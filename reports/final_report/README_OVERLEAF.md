# Hướng dẫn Upload & Biên dịch Báo cáo trên Overleaf (`IT4142E` — Group 02)

Thư mục này chứa toàn bộ mã nguồn LaTeX hoàn chỉnh của báo cáo cuối kỳ môn **IT4142E — Introduction to Data Science** (Giảng viên hướng dẫn: **TS. Nguyễn Đức Anh**).

## 1. Cách đưa lên Overleaf nhanh nhất (1 cú click)
1. Truy cập [Overleaf](https://www.overleaf.com/) $\rightarrow$ bấm **New Project** $\rightarrow$ chọn **Upload Project**.
2. Chọn file nén **`HUST_IT4142E_Group02_Overleaf_Report.zip`** trong thư mục này.
3. Overleaf sẽ tự động nhận `main.tex` làm file chính và biên dịch ngay với trình biên dịch mặc định **`pdfLaTeX`** (cũng tương thích hoàn toàn với `XeLaTeX` và `LuaLaTeX` nhờ gói `iftex` + bảng mã tiếng Việt `T5` `\vn{...}`).

## 2. Cấu trúc file trong gói Overleaf
- `main.tex`: Toàn bộ nội dung báo cáo viết bằng tiếng Anh theo đúng cấu trúc **Top-Down 7 chương** trên bảng của thầy Nguyễn Đức Anh + trang bìa logo HUST + bảng **List of Contributions** cho 9 thành viên + danh mục tài liệu tham khảo tự chứa (`thebibliography`).
- `references.bib`: File BibTeX chuẩn của 12 tài liệu tham khảo học thuật và bộ dữ liệu.
- `figures/hust_logo.png`: Logo Trường Đại học Bách khoa Hà Nội (HUST) trên trang bìa (có thể thay thế bằng file ảnh logo HUST khác cùng tên `hust_logo.png` nếu muốn).
- `figures/fig01_*.png` $\dots$ `figures/fig10_*.png`: 10 biểu đồ thực nghiệm chất lượng cao (300 DPI).

## 3. Những chỗ nhóm cần điền trước khi xuất PDF nộp bài
1. **Danh sách 9 thành viên (Họ tên & MSSV):**
   - Mở `main.tex`, tìm hai bảng:
     - **Trang bìa** (khoảng dòng `140–148`): thay `\vn{[Họ và Tên Thành viên 01]}` và `\texttt{[202XXXXX]}` bằng họ tên tiếng Việt có dấu (giữ bên trong `\vn{...}`) và MSSV thật của 9 bạn.
     - **Mục `List of Contributions`** ở cuối báo cáo (khoảng dòng `770–778`): điền tương ứng Họ tên, MSSV và điều chỉnh tỷ lệ `%` đóng góp nếu nhóm muốn.
2. **(Tùy chọn) Điền điểm Human Precision@K sau khi nhóm chấm xong 160 dòng trên Google Sheet:**
   - Sau khi 5 thành viên điền xong cột `is_genuine_trend` trên Google Sheet 160 mẫu và chạy lệnh chấm điểm, bạn chỉ cần cập nhật con số `Precision@25`, `Precision@50`, `Precision@100` và `Cohen's kappa` vào dòng cuối của **Table 6 (`tab:sensitivity_audit`)** và đoạn cuối mục **Section 6.6**.
