# Task 5 · Reranking uncertain event assignments in Phase 3B

**We recommend keeping the original event assignments for trend detection.** The cross-encoder recovered 22 more same-event pairs overall, but it also grouped 37 more pairs from distinct events. Pairwise F1 rose from 0.6347 to 0.6391, while B³ F1 fell from 0.9330 to 0.9304.

## Research question and scope

When the original clustering score fell in the range `0.65 ≤ score < 0.72`, Phase 3B marked the article as `uncertain`, opened a new event and saved the best candidate. Could a cross-encoder recover articles about the same incident without grouping different incidents that share a topic?

The candidate pool came from 463,995 articles published by Thanh Niên, Tuổi Trẻ and VietnamNet between 1 January 2023 and 7 November 2026. Of the 34,560 uncertain articles in that stream, **112 were in the annotated sample**. We reranked those 112 and evaluated both sets of assignments on all 1,356 sampled articles across 1,032 reference events. We treated each of the 43 unassigned articles as a separate singleton.

## Results

The model scored 336 article–candidate pairs. Of the 112 uncertain articles, 35 joined the original best candidate, 24 joined an alternative and 53 kept their original event. The number of predicted clusters in the sample fell from 1,034 to 1,010.

| Measure | Baseline | Reranked | Change in percentage points |
| --- | ---: | ---: | ---: |
| B³ precision | 0.9365 | 0.9238 | −1.27 |
| B³ recall | 0.9295 | 0.9370 | +0.75 |
| **B³ F1** | **0.9330** | **0.9304** | **−0.26** |
| Pairwise precision | 0.6721 | 0.6482 | −2.39 |
| Pairwise recall | 0.6013 | 0.6303 | +2.90 |
| **Pairwise F1** | **0.6347** | **0.6391** | **+0.44** |

B³ gives each article equal weight, including singletons. Pairwise scoring counts links between articles, so a single move into a large event can change many pairs. Both measures show better recall and lower precision. The recall gain was large enough to raise only pairwise F1.

### Results by publication date

| Date | Articles | Uncertain | Reassigned | B³ F1, before → after | Pairwise F1, before → after |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 March 2026 | 663 | 68 | 30 | 0.9365 → 0.9365 | 0.6447 → 0.6501 |
| 15 June 2026 | 693 | 44 | 29 | 0.9294 → 0.9243 | 0.6286 → 0.6325 |

Pairwise F1 increased on both dates. B³ F1 was unchanged to four decimals in March and fell in June, when false merges increased from 113 to 140 pairs.

### Which errors changed?

Each count represents an unordered pair of articles. A false split separates two articles about the same event. A false merge groups articles from distinct reference events.

| Error | Baseline | Corrected | Introduced | Reranked | Net change |
| --- | ---: | ---: | ---: | ---: | ---: |
| False splits | 303 | 33 | 11 | 281 | −22 |
| False merges | 223 | 1 | 38 | 260 | +37 |

**A corrected split.** Article `P3_0266` asked why humans have yet to hear from extraterrestrial civilizations. Article `P3_0314` described how space weather could disrupt their signals. Both covered the same research. The reranker moved the second article from `E223338` to `E223312`, reuniting the pair.

**One move caused both kinds of error.** Article `P3_0164` covered Hanoi's plan to remove residency and district restrictions for grade 10 admissions. Moving it from `E223242` to `E222791` separated it from a second report on the Hanoi policy (`P3_0168`) and grouped it with a story about supplementary admissions in Ho Chi Minh City (`P3_0190`). The shared topic masked a difference in jurisdiction.

## Method

1. For each uncertain article, consider only articles published strictly earlier within the preceding three days. Exclude events older than 14 days. Keep the original candidate and retrieve up to two additional events.
2. Represent each event by the eligible article with the highest Jaccard similarity between sets of lowercased headline words. Rank alternatives by this score and require positive overlap.
3. Score each pair of headlines and leads with [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3), truncating the pair to 128 tokens. Accept the highest-scoring event if the sigmoid score reaches 0.5. Otherwise, retain the original assignment. The score measures relevance and is not a calibrated probability of event identity.
4. Change only the uncertain article's event ID. Keep the original histories for later queries. Use the consolidated Phase 3 labels only to evaluate the assignments, with no training or threshold tuning.

This retrospective comparison measures individual reassignments. It does not measure how updated event histories would influence later articles or how reranking would change detected trends. The sample covers only two dates, and independent annotator agreement remains unmeasured. A useful next experiment would check whether conflicting locations can prevent false merges, then evaluate that rule on additional dates.

## Reproduce the audit

Use Python 3.10 or later from the repository root. Place the shared inputs at the paths in [paths.yaml](../configs/paths.yaml). The repository excludes the datasets and generated audit files from Git.

| Input under `data/` | Purpose |
| --- | --- |
| `processed/articles_clean.parquet` | Headlines and leads |
| `processed/article_events.parquet` | Publication times, original decisions and candidate events |
| `annotations/event_clustering_1356/phase3_annotation_1356.csv` | Article IDs, sample IDs and dates |
| `annotations/event_clustering_1356/gold_labels.csv` | Consolidated reference labels |
| `annotations/event_clustering_1356/validation_report.json` | Expected sample size and gold-file checksum |

Leave `phase3b_reranker.full_corpus` set to `false` in [clustering.yaml](../configs/clustering.yaml). The configuration pins the model revision. The first run requires access to the model weights unless they are already cached.

```sh
python -m pip install -e ".[reranker]"
python -m unittest discover -s tests -p "test_phase3_reranker.py" -v
python scripts/03_rerank_branch_b.py
```

The [experiment script](../scripts/03_rerank_branch_b.py) calls the [reranker](../src/vn_news_trends/events/reranker.py) and writes three files under `data/interim/`.

| Output | Contents |
| --- | --- |
| `phase3b_reranker_audit.json` | Settings, metrics and error pairs for both methods |
| `phase3b_reranker_sample.csv` | Reference, original and revised event IDs for the 1,356 articles |
| `phase3b_reranker_pairs.csv` | Candidate events, representative articles and scores for 336 pairs |

Scoring took 141.82 seconds on CPU. At the same rate, scoring three candidates for each of the 34,560 uncertain articles would take about 12 hours. **The full-corpus run was not performed.** The original assignment table remains the input to downstream analyses.

The [English LaTeX insert](final_report/phase3b_reranker.tex) includes placement instructions for sections V.1 and VI.2 of the group report.
