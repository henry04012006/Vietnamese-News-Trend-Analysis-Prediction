# Git handoff — Phần Người 3

## Đợt XLSX hiện hành

Checkout hiện có Git: `ablation/person3`, HEAD `4c79af9`, ban đầu sạch. Chỉ fetch hai remote refs liên quan; không stage, commit, push hay đổi branch. Các file lịch sử ở bảng dưới đã có trong HEAD; không cần stage lại chỉ vì có tên trong bảng. Ba ngoại lệ ở `.gitignore` tiếp tục chỉ cho ba CSV tổng hợp hiện có; không thêm ngoại lệ cho XLSX, evidence hay runs. Bảng số liệu cập nhật nằm trong Markdown thay vì thêm file CSV riêng vào Git.

Dùng Windows CMD tại root project:

```bat
git add -- pyproject.toml configs/ablation.yaml configs/timeseries.yaml ^
 scripts/ablation_annotations.py scripts/ablation_evaluate.py scripts/analyze_ablation.py scripts/run_ablation.py ^
 tests/test_ablation.py tests/test_ablation_annotations.py tests/test_ablation_followup.py ^
 docs/ablation_input_audit.md docs/ablation_plan.md docs/ablation_results.md docs/ablation_report_en.md ^
 docs/experiment_status.md docs/ablation_handoffs.md docs/ablation_git_handoff.md
```

Không đưa `D:\person3-ablation`, bất kỳ outputs nhãn/episode/evidence, dữ liệu, `.venv`, cache, tài liệu bài báo `.tex` hay tệp báo cáo chung lên Git. Không dùng `git add .`.

## Lịch sử: allowlist của đợt ZIP (không phải danh sách thay đổi hiện tại)

Workspace là ZIP: `git status --short` báo không có repository. Không xác minh được diff với upstream; trạng thái dưới đây dựa trên các file phần Người 3 đã tạo/chỉnh trong hai đợt. Không clone, init, stage, commit hay push tại đây. Đường dẫn bên dưới tính từ root project.

| Đường dẫn | Trạng thái | Lý do đưa lên Git |
|---|---|---|
| `.gitignore` | Sửa | Bỏ qua run/log cục bộ; chỉ mở đúng ba CSV tổng hợp |
| `configs/ablation.yaml` | Mới từ đợt đầu | Biến thể và cutoffs preregistered |
| `configs/ablation_reference.json` | Mới | Mốc config và SHA của snapshot gốc, không chứa dữ liệu hay đường dẫn máy |
| `configs/ablation_experiment.example.yaml` | Mới | Mẫu schema nhận bàn giao Người 2, không phải kết quả sensitivity |
| `scripts/run_ablation.py` | Mới từ đợt đầu, đã sửa | Runner, cache/provenance, tái dựng Phase 4 khi cần |
| `scripts/ablation_config.py` | Mới | Resolve và validate tham số nghiêm ngặt |
| `scripts/ablation_evaluate.py` | Mới từ đợt đầu, đã sửa | Đánh giá nhãn độc lập, không ghi đè run cũ khi chấm lại |
| `scripts/analyze_ablation.py` | Mới | Phân tích nguyên nhân từ artifact, không gọi detector |
| `scripts/audit_ablation_inputs.py` | Mới từ đợt đầu | Audit schema/coverage đầu vào cục bộ |
| `src/vn_news_trends/trends/definition.py` | Sửa từ đợt đầu | Bỏ đúng một gate, mặc định giữ logic gốc |
| `src/vn_news_trends/trends/catalog_builder.py` | Sửa từ đợt đầu | Truyền tùy chọn chỉ cho event branch |
| `src/vn_news_trends/trends/episode_segmenter.py` | Sửa từ đợt đầu | Tắt cả nối ngày mask khi được yêu cầu |
| `tests/test_ablation.py` | Mới từ đợt đầu | Gate, coverage, count, và gap |
| `tests/test_ablation_followup.py` | Mới | Alpha, precedence, cache, Phase 4 và đối chiếu split/merge/hạng |
| `docs/ablation_input_audit.md` | Mới từ đợt đầu | Schema và kết luận audit, không chứa hàng dữ liệu |
| `docs/ablation_plan.md` | Mới từ đợt đầu | Thiết kế và matching |
| `docs/ablation_results.md` | Mới từ đợt đầu, đã sửa | Kết quả gốc và phân tích nguyên nhân |
| `docs/ablation_report_en.md` | Mới từ đợt đầu, đã sửa | Nội dung thêm vào V.3/VI.5; báo cáo chung không sửa |
| `docs/experiment_status.md` | Mới từ đợt đầu, đã sửa | Tiến độ, config contract và lệnh |
| `docs/ablation_handoffs.md` | Mới từ đợt đầu | Tình trạng đầu ra Người 2/5/6 |
| `docs/ablation_git_handoff.md` | Mới | Allowlist và thao tác bàn giao |
| `docs/ablation_tables/person3_final_gate_counts.csv` | Mới | Bảng gate tổng hợp từ `gate_diagnostics.csv`, không ID/ngày riêng lẻ/nhãn |
| `docs/ablation_tables/person3_final_transition_counts.csv` | Mới | Đếm nhóm chuyển tiếp, từ `transition_counts.csv` |
| `docs/ablation_tables/person3_final_topk100_counts.csv` | Mới | Số đếm phân loại Top-100 cấp event/episode, lọc `k=100` từ `topk_change_counts.csv` |

**Không stage** `data/`, bản nhãn, review batch/mapping, bài báo, bảng chi tiết có event/date, Parquet, embedding, bất kỳ `results/ablation/`, manifest local có đường dẫn máy, `.venv/`, `build/`, cache, `ablation-*.log` hoặc thông tin đăng nhập. Không có hình bổ sung cần stage. Giữ artifact cục bộ; để tái tạo, dùng runner mới với snapshot gốc và không override, rồi chạy `analyze_ablation.py` trên run hoàn chỉnh theo `experiment_status.md`. Có thể dùng `person3-final` nếu đã có đủ artifact được xác minh. Ba CSV trên xuất bằng cách chép hai bảng tổng hợp tương ứng và lọc `k=100` ở bảng hạng; không mở theo dõi CSV hoặc Parquet toàn repo.

Trong **checkout có Git**, kiểm tra ba ngoại lệ bằng `git check-ignore --no-index -v` nếu cần, rồi chạy lệnh Windows CMD sau từ root; không dùng `git add .`:

```bat
git add -- .gitignore configs/ablation.yaml configs/ablation_reference.json configs/ablation_experiment.example.yaml ^
 scripts/run_ablation.py scripts/ablation_config.py scripts/ablation_evaluate.py scripts/analyze_ablation.py scripts/audit_ablation_inputs.py ^
 src/vn_news_trends/trends/definition.py src/vn_news_trends/trends/catalog_builder.py src/vn_news_trends/trends/episode_segmenter.py ^
 tests/test_ablation.py tests/test_ablation_followup.py ^
 docs/ablation_input_audit.md docs/ablation_plan.md docs/ablation_results.md docs/ablation_report_en.md ^
 docs/experiment_status.md docs/ablation_handoffs.md docs/ablation_git_handoff.md ^
 docs/ablation_tables/person3_final_gate_counts.csv docs/ablation_tables/person3_final_transition_counts.csv docs/ablation_tables/person3_final_topk100_counts.csv
```