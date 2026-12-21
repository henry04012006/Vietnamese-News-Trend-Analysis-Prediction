# Trạng thái thực nghiệm — Người 3

- [x] Khảo sát ban đầu: ZIP không có `.git`; dữ liệu nằm ngay `data/`; có panel, baseline, hai bản CSV Phase 7 và manifest mẫu gốc. Báo cáo chung ở `reports/final_report/main.tex`, chưa sửa.
- [x] Đọc luồng Phase 4–7 và ghi thiết kế trong `ablation_plan.md`, chốt K trước khi xem kết quả ablation.
- [x] Tạo `.venv` Python 3.13 từ dependencies `pyproject.toml` (không thay đổi Python toàn hệ thống); runner và kiểm thử gate/segmentation đã triển khai.
- [x] Hai kiểm thử chức năng đạt; cả 7 biến thể chạy trên chuỗi đầy đủ trong `results/ablation/smoke-p3/`. Full smoke: 48 event-days, 16 episode; no-gap giữ 48 event-days, tách thành 21 episode.
- [x] Audit input ghi tại `results/ablation/input_audit.json`. Ba test hồi quy Phase 5 cũng đạt.
- [x] Full trên toàn bộ input: 1.229 event-days, 1.079 episode. Lần `person3` chỉ vướng dung sai Robust Z theo ngày; `person3-final` đã khớp implementation điều kiện gốc và cả ba artifact theo khóa nội dung. Sai khác Z tuyệt đối tối đa 2,48e-5 (event), 3,44e-5 (term); không có sai khác max Z của episode. Không đổi tham số detector.
- [x] Cả sáu biến thể còn lại hoàn thành trong `results/ablation/person3-final/`; full được tái sử dụng đúng manifest. Tổng hợp đã chạy và batch 64 episode đã xuất. Đã thử vòng đọc lại bằng bản sao batch để trống, không chạy detector và không gán nhãn thử lên dữ liệu thật.
- [ ] Nhóm chấm batch mới, xử lý bất đồng và phát hành nhãn cuối. Người 2, 5, 6 chưa có kết quả bàn giao (xem `ablation_handoffs.md`).

## Lệnh từ thư mục gốc (Windows CMD)

```bat
.venv\Scripts\python.exe scripts\run_ablation.py --run-id person3-repro
.venv\Scripts\python.exe scripts\run_ablation.py --run-id person3-smoke --smoke
set PYTHONPATH=src
.venv\Scripts\python.exe -m unittest discover -s tests -p test_ablation.py
.venv\Scripts\python.exe -m unittest discover -s tests -p test_phase5_trends.py
```

`person3-final` là run cũ bất biến: không resume detector lên thư mục này. Với run mới, lặp lại lệnh cùng run ID và cùng mọi tham số để tiếp tục. Có thể lặp `--variant` để chọn biến thể; runner tự bảo đảm `full` có trước. Không chạy đồng thời hai tiến trình ghi cùng run ID. Để chấm, sao chép `review_batch_blind.csv` thành `review_completed.csv` ngoài thư mục kết quả; giữ `review_id`, điền `label_final` là `1`, `0` hoặc `CHUA_RO`. Không gửi bảng ánh xạ riêng cho người chấm.

```bat
.venv\Scripts\python.exe scripts\run_ablation.py --run-id person3-final --evaluate-only --evaluation-out results\ablation\person3-final-recheck --supplemental-labels review_completed.csv
```

Lệnh trên đọc Parquet sẵn có, không gọi detector, ghi vào thư mục đánh giá riêng. Giữ bản CSV đã chấm riêng: batch xuất lại vẫn để trống. `evaluation_manifest.json` lưu hash nguồn và nhãn bổ sung.

## Nhận tham số Người 2

1. Nhận YAML theo `configs/ablation_experiment.example.yaml`; giá trị trong file ví dụ chỉ để minh họa. Runner không theo dõi file tự động.
2. Thứ tự: config chuẩn `trend_detection.yaml`, `timeseries.yaml`, `evaluation.yaml` (chỉ `cross_branch`) → file `--experiment-config` → `--set` tường minh. Thiếu khóa bắt buộc, khóa lạ, khóa trùng trong một nguồn, số ngoài miền và khai báo `surprise_threshold` bị từ chối; ngưỡng đó chỉ suy từ α. `resolved_config.json` lưu giá trị hiệu lực, nguồn, SHA và lịch sử override. `parameter_comparison.csv` đối chiếu với mốc đóng băng `configs/ablation_reference.json` (không phải nguồn override).
3. Dùng run ID mới cho mỗi cấu hình. Cả A và B dùng config của run mới; A cố định **trong** run. So sánh với artifact legacy chỉ khi config và từng fingerprint đầu vào khớp reference. Nếu khác, `full` mới là mốc của mọi ablation; không chuyển nhãn Phase 7 cũ cho cấu hình không được xác minh theo reference.

```bat
.venv\Scripts\python.exe scripts\run_ablation.py --run-id person2-handoff-01 --experiment-config person2.yaml
.venv\Scripts\python.exe scripts\run_ablation.py --run-id person2-alpha-override --set trend_detection.poisson_surprise.alpha=0.005
.venv\Scripts\python.exe scripts\analyze_ablation.py --run results\ablation\person3-final --out results\ablation\person3-causes
```

**Đường tham số thực thi.** Resolver tạo `TrendDefinitionParams` không fallback; detector truyền α tới gate (`-log10(alpha)`) và `min_expected_lambda` tới Poisson score, lift và Kleinberg. `kleinberg.s` không phải `min_lift_ratio`. Z-score threshold không được đọc khi quyết định burst. `05_detect_unsupervised_trends.py` và `07_run_unsupervised_evaluation.py` là đường legacy độc lập; Phase 7 có các mức sensitivity hard-code và không nhận override runner, nên không dùng làm bộ phân tích thí nghiệm này. Analysis đọc ngưỡng đã lưu thay vì config hiện tại.

**Phase 4 và cache.** Window/kappa/prior (hoặc thay config Phase 4 khác) buộc dựng lại corpus, event và term từ coverage mask, assignments, routine flags và term assignments; không dùng lại `expected_baseline`. Khi snapshot input/Phase 4 source không khớp reference cũng dựng lại; thiếu file/cột cần thiết thì lỗi, không fallback. Các panel được dựng trong bộ nhớ; bảng burst B lưu baseline thực dùng. Fingerprint theo dõi runner/resolver, loader, các module trends/timeseries, config liên quan và đúng các file input/đối chiếu được đọc vào detector; lưu Python, OS, numpy, pandas, scipy, PyYAML và PyArrow. Thay module trong tập này không resume output cũ. Không theo dõi toàn repo hay dữ liệu upstream không được đọc (crawl, embedding, clustering); thay đổi upstream phải thể hiện bằng artifact đầu vào mới. Phân tích ngoại tuyến chấp nhận snapshot cũ có đủ hash đầu ra/config và tự kiểm lại bất biến; không chứng nhận nguồn code cũ nếu thiếu provenance.

## Kiểm chứng phần tiếp nối

- [x] 7 test `test_ablation*.py` đạt: bỏ đúng gate, gap, α đi tới quyết định thực tế (α nhỏ hơn → ngưỡng cao hơn), precedence/schema, cache lệch config/code/input, nhánh bắt buộc dựng lại Phase 4, split/merge và hạng.
- [x] `person3-v2-check/full` tái lập 1.229 event-days và 1.079 episode trên toàn bộ dữ liệu; đối chiếu ba artifact legacy đạt cùng dung sai Robust Z đã công bố. Không ghi vào `person3-final`.
- [x] `person3-alpha-plumbing`: smoke end-to-end với YAML ví dụ nhận α=0,005, ngưỡng 2,3010299957, dựng baseline `full` riêng. Cùng lệnh/config resume được; dùng lại run ID với α khác bị chặn. Run legacy không được resume bằng runner mới.
- [x] `person3-phase4-plumbing`: smoke trên dữ liệu thật với window 7 và prior 0,004, manifest ghi `rebuild`; 775/775 hàng hợp lệ chung với smoke giữ Phase 4 gốc có `expected_baseline` khác. Số smoke chỉ kiểm đường truyền, không đưa vào bảng so sánh sensitivity.
- [x] Phân tích ngoại tuyến đủ 7 cấu hình, 786.034 dòng panel trong `person3-causes`; kiểm đủ các bất biến. Thử đánh giá riêng từ run legacy bằng bản sao batch trống: vẫn 64 mục thiếu nhãn, không chạy detector.
- [x] Kiểm 24 đường dẫn allowlist và 3 ngoại lệ CSV đúng đường dẫn (`ablation_git_handoff.md`). Không thể kiểm staging thật với workspace ZIP; không commit/push.