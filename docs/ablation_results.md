# Kết quả ablation — Người 3

**Kết quả chính:** Poisson có ảnh hưởng lớn nhất đến số đợt và thành phần Top-100 trong cấu hình hiện tại. Bỏ sàn volume-share không làm thay đổi catalog trên snapshot này. Chưa có đủ nhãn để kết luận biến thể nào chính xác hơn.

## Cập nhật Phase 7 từ XLSX — kết quả hiện hành

Worktree `ablation/person3`, mốc `4c79af9`; detector nguồn `person3-final`. Đã kiểm status, hash các output và config của đủ bảy biến thể; không chạy lại detector trên tập đầy đủ. Kết quả này đánh giá output đóng băng, không chứng nhận tái lập môi trường đã tạo run. Nhãn đọc trực tiếp từ `data/annotations/trend_precision_samples/phase7_trend_precision_160_merged_final.xlsx`, không dùng CSV nhãn cũ.

Trong mỗi ô dưới đây: **dương / âm / chưa xử lý / thiếu**. Hai số đầu cộng lại là số nhãn dùng lại và tử số coverage (mẫu số là K); precision trên phần đã chấm là dương chia cho dương + âm. Chưa xử lý bao gồm bằng chứng không khớp, không gộp với âm.

| Biến thể | Top-25 | Top-50 | Top-100 | Precision phần đã chấm ở Top-100 |
|---|---:|---:|---:|---:|
| full | 22 / 2 / 1 / 0 | 46 / 3 / 1 / 0 | 91 / 8 / 1 / 0 | 91/99 (91,92%) |
| no_poisson_gate | 13 / 2 / 0 / 10 | 30 / 2 / 0 / 18 | 58 / 6 / 0 / 36 | 58/64 (90,63%) |
| no_kleinberg_gate | 22 / 2 / 1 / 0 | 46 / 3 / 1 / 0 | 91 / 8 / 1 / 0 | 91/99 (91,92%) |
| no_lift_gate | 20 / 2 / 1 / 2 | 42 / 3 / 1 / 4 | 87 / 8 / 1 / 4 | 87/95 (91,58%) |
| no_volume_share_gate | 22 / 2 / 1 / 0 | 46 / 3 / 1 / 0 | 91 / 8 / 1 / 0 | 91/99 (91,92%) |
| no_multisource_gate | 22 / 2 / 1 / 0 | 46 / 3 / 1 / 0 | 87 / 8 / 1 / 4 | 87/95 (91,58%) |
| no_gap_bridge | 20 / 1 / 1 / 3 | 39 / 2 / 1 / 8 | 76 / 5 / 1 / 18 | 76/81 (93,83%) |

**Không có Precision@25/50/100 đầy đủ cho bất kỳ biến thể nào.** Mẫu gốc khớp cả thứ tự và thành phần ba Top-K của `full`. Các tỷ lệ nhãn chính thô 23/25, 47/50, 92/100 đều chứa mẫu số 4 (`E150335`, 05–07/06/2025); URL đầu trong XLSX khác template và bằng chứng tái dựng. Cách ly nhãn, đưa episode vào batch mới. Hai bất đồng ngoài hợp Top-K: mẫu 132 `E162327` (23/07/2025) và 139 `E128899` (17/02/2025); cần N7 phân xử riêng. XLSX có 145 dương/15 âm primary, 36 secondary nhị phân, không có `label_final`. Dùng được 157 nhãn trên toàn mẫu sau khi loại ba trường hợp, theo quy tắc primary khi không có bất đồng hoặc `CHUA_RO`.

**63 episode trong hợp Top-K còn cần chấm**: 62 chưa có nhãn dùng lại và 1 bằng chứng lệch. Batch mù: `D:\person3-ablation\phase7-verified\review_batch_blind.csv`. Giữ riêng `review_mapping_private.csv`, `remaining_private.csv`, `review_batch_manifest_private.json` và `verified_historical_labels.csv`. Các tập con được chấm khác nhau; không dùng các tỷ lệ trên để chọn detector, ước lượng recall hoặc khẳng định khả năng dự báo.

## Định nghĩa vận hành trong run nguồn

- `y` là số bài non-routine của event/ngày, `N` là số bài non-routine toàn corpus cùng ngày (ba báo); `share=y/max(N,1)` không đơn vị. Mask Phase 2 phải hợp lệ. λ̂ (bài/ngày) là `N * (sum(y)+κ*nbar*p0)/(sum(N)+κ*nbar)` tính trên lịch sử hợp lệ trong panel từ `t-14` đến `t-1`; `nbar` là trung bình N trên phần hợp lệ của cửa sổ corpus (fallback N ngày hợp lệ đầu tiên, tối thiểu 1), κ=3 và p0=0,002.
- Với λ=`max(λ̂,0,05)`, Poisson surprise `−log10 P(Poisson(λ)≥y)` phải ≥3 (α=0,001; có xấp xỉ khi tail quá nhỏ). Viterbi phải ở state 1, với rate nền λ và rate burst `sλ`, `s=2,5`, phí lên state `γ ln(max(2,số ngày hợp lệ))`, γ=1. Lift `y/λ≥2,5`; count ≥3 bài/ngày; share ≥0,0075 (0,75%); ≥2 báo phân biệt tích lũy đến ngày đó (cộng từ bài non-routine kể cả quan sát trên ngày mask, nhưng ngày mask không được burst). A không dùng gate tích lũy báo B. Robust Z chỉ diagnostic. Đây là ngưỡng của project, không phải chuẩn chung.
- Nối hai burst cùng event nếu có tối đa một ngày **hợp lệ nhưng yên** giữa hai burst liên tiếp; ngày mask không tiêu ngân sách. Với `B` burst, `q` yên, `M` mask: `BB` và `BqB` nối, `BqqB` tách, `BMB` nối khi gap budget=0 nhưng không nối với `bridge_gaps=False`, `BqBMB` nối cả đoạn ở cấu hình gốc. Ngân sách tính theo từng cặp. Onset/end là burst đầu/cuối; `duration_days` đếm ngày lịch gồm hai đầu trên panel liên tục, `active_burst_days` chỉ đếm B. Peak là ngày share cao nhất (hòa lấy ngày đầu), không nhất thiết là ngày có `peak_daily_articles` (max count); `total_burst_articles` cộng cả ngày yên hợp lệ trong khoảng. `n_sources` là max cumulative trong khoảng.
- `burst_weight=round(sum(max(0,y ln(s)−(s−1)λ)),4)` trên mọi ngày hợp lệ trong khoảng. Catalog xếp weight giảm, rồi max surprise giảm; khi hòa cả hai giữ thứ tự dựng catalog, không áp tie-break mới khi replay. Event Top-K khử trùng event theo lần xuất hiện đầu trong episode catalog. Online Kleinberg chỉ nhìn prefix, Viterbi hồi cứu nhìn cả chuỗi; bảng quý nhóm các onset đã có, không phải rolling-origin rerun.

## Lịch sử run và kết quả theo cơ chế (không phải nhãn cập nhật)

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

Đánh giá CSV lịch sử, không phải số hiện hành: `full` có 24/25, 48/50 và 98/100 nhãn hợp lệ; 81/98 (82,65%) là precision trên phần Top-100 đã chấm, không phải Precision@100. Tỷ lệ trên phần đã chấm của no Poisson lúc đó là 52/63 (82,54%). Batch lịch sử gồm 64 episode và có một bất đồng stratified. Không dùng batch đó để nhập nhãn vào kết quả cập nhật. Xem `ablation_handoffs.md` cho kiểm kê mới về Người 2/5/6.

## Phân tích nguyên nhân trên `person3-final` (không chạy lại detector)

**Cấu hình đã chạy:** manifest lưu `alpha=0,001` ⇒ `-log10(alpha)=3`, sàn λ 0,05, Kleinberg `s=2,5`, `gamma=1`, lift ≥ 2,5, ≥ 3 bài, volume-share ≥ 0,0075, ≥ 2 nguồn tích lũy và gap hợp lệ ≤ 1 ngày; mask luôn áp dụng. Mốc Phase 4 đối chiếu qua config/sha của snapshot là window 14, kappa 3, prior share 0,002. `s` và lift là hai tham số độc lập. Xem luồng cấu hình mới trong `experiment_status.md`.

**Cấp ngày.** Đối chiếu đủ 786.034 cặp event/date; mọi biến thể giữ nguyên các tín hiệu trước gate và 1.229 ngày burst gốc; không có ngày mất. Số ngày chỉ bị gate tương ứng chặn: Poisson 1.423, Kleinberg 3, lift 5, volume-share 0, đa nguồn 124. Trong 779.620 event-days hợp lệ có điểm Poisson dưới 3, 778.197 còn bị ít nhất một gate khác chặn; 1.423 ngày còn lại vì thế trở thành burst khi bỏ Poisson. Đây là cơ chế đo được, không phải nhận định chúng đều là trend thật. Trong 765.632 ngày hợp lệ dưới sàn volume-share, **tất cả** cũng trượt Poisson; không có ngày chỉ trượt volume-share. Điều này giải thích kết quả bằng 0 trên snapshot, không chứng minh có thể bỏ gate đó ở corpus/ngưỡng khác.

**Cấp episode.** Liên hệ khi cùng event và giao khoảng ngày (tính cả hai đầu); mỗi episode chỉ nằm trong một thành phần. Kiểm bằng ngày burst: mỗi ngày thuộc đúng một episode của cấu hình tương ứng; kiểm lại tổng điểm trên khoảng. Bỏ Poisson tạo 926 nhóm mới hoàn toàn, 185 mở rộng một-một và 10 merge. `no_gap_bridge` giữ nguyên ngày burst: 23 nhóm split do 24 ngày hợp lệ yên, không có ngày mask gây split trên snapshot này; một nhóm có nhiều hơn hai đoạn. File `gap_causes.csv` ghi cặp ngày burst hai bên và từng ngày ngắt.

**Top-K.** Trong 36 episode Top-100 `full` không còn trong Top-100 khi bỏ Poisson, 21 mất khóa vì đổi biên/gộp; 15 còn nguyên khóa nhưng xuống dưới K. Ở cấp event, 15 event rớt Top-100 vẫn còn trong catalog. Khi tắt nối gap, cả 18 episode rời Top-100 do mất khóa khoảng, còn 9 event rớt hạng vẫn tồn tại. Điểm episode là tổng phần dương `kleinberg_delta` của mọi ngày hợp lệ trong khoảng (kể cả ngày nối không phải burst), làm tròn 4 chữ số; khóa phụ max surprise. Mở rộng/gộp/tách thay đổi khoảng cộng, còn episode giữ nguyên điểm vẫn có thể đổi hạng do ứng viên khác thay đổi. Event Top-K dùng episode xếp cao nhất của event, không cộng điểm qua mọi episode. `no_kleinberg_gate` vẫn dùng tín hiệu Kleinberg để xếp hạng, không phải loại toàn bộ thuật toán.

Bảng chi tiết đã tái xuất tại `D:\person3-ablation\causes-xlsx\`: `gate_diagnostics.csv`, `gate_blocker_combinations.csv`, `changed_days.csv`, `episode_transitions.csv`, `topk_changes.csv`, `gap_causes.csv`, `examples.csv` và `analysis_manifest.json`. Nhánh A được kiểm giữ nguyên sau khi bỏ các trường liên kết và ID xếp hạng; cross-branch links được tính lại cho B. Ví dụ chọn theo khóa sớm nhất mỗi nhóm thay đổi ngày/episode, hoặc theo hạng và event ID mỗi nhóm Top-K; không lọc theo nhãn hay agreement. Bảng tổng hợp đã bỏ ID/nhãn ở `docs/ablation_tables/`. Phân tích không dùng nội dung bài báo, không bổ sung bằng chứng về độ chính xác hay recall.