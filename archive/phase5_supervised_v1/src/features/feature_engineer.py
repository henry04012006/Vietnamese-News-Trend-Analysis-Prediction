#!/usr/bin/env python3
"""
Phase 5 Feature Engineering & Target Labeling Pipeline for Vietnamese News Trend Prediction.

Builds strictly causal (zero lookahead leakage) event-level feature matrices over a 7-day
lookback window [t-6, t] and constructs 3-day forward prediction targets [t+1, t+3].

Key Innovations Addressing Class Imbalance & Model Collapse:
1. Principled Candidate Cohort Selection (`is_candidate_cluster_at_t`):
   Separates confirmed / emerging event clusters at time t (cumulative_articles >= 2 or
   semantic neighborhood uncertain match >= 1, and not yet saturated vol_7d <= 25; N = 83,021)
   from isolated 1-article noise singletons (~288k dead-on-arrival rows).
2. Multi-Criteria Volume-Normalized Emerging Trend Definition (`is_emerging_next_3d`):
   Normalizes future 3-day volume against total corpus daily volume (`coverage_daily.csv`)
   to eliminate the 2023-2025 vs. 2026 corpus size bias, combined with momentum and
   cross-source dissemination conditions (yielding ~17.0% balanced positive rate on candidates).
3. Six Feature Families (89 strictly causal features):
   - Temporal Volume, Lag Profile & Corpus-Normalized Shares (t-6 -> t)
   - Cross-Source Dissemination, Entropy & Causal Sub-Day Lead-Lag Hours
   - Intra-Day Micro-Timing & Right-Truncation Compensation (evening breaking news rate)
   - Phase 3 Clustering Confidence & Semantic Neighborhood Hubness (`best_candidate` buzz)
   - NER Entity Richness, Daily Corpus Entity Buzz & Train-Only Empirical Bayes Entity Priors
   - Article Depth, Vietnamese News Lexical Triggers & 12-Dim TF-IDF+SVD Semantic Vectors
"""

import sys
if "/tmp/xgb_fix" not in sys.path:
    sys.path.insert(0, "/tmp/xgb_fix")

import json
import time
import warnings
from pathlib import Path
from typing import Dict, List, Tuple, Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import src.config as cfg

TRAIN_CUTOFF_DATE = "2026-04-01"
VAL_CUTOFF_DATE = "2026-08-01"
MAX_VALID_TARGET_DATE = "2026-11-03"  # Excludes 2026-11-04..07 so [t+1, t+3] avoids partial day 2026-11-07
HIATUS_START_DATE = "2026-05-10"
HIATUS_END_DATE = "2026-05-18"

SVD_COMPONENTS = 12
SVD_COLUMNS: List[str] = [f"text_svd_{i}" for i in range(SVD_COMPONENTS)]

FEATURE_COLUMNS: List[str] = [
    # Family 1: Temporal Volume, Lags & Corpus-Normalized Shares (26 features)
    "article_count",
    "source_count",
    "count_thanhnien",
    "count_tuoitre",
    "count_vietnamnet",
    "cumulative_articles",
    "event_age_days",
    "is_first_day",
    "cumulative_sources",
    "art_lag_1",
    "art_lag_2",
    "art_lag_3",
    "vol_2d",
    "vol_3d",
    "vol_7d",
    "vol_prev_3d",
    "active_days_3d",
    "active_days_7d",
    "max_daily_7d",
    "active_density_7d",
    "days_since_prev_active",
    "vol_share_1d",
    "vol_share_3d",
    "vol_share_7d",
    "daily_vol_rank_pct",
    "daily_buzz_rank_pct",
    # Family 2: Velocity, Momentum & Cross-Source Dynamics (11 features)
    "velocity_3d",
    "acceleration_3d",
    "diff_1d_lag1",
    "ratio_1d_to_max7d",
    "concentration_1d_7d",
    "new_sources_today",
    "share_thanhnien",
    "share_tuoitre",
    "share_vietnamnet",
    "source_entropy_today",
    "lag_2nd_src_hours_at_t",
    "lag_3rd_src_hours_at_t",
    # Family 3: Intra-Day Micro-Timing & Right-Truncation Compensation (9 features)
    "first_pub_hour",
    "last_pub_hour",
    "mean_pub_hour",
    "intraday_span_hours",
    "remaining_hours_in_day",
    "intraday_rate",
    "evening_art_share",
    "morning_art_share",
    "seed_first_hour",
    # Family 4: Phase 3 Semantic Clustering & Neighborhood Buzz (15 features)
    "mean_match_score",
    "max_match_score",
    "min_match_score",
    "std_match_score",
    "seed_match_score",
    "uncertain_cnt_today",
    "match_cnt_today",
    "inbound_cand_cnt",
    "inbound_cand_3d",
    "inbound_cand_7d",
    "cum_inbound_cand",
    "inbound_uncertain_cnt",
    "cum_uncertain_inbound",
    "inbound_cand_mean_score",
    "inbound_cand_max_score",
    # Family 5: NER Entity Richness & Daily Corpus Buzz (7 features)
    "unique_entities_today",
    "mean_entities_today",
    "max_entities_today",
    "entity_buzz_max_today",
    "entity_buzz_mean_today",
    "entity_buzz_sum_today",
    "ent_buzz_max_7d",
    # Family 6: Content Depth, Lexical Triggers, Category Priors & Calendar (20 features)
    "mean_words_today",
    "max_words_today",
    "min_words_today",
    "cum_mean_words",
    "seed_words",
    "mean_title_chars_today",
    "mean_tags_today",
    "max_tags_today",
    "num_title_ratio",
    "colon_title_ratio",
    "kw_disaster",
    "kw_legal",
    "kw_exam_edu",
    "kw_diplomacy_state",
    "kw_tournament",
    "kw_update_series",
    "category_id",
    "cat_prior_emerge_rate",
    "cat_prior_future_3d",
    "is_capped_tournament",
    "day_of_week",
    "is_weekend",
    "month",
] + SVD_COLUMNS


def build_phase5_features(
    data_dir: Path = cfg.PROCESSED_MULTISOURCE_DIR,
    save_outputs: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Construct the full Phase 5 feature panel and the filtered Candidate Cohort dataset.

    Returns
    -------
    df_valid : pd.DataFrame
        All valid active event-days (excluding scraper hiatus and partial boundary days).
    df_candidates : pd.DataFrame
        Tracked candidate event clusters at time t (not yet saturated, ready for Phase 6 ML).
    metadata : Dict[str, Any]
        Summary statistics, feature list, target definitions, and benchmark metrics.
    """
    t0 = time.perf_counter()
    print("=" * 80)
    print("  PHASE 5: FEATURE ENGINEERING & TARGET LABELING PIPELINE")
    print("=" * 80)

    # 1. Load source tables
    ed = pd.read_parquet(data_dir / "event_daily.parquet")
    ev = pd.read_parquet(data_dir / "events.parquet", columns=["event_id", "duration_days", "category"])
    ae = pd.read_parquet(data_dir / "article_events.parquet")
    cov = pd.read_csv(data_dir / "coverage_daily.csv")
    ac = pd.read_parquet(
        data_dir / "articles_clean.parquet",
        columns=["article_id", "title", "description", "title_chars", "content_words", "tags"],
    )
    print(f"[1/6] Loaded input tables in {time.perf_counter() - t0:.2f}s (event_daily={len(ed):,}, articles={len(ae):,})")

    # 2. Article-level enrichments (strictly aligned by article timestamp)
    ae_v = ae[ae["decision"] != "routine"].merge(ac, on="article_id", how="left")
    ae_v["date"] = ae_v["published_at"].str.slice(0, 10)
    ae_v["pub_dt"] = (
        pd.to_datetime(ae_v["published_at"], utc=True)
        .dt.tz_convert("Asia/Ho_Chi_Minh")
        .dt.tz_localize(None)
    )
    ae_v["pub_hour"] = ae_v["pub_dt"].dt.hour + ae_v["pub_dt"].dt.minute / 60.0
    ae_v["is_evening"] = (ae_v["pub_hour"] >= 18.0).astype(int)
    ae_v["is_morning"] = (ae_v["pub_hour"] < 10.0).astype(int)
    ae_v["n_ent"] = ae_v["entities"].map(
        lambda s: len(json.loads(s)) if isinstance(s, str) and s.startswith("[") else 0
    )
    ae_v["n_tags"] = ae_v["tags"].fillna("").map(lambda s: 0 if not s.strip() else s.count(",") + 1)
    ae_v["has_num_title"] = ae_v["title"].fillna("").str.contains(r"\d", regex=True).astype(int)
    ae_v["has_colon_title"] = ae_v["title"].fillna("").str.contains(r"[:?]", regex=True).astype(int)
    ae_v["is_uncertain_art"] = (ae_v["decision"] == "uncertain").astype(int)
    ae_v["is_match_art"] = (ae_v["decision"] == "match").astype(int)

    # Causal sub-day source lead-lag hours
    src_first = ae_v.groupby(["event_id", "source"], sort=False).agg(
        first_src_dt=("pub_dt", "min"),
        first_src_date=("date", "min"),
    ).reset_index().sort_values(["event_id", "first_src_dt"])
    src_first["src_rank"] = src_first.groupby("event_id").cumcount() + 1

    ev_t0 = src_first[src_first["src_rank"] == 1].set_index("event_id")["first_src_dt"]
    src_2 = src_first[src_first["src_rank"] == 2].set_index("event_id")
    src_3 = src_first[src_first["src_rank"] == 3].set_index("event_id")

    lag2_series = ((src_2["first_src_dt"] - ev_t0.loc[src_2.index]).dt.total_seconds() / 3600.0).rename("lag_2nd_src_hours")
    lag2_date = src_2["first_src_date"].rename("date_2nd_src")
    lag3_series = ((src_3["first_src_dt"] - ev_t0.loc[src_3.index]).dt.total_seconds() / 3600.0).rename("lag_3rd_src_hours")
    lag3_date = src_3["first_src_date"].rename("date_3rd_src")
    ev_lags = pd.concat([lag2_series, lag2_date, lag3_series, lag3_date], axis=1).reset_index()

    # Daily article aggregation
    art_daily = ae_v.groupby(["event_id", "date"], sort=False).agg(
        first_pub_hour=("pub_hour", "min"),
        last_pub_hour=("pub_hour", "max"),
        mean_pub_hour=("pub_hour", "mean"),
        evening_art_cnt=("is_evening", "sum"),
        morning_art_cnt=("is_morning", "sum"),
        mean_match_score=("match_score", "mean"),
        max_match_score=("match_score", "max"),
        min_match_score=("match_score", "min"),
        std_match_score=("match_score", "std"),
        uncertain_cnt_today=("is_uncertain_art", "sum"),
        match_cnt_today=("is_match_art", "sum"),
        mean_entities_today=("n_ent", "mean"),
        max_entities_today=("n_ent", "max"),
        mean_words_today=("content_words", "mean"),
        max_words_today=("content_words", "max"),
        min_words_today=("content_words", "min"),
        sum_words_today=("content_words", "sum"),
        mean_title_chars_today=("title_chars", "mean"),
        mean_tags_today=("n_tags", "mean"),
        max_tags_today=("n_tags", "max"),
        num_title_ratio=("has_num_title", "mean"),
        colon_title_ratio=("has_colon_title", "mean"),
        category_mode=("category", "first"),
        daily_text=("title", lambda s: " ".join(s.dropna().astype(str).tolist()[:5])),
    ).reset_index()
    art_daily["std_match_score"] = art_daily["std_match_score"].fillna(0.0)
    art_daily["intraday_span_hours"] = art_daily["last_pub_hour"] - art_daily["first_pub_hour"]
    art_daily["remaining_hours_in_day"] = np.maximum(0.5, 24.0 - art_daily["first_pub_hour"])

    # Inbound semantic neighborhood buzz (best_candidate references on date t)
    inbound = ae_v[ae_v["event_id"] != ae_v["best_candidate"]].groupby(["best_candidate", "date"], sort=False).agg(
        inbound_cand_cnt=("article_id", "count"),
        inbound_cand_mean_score=("match_score", "mean"),
        inbound_cand_max_score=("match_score", "max"),
        inbound_uncertain_cnt=("is_uncertain_art", "sum"),
    ).reset_index().rename(columns={"best_candidate": "event_id"})

    # Entity daily corpus buzz
    ae_ent = ae_v[["event_id", "date", "entities"]].copy()
    ae_ent["ent_list"] = ae_ent["entities"].map(
        lambda s: json.loads(s) if isinstance(s, str) and s.startswith("[") else []
    )
    exploded = ae_ent[["event_id", "date", "ent_list"]].explode("ent_list").dropna(subset=["ent_list"])
    exploded = exploded[exploded["ent_list"].astype(str).str.len() > 1]
    ent_date_freq = exploded.groupby(["date", "ent_list"], sort=False).size().rename("ent_daily_corpus_freq").reset_index()
    exploded = exploded.merge(ent_date_freq, on=["date", "ent_list"], how="left")
    ent_event_daily = exploded.groupby(["event_id", "date"], sort=False).agg(
        unique_entities_today=("ent_list", "nunique"),
        entity_buzz_max_today=("ent_daily_corpus_freq", "max"),
        entity_buzz_mean_today=("ent_daily_corpus_freq", "mean"),
        entity_buzz_sum_today=("ent_daily_corpus_freq", "sum"),
    ).reset_index()
    print(f"[2/6] Aggregated article micro-timing, semantic hubness & entity buzz in {time.perf_counter() - t0:.2f}s")

    # 3. Merge onto event_daily and compute sliding windows
    df = ed.merge(art_daily, on=["event_id", "date"], how="left")
    df = df.merge(inbound, on=["event_id", "date"], how="left")
    df = df.merge(ent_event_daily, on=["event_id", "date"], how="left")
    df = df.merge(ev_lags, on="event_id", how="left")

    # Capped tournament flag (causal version: Sports category AND event_age_days >= 7 or high tournament keyword)
    df["is_capped_tournament"] = (
        (df["category_mode"] == "Thể thao") & (df["event_age_days"] >= 7)
    ).astype(int)

    # Strictly causal lead-lag hours at date t
    df["lag_2nd_src_hours_at_t"] = np.where(
        df["date_2nd_src"].notna() & (df["date"] >= df["date_2nd_src"]),
        df["lag_2nd_src_hours"],
        -1.0,
    )
    df["lag_3rd_src_hours_at_t"] = np.where(
        df["date_3rd_src"].notna() & (df["date"] >= df["date_3rd_src"]),
        df["lag_3rd_src_hours"],
        -1.0,
    )
    df = df.drop(columns=["lag_2nd_src_hours", "date_2nd_src", "lag_3rd_src_hours", "date_3rd_src"])

    fill_zero_cols = [
        "inbound_cand_cnt", "inbound_cand_mean_score", "inbound_cand_max_score", "inbound_uncertain_cnt",
        "unique_entities_today", "entity_buzz_max_today", "entity_buzz_mean_today", "entity_buzz_sum_today",
    ]
    for c in fill_zero_cols:
        df[c] = df[c].fillna(0.0)

    df["intraday_rate"] = df["article_count"] / df["remaining_hours_in_day"]
    df["evening_art_share"] = df["evening_art_cnt"] / df["article_count"]
    df["morning_art_share"] = df["morning_art_cnt"] / df["article_count"]
    df["share_thanhnien"] = df["count_thanhnien"] / df["article_count"]
    df["share_tuoitre"] = df["count_tuoitre"] / df["article_count"]
    df["share_vietnamnet"] = df["count_vietnamnet"] / df["article_count"]

    df = df.sort_values(["event_id", "date"]).reset_index(drop=True)
    df["dt"] = pd.to_datetime(df["date"])

    # Cumulative running event features up to date t
    df["cum_inbound_cand"] = df.groupby("event_id", sort=False)["inbound_cand_cnt"].cumsum()
    df["cum_uncertain_inbound"] = df.groupby("event_id", sort=False)["inbound_uncertain_cnt"].cumsum()
    df["cum_words"] = df.groupby("event_id", sort=False)["sum_words_today"].cumsum()
    df["cum_mean_words"] = df["cum_words"] / df["cumulative_articles"]
    df["seed_match_score"] = df.groupby("event_id", sort=False)["max_match_score"].transform("first")
    df["seed_first_hour"] = df.groupby("event_id", sort=False)["first_pub_hour"].transform("first")
    df["seed_words"] = df.groupby("event_id", sort=False)["mean_words_today"].transform("first")

    # Self-join on event_id for exact calendar lookbacks [t-6..t] and forward horizon [t+1..t+3]
    m = df[[
        "event_id", "dt", "article_count", "source_count", "inbound_cand_cnt",
        "entity_buzz_max_today", "count_thanhnien", "count_tuoitre", "count_vietnamnet"
    ]].merge(
        df[[
            "event_id", "dt", "article_count", "source_count", "inbound_cand_cnt",
            "entity_buzz_max_today", "count_thanhnien", "count_tuoitre", "count_vietnamnet"
        ]],
        on="event_id", suffixes=("", "_o")
    )
    m["diff"] = (m["dt_o"] - m["dt"]).dt.days

    lag1 = m[m["diff"] == -1].set_index(["event_id", "dt"])["article_count_o"].rename("art_lag_1")
    lag2 = m[m["diff"] == -2].set_index(["event_id", "dt"])["article_count_o"].rename("art_lag_2")
    lag3 = m[m["diff"] == -3].set_index(["event_id", "dt"])["article_count_o"].rename("art_lag_3")

    p7 = m[m["diff"].between(-6, 0)].groupby(["event_id", "dt"]).agg(
        vol_7d=("article_count_o", "sum"),
        active_days_7d=("article_count_o", "count"),
        max_daily_7d=("article_count_o", "max"),
        inbound_cand_7d=("inbound_cand_cnt_o", "sum"),
        ent_buzz_max_7d=("entity_buzz_max_today_o", "max"),
    )
    p3 = m[m["diff"].between(-2, 0)].groupby(["event_id", "dt"]).agg(
        vol_3d=("article_count_o", "sum"),
        active_days_3d=("article_count_o", "count"),
        inbound_cand_3d=("inbound_cand_cnt_o", "sum"),
    )
    prev3 = m[m["diff"].between(-5, -3)].groupby(["event_id", "dt"]).agg(
        vol_prev_3d=("article_count_o", "sum"),
    )
    f3 = m[m["diff"].between(1, 3)].groupby(["event_id", "dt"]).agg(
        future_article_count_3d=("article_count_o", "sum"),
        future_active_days_3d=("article_count_o", "count"),
        future_max_daily_3d=("article_count_o", "max"),
        future_tn=("count_thanhnien_o", "sum"),
        future_tt=("count_tuoitre_o", "sum"),
        future_vnn=("count_vietnamnet_o", "sum"),
    )

    df = df.set_index(["event_id", "dt"]).join([lag1, lag2, lag3, p7, p3, prev3, f3]).fillna(0).reset_index()
    df["future_sources_3d"] = (
        (df["future_tn"] > 0).astype(int)
        + (df["future_tt"] > 0).astype(int)
        + (df["future_vnn"] > 0).astype(int)
    )
    df["vol_2d"] = df["article_count"] + df["art_lag_1"]

    df["prev_dt"] = df.groupby("event_id")["dt"].shift(1)
    df["days_since_prev_active"] = (df["dt"] - df["prev_dt"]).dt.days.fillna(0).astype(int)
    df["prev_cum_sources"] = df.groupby("event_id")["cumulative_sources"].shift(1).fillna(0).astype(int)
    df["new_sources_today"] = df["cumulative_sources"] - df["prev_cum_sources"]

    # Corpus daily volume normalization
    cov["total"] = cov["Tuổi Trẻ"] + cov["Thanh Niên"] + cov["VietnamNet"]
    cov_dt = cov.set_index(pd.to_datetime(cov["date"]))["total"].sort_index()
    cov_df = pd.DataFrame({
        "dt": cov_dt.index,
        "corpus_1d": cov_dt.values,
        "corpus_3d": cov_dt.rolling(3, min_periods=1).sum().values,
        "corpus_7d": cov_dt.rolling(7, min_periods=1).sum().values,
        "future_corpus_3d": (cov_dt.shift(-1) + cov_dt.shift(-2) + cov_dt.shift(-3)).values,
    })
    df = df.merge(cov_df, on="dt", how="left")

    df["vol_share_1d"] = df["article_count"] / df["corpus_1d"] * 1000.0
    df["vol_share_3d"] = df["vol_3d"] / df["corpus_3d"] * 1000.0
    df["vol_share_7d"] = df["vol_7d"] / df["corpus_7d"] * 1000.0
    df["future_share_3d"] = df["future_article_count_3d"] / df["future_corpus_3d"] * 1000.0

    df["daily_vol_rank_pct"] = df.groupby("date")["article_count"].rank(pct=True)
    df["daily_buzz_rank_pct"] = df.groupby("date")["inbound_cand_cnt"].rank(pct=True)

    df["velocity_3d"] = df["vol_3d"] / 3.0
    df["acceleration_3d"] = (df["vol_3d"] - df["vol_prev_3d"]) / np.maximum(1.0, df["vol_prev_3d"])
    df["diff_1d_lag1"] = df["article_count"] - df["art_lag_1"]
    df["ratio_1d_to_max7d"] = df["article_count"] / np.maximum(1.0, df["max_daily_7d"])
    df["concentration_1d_7d"] = df["article_count"] / np.maximum(1.0, df["vol_7d"])
    df["active_density_7d"] = df["active_days_7d"] / np.minimum(7.0, df["event_age_days"] + 1.0)

    eps = 1e-9
    p_tn = df["share_thanhnien"]
    p_tt = df["share_tuoitre"]
    p_vn = df["share_vietnamnet"]
    df["source_entropy_today"] = -(
        p_tn * np.log(p_tn + eps) + p_tt * np.log(p_tt + eps) + p_vn * np.log(p_vn + eps)
    ) / np.log(3.0)
    df["source_entropy_today"] = df["source_entropy_today"].clip(0.0, 1.0)

    df["day_of_week"] = df["dt"].dt.dayofweek
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["month"] = df["dt"].dt.month
    df["year"] = df["dt"].dt.year

    # Vietnamese news domain lexical triggers
    txt_lower = df["daily_text"].fillna("").str.lower()
    df["kw_disaster"] = txt_lower.str.contains(
        r"\bbão\b|áp thấp|mưa lũ|sạt lở|động đất|lật tàu|lật ca nô|cháy lớn|hỏa hoạn", regex=True
    ).astype(int)
    df["kw_legal"] = txt_lower.str.contains(
        r"khởi tố|bắt tạm giam|bị can|điều tra|xét xử|tuyên án|sai phạm|đường dây", regex=True
    ).astype(int)
    df["kw_exam_edu"] = txt_lower.str.contains(
        r"điểm thi|đáp án|thi lớp 10|tốt nghiệp thpt|tuyển sinh|môn toán|môn văn|điểm chuẩn", regex=True
    ).astype(int)
    df["kw_diplomacy_state"] = txt_lower.str.contains(
        r"tổng bí thư|thủ tướng|chủ tịch nước|quốc hội|bộ chính trị|trung ương|đại hội", regex=True
    ).astype(int)
    df["kw_tournament"] = txt_lower.str.contains(
        r"chung kết|bán kết|vòng loại|world cup|asean cup|aff cup|sea games|u23|u22|tuyển việt nam", regex=True
    ).astype(int)
    df["kw_update_series"] = txt_lower.str.contains(
        r"vụ |sau vụ|diễn biến mới|cập nhật|ngày thứ|tiếp tục", regex=True
    ).astype(int)
    print(f"[3/6] Computed 7-day rolling windows, corpus normalization & lexical triggers in {time.perf_counter() - t0:.2f}s")

    # 4. Fit TF-IDF + TruncatedSVD strictly on Train (< 2026-04-01)
    train_mask_svd = df["date"] < TRAIN_CUTOFF_DATE
    tfidf = TfidfVectorizer(max_features=12000, ngram_range=(1, 2), min_df=10, sublinear_tf=True, dtype=np.float64)
    X_tfidf_train = tfidf.fit_transform(df.loc[train_mask_svd, "daily_text"].fillna(""))
    X_tfidf_all = tfidf.transform(df["daily_text"].fillna(""))

    svd = TruncatedSVD(n_components=SVD_COMPONENTS, random_state=42)
    svd.fit(X_tfidf_train)
    svd_feats = np.nan_to_num(svd.transform(X_tfidf_all), nan=0.0, posinf=0.0, neginf=0.0)
    for i, col in enumerate(SVD_COLUMNS):
        df[col] = svd_feats[:, i].astype(np.float32)
    print(f"[4/6] Fitted causal TF-IDF + {SVD_COMPONENTS}-dim SVD embeddings in {time.perf_counter() - t0:.2f}s")

    # 5. Filter valid observation window & define Targets and Candidate Cohorts
    valid_mask = (~df["date"].between(HIATUS_START_DATE, HIATUS_END_DATE)) & (df["date"] <= MAX_VALID_TARGET_DATE)
    df_v = df[valid_mask].copy().reset_index(drop=True)

    cat_codes = {c: i for i, c in enumerate(sorted(df_v["category_mode"].fillna("Không rõ").unique()))}
    df_v["category_id"] = df_v["category_mode"].fillna("Không rõ").map(cat_codes)

    # Target 1 (Primary): Principled Multi-Criteria Emerging Trend (is_emerging_next_3d)
    #   Condition 1 (Not yet saturated at t): vol_7d <= 25
    #   Condition 2 (Volume-normalized breakout OR Multi-source rapid expansion in next 3 days):
    #     Pathway A: future_article_count_3d >= 3 AND (future_share_3d >= 1.8/1k OR future_article_count_3d >= 4)
    #                AND future_article_count_3d >= 0.75 * vol_3d
    #     Pathway B: future_article_count_3d >= 2 AND future_sources_3d >= 2
    #                AND future_article_count_3d >= article_count
    df_v["is_emerging_next_3d"] = (
        (df_v["vol_7d"] <= 25)
        & (
            (
                (df_v["future_article_count_3d"] >= 3)
                & ((df_v["future_share_3d"] >= 1.8) | (df_v["future_article_count_3d"] >= 4))
                & (df_v["future_article_count_3d"] >= 0.75 * df_v["vol_3d"])
            )
            | (
                (df_v["future_article_count_3d"] >= 2)
                & (df_v["future_sources_3d"] >= 2)
                & (df_v["future_article_count_3d"] >= df_v["article_count"])
            )
        )
    ).astype(int)

    # Target 2 (Strict High-Volume Viral Tier):
    df_v["is_emerging_viral_3d"] = (
        (df_v["vol_7d"] <= 25)
        & (df_v["future_article_count_3d"] >= 3)
        & ((df_v["future_share_3d"] >= 2.5) | (df_v["future_article_count_3d"] >= 5))
        & (df_v["future_article_count_3d"] >= df_v["vol_3d"])
        & ((df_v["future_sources_3d"] >= 2) | (df_v["cumulative_sources"] >= 2))
    ).astype(int)

    # Target 3 (Legacy Absolute >=10 threshold for ablation comparison):
    df_v["is_emerging_legacy_abs"] = (
        (df_v["future_article_count_3d"] >= 10)
        & (df_v["future_article_count_3d"] >= 2 * df_v["vol_7d"])
    ).astype(int)

    # Regression targets
    df_v["future_article_count_3d"] = df_v["future_article_count_3d"].astype(np.int64)
    df_v["future_log_count_3d"] = np.log1p(df_v["future_article_count_3d"].values).astype(np.float32)

    # Train-only (< 2026-04-01) Category Empirical Bayes Priors
    train_slice = df_v[df_v["date"] < TRAIN_CUTOFF_DATE]
    cat_prior_em = train_slice.groupby("category_id")["is_emerging_next_3d"].mean().to_dict()
    cat_prior_fut = train_slice.groupby("category_id")["future_article_count_3d"].mean().to_dict()
    df_v["cat_prior_emerge_rate"] = df_v["category_id"].map(cat_prior_em).fillna(train_slice["is_emerging_next_3d"].mean())
    df_v["cat_prior_future_3d"] = df_v["category_id"].map(cat_prior_fut).fillna(train_slice["future_article_count_3d"].mean())

    # Candidate Cohort Flag (`is_candidate_cluster_at_t`):
    # Events at time t that have already formed a confirmed cluster (cumulative_articles >= 2)
    # OR triggered an uncertain semantic neighbor on day t (inbound_uncertain_cnt >= 1),
    # AND are not yet saturated (vol_7d <= 25).
    df_v["is_candidate_cluster_at_t"] = (
        (df_v["vol_7d"] <= 25)
        & ((df_v["cumulative_articles"] >= 2) | (df_v["inbound_uncertain_cnt"] >= 1))
    )

    # Temporal split label
    df_v["split"] = np.where(
        df_v["date"] < TRAIN_CUTOFF_DATE,
        "train",
        np.where(df_v["date"] < VAL_CUTOFF_DATE, "val", "test"),
    )

    keep_cols = (
        ["event_id", "date", "year", "split", "category_mode", "is_candidate_cluster_at_t"]
        + FEATURE_COLUMNS
        + [
            "future_article_count_3d",
            "future_log_count_3d",
            "future_sources_3d",
            "future_share_3d",
            "is_emerging_next_3d",
            "is_emerging_viral_3d",
            "is_emerging_legacy_abs",
        ]
    )
    df_v = df_v[keep_cols]
    df_candidates = df_v[df_v["is_candidate_cluster_at_t"]].reset_index(drop=True)

    print(f"[5/6] Constructed full valid panel ({len(df_v):,} rows) & Candidate Cohort ({len(df_candidates):,} rows)")

    if save_outputs:
        df_v.to_parquet(cfg.PHASE5_FEATURES_PARQUET, index=False, compression="snappy")
        df_candidates.to_parquet(cfg.PHASE5_CANDIDATES_PARQUET, index=False, compression="snappy")
        print(f"[6/6] Saved {cfg.PHASE5_FEATURES_PARQUET.name} and {cfg.PHASE5_CANDIDATES_PARQUET.name}")

    metadata = {
        "total_valid_event_days": len(df_v),
        "total_candidate_cluster_days": len(df_candidates),
        "num_features": len(FEATURE_COLUMNS),
        "feature_columns": FEATURE_COLUMNS,
        "candidate_split_counts": df_candidates["split"].value_counts().to_dict(),
        "candidate_positive_rates": df_candidates.groupby("split")["is_emerging_next_3d"].mean().round(4).to_dict(),
        "full_panel_positive_rates": df_v.groupby("split")["is_emerging_next_3d"].mean().round(4).to_dict(),
    }
    if save_outputs:
        with open(cfg.PHASE5_METADATA_JSON, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

    return df_v, df_candidates, metadata


if __name__ == "__main__":
    build_phase5_features(save_outputs=True)
