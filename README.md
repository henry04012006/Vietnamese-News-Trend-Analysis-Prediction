# Vietnamese News Burst Detection

Dự án phát hiện **những đợt đưa tin tăng bất thường** trên báo tiếng Việt và phân tích cách mức đưa tin thay đổi trước và sau ngày đạt đỉnh.

- **Sự kiện** là một nhóm bài cùng đưa tin về một vụ việc cụ thể. Một sự kiện có thể có nhiều đợt bùng phát.
- **Đợt bùng phát (burst episode)** là một khoảng thời gian có những ngày lượng tin vượt mức kỳ vọng và đủ bằng chứng từ các nguồn báo được theo dõi.
- **Đầu ra chính** là danh mục các đợt bùng phát theo sự kiện, thực thể hoặc cụm từ. Mỗi đợt có ngày bắt đầu, ngày đỉnh, ngày kết thúc và điểm dùng để xếp hạng. Các đợt theo sự kiện còn được phân nhóm theo hình dạng vòng đời.

## Dữ liệu

- **Nguồn báo** gồm Thanh Niên, Tuổi Trẻ và VietnamNet. Giai đoạn 2023–2025 lấy từ [VietOnlineNews](https://huggingface.co/datasets/VLUS06/VietOnlineNews). Dữ liệu năm 2026 do nhóm thu thập từ cùng ba nguồn.
- **Phạm vi** gồm 463.995 bài đã làm sạch từ 01/01/2023 đến 07/11/2026. Ngày cuối mới được thu thập một phần.
- **Chuẩn bị dữ liệu** gồm chuẩn hóa URL, mã bài, văn bản Unicode và giờ đăng theo múi giờ Việt Nam, sau đó loại bản ghi thiếu nội dung, trang không phải bài báo và bài trùng.

## Pipeline

### Phase 2 · Kiểm tra độ phủ và lọc bản tin định kỳ

- **Độ phủ theo ngày.** So số bài của từng nguồn với ngưỡng tối thiểu và trung vị trượt 31 ngày. Kết hợp các khoảng gián đoạn crawl đã biết để đánh dấu ngày dữ liệu thiếu hoặc chưa thu thập xong.
- **Bản tin định kỳ.** Kết hợp cờ có sẵn từ bước gán sự kiện với mẫu tiêu đề cho các loại tin như giá vàng, dự báo thời tiết và lịch phát sóng. Các bài được đánh dấu sẽ được loại khỏi phân tích burst.
- **Đầu ra** gồm `coverage_mask.parquet` theo ngày và `article_routine_flags.parquet` theo bài. Cấu hình nằm trong [`preprocessing.yaml`](configs/preprocessing.yaml).

### Phase 3 · Tổ chức bài báo theo hai nhánh

- **Nhánh A · Thực thể và cụm từ.** Chuẩn hóa thực thể đã lưu trong bảng gán bài, rồi dùng TF–IDF để chọn tối đa hai cụm từ nổi bật dài 2–3 từ trong mỗi tiêu đề. Lọc các mục quá hiếm hoặc quá phổ biến và lưu bảng liên kết bài–cụm từ cùng bộ từ vựng.
- **Nhánh B · Sự kiện cụ thể.** Bảng gán sự kiện được tạo trước bằng Vietnamese Bi-Encoder. Bài được xử lý theo thời gian và so với các cụm còn hoạt động dựa trên độ tương đồng ngữ nghĩa với tâm cụm và các bài gần nhất, cùng tín hiệu trùng thực thể. Ca dưới ngưỡng gán có thể mở cụm mới và giữ ứng viên tốt nhất để kiểm tra.
- **Đánh giá gom cụm.** Pipeline dùng lại bảng `article_events.parquet` và đối chiếu với 1.356 bài đã gán nhãn thủ công. B³ đánh giá theo từng bài, còn Pairwise đánh giá theo các cặp bài được xếp cùng sự kiện. Cấu hình hai nhánh nằm trong [`clustering.yaml`](configs/clustering.yaml).

### Phase 4 · Xây dựng chuỗi thời gian và đường nền

- **Ba cấp chuỗi.** Tạo chuỗi theo ngày cho toàn bộ tập tin, từng sự kiện và từng thực thể hoặc cụm từ. Chuỗi toàn tập cung cấp tổng lượng tin dùng để tính tỷ trọng của từng đối tượng.
- **Ngày yên ắng và ngày thiếu dữ liệu.** Trong phạm vi theo dõi của đối tượng, ngày hợp lệ không có bài được điền `0`. Ngày bị đánh dấu thiếu dữ liệu được giữ là giá trị thiếu.
- **Mức đưa tin kỳ vọng.** Ước lượng tỷ trọng nền từ các ngày hợp lệ trong 14 ngày trước. Kết hợp một tỷ trọng tiên nghiệm để ổn định đường nền khi lịch sử còn ngắn, rồi nhân với tổng số bài của ngày đang xét để ra số bài kỳ vọng.
- **Đầu ra** gồm ba bảng Parquet trong `data/processed/timeseries/`. Tham số nằm trong [`timeseries.yaml`](configs/timeseries.yaml).

### Phase 5 · Phát hiện ngày bùng phát và ghép thành đợt

- **Poisson Surprise** đo độ bất thường của số bài đã quan sát so với số bài kỳ vọng. Điểm càng cao thì xác suất quan sát số bài lớn đến mức đó dưới đường nền Poisson càng thấp.
- **Kleinberg hai trạng thái** mô hình hóa mức đưa tin nền và mức bùng phát. Chi phí chuyển trạng thái giúp hạn chế việc chuyển qua lại do dao động ngắn.
- **Điều kiện theo ngày.** Theo cấu hình mặc định, ngày phải hợp lệ, ở trạng thái bùng phát và có Poisson Surprise từ 3 trở lên. Số bài phải đạt ít nhất 2,5 lần mức kỳ vọng, tối thiểu 3 bài, chiếm ít nhất 0,75% tổng lượng tin trong ngày và có hỗ trợ từ ít nhất 2 nguồn. Với sự kiện, số nguồn được tính tích lũy đến ngày xét. Với thực thể hoặc cụm từ, số nguồn được tính trong ngày.
- **Ghép và xếp hạng.** Nối các ngày bùng phát cách nhau tối đa một ngày hợp lệ yên ắng. Ngày đỉnh là ngày có tỷ trọng bài cao nhất trong đợt. Xếp hạng theo điểm bùng phát tích lũy của mô hình Kleinberg.
- **Đối chiếu hai nhánh.** Một đợt theo sự kiện có thêm tín hiệu hỗ trợ nếu thực thể hoặc cụm từ xuất hiện trong các bài của sự kiện cũng bùng phát trong khoảng thời gian tương ứng, với dung sai một ngày.
- **Đầu ra** gồm điểm burst theo ngày và `trend_catalog.parquet`. Các ngưỡng nằm trong [`trend_detection.yaml`](configs/trend_detection.yaml).

### Phase 6 · Phân nhóm hình dạng vòng đời

- **Căn theo ngày đỉnh.** Với mỗi đợt bùng phát của sự kiện, lấy chuỗi tỷ trọng từ 5 ngày trước đến 9 ngày sau đỉnh, tổng cộng 15 ngày.
- **So sánh hình dạng.** Chuẩn hóa chuỗi để giảm ảnh hưởng của quy mô đưa tin. Phân cụm theo phương pháp kiểu K-SC, cho phép dịch tối đa một ngày khi so sánh chuỗi với tâm cụm. Chọn số cụm trong khoảng 3–6 bằng điểm silhouette có xét độ dịch.
- **Đầu ra** gồm các chuỗi đã căn chỉnh và nhóm vòng đời. Lần chạy trong báo cáo thu được bốn nhóm, gồm tăng vọt ngắn, tăng vọt rồi giảm dần, kéo dài hoặc nhiều sóng, và tăng dần tới đỉnh. Xem [biểu đồ tâm cụm](reports/figures/p6_patterns/fig1_phase6_lifecycle_archetype_centroids.png).

### Phase 7 · Đánh giá kết quả phát hiện

- **Đối chiếu tự động.** Đo mức đồng thuận giữa hai nhánh, tổng hợp các đợt theo quý và kiểm tra kết quả thay đổi ra sao khi điều chỉnh ngưỡng.
- **Thời điểm phát hiện.** So ngày cảnh báo theo bộ lọc Kleinberg chạy tiến với ngày đỉnh của đợt được xác định hồi cứu.
- **Chấm thủ công.** Xuất 160 đợt theo sự kiện, gồm 100 đợt xếp hạng cao nhất và 15 đợt ngoài nhóm này cho mỗi năm. Người chấm kiểm tra biểu đồ và bài gốc để xác nhận đợt bùng phát. Precision@25/50/100 được tính khi có đủ nhãn cuối cho nhóm tương ứng. Xem [hướng dẫn gán nhãn](docs/annotation_guidelines.md).

### Phase 8 · Dashboard

- Lọc và xem danh mục theo thời gian hoặc nhánh phân tích. Mở từng sự kiện để xem số bài, đường nền, khoảng bùng phát và các bài liên quan.
- So sánh các nhóm vòng đời và xem kết quả đánh giá. Chế độ phát lại theo ngày lọc các sự kiện có trạng thái Kleinberg chạy tiến tại ngày chọn và có cờ burst từ phân tích hồi cứu.

## Kết quả trong báo cáo

- **1.079** đợt bùng phát theo sự kiện và **1.930** đợt theo thực thể hoặc cụm từ.
- **96/100** đợt theo sự kiện xếp hạng cao nhất có tín hiệu hỗ trợ từ nhánh thực thể và cụm từ. Tỷ lệ này đo mức đồng thuận giữa hai nhánh dùng chung dữ liệu bài báo.
- Báo cáo đã ghi kết quả kiểm tra gom cụm và chuẩn bị mẫu đánh giá burst. Bảng Precision@K còn chờ hoàn tất chấm thủ công. Xem [báo cáo cuối kỳ](reports/final_report/main.tex).

## Chạy dự án

Dùng Python 3.10 trở lên và `make`. Chạy từ thư mục gốc của repository.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dashboard]'
```

`make pipeline` chạy Phase 2–7 từ dữ liệu nhóm đã làm sạch, bảng gán sự kiện và tập nhãn Phase 3. Các tệp dữ liệu này được lưu ngoài Git. Đặt chúng theo [`configs/paths.yaml`](configs/paths.yaml).

| Thư mục | Tệp đầu vào |
| --- | --- |
| `data/processed/` | `articles_clean.parquet`, `coverage_daily.csv`, `article_events.parquet`, `events.parquet` |
| `data/annotations/event_clustering_1356/` | `gold_labels.csv`, `validation_report.json` |

```bash
make pipeline
python -m streamlit run dashboard/app.py
make test
```

Các đầu ra chính trong `data/processed/` gồm chuỗi theo ngày ở `timeseries/`, danh mục `trends/trend_catalog.parquet` và bảng phân nhóm `patterns/trend_lifecycle_clusters.parquet`. Báo cáo đánh giá Phase 7 nằm ở `data/interim/phase7_evaluation_summary.json`.

## Chạy lại sensitivity và ablation

Chạy `make pipeline` để chuẩn bị dữ liệu cho hai thí nghiệm.

- **Sensitivity** thay từng tham số một trên cấu hình gốc. Kết quả tổng hợp nằm ở `reports/phase_summaries/p5_sensitivity_oat.csv`. Xem [bàn giao sensitivity](reports/handoff/p2_sensitivity.md).
- **Ablation** bỏ từng điều kiện phát hiện hoặc tắt bước nối ngày để đo ảnh hưởng lên các đợt bùng phát. Chạy thử với `--smoke` trước. Khi chạy trên toàn bộ dữ liệu, bỏ `--smoke` và dùng một `--run-id` mới. Xem [hướng dẫn ablation](docs/experiment_status.md).

```bash
python -m pip install -e '.[sensitivity,ablation]'
python scripts/05b_sensitivity_analysis.py
python scripts/run_ablation.py --run-id main-smoke --smoke
```

Dùng bảng nhãn Phase 7 để đánh giá các đợt được phát hiện. Kết quả tự động vẫn có thể chạy trong khi chờ hoàn tất nhãn thủ công.
