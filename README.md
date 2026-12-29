# Vietnamese News Burst Detection

Dự án phát hiện **những đợt đưa tin tăng bất thường** trên báo tiếng Việt và phân tích cách mức đưa tin thay đổi trước và sau ngày đạt đỉnh.

- **Sự kiện** là một nhóm bài cùng đưa tin về một vụ việc cụ thể. Một sự kiện có thể có nhiều đợt bùng phát.
- **Đợt bùng phát (burst episode)** là một khoảng thời gian có những ngày lượng tin vượt mức kỳ vọng và đủ bằng chứng từ các nguồn báo được theo dõi.
- **Đầu ra chính** là danh mục các đợt bùng phát theo sự kiện, thực thể hoặc cụm từ. Mỗi đợt có ngày bắt đầu, ngày đỉnh, ngày kết thúc và điểm dùng để xếp hạng. Các đợt theo sự kiện còn được phân nhóm theo hình dạng vòng đời.

## Dữ liệu

- **Nguồn báo** gồm Thanh Niên, Tuổi Trẻ và VietnamNet. Giai đoạn 2023–2025 lấy từ [VietOnlineNews](https://huggingface.co/datasets/VLUS06/VietOnlineNews). Dữ liệu năm 2026 do nhóm thu thập từ cùng ba nguồn.
- **Phạm vi** gồm 463.995 bài đã làm sạch từ 01/01/2023 đến 07/11/2026. Ngày cuối mới được thu thập một phần.
- **Chuẩn bị dữ liệu** gồm chuẩn hóa URL, mã bài, văn bản Unicode và giờ đăng theo múi giờ Việt Nam, sau đó loại bản ghi thiếu nội dung, trang không phải bài báo và bài trùng.

### Cấu trúc thư mục

| Thư mục | Nội dung |
| --- | --- |
| `data/processed/` | Đầu vào gồm `articles_clean.parquet`, `coverage_daily.csv`, `article_events.parquet` và `events.parquet`. Các thư mục `timeseries/`, `trends/` và `patterns/` chứa đầu ra cho dashboard và thực nghiệm. |
| `data/annotations/event_clustering_1356/` | Mẫu 1.356 bài trong `phase3_annotation_1356.csv`, nhãn `gold_labels.csv` và `validation_report.json` để đối chiếu kết quả gom cụm Phase 3B. |
| `data/annotations/trend_precision_samples/` | Workbook nhãn Phase 7 `phase7_trend_precision_160_merged_final.xlsx`. Ablation đọc trực tiếp workbook ở bước đánh giá có nhãn. |
| `data/interim/` | Các bảng trung gian và tóm tắt theo phase. `phase7_review/` giữ CSV mẫu và manifest để đối chiếu workbook với đúng danh mục burst. |

Dữ liệu chạy và nhãn được lưu ngoài Git. Xem [cấu hình đường dẫn](configs/paths.yaml) và [schema các bảng giữa các phase](docs/data_contract.md).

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
- Phase 7 đã đối chiếu 160 mẫu. Precision@25/50/100 của danh mục Poisson lần lượt là **92%**, **94%** và **92%**. Xem [kết quả Phase 7](reports/phase7_results.md) và [báo cáo cuối kỳ](reports/final_report/main.tex).

## Đầu vào và phạm vi kiểm chứng

- **Phase 3B** dùng nhãn về bài nào cùng sự kiện. Tập nhãn này được lưu ngoài Git và là đầu vào bắt buộc của `make pipeline`.
- **Phase 7 tự động** tổng hợp kết quả và xuất mẫu để chấm. Bộ kiểm thử có dữ liệu giả lập cho phép kiểm tra cách tính Precision@K. Kết quả Precision@K trên dữ liệu thật phải dựa trên nhãn đúng với danh mục và mẫu đang đánh giá. Xem [hướng dẫn gán nhãn](docs/annotation_guidelines.md).
- **Reranker Phase 3B** là thử nghiệm riêng. Script chính dùng `article_events.parquet` đã chuẩn bị. Đầu vào, mô hình và lệnh của reranker nằm trong [báo cáo thử nghiệm](reports/phase3b_reranker_report.md).
- **Ablation có nhãn** dùng bước `--evaluate-only` với dữ liệu chấm Phase 7 tương ứng. Xem [hướng dẫn ablation](docs/experiment_status.md).

## Chạy dự án

Dùng Python 3.10 trở lên và `make`. Chạy từ thư mục gốc của repository.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dashboard,ablation]'
```

`make pipeline` chạy Phase 2–7 từ dữ liệu đã làm sạch, bảng gán sự kiện và tập nhãn Phase 3B ở trên. Phase 7 đọc CSV trong `data/interim/phase7_review/` khi tính Precision@K. Đối chiếu workbook với mẫu trước khi chuyển nhãn sang CSV.

```bash
make pipeline
make dashboard
make test
```

### Chạy Web Dashboard (giao diện web tùy biến)

Sau khi đặt thư mục `data/` vào gốc dự án, chạy trực tiếp bằng 2 lệnh:

```bash
python -m pip install -e ".[dashboard]"
python dashboard/web_server.py
```

Hoặc dùng `make web-dashboard`, sau đó mở trình duyệt tại `http://127.0.0.1:8501`. *(Bản Streamlit gốc vẫn chạy bình thường qua `make dashboard`.)*

Các đầu ra chính trong `data/processed/` gồm chuỗi theo ngày ở `timeseries/`, danh mục `trends/trend_catalog.parquet` và bảng phân nhóm `patterns/trend_lifecycle_clusters.parquet`. Báo cáo đánh giá Phase 7 nằm ở `data/interim/phase7_evaluation_summary.json`.

## Chạy lại sensitivity và ablation

Hai thí nghiệm dùng các bảng Phase 2–4 đã có. Khi chưa có các bảng này, chạy `make pipeline` để tạo chúng.

- **Sensitivity** thay từng tham số một trên cấu hình gốc. Kết quả tổng hợp nằm ở `reports/phase_summaries/p5_sensitivity_oat.csv`. Xem [bàn giao sensitivity](reports/handoff/p2_sensitivity.md).
- **Ablation** bỏ từng điều kiện phát hiện hoặc tắt bước nối ngày để đo ảnh hưởng lên các đợt bùng phát. Chạy thử với `--smoke` trước. Khi chạy trên toàn bộ dữ liệu, bỏ `--smoke` và dùng một `--run-id` mới. Xem [hướng dẫn ablation](docs/experiment_status.md).

```bash
python -m pip install -e '.[sensitivity,ablation]'
python scripts/05b_sensitivity_analysis.py
python scripts/run_ablation.py --run-id main-smoke --smoke
```

Sensitivity có thể đọc CSV đã đối chiếu tại `data/interim/phase7_review/phase7_trend_precision_160.csv` qua `--labels`. Để chỉ chấm lại ablation, dùng `--evaluate-only` với ID của run đã hoàn thành. Trình đánh giá đọc workbook Phase 7 theo cấu hình và nhận `--phase7-xlsx` nếu cần dùng tệp khác.

## So sánh Poisson và Negative Binomial

Poisson là cấu hình chính. Thực nghiệm NB2 thay cách tính điểm bất thường ở nhánh sự kiện và giữ các điều kiện còn lại, bao gồm đối chiếu với danh mục nhánh từ đã có. Kết quả đã lưu dùng 159 nhãn lịch sử. Xem [bảng so sánh](reports/phase_summaries/phase5_negbin_comparison.csv).

Chạy từ thư mục gốc sau khi đã có chuỗi Phase 4 và danh mục Phase 5. Dùng thư mục đầu ra riêng để giữ bảng của lần bàn giao.

```bash
python scripts/05b_compare_poisson_vs_negbin.py --output-dir results/negbin
```

Tuỳ chọn `--phase7-csv` nhận CSV có nhãn `label_primary` và mã đợt tương ứng với danh mục Poisson. Precision@K chính trong báo cáo lấy từ lần đánh giá riêng trên 160 nhãn đã phân xử.
