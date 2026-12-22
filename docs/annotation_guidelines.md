# Hướng dẫn gán nhãn Phase 3 và Phase 7

## 1. Phase 3: gán nhóm sự kiện (7 người)

Giữ **1.356 bài**, mỗi bài có một người chấm chính; **272 bài (~20%)** có thêm
người chấm chéo độc lập. Tổng **1.628 lượt chấm**. Nhãn dùng để kiểm chứng;
không dùng tập kiểm chứng để chỉnh ngưỡng phát hiện trend.

**File:** [phase3_annotation_1356.csv](../data/annotations/event_clustering_1356/phase3_annotation_1356.csv), gồm
663 bài ngày 10/03/2026 và 693 bài ngày 15/06/2026. Đây là đợt gán nhãn hiện tại;
chưa mở rộng mẫu. Nhập CSV lên Google Sheets để làm chung hoặc mở bằng Excel.

### Phân công

Thay N1–N7 bằng tên thành viên. Lọc theo **`sample_id`**, không theo số dòng Excel.
Mỗi người chỉ điền các dòng được giao; giữ nguyên ID và nội dung bài.

| Người | Từ `sample_id` | Đến `sample_id` | Chấm chính | Chấm chéo bổ sung |
|---|---|---|---:|---|
| N1 | P3_0001 | P3_0194 | 194 | 38 bài của N7 |
| N2 | P3_0195 | P3_0388 | 194 | 39 bài của N1 |
| N3 | P3_0389 | P3_0582 | 194 | 39 bài của N2 |
| N4 | P3_0583 | P3_0776 | 194 | 39 bài của N3 |
| N5 | P3_0777 | P3_0970 | 194 | 39 bài của N4 |
| N6 | P3_0971 | P3_1163 | 193 | 39 bài của N5 |
| N7 | P3_1164 | P3_1356 | 193 | 39 bài của N6 |

### Chấm chéo

1. N7 chọn mẫu ngẫu nhiên một lần trước khi chấm: **39 bài mỗi phần N1–N6,
   38 bài phần N7**. Riêng phần N4, lấy 16 bài ngày 10/03 và 23 bài ngày 15/06.
   Tổng mẫu chéo: **133 bài ngày 10/03 + 139 bài ngày 15/06**.
2. Tạo bảng chấm chéo riêng gồm 272 bài, giữ nội dung nhưng để trống các cột
   nhãn. Giao theo bảng trên; người chấm chéo **không xem nhãn chính**.
3. Điền theo cùng quy tắc bên dưới, dùng mã tạm của chính mình. Lưu riêng
   `article_id, annotator_id, temporary_event_id, event_summary, note`;
   **không ghi đè nhãn chính**. CSV gốc vẫn giữ 1.356 dòng.

Đối chiếu **những bài được nhóm chung**, không so trực tiếp tên mã tạm.
Ví dụ hai người cùng nhóm A–B là đồng thuận dù đặt mã khác nhau.

### Cách điền

Đọc `title` và `description`; xem `content` hoặc `url` nếu chưa rõ.
Xác định bài đang nói về **sự vụ cụ thể nào**, rồi điền:

| Cột | Cách điền |
|---|---|
| `annotator_id` | N1, N2, …, N7 |
| `temporary_event_id` | Mã tạm trong phần việc của mình: `N1_001`, `N1_002`, …; bài cùng sự vụ dùng cùng mã |
| `event_summary` | Một câu nêu ai/chuyện gì, ở đâu, khi nào; các bài cùng mã dùng cùng mô tả |
| `gold_cluster_id` | Để trống khi chấm; điền sau bước hợp nhất mã |
| `note` | Ghi trường hợp chưa rõ hoặc bài tổng hợp nhiều sự vụ; bình thường để trống |

**Quy tắc nhóm bài:**

- Cùng một sự vụ, dù khác nguồn báo hoặc góc đưa tin → cùng mã.
- Cùng chủ đề nhưng khác sự vụ → khác mã. Ví dụ hai trận đấu khác nhau hoặc hai vụ tai nạn khác tỉnh.
- Bài không chung sự vụ với bài nào trong phần được giao → mã riêng.
- Ví dụ: các bài về trận tuyển nữ Việt Nam–Nhật Bản ngày 10/3 có thể chung mã;
  bài về một trận khác phải tách mã.
- Chưa rõ: ghi `CHUA_RO` trong `note`, để trống mã tạm và tự xử lý lại trước khi nộp.

### Tổng hợp sau khi 7 người hoàn thành

N7 đối chiếu phần chấm chéo và thống nhất các ca bất đồng với người chấm;
giữ lại cả hai bản nhãn gốc để tính độ đồng thuận trước khi thống nhất.

N7 làm đầu mối ghép kết quả. Một sự kiện có thể nằm trong phần việc của nhiều
người và đang có nhiều mã tạm. Đối chiếu mô tả, ngày và bài liên quan để hợp nhất
các mã đó, rồi điền `gold_cluster_id` chung (`G0001`, `G0002`, …) cho mọi bài cùng
sự kiện. Chỉ chấm chéo 272 bài đã chọn; bước ghép mã áp dụng cho toàn bộ tập.

Bản cuối phải đủ **1.356 `article_id` duy nhất**, mỗi bài có một
`gold_cluster_id`, không còn dòng `CHUA_RO`. Xuất CSV UTF-8 với các cột:
`article_id, gold_cluster_id, annotator_id, note`.

## 2. Phase 7 — chấm trend đã phát hiện (5 người)

Mỗi mẫu là **một sự kiện trong một khoảng ngày**. Hãy kiểm tra xem báo chí có đưa tin tăng rõ về cùng một sự vụ trong khoảng đó không. Bộ mẫu có 160 trend, gồm Top 100 và 15 mẫu ngoài Top 100 mỗi năm từ 2023 đến 2026. Có 32 mẫu được hai người chấm độc lập.

### Cách chấm

1. Sau khi Phase 7 xuất trang chấm, mở `data/interim/phase7_review/reviewers/index.html` và chọn đúng mã. Xem khoảng ngày, cột xanh (số bài) so với đường đỏ (mức nền) và tiêu đề bài báo. Mở bài gốc nếu tiêu đề chưa đủ rõ. Vùng xám là ngày thiếu dữ liệu.
2. Chọn **`1`** nếu các bài cùng một sự vụ và lượng bài tăng rõ trong khoảng đó. Chọn **`0`** nếu có bằng chứng báo nhầm, ví dụ gộp nhiều sự vụ, chỉ là tin định kỳ hoặc không thấy đợt tăng. Chọn **`CHUA_RO`** nếu thiếu bằng chứng. Ghi một câu lý do cho nhãn `0` và `CHUA_RO`.
3. Chấm độc lập, mỗi mẫu một nhãn. Chấm xong bấm **Tải kết quả CSV** và gửi file `P7-*_phase7_reviews.csv` cho N7.

### Phân công

| Mã | Chấm chính | Chấm chéo | Tổng lượt |
|---|---:|---:|---:|
| P7-A | 32 | 7 | 39 |
| P7-B | 32 | 7 | 39 |
| P7-C | 32 | 6 | 38 |
| P7-D | 32 | 6 | 38 |
| P7-E (N7) | 32 | 6 | 38 |
| **Tổng** | **160** | **32** | **192** |

**N7 tổng hợp** 5 CSV theo `trend_id` và vai trò vào bảng mẫu gốc. Giữ hai nhãn độc lập, rồi đối chiếu bất đồng và ghi nhãn đã thống nhất vào `label_final`. Xem lại các mẫu `CHUA_RO`; nếu vẫn thiếu bằng chứng, giữ trạng thái chưa rõ. Chạy `make p7` sau khi hợp nhất để tính Precision@25/50/100 trên các nhóm Top K đủ nhãn.

