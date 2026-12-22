# Đề cương báo cáo final · Vietnamese News Burst Detection

## Phạm vi và tệp Overleaf

Báo cáo tiếng Anh, mục tiêu 25–30 trang PDF tính cả trang bìa, tóm tắt, mục lục và tài liệu tham khảo. Mốc phân bổ bên dưới là 28 trang. Phần mở rộng nên đến từ mô tả dữ liệu và nhãn, bảng kết quả, phân tích sai lệch, ví dụ có bài báo gốc và cách diễn giải thí nghiệm.

Giữ template A4 12 pt, trang bìa HUST, danh sách thành viên, mục lục, đánh số chương La Mã và bố cục I–VIII. Tệp chính trên Overleaf là `main.tex`, không cần tạo tệp `maintext.tex`. Tài liệu tham khảo và hình được đặt tương đối với tệp chính. [Tệp LaTeX](reports/final_report/main.tex) · [BibTeX](reports/final_report/references.bib) · [Thư mục hình](reports/final_report/figures/)

```text
reports/final_report/
├── main.tex
├── references.bib
└── figures/
```

### Quy tắc viết và trình bày

1. Chỉ dùng chữ đậm cho tiêu đề hoặc tên cột của bảng. Mở đoạn bằng câu văn thường. Dùng tiểu mục, đoạn ngắn và bảng khi chúng giúp người đọc đi theo thứ tự lập luận.
2. Với mỗi chỉ số, nêu câu hỏi mà nó trả lời, công thức, ý nghĩa ký hiệu, đơn vị, cách chọn mẫu và mẫu số. Thay số thực tế vào ít nhất một ví dụ rồi giải thích kết quả. Áp dụng cho B³, Pairwise, Precision@K, Wilson, Cohen’s kappa, silhouette, Davies–Bouldin, tỷ lệ đối chiếu hai nhánh, độ trễ và Top-K overlap.
3. Với mỗi thực nghiệm, viết theo thứ tự câu hỏi → dữ liệu và mốc chuẩn → thành phần giữ cố định → thành phần thay đổi → cách chạy và đo → kết quả → kết luận trong đúng phạm vi. Dẫn tới code, cấu hình và bảng kết quả đã dùng. Trình bày sensitivity theo phép so khoảng ngày giao nhau và ablation theo khóa đợt trùng chính xác.
4. Mỗi nhận định định lượng có ít nhất một cặp so sánh, một mẫu số hoặc một hình. Khi kết quả thay đổi ít, ghi rõ mức biến đổi đã thử. Ví dụ, ablation bỏ điều kiện trạng thái Kleinberg thêm ba đợt mà vẫn giữ nguyên Top 100.
5. Tách mô tả cách làm của tài liệu tham khảo khỏi lựa chọn cụ thể trong code. Kết quả của bản final lấy từ đầu ra đã kiểm chứng. Các phần ngoài phạm vi được lược khỏi nội dung chính.
6. Sửa nguồn trực tiếp trong `reports/final_report/main.tex` và `references.bib`. Hình cần dùng đặt trong `figures/`. Dùng các tệp nguồn này trên Overleaf.

### Kết quả được đưa vào bản final

- Dùng pipeline phát hiện burst trên báo tiếng Việt, đánh giá gom cụm Phase 3B, kiểm chứng thủ công Phase 7, phân nhóm vòng đời, sensitivity và ablation trên danh mục chính. Đóng băng danh mục có 1.079 event episodes, 1.930 term episodes. Phân biệt 987 sự kiện với 1.079 đợt của các sự kiện. [Danh mục và thông số](data/interim/phase5_trends_summary.json)
- Negative Binomial (NB2) là thực nghiệm bổ sung ở Phase 5, có code, cấu hình, bài kiểm thử và bảng kết quả trên GitHub. Dùng kết quả lưu sẵn trên 159 nhãn lịch sử. Đánh giá chính ở Phase 7 dùng 160 mẫu đã đối chiếu, với Precision@K tính theo thứ hạng của danh mục Poisson. [Bảng so sánh CSV](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/reports/phase_summaries/phase5_negbin_comparison.csv) · [Phase 7](data/interim/phase7_evaluation_summary.json)
- Quyết định biên tập cho bản final là bỏ tiểu mục reranker và phép thử kết hợp reranker–NB2. Phần gom cụm dùng đúng kết quả của bảng gán sự kiện gốc. Trong ablation, báo cáo thay đổi danh mục và độ trùng Top-K trên cả bảy cấu hình. Nếu thêm cột Precision@K, chỉ đưa giá trị có đủ K nhãn hợp lệ. [Audit Phase 3B](data/interim/phase3_branch_b_audit.json) · [Bảng ablation](results/ablation/evaluations/main-phase7-adjudicated/summary.csv)

## Bố cục và ngân sách trang

| Phần trong template | Trang | Nội dung chính |
| --- | ---: | --- |
| Cover, Abstract, Table of Contents | 3 | Bìa theo mẫu, tóm tắt khoảng 180–220 từ, mục lục |
| I · Introduction | 2 | Bối cảnh, ví dụ một burst, câu hỏi nghiên cứu và phạm vi |
| II · Literature Research | 3–4 | So sánh công trình theo nhóm bài toán, liên hệ với lựa chọn của dự án |
| III · Data Collection and Preparation | 3 | Nguồn, làm sạch, độ phủ, bản tin định kỳ và schema |
| IV · Problem Formulation | 2 | Đơn vị phân tích, đầu vào/đầu ra, định nghĩa burst và ground truth |
| V · Methods | 4 | Hai nhánh, đường nền, Poisson và Kleinberg, biến thể NB2, vòng đời, dashboard |
| VI · Experimental Setup and Results | 8 | Audit gom cụm, burst, trường hợp minh họa, sensitivity, ablation, Phase 7 |
| VII · Conclusion | 1 | Trả lời câu hỏi nghiên cứu, giới hạn diễn giải và ứng dụng |
| VIII · Contributors and Repository | 1 | Thành viên, đóng góp và thông tin tái lập |
| References | 1 | Bibliography từ nguồn đã trích dẫn. Có thể sang 2 trang tùy dàn trang |
| Tổng mục tiêu | 28 | Giữ trong khoảng 25–30 trang sau khi biên dịch |

## Nội dung chi tiết

### Abstract và I · Introduction

- Abstract. Bối cảnh biến động của lượng tin, 463.995 bài đã làm sạch, cách phát hiện burst, quy mô đầu ra, bốn nhóm vòng đời và Precision@25/50/100. Chọn tối đa ba nhóm số liệu nổi bật để câu dễ đọc.
- Mở bài. Dùng đợt thi tuyển sinh tại TP.HCM 31/05–02/06/2026 với 87 bài và đỉnh ngày 01/06. Sau ví dụ, dùng chênh lệch lượng tin ngày điển hình giữa 2023 và 2026 để giải thích vì sao cần tỷ trọng và đường nền.
- Câu hỏi nghiên cứu. RQ1 hỏi khả năng gom đúng bài cùng sự kiện. RQ2 hỏi lúc nào mức đưa tin cao bất thường và hai nhánh cùng ghi nhận ra sao. RQ3 hỏi kiểu vòng đời nào lặp lại và bao nhiêu đợt xếp hạng cao được người chấm xác nhận.
- Đóng góp. Danh mục có thể truy về bài báo gốc, đối chiếu hai nhánh, phân nhóm vòng đời và đánh giá có nhãn. Phạm vi là mức đưa tin của ba tòa soạn trong dữ liệu lịch sử. [Bản I–II đã tích hợp](reports/final_report/main.tex) · [Survey bàn giao](reports/handoff/news-survey/survey.md)

### II · Literature Research

Viết theo câu hỏi mà tài liệu giúp trả lời. Dùng một bảng khoảng 6–8 dòng ở thân bài, với các cột bài toán, dữ liệu tham chiếu, điểm mượn và cách áp dụng. Ma trận đầy đủ có thể dùng để đối chiếu khi viết. Các điểm F1 của nghiên cứu trước đi kèm ngôn ngữ, tập dữ liệu và định nghĩa metric của chính nghiên cứu đó. [Ma trận đối chiếu](reports/handoff/news-survey/comparison_matrix.csv)

| Công trình hoặc nguồn | Điều cần nêu khi viết report và slide |
| --- | --- |
| VietOnlineNews và Vietnamese Bi-Encoder | VietOnlineNews cung cấp bài báo lịch sử. Model BKAI cung cấp biểu diễn văn bản cho bảng gán sự kiện có sẵn. Nhãn chuyên mục của dataset và nhãn cùng sự kiện là hai loại dữ liệu riêng. [VietOnlineNews](https://huggingface.co/datasets/VLUS06/VietOnlineNews) · [BKAI model card](https://huggingface.co/bkai-foundation-models/vietnamese-bi-encoder) |
| BKEE, Miranda và Saravanakumar | BKEE đặt bài toán tìm trigger và đối số trong văn bản tiếng Việt. Miranda và Saravanakumar cung cấp tiền lệ cho gom bài qua thời gian và dùng thực thể làm tín hiệu nhận diện sự kiện. [BKEE](https://aclanthology.org/2024.lrec-main.217/) · [Miranda et al.](https://aclanthology.org/D18-1483/) · [Saravanakumar et al.](https://aclanthology.org/2021.eacl-main.198/) |
| Fung và Kleinberg | Fung gợi ý tìm từ bùng phát và kiểm tra liên kết qua bài chung. Bài Fung dùng mô hình binomial cho phép tính gốc. Mô hình Poisson theo ngày là cách triển khai của dự án. Kleinberg cung cấp ý tưởng chuyển trạng thái với chi phí chuyển. Dự án dùng phiên bản hai trạng thái. [Fung et al.](https://www.vldb.org/conf/2005/papers/p181-fung.pdf) · [Kleinberg](https://www.cs.cornell.edu/home/kleinber/bhs.pdf) |
| Amigó, Feys, MABED và HERMEVENT | Dùng Amigó để giải thích B³ và đánh giá gom cụm. Dùng các nghiên cứu còn lại để giải thích vai trò của tiêu chí chấm, mẫu xếp hạng và việc nhiều người đánh giá một phát hiện. Các số tham chiếu chi tiết có trong ma trận bàn giao. [Amigó et al.](https://doi.org/10.1007/s10791-008-9066-8) · [Feys et al.](https://doi.org/10.1145/2824864.2824868) · [MABED](https://doi.org/10.1007/s13278-015-0258-0) · [HERMEVENT](https://doi.org/10.1145/3102254.3102262) |
| Yang–Leskovec và Paparrizos–Gravano | Mượn ý tưởng so hình dạng sau khi chuẩn hóa và căn chỉnh theo thời gian. Dự án dùng cách triển khai kiểu K-SC, với cửa sổ 15 ngày và độ dịch tối đa một ngày. [K-SC](https://cs.stanford.edu/people/jure/pubs/memeshapes-wsdm11.pdf) · [k-Shape](https://www.paparrizos.org/papers/PaparrizosSIGMOD15.pdf) |

### III · Data Collection and Preparation

1. Nguồn và thời gian. VietOnlineNews 2023–2025 và crawl năm 2026 của Thanh Niên, Tuổi Trẻ, VietnamNet. Khoảng 01/01/2023–07/11/2026, ngày cuối thu thập một phần. Bảng số bài theo nguồn/giai đoạn dùng đúng số trước và sau làm sạch.
2. Làm sạch. Mô tả chuẩn hóa URL, mã bài, Unicode và giờ địa phương, loại bản ghi sai dạng, thiếu dữ liệu, nội dung ngắn và trùng. Chọn 4–6 cột tiêu biểu và khóa nối bài–sự kiện để minh họa. Nêu cách sử dụng bảng gán sự kiện đóng băng.
3. Kiểm tra độ phủ. Có 1.407 ngày lịch, 1.402 ngày hợp lệ và 5 ngày đánh dấu thiếu. Dùng ví dụ khoảng gián đoạn của Tuổi Trẻ và quy tắc phân biệt 0 với giá trị thiếu.
4. Lọc bản tin định kỳ. Có 16.768 bài được đánh dấu định kỳ, còn 447.227 bài trong tập phân tích. Nêu ví dụ giá cả, xổ số hoặc lịch phát sóng.
5. Đầu ra. Bảng gọn cho ba cấp chuỗi và đơn vị từng dòng. Chuỗi sự kiện có 47.925 sự kiện đủ điều kiện, 786.034 dòng. Chuỗi nhánh từ khóa có 8.452 mục đủ điều kiện. Đọc hình độ phủ cùng thống kê quy mô cụm. [Kiểm tra dữ liệu](data/interim/phase2_raw_audit_summary.json) · [Chuỗi thời gian](data/interim/phase4_timeseries_summary.json) · [Schema](docs/data_contract.md)

### IV · Problem Formulation

1. Đơn vị. Phân biệt bài báo, sự kiện, ngày bùng phát và cả đợt. Một sự kiện có thể tạo nhiều đợt. Định nghĩa $y_o(t)$ là số bài của đối tượng, $N(t)$ là tổng bài phi định kỳ cùng ngày, $p_o(t)=y_o(t)/N(t)$ và $M(t)$ là cờ độ phủ.
2. Đầu ra. Danh mục theo nhánh, mã sự kiện hoặc từ, ngày bắt đầu, đỉnh, kết thúc, điểm xếp hạng, số nguồn và liên kết đối chiếu. Đỉnh được xác định bằng tỷ trọng bài cao nhất trong khoảng.
3. Quy tắc burst. Một bảng điều kiện gồm ngày hợp lệ, Poisson Surprise ≥3, trạng thái Kleinberg burst, lift ≥2,5, ≥3 bài, tỷ trọng ≥0,75% và ≥2 nguồn. Với sự kiện, nguồn tính tích lũy. Với từ/cụm từ, nguồn tính trong ngày. Nối hai ngày burst nếu giữa chúng có tối đa một ngày hợp lệ yên ắng. [Điều kiện trong code](src/vn_news_trends/trends/definition.py) · [Cách ghép đợt](src/vn_news_trends/trends/episode_segmenter.py)
4. Ground truth. Phase 3B xét bài nào cùng sự kiện. Phase 7 xét một đợt có tăng đưa tin về cùng sự kiện với bằng chứng đủ rõ hay không. Trình bày mẫu và hướng dẫn chấm ngay cạnh từng định nghĩa. [Hướng dẫn gán nhãn](docs/annotation_guidelines.md)

### V · Methods

- V.1 Two views of the news stream. Sơ đồ từ bài đã làm sạch đến hai nhánh. Nhánh sự kiện dùng bảng gán có sẵn theo embedding, thực thể và thời gian. Nhánh từ khóa dùng thực thể và cụm TF–IDF dài 2–3 từ từ tiêu đề. Đối chiếu bằng bài chung và khoảng thời gian gần nhau. Giải thích vì sao một sự kiện có thể bị chia nhỏ và một từ khóa có thể xuất hiện trong nhiều sự kiện. [Code nhánh từ khóa](src/vn_news_trends/events/lexical_entity_stream.py) · [Code xây danh mục](src/vn_news_trends/trends/catalog_builder.py)
- V.2 Daily baselines and state changes. Dùng một ví dụ số hoặc công thức ngắn cho đường nền từ 14 ngày trước, điều chỉnh theo $N(t)$ và dùng prior $p_0=0{,}002$ khi lịch sử còn ít. Nêu điểm Poisson là log âm của xác suất đuôi phải, sau đó giải thích Kleinberg bằng hai trạng thái nền/burst, hệ số $s=2{,}5$ và chi phí chuyển trạng thái. Tóm tắt điểm xếp hạng bằng một công thức hoặc một câu. Phần suy diễn chi tiết chỉ đưa vào nếu người đọc cần để tái lập code. [Đường nền](src/vn_news_trends/timeseries/causal_baseline.py) · [Poisson](src/vn_news_trends/trends/poisson_surprise.py) · [Kleinberg](src/vn_news_trends/trends/kleinberg.py)
- V.3 Comparison and lifecycle representation. Nêu OAT thay một tham số tại một thời điểm và ablation bỏ một điều kiện hoặc tắt ghép ngày. Với vòng đời, giải thích cửa sổ từ 5 ngày trước đến 9 ngày sau đỉnh, chuẩn hóa L2 và so khớp lệch tối đa một ngày. Trình bày chọn K theo silhouette. [Cấu hình sensitivity](configs/sensitivity.yaml) · [Cấu hình ablation](configs/ablation.yaml) · [Code phân cụm vòng đời](src/vn_news_trends/patterns/shape_clustering.py)
- V.4 Dashboard and evidence trail. Một đoạn mô tả bốn tab Streamlit và cách đi từ một điểm cảnh báo đến biểu đồ và bài gốc. Nếu có ảnh dashboard, chọn một khung chi tiết sự kiện để minh họa đường nền, khoảng burst và link bài. Phát lại theo ngày dùng trạng thái Kleinberg chạy tiến cùng cờ burst hồi cứu. [Dashboard](dashboard/app.py) · [Code phát lại](dashboard/data_loader.py)

### VI · Experimental Setup and Results

| Tiểu mục | Viết và minh họa |
| --- | --- |
| VI.1 Protocol and metrics | Ghi phạm vi hồi cứu, tập bài Phase 3B và mẫu Phase 7. Giải thích B³ theo bài, Pairwise theo cặp bài, Precision@K theo số đợt đúng trong top K, Wilson cho từng K và Cohen’s kappa trước phân xử. |
| VI.2 Event clustering audit | Bảng Precision/Recall/F1 của B³ và Pairwise. B³ F1 0,9330, Pairwise F1 0,6347 trên 1.356 bài. Giải thích tác động của singleton và tách quá nhiều cụm. Có thể dùng một ví dụ gộp hoặc tách được xác minh từ bảng audit của pipeline chính. |
| VI.3 Detected episodes and corroboration | 1.079 đợt thuộc 987 sự kiện, 1.930 đợt nhánh từ. Đồng thuận chéo 64,78% toàn danh mục sự kiện và 96/100 trong Top 100. Phân tích ví dụ thi tuyển sinh và một ví dụ thứ hai từ hình giải phẫu. Dành khoảng nửa đến một trang cho phép so sánh Poisson–NB2, với Hình 13 và các số liệu tại mức phân tán Active-MLE. |
| VI.4 Lifecycle shapes | Giải thích K=4 đạt silhouette 0,3780. Bảng bốn hình thái 559 / 326 / 102 / 92 đợt. Dùng đường tâm cụm để diễn giải khác biệt trước và sau đỉnh. |
| VI.5 Quarterly coverage, sensitivity, ablation and timing | Tách tổng hợp theo quý, thí nghiệm OAT, bỏ điều kiện và độ trễ thành các đoạn ngắn. Chọn bảng kết quả gần baseline và hình OAT đầy đủ. Dùng biểu đồ ablation để cho thấy điều kiện nào thay đổi số đợt đáng kể. |
| VI.6 Human trend validation | Bảng 23/25 = 92%, 47/50 = 94%, 92/100 = 92% cùng khoảng Wilson. Hai người chấm 36 mẫu, đồng thuận 34/36, kappa 0,6364 trước phân xử. Nêu quy trình xử lý hai bất đồng và một ngoại lệ URL trong một đoạn. |

Nguồn số liệu cho VI. [Gom cụm](data/interim/phase3_branch_b_audit.json) · [Burst](data/interim/phase5_trends_summary.json) · [Vòng đời](data/interim/phase6_patterns_summary.json) · [Sensitivity](data/interim/sensitivity/p5_sensitivity_oat.csv) · [Ablation](results/ablation/evaluations/main-phase7-adjudicated/summary.csv) · [Phase 7](data/interim/phase7_evaluation_summary.json)

#### Kết quả cần làm nổi bật trong report và slide

- Poisson Surprise. Đổi ngưỡng từ 3 xuống 2,75 cho 1.226 đợt, tăng lên 3,25 cho 932 đợt. Top 100 còn trùng 99% và 98%. Bỏ hẳn điều kiện Poisson trong ablation làm số đợt tăng từ 1.079 lên 1.995, độ trùng Top 100 theo đợt còn 64%. Đây là thay đổi về số lượng và thành phần danh mục. [Sensitivity](data/interim/sensitivity/p5_sensitivity_oat.csv) · [Ablation](results/ablation/evaluations/main-phase7-adjudicated/summary.csv)
- Prior $p_0$. Hai giá trị sát mức gốc $0{,}002$ là $0{,}0015$ và $0{,}003$, cho 1.358 và 778 đợt, độ trùng Top 100 đạt 98% và 95%. Dùng ví dụ này để giải thích vì sao cách đặt đường nền ảnh hưởng số cảnh báo. [Sensitivity](data/interim/sensitivity/p5_sensitivity_oat.csv)
- Kleinberg. Mượn ý tưởng trạng thái và chi phí chuyển từ Kleinberg. Quanh $s=2{,}5$, hai mức 2,25 và 2,75 cho 1.064 và 1.081 đợt, với độ trùng Top 100 97% và 98%. Mức xa hơn $s=1{,}5$ làm số đợt giảm xuống 668. Trong ablation, bỏ điều kiện trạng thái Kleinberg làm số đợt tăng từ 1.079 lên 1.082 và giữ 100% Top 100. Phép bỏ điều kiện vẫn dùng trọng số Kleinberg để xếp hạng. Câu chốt dùng trong slide là “Ở cấu hình hiện tại, điều kiện trạng thái có ảnh hưởng nhỏ lên danh mục, trong khi ngưỡng Poisson có ảnh hưởng lớn hơn.” [Nguồn Kleinberg](https://www.cs.cornell.edu/home/kleinber/bhs.pdf) · [Code ablation](scripts/run_ablation.py) · [Bảng kết quả](results/ablation/evaluations/main-phase7-adjudicated/summary.csv)
- Các điều kiện còn lại. Bỏ ngưỡng tỷ trọng giữ nguyên 1.079 đợt. Bỏ điều kiện đa nguồn tăng lên 1.193 đợt. Tắt ghép ngày giữ 1.229 cặp sự kiện–ngày burst, nhưng số đợt tăng lên 1.103. Dùng kết quả này để phân biệt điều kiện phát hiện ngày burst và quy tắc tạo khoảng burst. [Bảng ablation](results/ablation/evaluations/main-phase7-adjudicated/summary.csv)
- Độ trễ. Trong 1.079 đợt đã được xác định hồi cứu, bộ lọc chạy tiến đạt điều kiện trước đỉnh ở 102 đợt và đúng ngày đỉnh ở 977 đợt. Đây là thời điểm tương đối với đỉnh đã quan sát. Hình theo quý cũng tổng hợp cùng danh mục hồi cứu, với Q4/2026 chỉ có 37 ngày hợp lệ. [Phase 7](data/interim/phase7_evaluation_summary.json)

Cách viết đoạn phương pháp dùng chung cho report và slide là nguồn nào → dùng ý tưởng gì → tác động đo được. Mỗi kỹ thuật có một vai trò cụ thể. Dành thêm chỗ cho biểu đồ hoặc ví dụ khi kỹ thuật làm thay đổi kết quả. Các thống kê ổn định, chẳng hạn độ trùng Top-K, đo sự giống nhau với baseline. Các nhãn thủ công đo độ chính xác ở phạm vi mẫu đã chấm.

#### V.2 và VI.3 · So sánh Poisson với Negative Binomial (NB2)

1. Câu hỏi. Với cùng mức kỳ vọng số bài, dùng NB2 để mô hình hóa phương sai lớn hơn trung bình sẽ thay đổi số cảnh báo và khả năng giữ các đợt hợp lệ như thế nào?
2. Mô hình ở V.2. Đặt $\mu=\max(\hat{\lambda},0{,}05)$ theo đường nền hiện có. Phương sai Poisson là $\mu$, còn NB2 dùng $\mu+\alpha_{\mathrm{disp}}\mu^2$. Điểm surprise là $-\log_{10}P(Y\ge y)$ với $y$ là số bài thực tế. $\alpha_{\mathrm{disp}}$ là hệ số phân tán. Ngưỡng xác suất đuôi phải dùng chung là $0{,}001$, tương ứng điểm surprise tối thiểu bằng 3. Ở mức phân tán 0, code gọi lại điểm Poisson. [Tham số hóa NB2](https://www.statsmodels.org/stable/generated/statsmodels.genmod.families.family.NegativeBinomial.html) · [Code tính điểm](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/src/vn_news_trends/trends/negbin_surprise.py)
3. Thiết lập ở VI.3. Dùng lại panel sự kiện–ngày Phase 4, đường nền, Kleinberg, các điều kiện burst còn lại và quy tắc ghép đợt. Thay phân phối dùng cho điểm surprise ở nhánh sự kiện, rồi dựng lại danh mục. Giữ danh mục nhánh từ cố định để đối chiếu chéo. Ước lượng một hệ số phân tán chung bằng MLE với $\mu$ cố định trên 124.666 cặp sự kiện–ngày hợp lệ đến hết ngày $\mathrm{last\_seen}$ của từng sự kiện. MLE xấp xỉ 0,1601, so với 0,8198 theo phương pháp mô men trên cùng tập. Lưới có 9 mức, gồm Poisson ở 0 và 8 mức NB2 từ 0,05 đến 1,00. Cấu hình GitHub mặc định vẫn chọn Poisson. [Script so sánh](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/scripts/05b_compare_poisson_vs_negbin.py) · [Cấu hình](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/configs/trend_detection.yaml) · [Kết quả ước lượng JSON](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/reports/phase_summaries/phase5_negbin_comparison.json)
4. Cách đối chiếu nhãn. Một đợt trong danh mục Poisson được xem là giữ lại nếu được script ghép với đợt của cấu hình thử nghiệm theo cùng mã sự kiện và hai khoảng ngày giao nhau. Script chọn đợt Poisson giao nhau đầu tiên theo thứ tự danh mục. Tập nhãn lịch sử có $P=126$ đợt hợp lệ và $N=33$ đợt bị chấm sai cảnh báo. Đặt $P_r,N_r$ là số đợt thuộc hai nhóm được giữ. Precision trên tập giữ lại là $P_r/(P_r+N_r)$, tỷ lệ giữ đợt hợp lệ là $P_r/P$, tỷ lệ loại cảnh báo sai là $(N-N_r)/N$. Ba chỉ số có mẫu số khác nhau và chỉ áp dụng cho phép đối chiếu trên 159 nhãn. Nếu nêu độ trùng Top 100 của NB2, dùng số mã sự kiện chung chia cho số mã sự kiện trong Top 100 Poisson sau khi khử trùng theo sự kiện. [Hàm đối chiếu và tính chỉ số](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/scripts/05b_compare_poisson_vs_negbin.py)

| Cấu hình | Cặp sự kiện–ngày burst | Đợt sự kiện | Precision trên tập giữ lại | Giữ đợt hợp lệ | Loại cảnh báo sai |
| --- | ---: | ---: | ---: | ---: | ---: |
| Poisson | 1.229 | 1.079 | 126/159 = 79,25% | 126/126 = 100% | 0/33 = 0% |
| NB2 Active-MLE (0,1601) | 815 | 755 | 110/136 = 80,88% | 110/126 = 87,30% | 7/33 = 21,21% |

Tại mức Active-MLE, số đợt giảm 30,03%, trong khi precision trên tập giữ lại tăng 1,63 điểm phần trăm. Viết rõ trong 23 mẫu bị loại có 7 cảnh báo sai và 16 đợt được chấm hợp lệ. Điều này cho thấy lợi ích về khối lượng cảnh báo đi kèm chi phí mất đợt hợp lệ. Nếu cần minh họa, chọn một dòng trong bảng bất đồng để chỉ ra điểm NB2 cao nhất trong khoảng đợt Poisson và so với ngưỡng 3. Bảng Phase 7 chính tiếp tục dùng Precision@25/50/100 trên danh mục Poisson theo quy trình đã phân xử 160 mẫu. [Bảng so sánh CSV](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/reports/phase_summaries/phase5_negbin_comparison.csv) · [Các đợt Poisson bị loại ở Active-MLE](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/reports/phase_summaries/phase5_negbin_disagreements.csv) · [Hình đánh đổi](reports/final_report/figures/fig13_negbin_tradeoff.png)

Ghi chú khi soạn và tái lập. Dẫn snapshot GitHub `7c89dd7` ở mục VIII. Script đọc Parquet Phase 4–5 và nhận CSV nhãn qua `--phase7-csv`. Lần bàn giao tính theo `label_primary`. Nếu nhóm chạy một phép so sánh riêng trên 160 mẫu đã phân xử, cần dùng cột `label_final` từ lần đánh giá workbook và kiểm tra lại ánh xạ sang danh mục Poisson trước khi thay số liệu hoặc hình. Bản báo cáo này dùng đầu ra lịch sử đã lưu theo lựa chọn hiện tại. [Commit GitHub](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/commit/7c89dd7ddc4ed7d79a97152767c81cd56637da90) · [Bài kiểm thử](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/tests/test_phase5_negbin.py)

### VII–VIII · Conclusion, Contributors and Repository

- VII. Trả lời lần lượt ba RQ bằng kết quả đã nêu. Kết luận ở phạm vi ba nguồn báo và khoảng thời gian quan sát. Nêu giới hạn có tác động đến diễn giải, gồm độ phủ thay đổi, khả năng chia nhỏ sự kiện, mẫu audit tập trung theo ngày và cách xử lý dữ liệu hồi cứu.
- VIII. Giữ bảng thành viên và phân công theo template. Ghi commit, cấu hình, workbook, manifest và đầu ra dùng để lập bảng. Chỉ đưa dữ liệu công khai hoặc thống kê tổng hợp vào gói Overleaf. Nhãn cá nhân, bản đồ mẫu và dữ liệu bài báo lớn được lưu theo quy trình nội bộ của nhóm. [Cấu trúc dữ liệu](README.md#cấu-trúc-thư-mục)

## Hình và bảng cho Overleaf

Hình đặt tại `reports/final_report/figures/`. Sáu hình từ fig11 đến fig16 trong danh sách bên dưới đã được chuẩn bị cho lần soạn LaTeX này. `fig11_sensitivity_current.png` dùng bản baseline 1.079 đợt. Tệp cũ `fig11_sensitivity_oat.png` thuộc lần bàn giao 1.080 đợt. Chọn bản current khi ghép.

| Dùng ở | Tệp hình | Mục đích và cách đặt |
| --- | --- | --- |
| III | `fig01_raw_audit_and_filtering.png`, `fig03_corpus_trajectory_and_powerlaw.png` | Minh họa độ phủ, loại bản tin định kỳ và quy mô cụm. Đặt gần bảng dữ liệu. |
| V.1–V.2 | `fig02_lexical_entity_stream.png`, `fig04_canonical_timeseries_baseline.png` | Chọn hình giúp giải thích mô hình hai nhánh và đường nền. Có thể đặt sơ đồ pipeline dạng LaTeX trước hai hình. |
| VI.3 | `fig05_trend_density_and_agreement.png`, `fig06_burst_episode_anatomy.png` | Cho thấy kết quả hai nhánh và ít nhất một ví dụ truy được đến dữ liệu bài báo. Kiểm tra kích thước chữ khi đặt toàn chiều ngang. |
| VI.3 · NB2 | `fig12_negbin_overdispersion.png`, `fig13_negbin_tradeoff.png`, `fig14_negbin_examples.png` | Hình 13 là lựa chọn chính, ghi rõ 159 nhãn lịch sử và đối chiếu các điểm với CSV GitHub. Hình 12 dùng khi giải thích độ phân tán. Hình 14 có bốn panel cao, hợp với phụ lục hoặc chỉ chọn một ví dụ để diễn giải trong thân bài. |
| VI.4 | `fig07_lifecycle_archetype_centroids.png`, `fig08_cluster_selection_and_shares.png` | Hình 07 và bảng bốn nhóm là phần chính. Hình 08 bổ sung khi cần minh họa lựa chọn K. |
| VI.5 · Thời gian | `fig16_quarterly_coverage.pdf`, `fig10_online_timeliness_and_archetypes.png` | Hình 16 tách riêng số đợt và số đợt trên 1.000 bài theo quý. Hình 10 giải thích phân bố phát hiện trước/đúng ngày đỉnh. |
| VI.5 · Thử nghiệm | `fig11_sensitivity_current.png`, `fig15_ablation_episode_counts.pdf` | Hình 11 cho lưới OAT. Hình 15 lấy số đợt của bảy cấu hình từ bảng ablation local. Thêm bảng nhỏ có cột Top 100 overlap và số cặp sự kiện–ngày nếu cần. |

Bảng nên có. Dữ liệu trước/sau làm sạch, schema và khóa nối, điều kiện burst, audit gom cụm, bốn nhóm vòng đời, giá trị sensitivity gần baseline, kết quả ablation và Phase 7. Bảng dài dùng `tabularx` hoặc chia thành nhiều bảng nhỏ. Hình nên có chú thích nói rõ đơn vị, tập dữ liệu và kết luận đọc được từ hình. [Thư mục hình](reports/final_report/figures/)

Sơ đồ pipeline gợi ý cho LaTeX

```text
Báo tiếng Việt → bài đã làm sạch + độ phủ
              → nhánh A (thực thể/cụm từ) và nhánh B (sự kiện)
              → chuỗi theo ngày + mức kỳ vọng
              → phát hiện & ghép ngày burst → danh mục
              → vòng đời, đánh giá có nhãn, dashboard
```

## Chia công việc cho agent thành 5 phiên

| Phiên | Phạm vi giao | Đầu ra cần kiểm trước khi chuyển phiên |
| --- | --- | --- |
| 1 · Chốt số liệu và thiết lập đánh giá | Đối chiếu workbook, manifest, cấu hình và bảng kết quả. Gắn mỗi số với đúng snapshot. Viết thiết lập, công thức và các kết quả chính vào Mục VI. | Nguồn thống nhất trên main, baseline 1.079 đợt và bản LaTeX biên dịch được. |
| 2 · Văn bản mở đầu và survey | Hoàn thiện Abstract, I và II từ survey đã tích hợp. Viết câu hỏi nghiên cứu và bảng đối chiếu có trích dẫn nguồn gốc. | Bản LaTeX của phần mở đầu, đủ khóa BibTeX. Mỗi nguồn nối tới một lựa chọn cụ thể của dự án. |
| 3 · Dữ liệu và phương pháp | Viết III–V theo code và cấu hình. Tạo sơ đồ pipeline, bảng điều kiện burst và mô tả hai bộ nhãn. | Công thức, ngưỡng, đơn vị tính và tên tệp khớp code. Phần Kleinberg ngắn gọn và liên hệ được với ablation. |
| 4 · Thực nghiệm và kết luận | Viết VI–VIII, ghép hình, bảng, ví dụ bài báo, kết luận. Viết phép so sánh Poisson–NB2 theo script, cấu hình và bảng kết quả ở commit `7c89dd7`. | Các nhận định dẫn đến đúng bảng/hình, có mẫu số cho mỗi metric. Kết luận trả lời từng RQ. |
| 5 · Review và Overleaf | Kiểm tra ngược từng số, hình, trích dẫn, tham chiếu nội bộ và số trang. Biên dịch thử và chỉnh cách bố trí hình, bảng. | PDF 25–30 trang, mở đúng `main.tex` trên Overleaf, hình và BibTeX hiện đủ và bố cục bìa thống nhất. |

Phiên 2 và 3 có thể soạn độc lập sau khi khóa phạm vi. Phiên 4 dùng chung quy ước và số liệu của ba phiên đầu. Giao cho mỗi phiên mục LaTeX cần sửa, bảng dữ liệu được phép trích, tiêu chí bàn giao và ngân sách trang. Người ghép cuối kiểm toàn bộ `main.tex` một lượt để thống nhất cách gọi sự kiện, đợt, ngày và độ chính xác.

## Bàn giao sau phiên 1

| Nhóm số liệu đã đối chiếu | Giá trị khóa cho bản final | Nguồn để kiểm lại |
| --- | --- | --- |
| Dữ liệu và lịch phân tích | 463.995 bài đã làm sạch, 447.227 bài phi định kỳ, 1.402/1.407 ngày hợp lệ | [Audit phần dữ liệu](data/interim/phase2_raw_audit_summary.json) |
| Gom cụm | 1.356 bài, 457 cặp đúng trên 680 cặp dự đoán, 760 cặp tham chiếu, B³ F1 0,9330 và Pairwise F1 0,6347 | [Bảng đối chiếu bài](data/interim/phase3_evaluation_alignment.csv) · [Audit gom cụm](data/interim/phase3_branch_b_audit.json) |
| Burst và vòng đời | 1.079 đợt từ 987 sự kiện, 1.930 đợt từ khóa, đối chiếu 699/1.079 và 96/100, 4 nhóm với silhouette 0,3780 | [Danh mục burst](data/interim/phase5_trends_summary.json) · [Vòng đời](data/interim/phase6_patterns_summary.json) |
| Đánh giá thủ công | 23/25, 47/50, 92/100, Cohen’s kappa 0,6364 trước phân xử | [Kết quả Phase 7 và Wilson CI](data/interim/phase7_evaluation_summary.json) · [Các quyết định phân xử](data/interim/phase7_review/phase7_adjudication.json) |
| Sensitivity và ablation | 33 dòng của 5 lượt quét OAT, gồm 28 lần thay đổi và 5 dòng tham chiếu. Ablation có 7 cấu hình trên cùng panel | [Sensitivity](data/interim/sensitivity/p5_sensitivity_oat.csv) · [Ablation](results/ablation/evaluations/main-phase7-adjudicated/summary.csv) |
| Negative Binomial | Poisson 1.079 đợt, NB2 Active-MLE 755 đợt. Các chỉ số giữ và loại đợt dùng 159 nhãn lịch sử | [Bảng so sánh CSV](https://github.com/henry04012006/Vietnamese-News-Trend-Analysis-Prediction/blob/7c89dd7ddc4ed7d79a97152767c81cd56637da90/reports/phase_summaries/phase5_negbin_comparison.csv) · [Hình NB2](reports/final_report/figures/fig13_negbin_tradeoff.png) |

Phiên 1 đã đưa thiết lập, công thức, phép tính mẫu và các kết quả thực nghiệm chính vào Mục VI của `main.tex`. Code detector và dữ liệu đóng băng được giữ để các phiên soạn tiếp dùng chung kết quả.

## Bàn giao sau phiên 2

Abstract, Introduction và Literature Research đã được viết trực tiếp trong nguồn LaTeX. Literature đi theo năm mục gồm nhận diện sự kiện, detector và đường nền, vòng đời, đánh giá, và bảng nối tài liệu với cách dự án áp dụng. Giữ ma trận khảo sát bàn giao làm nguồn tra cứu khi cần mở rộng trích dẫn.

Nguồn cần dùng tiếp là [main.tex](reports/final_report/main.tex), [references.bib](reports/final_report/references.bib) và [ma trận survey](reports/handoff/news-survey/comparison_matrix.csv).

## Kiểm tra trước khi hoàn thiện

- Công thức và mô tả bám code thực tế. Tên các nghiên cứu ở References khớp BibTeX, các nhận định phân biệt ảnh hưởng quan sát được với lý do dùng kỹ thuật.
- Bảng Phase 7 dùng kết quả 92% / 94% / 92% với các mẫu số 25 / 50 / 100. Mọi caption NB2 ghi đúng phạm vi 159 nhãn lịch sử và phân biệt precision trên tập giữ lại với Precision@K của Phase 7.
- Thống nhất hình sensitivity hiện tại, tên dự án, thống kê 1.079 đợt ở Abstract, VI và Conclusion. Chọn hình theo chức năng từng chương để kiểm soát số trang.
- Biên dịch từ `reports/final_report/main.tex`, rà PDF và cập nhật các tệp nguồn trên Overleaf. Đặt `main.tex`, `references.bib` và thư mục `figures/` ở thư mục gốc của dự án Overleaf. Xem [hướng dẫn tải và biên dịch](reports/final_report/README_OVERLEAF.md).
