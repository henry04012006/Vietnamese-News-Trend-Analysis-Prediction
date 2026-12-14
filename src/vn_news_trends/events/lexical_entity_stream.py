"""Phase 3 — Branch A: Lexical & NER Entity Stream Extraction (Feature-Pivot).

Extracts normalized NER entities (from `article_events.parquet`) and salient
title TF-IDF n-gram keyphrases (from `articles_clean.parquet`) for all non-routine
articles, filtering overly generic background terms (>1% doc freq) and rare noise
(<10 articles). Produces `article_terms.parquet` and `term_vocab.parquet` for
Phase 4 canonical time-series construction and Phase 5 cross-branch burst validation.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from vn_news_trends.viz.style import PALETTE, apply_pub_style

REQUIRED_ARTICLE_TERMS_COLS: List[str] = [
    "article_id",
    "date",
    "source",
    "term",
    "term_type",
    "weight",
]

REQUIRED_TERM_VOCAB_COLS: List[str] = [
    "term",
    "term_type",
    "doc_freq",
    "doc_freq_ratio",
    "n_sources",
    "first_seen",
    "last_seen",
]

VN_STOPWORDS = {
    "của", "và", "các", "những", "trong", "cho", "với", "từ", "được", "không",
    "người", "này", "khi", "tại", "theo", "sau", "trước", "đang", "về", "đã",
    "sẽ", "bị", "do", "đến", "trên", "dưới", "nhiều", "cũng", "hơn", "như",
    "một", "hai", "ba", "ngày", "năm", "tháng", "tuần", "giờ", "phút", "qua",
    "lại", "nhưng", "vì", "nên", "nếu", "thì", "mà", "hay", "hoặc", "có",
    "là", "ở", "ra", "vào", "lên", "xuống", "đi", "để", "còn", "đều", "rất",
    "quá", "chỉ", "mới", "vừa", "đây", "đó", "nào", "gì", "sao", "ai", "đâu",
    "hôm", "nay", "mai", "tới", "bởi", "cùng", "giữa", "ngoài", "khác", "từng",
    "mỗi", "mọi", "tất", "cả", "hết", "làm", "nói", "biết", "thấy", "phải",
    "cần", "muốn", "khiến", "giúp", "gây", "mang", "tạo", "lấy", "đưa", "nhận",
    "việc", "cách", "lần", "đầu", "cuối", "sau", "trước", "vụ", "tin", "bài",
}

_PUNCT_STRIP_RE = re.compile(r"^[\s\W_]+|[\s\W_]+$", flags=re.UNICODE)
_MULTI_SPACE_RE = re.compile(r"\s+")
_PURE_NUM_RE = re.compile(r"^[\d\s.,:/-]+$")


def normalize_term(raw: str) -> str:
    """Normalize Vietnamese entity/term to canonical lowercase NFC form."""
    text = unicodedata.normalize("NFC", str(raw)).strip().lower()
    text = _MULTI_SPACE_RE.sub(" ", text)
    text = _PUNCT_STRIP_RE.sub("", text)
    return text


def _extract_entity_stream(
    df: pd.DataFrame,
    stop_entities: set[str],
    min_chars: int,
    min_df: int,
    max_df_ratio: float,
) -> pd.DataFrame:
    """Explode and filter Underthesea NER entities from article_events."""
    n_docs = max(1, len(df))
    max_df = int(np.floor(max_df_ratio * n_docs))

    art_ids: List[str] = []
    dates: List[str] = []
    sources: List[str] = []
    terms: List[str] = []

    for aid, dt, src, raw_ent in zip(
        df["article_id"].tolist(),
        df["date_str"].tolist(),
        df["source"].tolist(),
        df["entities"].tolist(),
    ):
        if not raw_ent or raw_ent == "[]":
            continue
        try:
            ent_list = json.loads(raw_ent) if isinstance(raw_ent, str) else list(raw_ent)
        except Exception:
            continue
        seen_local = set()
        for e in ent_list:
            norm = normalize_term(e)
            if (
                len(norm) < min_chars
                or norm in stop_entities
                or _PURE_NUM_RE.match(norm)
                or norm in seen_local
            ):
                continue
            seen_local.add(norm)
            art_ids.append(aid)
            dates.append(dt)
            sources.append(src)
            terms.append(norm)

    if not terms:
        return pd.DataFrame(columns=REQUIRED_ARTICLE_TERMS_COLS)

    ent_df = pd.DataFrame({
        "article_id": art_ids,
        "date": dates,
        "source": sources,
        "term": terms,
        "term_type": "entity",
        "weight": np.float32(1.0),
    })

    # Filter by global document frequency [min_df, max_df]
    df_counts = ent_df["term"].value_counts()
    valid_terms = df_counts[(df_counts >= min_df) & (df_counts <= max_df)].index
    ent_df = ent_df[ent_df["term"].isin(valid_terms)].reset_index(drop=True)
    return ent_df


def _extract_keyphrase_stream(
    df: pd.DataFrame,
    stop_entities: set[str],
    min_df: int,
    max_df_ratio: float,
    kp_cfg: Dict[str, Any],
) -> pd.DataFrame:
    """Extract top-k salient title n-gram keyphrases per article via TF-IDF."""
    if not kp_cfg.get("enabled", True) or len(df) == 0:
        return pd.DataFrame(columns=REQUIRED_ARTICLE_TERMS_COLS)

    ngram_range = tuple(kp_cfg.get("ngram_range", [2, 3]))
    max_features = int(kp_cfg.get("max_features", 8000))
    top_k = int(kp_cfg.get("top_k_per_article", 2))
    min_score = float(kp_cfg.get("min_tfidf_score", 0.28))

    titles = df["title"].fillna("").astype(str).tolist()
    vec = TfidfVectorizer(
        ngram_range=ngram_range,
        min_df=min_df,
        max_df=max_df_ratio,
        max_features=max_features,
        sublinear_tf=True,
        stop_words=list(VN_STOPWORDS),
        token_pattern=r"(?u)\b[^\W\d_]{2,}\b",
        dtype=np.float32,
    )
    X = vec.fit_transform(titles)
    vocab = vec.get_feature_names_out()

    # Filter out any n-grams that are in stop_entities
    valid_vocab_mask = np.array([t not in stop_entities for t in vocab], dtype=bool)

    art_ids_arr = df["article_id"].to_numpy()
    dates_arr = df["date_str"].to_numpy()
    sources_arr = df["source"].to_numpy()

    out_aids: List[str] = []
    out_dates: List[str] = []
    out_sources: List[str] = []
    out_terms: List[str] = []
    out_weights: List[float] = []

    indptr = X.indptr
    indices = X.indices
    data = X.data

    for row_idx in range(X.shape[0]):
        start, end = indptr[row_idx], indptr[row_idx + 1]
        if start == end:
            continue
        row_cols = indices[start:end]
        row_vals = data[start:end]

        keep = (row_vals >= min_score) & valid_vocab_mask[row_cols]
        if not np.any(keep):
            continue
        k_cols = row_cols[keep]
        k_vals = row_vals[keep]

        if len(k_vals) > top_k:
            top_idx = np.argpartition(k_vals, -top_k)[-top_k:]
            k_cols = k_cols[top_idx]
            k_vals = k_vals[top_idx]

        aid = art_ids_arr[row_idx]
        dt = dates_arr[row_idx]
        src = sources_arr[row_idx]
        for c, v in zip(k_cols, k_vals):
            out_aids.append(aid)
            out_dates.append(dt)
            out_sources.append(src)
            out_terms.append(str(vocab[c]))
            out_weights.append(float(v))

    if not out_terms:
        return pd.DataFrame(columns=REQUIRED_ARTICLE_TERMS_COLS)

    kp_df = pd.DataFrame({
        "article_id": out_aids,
        "date": out_dates,
        "source": out_sources,
        "term": out_terms,
        "term_type": "keyphrase",
        "weight": np.array(out_weights, dtype=np.float32),
    })

    # Re-enforce minimum post-filtering document frequency so sparse tail keyphrases are dropped
    df_counts = kp_df["term"].value_counts()
    valid_kp = df_counts[df_counts >= min_df].index
    return kp_df[kp_df["term"].isin(valid_kp)].reset_index(drop=True)


def build_branch_a_term_stream(
    df_articles: pd.DataFrame,
    df_events: pd.DataFrame,
    df_routine: pd.DataFrame,
    cfg: Dict[str, Any],
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """Build Phase 3 Branch A `article_terms` and `term_vocab` tables."""
    ba_cfg = cfg.get("branch_a_lexical_entity", {})
    max_df_ratio = float(ba_cfg.get("max_doc_freq_ratio", 0.01))
    min_df = int(ba_cfg.get("min_doc_freq", 10))
    min_chars = int(ba_cfg.get("min_term_chars", 3))
    stop_entities = {normalize_term(s) for s in ba_cfg.get("stop_entities", [])}
    kp_cfg = ba_cfg.get("tfidf_keyphrases", {})

    merged = (
        df_articles[["article_id", "date", "source", "title"]]
        .merge(df_events[["article_id", "entities"]], on="article_id", how="inner")
        .merge(df_routine[["article_id", "is_routine"]], on="article_id", how="inner")
    )
    non_routine = merged[~merged["is_routine"]].copy()
    non_routine["date_str"] = pd.to_datetime(non_routine["date"]).dt.strftime("%Y-%m-%d")
    n_non_routine = len(non_routine)

    ent_df = _extract_entity_stream(
        non_routine,
        stop_entities=stop_entities,
        min_chars=min_chars,
        min_df=min_df,
        max_df_ratio=max_df_ratio,
    )
    kp_df = _extract_keyphrase_stream(
        non_routine,
        stop_entities=stop_entities,
        min_df=min_df,
        max_df_ratio=max_df_ratio,
        kp_cfg=kp_cfg,
    )

    article_terms = pd.concat([ent_df, kp_df], ignore_index=True)
    article_terms = article_terms.drop_duplicates(
        subset=["article_id", "term", "term_type"]
    ).reset_index(drop=True)

    # Build term vocabulary summary
    vocab = (
        article_terms.groupby(["term", "term_type"], as_index=False)
        .agg(
            doc_freq=("article_id", "nunique"),
            n_sources=("source", "nunique"),
            first_seen=("date", "min"),
            last_seen=("date", "max"),
        )
    )
    vocab["doc_freq_ratio"] = (vocab["doc_freq"] / max(1, n_non_routine)).astype(np.float64)
    vocab = vocab.sort_values(["term_type", "doc_freq"], ascending=[True, False]).reset_index(drop=True)
    vocab = vocab[REQUIRED_TERM_VOCAB_COLS]

    n_ent_terms = int((vocab["term_type"] == "entity").sum())
    n_kp_terms = int((vocab["term_type"] == "keyphrase").sum())
    articles_with_term = int(article_terms["article_id"].nunique())

    summary = {
        "non_routine_articles_processed": int(n_non_routine),
        "articles_with_at_least_one_term": articles_with_term,
        "article_term_coverage_pct": round(articles_with_term / max(1, n_non_routine) * 100.0, 2),
        "total_article_term_links": int(len(article_terms)),
        "unique_entities_kept": n_ent_terms,
        "unique_keyphrases_kept": n_kp_terms,
        "multi_source_terms_pct": round(float((vocab["n_sources"] >= 2).mean() * 100.0), 2)
        if len(vocab) > 0
        else 0.0,
        "top_15_entities": vocab[vocab["term_type"] == "entity"]
        .head(15)[["term", "doc_freq", "n_sources"]]
        .to_dict(orient="records"),
        "top_15_keyphrases": vocab[vocab["term_type"] == "keyphrase"]
        .head(15)[["term", "doc_freq", "n_sources"]]
        .to_dict(orient="records"),
    }

    return article_terms[REQUIRED_ARTICLE_TERMS_COLS], vocab, summary


def plot_branch_a_overview(vocab: pd.DataFrame, summary: Dict[str, Any], out_dir: Path) -> Path:
    """Plot Top-15 NER Entities & Top-15 Title Keyphrases from Phase 3 Branch A."""
    apply_pub_style()
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_path = out_dir / "fig1_phase3_branch_a_term_stream.png"

    fig, axes = plt.subplots(1, 2, figsize=(14.6, 5.6))

    for ax, ttype, title, color in [
        (axes[0], "entity", f"A. Top 15 Filtered NER Entities (Total: {summary['unique_entities_kept']:,})", PALETTE["navy"]),
        (axes[1], "keyphrase", f"B. Top 15 Salient Title Keyphrases (Total: {summary['unique_keyphrases_kept']:,})", PALETTE["teal"]),
    ]:
        sub = vocab[vocab["term_type"] == ttype].head(15)
        y = np.arange(len(sub))
        bars = ax.barh(y, sub["doc_freq"], color=color, height=0.68, alpha=0.92)
        ax.set_yticks(y)
        ax.set_yticklabels(sub["term"], fontsize=9.0)
        ax.invert_yaxis()
        ax.set_xlabel("Distinct Non-Routine Articles (Document Frequency)")
        ax.set_xlim(0, sub["doc_freq"].max() * 1.22 if len(sub) > 0 else 10)
        ax.set_title(title)
        for bar, v in zip(bars, sub["doc_freq"]):
            ax.text(
                v + (sub["doc_freq"].max() * 0.015 if len(sub) > 0 else 1),
                bar.get_y() + bar.get_height() / 2,
                f"{int(v):,}",
                va="center",
                ha="left",
                fontsize=8.3,
                fontweight="bold",
            )

    fig.suptitle(
        f"Phase 3 Branch A (Feature-Pivot Stream): {summary['article_term_coverage_pct']:.1f}% Article Coverage | "
        f"{summary['multi_source_terms_pct']:.1f}% Multi-Source Terms",
        fontsize=13.2,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(fig_path)
    plt.close(fig)
    return fig_path
