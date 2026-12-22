# Kết quả đánh giá Phase 7

Lần chạy dùng các cụm sự kiện có sẵn và dữ liệu từ **01/01/2023 đến 07/11/2026**. Mục tiêu là mô tả các đợt bùng phát đã phát hiện và kiểm tra độ chính xác trên một mẫu được người chấm đánh giá.

| Nội dung | Kết quả |
|---|---|
| Gom cụm sự kiện ở Phase 3 | 1.356 bài đã gán nhãn. B³ F1 = 0,9330 và Pairwise F1 = 0,6347. Đây là điểm của cấu hình sẵn có trên toàn bộ mẫu. |
| Đợt bùng phát ở Phase 5 | 1.079 đợt sự kiện, thuộc 987 sự kiện riêng, và 1.930 đợt từ khóa hoặc thực thể. |
| Nhóm vòng đời ở Phase 6 | Chọn 4 nhóm. Silhouette đạt 0,3780, cao nhất trong bốn giá trị K đã thử. |
| Đồng thuận giữa hai nhánh | 96,00% trong Top 100 và 64,78% trên toàn bộ 1.079 đợt sự kiện. |
| Thời điểm phát hiện | Trong 1.079 đợt được xác định hồi cứu, 9,45% được bộ lọc phát hiện trước ngày đỉnh và 90,55% đúng ngày đỉnh. |
| Đánh giá thủ công | 160 mẫu gồm Top 100 và 15 mẫu ngoài Top 100 mỗi năm. Trong đó 36 mẫu được chấm chéo. Precision@25/50/100 lần lượt là 92% (23/25), 94% (47/50) và 92% (92/100). Hai người chấm đồng thuận 34/36 mẫu, Cohen’s kappa là 0,6364 trước phân xử. |

[Hình chuỗi thời gian và quy mô sự kiện](figures/p4_timeseries/fig1_phase4_corpus_and_event_scale.png) mô tả dữ liệu đầu vào. [Hình minh họa đợt bùng phát](figures/p5_trends/fig2_phase5_top_trend_burst_anatomy.png) đối chiếu số bài với đường nền. [Hình Phase 7](figures/p7_eval/fig2_phase7_online_latency_and_archetype_agreement.png) trình bày độ trễ và đồng thuận giữa hai nhánh.

[Bảng theo quý](phase_summaries/phase7_quarterly.csv) là thống kê hồi cứu trên một danh sách trend, với quý IV/2026 chỉ có dữ liệu đến 07/11. [Bảng độ nhạy](phase_summaries/phase7_sensitivity.csv) so sánh độ trùng thành viên của các tập Top 100 khi đổi ngưỡng phát hiện. Đồng thuận giữa hai nhánh là tín hiệu tự động. Precision@K dùng nhãn cuối của tập đã đối chiếu. Xem công thức, khoảng tin cậy và quy trình phân xử ở [báo cáo cuối kỳ](final_report/main.tex).
