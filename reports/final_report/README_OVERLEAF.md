# Báo cáo cuối kỳ IT4142E, Group 02

Mở [bộ ZIP](HUST_IT4142E_Group02_Overleaf_Report.zip) trên Overleaf bằng **New Project → Upload Project**. File chính là [main.tex](main.tex), dùng khổ A4, cỡ chữ 12 pt và trang bìa của mẫu nhóm cung cấp. Tài liệu tham khảo nằm trong [references.bib](references.bib).

Nếu cập nhật project Overleaf sẵn có, thay `main.tex`, `references.bib` và các hình cùng tên trong thư mục `figures/`. Nếu project đã có `figures/soict_logo.png`, hãy giữ file đó để dùng ở đầu trang. Bộ ZIP có sẵn hình HUST dùng thay thế khi thiếu logo SoICT.

Số liệu đến Phase 7 đã đối chiếu với lần chạy commit `db830b9`. Bảng **Phase 7 human validation** ở mục **VI.6** (nhãn LaTeX `tab:p7human`) để trống kết quả Precision@25/50/100, khoảng tin cậy 95% và Cohen's kappa. Sau khi tổng hợp nhãn theo [hướng dẫn chấm](../../docs/annotation_guidelines.md), chạy `make p7`, rồi điền bảng và cập nhật đoạn trạng thái ngay phía trên. Số liệu nằm ở trường `pillar_2_human_precision_at_k` trong bản tổng hợp Phase 7.
