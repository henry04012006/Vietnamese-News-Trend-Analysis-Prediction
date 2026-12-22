# Thiết kế ablation — Người 3

So sánh detector burst hồi cứu của nhánh sự kiện B trên cùng panel Phase 4, cùng assignments, baseline, coverage và ngưỡng. Nhánh A chạy một lần với cấu hình gốc; tín hiệu xác nhận A→B chỉ là đối chiếu nội bộ. Không chạy lại clustering, embedding, Phase 6, sensitivity hoặc xuất mẫu Phase 7 gốc.

| Biến thể | Thay đổi duy nhất |
|---|---|
| `full` | Điều kiện gốc: ngày hợp lệ; Poisson ≥ 3; Kleinberg Viterbi = 1; lift ≥ 2,5; ≥ 3 bài; share ≥ 0,0075; nguồn tích lũy ≥ 2 |
| `no_poisson_gate` | Không yêu cầu đạt ngưỡng Poisson |
| `no_kleinberg_gate` | Không yêu cầu trạng thái burst (cả khi áp dụng cùng quy tắc lên trạng thái online); vẫn giữ thuật toán và điểm Kleinberg |
| `no_lift_gate` | Không yêu cầu đạt ngưỡng lift |
| `no_volume_share_gate` | Không yêu cầu đạt ngưỡng tỷ trọng bài trong corpus |
| `no_multisource_gate` | Không yêu cầu đạt ngưỡng số nguồn tích lũy của event |
| `no_gap_bridge` | Chỉ gộp các ngày burst liên tiếp theo lịch, không nối qua ngày yên **hoặc** ngày mask. Trong code gốc, đặt `max_bridge_gap_days=0` riêng lẻ vẫn nối qua ngày mask. |

Robust Z-score là mô tả phụ, không phải gate. Giữ cách xếp hạng theo tổng phần dương Kleinberg delta trong khoảng episode và Poisson surprise tối đa làm khóa phụ; nội dung episode thay đổi có thể đổi điểm dù công thức giữ nguyên. Không dùng phần online để báo latency trong thí nghiệm này.

Chốt trước K = 25, 50, 100 ở cấp episode (cùng Phase 7); báo thêm Top-100 ở cấp event lấy lần xuất hiện đầu tiên trong catalog xếp hạng. Overlap chia cho số phần tử Top-K của full; Jaccard chia cho hợp. Khóa chính xác: `(event_id, onset_date, end_date)`. Báo thêm cấu trúc liên hệ: cạnh khi cùng event và hai khoảng ngày giao nhau (tính cả hai đầu); thành phần liên thông phân loại one-to-one, split, merge, complex, added, removed. Chỉ đếm trùng chính xác cho Top-K episode, không dùng cạnh giao nhau để chuyển nhãn.

Chuyển nhãn chỉ nếu dòng chấm đối chiếu được với mẫu gốc và snapshot, đồng thời episode và bằng chứng khớp. Nhãn cuối nhị phân được ưu tiên; nếu không có, dùng primary nhị phân ngoại trừ khi có bất đồng chưa giải quyết (theo Phase 7). Báo tình trạng chấm chéo chưa hoàn tất riêng. Chỉ xuất Precision@K khi đủ K nhãn hợp lệ, nếu thiếu báo coverage và precision trên phần đã chấm. Hợp các Top-100 còn thiếu nhãn thành batch riêng, xáo trộn và ẩn biến thể/thứ hạng, lưu ánh xạ nội bộ.

## Giao thức cập nhật XLSX

Tách ba việc: xác minh output detector theo manifest/status/hash đã đóng băng; đánh giá đúng thứ tự catalog đã lưu; xác minh riêng nguồn nhãn và bằng chứng hiển thị. Không cần môi trường detector cũ cho hai việc sau. Đối chiếu template, manifest mẫu, snapshot và tiêu đề/URL tái dựng trước khi chuyển nhãn; không dùng `trend_id` làm khóa. Mỗi lần đánh giá ghi thư mục mới. Batch v2 có ID theo snapshot, hash nguồn bằng chứng, tiêu chí và phiên bản code; hash từng hàng bao phủ khóa episode và mọi cột hiển thị. Chỉ gửi CSV mù, không gửi mapping/manifest nội bộ. Không chuyển nhãn qua cạnh giao khoảng; cờ `CHUA_RO`, URL không khớp và bất đồng đều không phải âm tính.

Sensitivity tách khỏi ablation cũ: `fixed-cohort` giữ panel (nếu đổi đường nền thì dựng lại và so khóa/mask), `end-to-end` dựng Phase 4 từ nguồn đủ rộng, chỉ trong phạm vi upstream Phase 2–3 giữ cố định. Đổi sàn số bài/eligibility phải chọn tường minh; không suy ra term-total filter vô hại từ min daily. Dùng `full` riêng cho mỗi resolved config.