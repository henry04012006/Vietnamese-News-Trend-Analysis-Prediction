# Person 3 — aggregate handoff

`person3_phase7_summary.csv` is a 21-row projection of `results/ablation/evaluations/phase7-restored/summary.csv` (7 variants × K=25/50/100). It contains no episode identifiers, labels by item, or article evidence. Coverage is usable labels divided by K; the labeled-subset rate is positives divided by usable labels. An empty `precision_at_k` means K verified judgments were not available, not zero precision. `unresolved` includes quarantined evidence; `missing` excludes unresolved cases. Counts are per variant and cutoff, not a count of unique episodes needing review.

| Provenance | Value |
|---|---|
| Frozen detector | `results/ablation/person3-final/` |
| Detector manifest SHA-256 | `012fd4ebec0f9e482dcbee27b63ef70e3a1e95cec0dcf0615ecd701f266a48a2` |
| Workbook | `data/annotations/trend_precision_samples/phase7_trend_precision_160_merged_final.xlsx` |
| Workbook SHA-256 | `6fb5c67fde9c3790944c582a32c58226c6e28026b6a31eeabd30832628a4742b` |
| Source summary SHA-256 | `b06268cd2c9540c5ab433551ff01bb26fcd2cc5bc115bee7a370934a1cbec103` |
| Evaluator SHA-256 | `673151cff401eb109f3be3ea3561bb0337788fc0c097daba52b50be1f62f503d` |
| Review protocol | `phase7-blind-v2`, manifest schema 2, no supplemental judgments in this summary |

The three `person3_final_*_counts.csv` files are aggregate cause tables (gate, transition, and Top-100 change counts) for the same frozen detector. See `../ablation_results.md` for interpretation and `../experiment_status.md` for commands and the relocation inventory. Private manifests, mappings and review CSVs remain under `results/ablation/`.