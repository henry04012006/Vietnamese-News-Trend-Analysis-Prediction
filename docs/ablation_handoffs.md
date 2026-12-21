# Bàn giao liên nhóm — Người 2, 5, 6

Mốc so sánh của Người 3: `results/ablation/person3-final/manifest.json` cùng `baseline_verification.json`. Không hợp nhất số liệu từ tập dữ liệu, assignments, mask hay định nghĩa metric khác mà không nêu giới hạn.

| Người | Trạng thái | Đầu ra cần nhận để đối chiếu |
|---|---|---|
| 2 — Sensitivity | `origin/sensitivity/person2@0121a88`: đã đọc `configs/sensitivity.yaml`, `scripts/05b_sensitivity_analysis.py`, `src/vn_news_trends/evaluation/sensitivity.py` (qua inventory), `reports/handoff/p2_sensitivity.md`, bảng `reports/phase_summaries/p5_sensitivity_oat.csv/.md`, hình `fig11_sensitivity_oat.png`. | Reference xuất 1.080 episode/988 event, không bằng 1.079/987 của Người 3; thiếu hash panel và catalogs từng mức trong checkout. Mức min daily 2 vẫn đọc panel có term max-daily=3 và term-total=15, nên không phải end-to-end. Quy trình dùng primary và chuyển nhãn khi giao khoảng; không nhập các tỷ lệ đó vào Precision@K Người 3. |
| 5 — Cross-encoder reranker | `origin/refactor/unsupervised-trend-timeseries@0274daf`: có `scripts/03_rerank_branch_b.py`, `src/vn_news_trends/events/reranker.py`, config/test và `reports/phase3b_reranker_report.md` trên mẫu Phase 3 (1.356 bài). Báo cáo: Pairwise F1 0,6347→0,6391, B³ F1 0,9330→0,9304, giảm 22 false-split pairs nhưng tăng 37 false-merge pairs. | Có recipe chạy audit, chưa chạy lại trong đợt này. Tác giả xác nhận chưa chạy full corpus; không có assignments mới đủ cho Phase 4. Giữ assignments gốc; không suy từ nhãn gom cụm sang nhãn trend. |
| 6 — Negative Binomial | `origin/refactor/unsupervised-trend-timeseries@fd1bb3b`: xác minh commit chỉ chứa ba hình `fig1_overdispersion_diagnostic.png`, `fig2_poisson_vs_negbin_tradeoff.png`, `fig3_disagreement_examples.png`. | Chưa thấy implementation, config dispersion, hash panel, tập ngày, catalog và mapping nhãn có thể đối chiếu. Hình không chứng nhận cùng baseline/input hay tái lập. |

Khi nhận đầu ra, ghi đường dẫn, hash dữ liệu/config, baseline và phạm vi trước khi chèn kết quả. Chỉ so detector kết hợp reranker khi có cả hai đầu ra đã xác minh. Không có thử nghiệm thay thế trong công việc Người 3.

Người 2 có thể bàn giao tham số dưới dạng overlay YAML theo `configs/ablation_experiment.example.yaml`, kèm run ID/manifest nếu đã chạy. Cách nhận và kiểm tra cấu hình: `experiment_status.md`. Giá trị ví dụ và các smoke run kiểm đường truyền không phải số liệu sensitivity để đưa vào báo cáo.

Git chỉ fetch/đọc remote refs; không checkout, merge, rebase hay cherry-pick. Với Người 2, chuyển từng giá trị grid thành một overlay/`--set` (bỏ cấp `timeseries` lặp của grid), giữ các giá trị còn lại nguyên; không dùng cả file grid như overlay. Với Người 5 + 6, chưa có đủ đầu vào cho thí nghiệm kết hợp.