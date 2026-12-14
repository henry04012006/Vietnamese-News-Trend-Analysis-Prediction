# Hướng dẫn Gán nhãn Kiểm chứng Thủ công (Evaluation Only)

> **Nguyên tắc bắt buộc:** Cả hai tập gán nhãn dưới đây CHỈ dùng để đánh giá khách quan (Evaluation), TUYỆT ĐỐI không dùng để huấn luyện mô hình hay quay lại chỉnh ngưỡng bộ phát hiện Trend.

## 1. Tập 1.356 bài báo — Đánh giá Phân cụm Sự kiện (Phase 3 Nhánh B)
- **Dữ liệu:** 663 bài ngày `10/03/2026` + 693 bài ngày `15/06/2026`.
- **Quy tắc gán `gold_cluster_id`:**
  - Chỉ gộp chung mã khi 2 bài nói về **cùng một sự vụ cụ thể** (cùng thời điểm, nhân vật/địa điểm, diễn biến).
  - Cùng chủ đề nhưng khác sự vụ (ví dụ 2 vụ tai nạn khác tỉnh, 2 trận đấu khác nhau) → **tách mã riêng**.
  - Bài đơn lẻ không chung sự vụ với bài nào → giữ mã riêng.
- **Gán chéo 20% (~270 bài):** Tối thiểu 2 thành viên gán độc lập để tính Cohen's / Fleiss' Kappa (IAA), họp phân xử bất đồng trước khi chốt Ground Truth Dev/Test.

## 2. Tập ~120–160 Trend — Đánh giá Precision@K (Phase 7)
- **Dữ liệu:** Top-25, Top-50, Top-100 từ `trend_catalog.parquet` + mẫu phân tầng 15 trend/năm (2023–2026).
- **Quy tắc chấm nhị phân (`is_real_trend` $\in \{0, 1\}$):**
  - `1` (Trend thật): Các bài báo thực sự xoay quanh một sự kiện/chủ đề nóng được báo chí đồng loạt đưa tin dồn dập trong khoảng `[onset_date, end_date]`.
  - `0` (Báo động giả): Tin định kỳ còn sót (giá vàng, lịch chiếu, thời tiết) hoặc cụm gộp nhầm nhiều tin rời rạc tạo đỉnh giả.
- Mỗi mẫu có 2 người chấm độc lập (~15–20 phút/thành viên).
