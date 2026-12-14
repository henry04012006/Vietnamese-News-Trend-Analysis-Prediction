# Data Contract — Vietnamese News Trend Analysis (Unsupervised)

Mọi file Parquet truyền giữa các Phase đều tuân theo bảng đặc tả này. Thành viên làm Phase sau chỉ cần đọc đúng file và đúng tên cột bên dưới.

| Phase | File Path | Primary Key | Required Columns | Notes |
|---|---|---|---|---|
| **P2** | `data/interim/coverage_mask.parquet` | `date` | `date`, `count_thanhnien`, `count_tuoitre`, `count_vietnamnet`, `total_articles`, `mask_thanhnien`, `mask_tuoitre`, `mask_vietnamnet`, `is_partial_day`, `is_valid_corpus_day`, `mask_reason` | Lịch liên tục `YYYY-MM-DD`; `is_valid_corpus_day` chính là $M(t) \in \{0, 1\}$. |
| **P2** | `data/interim/article_routine_flags.parquet` | `article_id` | `article_id`, `is_routine_v1`, `is_routine_v2`, `is_routine`, `routine_category` | `is_routine = is_routine_v1 | is_routine_v2` — loại hoàn toàn tin định kỳ gây false-positive burst. |
| **P3-A** | `data/interim/article_terms.parquet` | `(article_id, term, term_type)` | `article_id`, `date`, `source`, `term`, `term_type`, `weight` | `term_type` $\in$ `{"entity", "keyphrase"}`; chỉ gồm bài non-routine (`is_routine == False`). |
| **P3-A** | `data/interim/term_vocab.parquet` | `(term, term_type)` | `term`, `term_type`, `doc_freq`, `doc_freq_ratio`, `n_sources`, `first_seen`, `last_seen` | Từ điển các thực thể/từ khóa hợp lệ sau lọc stop-entities và tần suất $[10, 1\%]$. |
| **P3-B** | `data/processed/article_events.parquet` | `article_id` | `article_id`, `source`, `published_at`, `category`, `event_id`, `decision`, `match_score`, `best_candidate`, `entities` | Giữ nguyên output Online Clustering (Bi-Encoder + Underthesea NER); chờ chấm $B^3$ trên 1.356 bài. |
| **P4** | `data/processed/timeseries/corpus_daily_ts.parquet` | `date` | `date`, `total_articles`, `non_routine_articles`, `is_valid_corpus_day` | Chuỗi ngày liên tục $N(t)$ và $M(t)$. |
| **P4** | `data/processed/timeseries/term_entity_daily_ts.parquet` | `(term, term_type, date)` | `term`, `term_type`, `date`, `article_count`, `source_count`, `volume_share`, `expected_baseline`, `is_valid_corpus_day` | Chuỗi đều cấp từ khóa/thực thể (điền 0 ngày không bài, NaN ngày $M(t)=0$). |
| **P4** | `data/processed/timeseries/event_daily_ts.parquet` | `(event_id, date)` | `event_id`, `date`, `article_count`, `source_count`, `cumulative_sources`, `volume_share`, `expected_baseline`, `is_valid_corpus_day` | Chuỗi đều cấp sự kiện (`first_seen` đến `last_seen + 14d`). |
| **P5** | `data/processed/trends/trend_catalog.parquet` | `trend_id` | `trend_id`, `branch`, `object_id`, `name`, `onset_date`, `peak_date`, `end_date`, `duration_days`, `total_burst_articles`, `peak_volume_share`, `max_lift_ratio`, `burst_weight`, `max_surprise_score`, `n_sources`, `cross_branch_confirmed` | **Đầu ra chính của toàn dự án** — xếp hạng theo `burst_weight`. |
| **P6** | `data/processed/patterns/trend_lifecycle_clusters.parquet` | `trend_id` | `trend_id`, `cluster_id`, `archetype_name`, `silhouette_sample` | Phân cụm hình thái vòng đời bằng k-Shape / K-SC. |
