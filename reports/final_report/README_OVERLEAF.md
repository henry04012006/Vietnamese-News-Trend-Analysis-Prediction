# Biên dịch Vietnamese News Burst Detection trên Overleaf

## Tệp cần tải

Mở thư mục chứa bản báo cáo hiện tại trên nhánh main. Tải [main.tex](main.tex) và [references.bib](references.bib) vào thư mục gốc của dự án Overleaf. Tạo thư mục [figures/](figures/) cùng cấp với hai tệp này rồi tải các hình sau vào đó.

| Tệp trong figures/ | Nội dung |
| --- | --- |
| [hust_logo.png](figures/hust_logo.png) | Logo trên bìa và logo dự phòng ở đầu trang |
| [fig03_corpus_trajectory_and_powerlaw.png](figures/fig03_corpus_trajectory_and_powerlaw.png) | Độ phủ và quy mô cụm |
| [fig04_canonical_timeseries_baseline.png](figures/fig04_canonical_timeseries_baseline.png) | Số bài theo ngày và đường nền |
| [fig06_burst_episode_anatomy.png](figures/fig06_burst_episode_anatomy.png) | Hai ví dụ đợt bùng phát |
| [fig07_lifecycle_archetype_centroids.png](figures/fig07_lifecycle_archetype_centroids.png) | Bốn dạng vòng đời |
| [fig11_sensitivity_current.png](figures/fig11_sensitivity_current.png) | Kết quả sensitivity |
| [fig13_negbin_tradeoff.png](figures/fig13_negbin_tradeoff.png) | So sánh Poisson và NB2 |
| [fig15_ablation_episode_counts.pdf](figures/fig15_ablation_episode_counts.pdf) | Kết quả ablation |
| [fig16_quarterly_coverage.pdf](figures/fig16_quarterly_coverage.pdf) | Số đợt và độ phủ theo quý |

Nếu dự án Overleaf của nhóm đã có **figures/soict_logo.png**, có thể giữ tệp đó để dùng ở đầu trang. Hai tệp PDF trong bảng là biểu đồ được LaTeX chèn vào báo cáo.

## Các bước trên Overleaf

1. Mở dự án của nhóm hoặc chọn **New Project → Blank Project**. Tại thư mục gốc, nhấn **Upload** để tải main.tex và references.bib. Nếu dự án đã có các tệp cùng tên, xác nhận thay bằng bản hiện tại. [Hướng dẫn tải tệp](https://docs.overleaf.com/managing-projects-and-files/adding-files-to-a-project/uploading-files-to-a-project)
2. Vào **figures/** rồi tải các hình trong bảng, giữ đúng tên và phần mở rộng. Với dự án trống, dùng nút **New folder** để tạo thư mục này trước. [Hướng dẫn tải hình](https://docs.overleaf.com/writing-and-editing/inserting-images/uploading-images)
3. Mở biểu tượng bánh răng **Settings**, vào **Compiler**, chọn **Main document → main.tex** và **Compiler → pdfLaTeX**. [Chọn tệp chính](https://docs.overleaf.com/getting-started/recompiling-your-project/the-main-document) · [Chọn trình biên dịch](https://docs.overleaf.com/getting-started/recompiling-your-project/selecting-a-tex-live-version-and-latex-compiler)
4. Bấm **Recompile**. Kiểm tra trang bìa, mục lục, hình sensitivity và NB2, bảng VI.6 và tài liệu tham khảo. Bảng VI.6 có Precision@25/50/100 lần lượt là 92%, 94% và 92%. Sau khi kiểm tra, bấm **Download PDF** để lấy bản báo cáo.

Bộ tệp trong bảng đã được biên dịch thử độc lập ở local bằng Tectonic. Các bảng kết quả đã nằm sẵn trong main.tex.
