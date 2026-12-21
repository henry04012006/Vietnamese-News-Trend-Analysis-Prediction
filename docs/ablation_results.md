# Kết quả ablation — Người 3

**Kết quả chính:** Poisson có ảnh hưởng lớn nhất đến số đợt và thành phần Top-100 trong cấu hình hiện tại. Bỏ sàn volume-share không làm thay đổi catalog trên snapshot này. Chưa có đủ nhãn để kết luận biến thể nào chính xác hơn.

Run: `results/ablation/person3-final/`. `full` khớp lần chạy lại với điều kiện gốc và cả ba artifact baseline theo khóa nội dung. Sai số Robust Z theo ngày tối đa 2,48e-5 ở B, 3,44e-5 ở A, nhất quán với sai khác tính toán dấu phẩy động trong đường log/MAD; không xác định được chính xác phiên bản môi trường tạo artifact gốc. Max Robust Z của catalog, trạng thái Kleinberg, cờ burst và điểm xếp hạng khớp. Kiểm tra không có burst trên ngày mask; không điều chỉnh ngưỡng.

| Biến thể | Event có burst | Event-days | Episode | Thêm / mất khóa episode | Top-100 episode trùng / Jaccard | Top-100 event trùng | Coverage nhãn Top-100 | Giây |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| full | 987 | 1.229 | 1.079 | 0 / 0 | 100 / 1,000 | 100 | 98/100 | 31,72 |
| no_poisson_gate | 1.811 | 2.652 | 1.995 | 1.121 / 205 | 64 / 0,471 | 85 | 63/100 | 19,85 |
| no_kleinberg_gate | 990 | 1.232 | 1.082 | 3 / 0 | 100 / 1,000 | 100 | 98/100 | 19,72 |
| no_lift_gate | 987 | 1.234 | 1.080 | 5 / 4 | 96 / 0,923 | 100 | 94/100 | 20,87 |
| no_volume_share_gate | 987 | 1.229 | 1.079 | 0 / 0 | 100 / 1,000 | 100 | 98/100 | 26,36 |
| no_multisource_gate | 1.094 | 1.353 | 1.193 | 119 / 5 | 96 / 0,923 | 97 | 94/100 | 32,33 |
| no_gap_bridge | 987 | 1.229 | 1.103 | 47 / 23 | 82 / 0,695 | 91 | 80/100 | 20,95 |

Event-day là cặp `(event_id, date)` có burst, không phải số ngày lịch riêng biệt (full: 654). Thời gian tính detector B và dựng catalog, không tính đọc dữ liệu, ghi file, đối chiếu baseline hay chạy nhánh A dùng chung; các lần đo chịu tải máy khác nhau, không dùng làm benchmark tốc độ. Phân bố thời lượng 1 / 2 / ≥3 ngày: full **963 / 77 / 39**, no Poisson **1.488 / 350 / 157**, no gap **997 / 88 / 18**; thống kê đầy đủ và K=25/50/100 trong `summary.csv`.

## Bất đồng và cơ chế

- Bỏ Poisson tạo 926 episode không giao episode `full`, đổi biên 185 đợt một-một và gộp 10 nhóm. Ví dụ `E196050`: 15/12/2025 và 18–19/12/2025 gộp thành 15–19/12. Nhãn của hai đợt cũ không được chuyển sang đợt gộp.
- `no_gap_bridge` tách 23 nhóm; ví dụ `E282836` 16–19/08/2026 tách thành 16–17/08 và 19/08. Số event/day không đổi nhưng Top-100 đổi do biên và điểm tổng đổi. Ba đợt thêm khi bỏ gate Kleinberg đều nằm ngoài Top-100; ví dụ `E039627` ngày 16/09/2023 không được nhánh A xác nhận, nhưng điều đó không chứng minh báo nhầm.
- Cross-branch agreement trên toàn bộ episode B là 64,78% ở full, 52,93% khi bỏ Poisson và 61,69% khi bỏ đa nguồn. Nhánh A cố định và chia sẻ bài báo với B, nên đây không phải xác nhận độc lập hay ground truth. Số episode tăng, độ trùng cao hoặc agreement cao đều không đủ kết luận chất lượng tốt hơn. Không suy rộng việc volume-share không ảnh hưởng trên snapshot này sang corpus hoặc ngưỡng khác.

## Nhãn và giới hạn

Không biến thể nào có Precision@25/50/100 đầy đủ. `full` có 24/25, 48/50 và 98/100 nhãn hợp lệ; 81/98 (82,65%) là **precision chỉ trên phần Top-100 đã chấm hợp lệ**, không phải Precision@100. Tỷ lệ trên phần đã chấm của no Poisson là 52/63 (82,54%); phần được chấm đến từ một mẫu nghiêng về baseline và khác nhau giữa hai biến thể, nên không thể đọc chênh lệch như so sánh chất lượng. Không tính nhãn thiếu là âm; không ước lượng recall hay kết luận năng lực dự báo. Một bất đồng chưa xử lý nằm trong nhóm stratified, ngoài Top-100 gốc. Batch mù gồm **64 episode** từ hợp các Top-100 thiếu nhãn; xem hướng dẫn chấm lại trong `experiment_status.md`. Kết quả Người 2, 5, 6: **chưa có kết quả** bàn giao; xem `ablation_handoffs.md`.

## Phân tích nguyên nhân trên `person3-final` (không chạy lại detector)

**Cấu hình đã chạy:** manifest lưu `alpha=0,001` ⇒ `-log10(alpha)=3`, sàn λ 0,05, Kleinberg `s=2,5`, `gamma=1`, lift ≥ 2,5, ≥ 3 bài, volume-share ≥ 0,0075, ≥ 2 nguồn tích lũy và gap hợp lệ ≤ 1 ngày; mask luôn áp dụng. Mốc Phase 4 đối chiếu qua config/sha của snapshot là window 14, kappa 3, prior share 0,002. `s` và lift là hai tham số độc lập. Xem luồng cấu hình mới trong `experiment_status.md`.

**Cấp ngày.** Đối chiếu đủ 786.034 cặp event/date; mọi biến thể giữ nguyên các tín hiệu trước gate và 1.229 ngày burst gốc; không có ngày mất. Số ngày chỉ bị gate tương ứng chặn: Poisson 1.423, Kleinberg 3, lift 5, volume-share 0, đa nguồn 124. Trong 779.620 event-days hợp lệ có điểm Poisson dưới 3, 778.197 còn bị ít nhất một gate khác chặn; 1.423 ngày còn lại vì thế trở thành burst khi bỏ Poisson. Đây là cơ chế đo được, không phải nhận định chúng đều là trend thật. Trong 765.632 ngày hợp lệ dưới sàn volume-share, **tất cả** cũng trượt Poisson; không có ngày chỉ trượt volume-share. Điều này giải thích kết quả bằng 0 trên snapshot, không chứng minh có thể bỏ gate đó ở corpus/ngưỡng khác.

**Cấp episode.** Liên hệ khi cùng event và giao khoảng ngày (tính cả hai đầu); mỗi episode chỉ nằm trong một thành phần. Kiểm bằng ngày burst: mỗi ngày thuộc đúng một episode của cấu hình tương ứng; kiểm lại tổng điểm trên khoảng. Bỏ Poisson tạo 926 nhóm mới hoàn toàn, 185 mở rộng một-một và 10 merge. `no_gap_bridge` giữ nguyên ngày burst: 23 nhóm split do 24 ngày hợp lệ yên, không có ngày mask gây split trên snapshot này; một nhóm có nhiều hơn hai đoạn. File `gap_causes.csv` ghi cặp ngày burst hai bên và từng ngày ngắt.

**Top-K.** Trong 36 episode Top-100 `full` không còn trong Top-100 khi bỏ Poisson, 21 mất khóa vì đổi biên/gộp; 15 còn nguyên khóa nhưng xuống dưới K. Ở cấp event, 15 event rớt Top-100 vẫn còn trong catalog. Khi tắt nối gap, cả 18 episode rời Top-100 do mất khóa khoảng, còn 9 event rớt hạng vẫn tồn tại. Điểm episode là tổng phần dương `kleinberg_delta` của mọi ngày hợp lệ trong khoảng (kể cả ngày nối không phải burst), làm tròn 4 chữ số; khóa phụ max surprise. Mở rộng/gộp/tách thay đổi khoảng cộng, còn episode giữ nguyên điểm vẫn có thể đổi hạng do ứng viên khác thay đổi. Event Top-K dùng episode xếp cao nhất của event, không cộng điểm qua mọi episode. `no_kleinberg_gate` vẫn dùng tín hiệu Kleinberg để xếp hạng, không phải loại toàn bộ thuật toán.

Bảng chi tiết tại `results/ablation/person3-causes/`: `gate_diagnostics.csv`, `gate_blocker_combinations.csv`, `changed_days.csv`, `episode_transitions.csv`, `topk_changes.csv`, `gap_causes.csv`, `examples.csv`. Ví dụ chọn theo khóa sớm nhất mỗi nhóm thay đổi ngày/episode, hoặc theo hạng và event ID mỗi nhóm Top-K; không lọc theo nhãn hay agreement. Bảng tổng hợp đã bỏ ID/nhãn ở `docs/ablation_tables/`. Phân tích không dùng nội dung bài báo, không bổ sung bằng chứng về độ chính xác hay recall.