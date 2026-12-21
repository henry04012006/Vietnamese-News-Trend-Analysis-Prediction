# Bàn giao liên nhóm — Người 2, 5, 6

Mốc so sánh của Người 3: `results/ablation/person3-final/manifest.json` cùng `baseline_verification.json`. Không hợp nhất số liệu từ tập dữ liệu, assignments, mask hay định nghĩa metric khác mà không nêu giới hạn.

| Người | Trạng thái | Đầu ra cần nhận để đối chiếu |
|---|---|---|
| 2 — Sensitivity | **chưa có kết quả** bàn giao | Config từng perturbation, manifest baseline, bảng event/episode và định nghĩa Top-K/timing. Bảng `reports/phase_summaries/phase7_sensitivity.csv` là sensitivity gốc Phase 7 (thay threshold trên các tín hiệu có sẵn, đếm event, không dựng episode); không phải kết quả cải tiến của Người 2. |
| 5 — Cross-encoder reranker | **chưa có kết quả** | Baseline/reranker trên cùng mẫu Phase 3, tiêu chí chọn `uncertain`, ví dụ gộp/tách nhầm và assignments mới có manifest nếu có. Nhãn chấm cùng event của Phase 3 không phải nhãn trend Phase 7. |
| 6 — Negative Binomial | **chưa có kết quả** | Cấu hình dispersion, cùng event assignments/panel/coverage, ngày cảnh báo, catalog và mapping nhãn Phase 7 theo episode. |

Khi nhận đầu ra, ghi đường dẫn, hash dữ liệu/config, baseline và phạm vi trước khi chèn kết quả. Chỉ so detector kết hợp reranker khi có cả hai đầu ra đã xác minh. Không có thử nghiệm thay thế trong công việc Người 3.

Người 2 có thể bàn giao tham số dưới dạng overlay YAML theo `configs/ablation_experiment.example.yaml`, kèm run ID/manifest nếu đã chạy. Cách nhận và kiểm tra cấu hình: `experiment_status.md`. Giá trị ví dụ và các smoke run kiểm đường truyền không phải số liệu sensitivity để đưa vào báo cáo.