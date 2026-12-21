# Audit tiếp nối — 22/12/2026

Workspace hiện có Git (khác audit lịch sử bên dưới): `ablation/person3`, HEAD `4c79af9a4126e313447c1bf1a66b683dcebd1aa1`, worktree sạch trước khi sửa, trùng remote-tracking `origin/ablation/person3`. `origin` là `henry04012006/Vietnamese-News-Trend-Analysis-Prediction` trên GitHub. XLSX được tìm thấy trong `data/annotations/trend_precision_samples/`. Run và bảng nguyên nhân cũ có mặt trên đĩa; không dùng báo cáo cũ thay cho xác minh hash/schema.

Thứ tự thực hiện: kiểm XLSX và evidence gốc, khóa provenance và tách evaluation-only, kiểm cohort/config, chạy lại phân tích ngoại tuyến và regression, rồi chốt số liệu và bàn giao. Không ghi đè run hay nhãn gốc.

## Kết quả audit mới

- XLSX SHA-256 `6fb5c67fde9c3790944c582a32c58226c6e28026b6a31eeabd30832628a4742b`; 160 dòng mẫu và 839 hàng trống sau header. Ngày chuẩn ISO, số nguyên chính xác; ô nhãn trống không biến thành 0. Sáu weight `dd.mm` dùng ngày.tháng theo format, 141 weight style `#,##0` khớp khi đọc dạng nhóm nghìn dấu chấm (chỉ xác nhận khi bằng template và kiểm catalog dung sai làm tròn ≤0,0005). Một event name có cờ Excel `quotePrefix` và khớp khi phục hồi dấu `'` đầu. Không sửa workbook. Vẫn có một khác biệt nội dung URL ở mẫu 4.
- Manifest mẫu ghim SHA catalog `75241f9100da638492a312fa6efedbb5303d2546d8e8ece2befda14e08e0ca48`; kiểm lại nội dung mẫu theo catalog và tái dựng title/URL từ joins `article_events`, flags và `articles_clean`. Tệp `articles_clean` hiện có hash riêng nhưng run legacy không pin bản gốc tệp này; không tuyên bố có provenance toàn bộ phiên chấm lịch sử. Đối chiếu nội dung, không chỉ `trend_id`. Template và `full` khớp cả thứ tự lẫn thành phần Top-25/50/100. Nguồn hiện hành và chuyển đổi chi tiết trong `D:\person3-ablation\phase7-verified\label_audit.json`.
- `D:\person3-ablation\input-audit.json` ghi kết quả kiểm schema/key mới. `D:\person3-ablation\causes-xlsx\analysis_manifest.json` ghim status/hash cho đủ 7 biến thể và mọi bảng phân tích. Không dùng fingerprint code detector hiện tại để ép legacy resume.

## Audit lịch sử — ablation nhánh B

## Dữ liệu và luồng chạy

Root đã kiểm tra: `data/` trong workspace; đường dẫn chuẩn khớp `configs/paths.yaml`. Runner tự thử `Data/data` khi thiếu panel ở `data/`, hoặc nhận `--data-root`. Bản tải ZIP không có `.git`: manifest lưu SHA-256 thay vì bịa commit. Dùng `.venv` Python 3.13 và dependencies từ `pyproject.toml`; không dùng nhóm tùy chọn dashboard/patterns.

Luồng đã xác minh: Phase 2 coverage/routine → Phase 3 assignments cố định và term extraction → Phase 4 panel + baseline → Phase 5 ngày burst và episode → Phase 6 mô tả hình thái (không cần cho ablation) → Phase 7 đánh giá nhãn. Cả ba panel Phase 4 đã có, không dựng lại. Không chạy script Phase 7 gốc vì có chức năng xuất mẫu. README gốc và phần Phase 5/6 của README dữ liệu mô tả định hướng dự báo ba ngày; script/code của nhánh hiện tại phát hiện burst hồi cứu, không train model dự báo. Phase 7 hiện chỉ gom thống kê theo quý của một catalog, không rolling-origin. Link `final_report/main.tex` trong phân công không đúng: file thực tế là `reports/final_report/main.tex`.

## Kiểm tra bằng Python

Schema Arrow, số hàng, null theo metadata, key và quan hệ: `results/ablation/input_audit.json`. Đọc metadata và cột khóa/thời gian; không đọc thân bài. Khóa `event_id`, `article_id` và ngày panel lưu chuỗi; count và baseline hai panel là số thực (cho phép null khi bị mask), coverage boolean. Số hàng null khóa và trùng khóa bằng 0 ở tất cả bảng đã kiểm khóa.

| Bảng | Hàng | Kiểm tra |
|---|---:|---|
| `articles_clean`, `article_events`, `article_routine_flags` | 463.995 mỗi bảng | ID bài khớp hai chiều giữa articles và assignments; mọi assignment có routine flag |
| `events` | 320.842 | Tất cả event trong panel có metadata; 12.659 dòng assignment toàn bảng không có metadata event. Số này trùng với nhóm routine theo README; không có thiếu metadata ở phạm vi detector. |
| `coverage_mask`, `corpus_daily_ts` | 1.407 mỗi bảng | 1.402 ngày hợp lệ, từ 01/01/2023 đến 07/11/2026; mask khớp hoàn toàn |
| `event_daily_ts` | 786.034 | 47.925 event, duyệt theo lịch không đứt ngày trong mỗi chuỗi; 5.052 hàng bị mask có count/source count/share/baseline null |
| `term_entity_daily_ts` | 11.891.964 | 8.452 term/type, mỗi chuỗi 1.407 ngày đúng thứ tự corpus; 42.260 hàng tương ứng thiếu do mask |
| `article_terms` | 1.496.543 | Dùng liên kết article→term khi dựng catalog |
| Baseline `bursts_event_daily`, `bursts_term_daily`, `trend_catalog` | 786.034 / 1.599.759 / 3.009 | Có sẵn để đối chiếu theo khóa nội dung |
| `trend_lifecycle_clusters` | 1.079 | Có sẵn; không dùng làm đầu vào detector |

Năm ngày mask: 25/01/2023, 13–15/05/2026 và 07/11/2026; không có bất đồng mask giữa panel B và corpus. Số bài theo nguồn: VietnamNet 172.899, Thanh Niên 172.795, Tuổi Trẻ 118.301. Công thức xếp hạng thực tế là tổng delta Kleinberg dương trên khoảng episode, khóa phụ max Poisson surprise; Robust Z không phải gate. Xác nhận liên nhánh cần term có mặt trong các bài non-routine thuộc event và khoảng episode giao khi nới ±1 ngày; code không lọc riêng ngày của bài chung trong phép nối.

## Nhãn Phase 7

- CSV đã chấm nằm ở `data/phase7_trend_precision_160 - phase7_trend_precision_160_new.csv`; CSV dưới `data/annotations/trend_precision_samples/` là mẫu gốc 160 dòng chưa chấm. Hai file không ghi đè. Manifest mẫu gốc khớp SHA-256 của catalog baseline.
- Evaluator gốc đọc `label_primary`, `label_secondary`, dùng `label_final` nếu có; nhóm Top-K xác định qua `sample_pool` và `sample_order`. README Phase 7 cho phép `0`, `1`, `CHUA_RO`; `CHUA_RO` không phải nhãn nhị phân. Export thực tế có 159 primary nhị phân (126 dương, 33 âm), 1 trống; 13 secondary nhị phân (12 dương, 1 âm), 147 trống. Trong 32 mẫu được chấm chéo, 19 chưa có nhãn secondary. Có 1 bất đồng nhị phân, chưa có `label_final` để xử lý; không có `CHUA_RO` trong export.
- Đối chiếu 160/160 khóa event + onset/end, đỉnh, thời lượng, số bài và số nguồn. `burst_weight` mẫu gốc làm tròn 3 số thập phân (sai khác tối đa 0,0005 với catalog); năm ô export thêm số `0` đứng đầu nhưng giá trị số không đổi. Một dòng (sample order 4) thay URL minh chứng nên cách ly dù khóa khớp. Các dòng còn lại giữ nguyên tiêu đề và URL minh chứng. Sau khi loại URL không khớp, bất đồng chưa xử lý và nhãn trống, còn 157 nhãn dùng được trên 160 mẫu gốc.
- Không dùng `trend_id` để chuyển nhãn; cột này chỉ lưu để audit. Chỉ chuyển nhãn cho episode có cùng khóa và cùng thuộc tính minh chứng, không chuyển khi đổi biên dù trùng event. Theo evaluator gốc, primary vẫn dùng được nếu chưa có secondary và chưa biết bất đồng; điều này không tương đương adjudication. Quy tắc chuyển, hash các file nguồn và dòng nào loại lưu ở `label_audit.json` và `verified_historical_labels.csv` trong run chính.