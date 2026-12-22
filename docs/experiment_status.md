# Trạng thái thực nghiệm — Người 3

## Lệnh dùng với cấu trúc dữ liệu hiện tại

Chạy từ thư mục gốc. Dùng `--run-id` của lần chạy detector đã hoàn thành và chọn một thư mục đánh giá mới. Ví dụ dưới đây dùng run local `main-full`.

```bash
python scripts/run_ablation.py --run-id main-full --evaluate-only \
  --evaluation-out results/ablation/evaluations/main-phase7-next
```

Evaluator dùng workbook và CSV đối chiếu trong `configs/paths.yaml`. Chỉ định `--phase7-xlsx` khi dùng workbook khác, hoặc `--data-root` khi dùng một bộ dữ liệu khác có cùng cấu trúc. Chạy detector riêng khi cần đổi cấu hình hoặc dữ liệu đầu vào.

## Lịch sử bàn giao Phase 7 XLSX

- Khôi phục `scripts/ablation_evaluate.py` từ implementation tại `a8fa5ae`, sau khi phát hiện file 0 byte trong `87ecf88`. Giữ kiểm tra đường ghi trong project, kiểm bằng chứng supplemental và batch còn thiếu tách riêng. Import evaluator, runner và analysis thành công; **20/20 test ablation đạt** (`results/ablation/logs/tests-restored.stderr.log`). Không chạy lại full discovery/dashboard; đợt lịch sử báo 71 tests, 1 skip thiếu artifact legacy và 1 error thiếu `streamlit`.
- `results/ablation/person3-final/` vẫn là detector đóng băng. Evaluation mới: `results/ablation/evaluations/phase7-restored/summary.csv`; phân tích mới: `results/ablation/analyses/person3-restored/`. Không chạy lại detector. Cả 21 hàng biến thể/K khớp báo cáo XLSX trước. Dùng lại 157/160 nhãn, hợp Top-K còn 63 episode; không biến thể nào đủ Precision@K. Bản CSV trắng nhập lại với đúng manifest không đổi kết quả (`phase7-restored-blank`).
- Chỉ gửi `review_batch_remaining_blind.csv` cho người chấm; bản `review_batch_issued_blind.csv` là toàn bộ danh sách phát hành. Người chấm sửa `label_final` (`1`, `0`, `CHUA_RO` hoặc để trống) và `note` trên bản sao; không sửa bằng chứng. Giữ riêng `review_batch_manifest_private.json` và mapping. Batch remaining là tập con dùng **cùng manifest**, không phải phiên bản nhãn thay thế. Khi nhập nhiều đợt, lặp `--supplemental-labels` cho tất cả các bản đã chấm thuộc cùng batch; xung đột hai nhãn nhị phân bị từ chối. Batch v2 của evaluator cũ chỉ được nhận nếu producer được nhận diện và toàn bộ provenance/bằng chứng khớp.
- Cần chấm lại mẫu 4 vì lệch URL; N7 phân xử riêng mẫu 132 và 139 ngoài Top-K. Không đổi workbook. Không tích hợp tham số Người 2, reranker Người 5 hay kết quả Người 6; xem `ablation_handoffs.md`.

## Lệnh của đợt bàn giao (Windows CMD)

Chọn ID/thư mục mới nếu tên ví dụ đã tồn tại. Chỉ chạy detector khi cần một run mới; cập nhật nhãn chỉ chạy evaluation-only. Lệnh cuối cần CSV đã chấm tương ứng với manifest `phase7-restored`; lưu bản nhận lại dưới `results\ablation\evaluations\review-inbox\`.

```bat
set PYTHONPATH=src
.venv\Scripts\python.exe -B scripts\run_ablation.py --run-id person3-new --log results\ablation\logs\person3-new.log
.venv\Scripts\python.exe -B scripts\analyze_ablation.py --run results\ablation\person3-final --analysis-out results\ablation\analyses\person3-next --log results\ablation\logs\person3-next.log
.venv\Scripts\python.exe -B scripts\run_ablation.py --run-id person3-final --evaluate-only --phase7-xlsx data\annotations\trend_precision_samples\phase7_trend_precision_160_merged_final.xlsx --evaluation-out results\ablation\evaluations\phase7-next --log results\ablation\logs\phase7-next.log
.venv\Scripts\python.exe -B scripts\run_ablation.py --run-id person3-final --evaluate-only --phase7-xlsx data\annotations\trend_precision_samples\phase7_trend_precision_160_merged_final.xlsx --evaluation-out results\ablation\evaluations\phase7-reviewed --supplemental-labels results\ablation\evaluations\review-inbox\review_completed.csv --batch-manifest results\ablation\evaluations\phase7-restored\review_batch_manifest_private.json --log results\ablation\logs\phase7-reviewed.log
```

## Kiểm kê relocation — đường dẫn lịch sử

`results/ablation/logs/relocation-inventory.json` ghi năm mục nguồn bên dưới; cả năm là `missing`, không có tệp sao chép hoặc cặp hash nguồn/đích. Không dùng probe cũ thay cho bản đã xác minh. Evaluation và analysis hiện hành là **tái tạo từ run trong project**, không phải bản sao của nguồn ngoài. Không sửa manifest lịch sử.

| Nguồn dưới `D:\person3-ablation\` | Đích dự kiến trong project |
|---|---|
| `phase7-verified` | `results/ablation/evaluations/phase7-verified/` |
| `causes-xlsx` | `results/ablation/analyses/causes-xlsx/` |
| `input-audit.json` | `results/ablation/logs/input-audit.json` |
| `tests.log` | `results/ablation/logs/tests.log` |
| `detector/<run_id>` | `results/ablation/<run_id>/` |

## Lưu ý sensitivity

Khi đổi eligibility hoặc ngưỡng count phải chọn `fixed-cohort` hoặc `end-to-end`. `fixed-cohort` kiểm hash panel/assignments và giữ khóa/mask; `end-to-end` dựng lại Phase 4 nhưng không mở rộng vocabulary Phase 3. Ngưỡng surprise suy từ α; `kleinberg.s` không phải ngưỡng lift. Không dùng `person3-final` làm đích resume. Đối chiếu baseline 1.079 ở đây với 1.080 của Người 2 trước khi so sánh; cần hash input và catalog mỗi setting.