"""Post-process uncertain Phase 3B rows against frozen, earlier event members."""

from __future__ import annotations

import re
from itertools import combinations

import pandas as pd

from .clustering_eval import bcubed_scores, pairwise_scores


def candidates(frame: pd.DataFrame, target_ids: set[str], *, max_gap_days: int,
               max_event_days: int, top_k: int) -> pd.DataFrame:
    """Keep the eligible saved candidate and fill remaining slots by headline Jaccard."""
    times = pd.to_datetime(frame.published_at, utc=True)
    if not times.is_monotonic_increasing:
        raise ValueError("Expected chronological article order")
    gap = pd.Timedelta(days=max_gap_days)
    age = pd.Timedelta(days=max_event_days)
    first = times.groupby(frame.event_id).min().to_dict()
    events = frame.event_id.fillna("").tolist()
    ids = frame.article_id.tolist()
    titles = frame.title.tolist()
    targets = frame.article_id.isin(target_ids) & frame.decision.eq("uncertain")
    rows = []
    tokens = {}
    for i in targets.to_numpy().nonzero()[0]:
        now = times.iloc[i]
        start, stop = times.searchsorted([now - gap, now])
        saved = frame.best_candidate.iloc[i]
        query = set(re.findall(r"\w+", titles[i].casefold()))
        best = {}
        for j in range(start, stop):
            event = events[j]
            if not event or event == events[i] or now - first[event] > age:
                continue
            if j not in tokens:
                tokens[j] = set(re.findall(r"\w+", titles[j].casefold()))
            overlap = len(query & tokens[j])
            if not overlap and event != saved:
                continue
            similarity = overlap / len(query | tokens[j]) if overlap else 0.0
            if event not in best or (similarity, j) > best[event]:
                best[event] = (similarity, j)
        ranked = sorted(best, key=lambda e: (e == saved, best[e]), reverse=True)
        rows.extend((ids[i], event, ids[best[event][1]]) for event in ranked[:top_k])
    return pd.DataFrame(rows, columns=["article_id", "candidate", "representative_id"])


def score_pairs(pairs: pd.DataFrame, text: pd.Series, cfg: dict) -> list[float]:
    """Score query and representative together. Sigmoid scores are not calibrated probabilities."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    model_id = cfg["model"]
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=cfg["revision"])
    model = AutoModelForSequenceClassification.from_pretrained(
        model_id, revision=cfg["revision"], use_safetensors=True
    ).to(cfg["device"]).eval()
    scores = []
    batch_size = cfg["batch_size"]
    with torch.inference_mode():
        for start in range(0, len(pairs), batch_size):
            batch = pairs.iloc[start:start + batch_size]
            inputs = tokenizer(
                text.loc[batch.article_id].tolist(), text.loc[batch.representative_id].tolist(),
                padding=True, truncation=True, max_length=cfg["max_length"], return_tensors="pt",
            ).to(model.device)
            scores.extend(model(**inputs).logits.squeeze(-1).sigmoid().tolist())
    return scores


def assign(frame: pd.DataFrame, scores: pd.DataFrame, cutoff: float) -> pd.DataFrame:
    """Keep original decision metadata and change only the qualifying event IDs."""
    winners = (scores.loc[scores.score >= cutoff]
               .sort_values("score", ascending=False, kind="stable")
               .drop_duplicates("article_id").set_index("article_id").candidate)
    result = frame.copy()
    selected = result.article_id.map(winners)
    change = result.decision.eq("uncertain") & selected.notna()
    result.loc[change, "event_id"] = selected[change]
    return result


def audit(sample: pd.DataFrame) -> tuple[dict, dict]:
    """Score exactly the aligned sample and enumerate unordered pair errors."""
    gold = sample.gold_cluster_id
    pred = sample.event_id.fillna("")
    pred = pred.mask(pred.str.strip().eq(""), "__singleton__" + sample.sample_id)

    def links(labels):
        return {pair for _, group in sample.groupby(labels)
                for pair in combinations(sorted(group.sample_id), 2)}

    actual, predicted = links(gold), links(pred)
    errors = {
        "false_merge": sorted(predicted - actual),
        "false_split": sorted(actual - predicted),
    }
    scores = {
        "predicted_clusters": int(pred.nunique()),
        **bcubed_scores(gold.tolist(), pred.tolist()),
        **pairwise_scores(gold.tolist(), pred.tolist()),
        **{key: len(value) for key, value in errors.items()},
    }
    return scores, errors
