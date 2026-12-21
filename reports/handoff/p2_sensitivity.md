# Người 2 · Sensitivity — bàn giao

Cập nhật 22/12/2026: lưới thử mịn hơn quanh giá trị gốc, thêm 7 tham số còn lại của Phase 4–5, có precision theo nhãn Phase 7.

## Đã làm

- **Config mức thử:** `configs/sensitivity.yaml`. Cấu hình gốc trong `trend_detection.yaml` và `timeseries.yaml` giữ nguyên. Danh sách `core` chọn 5 tham số cho bảng và hình chính; các tham số còn lại vào bảng và hình phụ.
- **Script:** `scripts/05b_sensitivity_analysis.py` và module `src/vn_news_trends/evaluation/sensitivity.py`.
  Mỗi mức thử chạy lại toàn bộ Phase 5: Kleinberg, các điều kiện burst, tách episode, nhánh term và cross-branch. Các tham số `timeseries.*` (`p0`, cửa sổ, κ) dựng lại cả baseline Phase 4.
  Bản cũ trong `temporal_stability.py` chỉ lọc lại ngày burst với trạng thái Kleinberg cố định và đếm *event*, không đếm *episode*.
- **Các tham số đã thử (64 mức, mỗi lần đổi một tham số):**

  | Tham số | Gốc | Mức thử |
  | --- | --- | --- |
  | Kleinberg `s` | 2,5 | 1,5 · 2 · 2,25 · 2,75 · 3 · 4 |
  | Lift `k` | 2,5 | 1,5 · 2 · 2,25 · 2,75 · 3 · 4 |
  | Ngưỡng Poisson S = −log10 α | 3 | 2 · 2,5 · 2,75 · 3,25 · 3,5 · 4 · 5 |
  | Số bài tối thiểu | 3 | 2 · 4 · 5 |
  | Prior `p0` | 0,002 | 0,0005 · 0,001 · 0,0015 · 0,003 · 0,004 · 0,008 |
  | Cửa sổ baseline W (ngày) | 14 | 7 · 10 · 21 · 28 |
  | κ | 3 | 1 · 2 · 5 · 10 |
  | Tỉ trọng tối thiểu | 0,75% | 0 · 0,25% · 0,5% · 1% · 1,5% |
  | Số nguồn tối thiểu | 2 | 1 · 3 |
  | Số ngày yên được nối | 1 | 0 · 2 · 3 |
  | Kleinberg γ | 1 | 0,5 · 1,5 · 2 |
  | Sàn λ | 0,05 | 0,01 · 0,1 · 0,2 |

- **Chạy lại:** cần đầu ra p2–p4, sau đó chạy `PYTHONPATH=src python3 scripts/05b_sensitivity_analysis.py --labels data/interim/phase7_labels_160.csv`. Mất khoảng 15 phút.
- **Đầu ra:**
  - `reports/phase_summaries/p5_sensitivity_oat.csv`, đủ cột
  - `reports/phase_summaries/p5_sensitivity_oat.md`
  - `reports/final_report/figures/fig11_sensitivity_oat.png` (5 tham số chính)
  - `reports/final_report/figures/fig12_sensitivity_oat_supplementary.png` (7 tham số còn lại)
  - Catalog event của từng mức ở `data/interim/sensitivity/`
- **Cách khớp episode:** hai episode khớp nhau khi cùng event và khoảng `[onset, end]` giao nhau. Top-K overlap là tỉ lệ episode thuộc Top-K gốc vẫn nằm trong Top-K của mức thử.
- **Nhãn Phase 7:** dùng `phase7_trend_precision_160_merged_final.xlsx`, chuyển sang CSV ở `data/interim/phase7_labels_160.csv`. Lấy `label_primary`: 160 episode, 145 nhãn 1, 15 nhãn 0. Cả 160 episode đều khớp được với bản chạy lại. Nhãn được chuyển sang mức thử qua phép khớp khoảng ngày nêu trên. Các cột: `labeled_precision_pct`, `tp_retained_pct`, `fp_removed_pct` (cùng cách tính với bảng Poisson vs NB2 của người 6) và `P@K_labeled`.

## Kết quả chính (tiếng Việt)

1. **Đầu bảng ổn định.** Với mức thử liền kề giá trị gốc của 5 tham số chính (`s` 2,25/2,75; `k` 2,25/2,75; S 2,75/3,25; `p0` 0,0015/0,003), Top-100 còn giữ 95–99%.
2. **Tổng số trend nhạy với S và `p0`.** Chỉ đổi sang mức liền kề, số episode đã đổi 14–28% (S: 1.226 và 932; `p0`: 1.358 và 778). Vì vậy con số 1.079/1.080 trend phụ thuộc vào ngưỡng, không phải số tuyệt đối.
3. **Chất lượng theo nhãn gần như không đổi** qua cả 64 mức: tỉ lệ nhãn 1 trong các đợt còn giữ là 89,9–93,5%, gốc 90,6% (khoảng tin cậy 85,1–94,2%). P@100 nằm trong 90,5–93,8%.
4. **Siết tham số thì đổi trend sai lấy trend thật.** S ≥ 5 loại 8/15 đợt sai nhưng mất 30% trend thật; số nguồn ≥ 3 loại 5/15 đợt sai nhưng mất 19%.
5. **Các tham số không nhạy:** cửa sổ 7–28 ngày, sàn λ, γ ≤ 1, lift ≤ 2,5, số bài 2–4, tỉ trọng ≤ 0,75% (thừa, khớp ablation của P3).
6. **Giới hạn của nhãn.** Mọi ghi chú có nêu lý do cho nhãn 0 đều nói cụm gộp nhiều sự vụ khác nhau. Như vậy nhãn chủ yếu đo độ thuần của cụm (Phase 3B), và ít nhạy với ngưỡng phát hiện ở Phase 5. Phải ghi rõ điều này, để không ai hiểu "precision không đổi" thành "tham số nào cũng tốt như nhau".

## Lưu ý cho người 1 và người 3

- **Lệch phiên bản nhãn với người 6:** bản nháp của người 6 ghi 159 nhãn (126 nhãn 1, 33 nhãn 0, precision Poisson 79,25%). File `merged_final` có 160 nhãn (145 nhãn 1, 15 nhãn 0, precision 90,6%). P3 dùng `phase7_trend_precision_160_new.csv` (98/100 nhãn ở Top-100). Cả nhóm cần dùng chung một file nhãn trước khi đưa số vào báo cáo.
- **Lệch 1 episode:** chạy lại cấu hình gốc ra 1.080 event episode (988 event), trong khi báo cáo cũ ghi 1.079 (987 event). Bộ lọc routine bây giờ loại 16.769 bài, báo cáo cũ ghi 16.768. Mọi so sánh dưới đây lấy bản chạy lại làm mốc. Ablation của P3 dùng artifact cũ nên ra 1.423 ngày chỉ bị Poisson chặn, còn bản chạy lại ra 1.422; đoạn LaTeX bên dưới không nhắc con số này, mà trỏ sang bảng ablation.
- **Bridge 0 ngày:** ở đây là `max_bridge_gap_days = 0`, nên vẫn nối qua ngày mask. P3 tắt hẳn việc nối, kể cả qua ngày mask, và đo trùng khớp chính xác theo ngày bắt đầu/kết thúc. Vì vậy hai con số Top-100 (92% ở đây, 82% ở P3) khác nhau là đúng.
- **Lỗi nhỏ trong báo cáo cũ.** Ở V.2, công thức `w` viết `1.5λ`. Thực chất đó là `(s−1)λ` với `s = 2.5`, nên `w` thay đổi theo `s`. Đoạn mới bên dưới đã viết lại theo `s`.
- **Câu cần sửa ở V.3:** *"The sensitivity analysis varies the surprise, lift, and minimum share thresholds one at a time while holding the historical state series fixed. It reports agreement of event sets, so it cannot establish which threshold has the highest manual precision."* Câu này không còn đúng. Thay bằng: *"The sensitivity analysis reruns the detector for one changed parameter at a time and compares each catalog with the reference, both by agreement and by the Phase 7 labels."*

---

## (A) V.2 – Daily baselines and state changes

**Thay** câu đầu của đoạn thứ hai (*"For the two-state model, the burst rate is 2.5λ…"*) và công thức `w` bằng đoạn sau. **Thêm** đoạn "Parameter roles" cùng bảng ngay trước câu *"A robust median absolute deviation score…"*.

```latex
For the two-state model, the burst rate is \(s\,\lambda_o(t)\) with \(s=2.5\). Viterbi decoding finds retrospective states. The forward filter uses observed state costs and an entry penalty \(\gamma\log(\max(2,n_t))\) with \(\gamma=1\), where \(n_t\) is the number of valid days seen so far. We rank episodes by the sum of positive log-likelihood advantages over valid days:
\[
 w=\sum_{t\in[t_{\mathrm{start}},t_{\mathrm{end}}],\,M(t)=1}
       \max\bigl(0,\; y_o(t)\log s-(s-1)\lambda_o(t)\bigr).
\]

\textbf{Each threshold controls a different failure mode, and every reference value was tested against nearby alternatives.}
The values were set by hand when the detector was built, so we treat them as choices to be checked rather than as optimal settings. The prior share \(p_0\) fixes the expected count of an event on its first days, when \(\mathcal{W}_o(t)\) is nearly empty and \(\widehat{\lambda}_o(t)\approx N(t)p_0\). With \(p_0=0.002\), a new event needs at least four articles on its first day to reach \(S_o(t)\ge 3\) at the 2023 median volume, and seven at the 2026 median volume. The prior strength \(\kappa\) sets how quickly observed history replaces this prior, and the 14-day window \(W\) sets how much history is used. The surprise cutoff \(S_o(t)\ge 3\) (\(\alpha=10^{-3}\)) limits chance exceedances over the roughly \(7.9\times10^{5}\) event-days. The Kleinberg ratio \(s\) and cost \(\gamma\) set how much excess reporting a day must show to enter the burst state. The lift floor \(k=2.5\) is set equal to \(s\) so that a qualifying day is at least as large as the burst rate, but the two are tested separately. The floors of three articles, a 0.75\% corpus share, and two outlets reject \(0\to1\) and \(0\to2\) changes and single-outlet coverage. Bridging one quiet day joins short interruptions. Table~\ref{tab:params} lists the tested values. Each run changes one value and keeps the others at the reference.

\begin{table}[htbp]
\centering
\caption{Detector parameters, reference values, and one-at-a-time test values}
\label{tab:params}
\small
\begin{tabular}{lll}
\toprule
Parameter & Reference & Tested values \\
\midrule
Kleinberg rate ratio \(s\) & 2.5 & 1.5, 2.0, 2.25, 2.75, 3.0, 4.0 \\
Lift floor \(k\) & 2.5 & 1.5, 2.0, 2.25, 2.75, 3.0, 4.0 \\
Surprise cutoff \(-\log_{10}\alpha\) & 3 & 2, 2.5, 2.75, 3.25, 3.5, 4, 5 \\
Minimum daily articles & 3 & 2, 4, 5 \\
Prior share \(p_0\) & 0.002 & 0.0005, 0.001, 0.0015, 0.003, 0.004, 0.008 \\
\midrule
Baseline window \(W\) (days) & 14 & 7, 10, 21, 28 \\
Prior strength \(\kappa\) & 3 & 1, 2, 5, 10 \\
Corpus-share floor & 0.75\% & 0, 0.25\%, 0.5\%, 1\%, 1.5\% \\
Minimum outlets & 2 & 1, 3 \\
Bridged quiet days & 1 & 0, 2, 3 \\
Kleinberg cost \(\gamma\) & 1 & 0.5, 1.5, 2 \\
Floor \(\lambda_{\min}\) on the expected count & 0.05 & 0.01, 0.1, 0.2 \\
\bottomrule
\end{tabular}
\end{table}
```

## (B) VI.5 – Quarterly coverage, sensitivity, and detection timing

**Thay** đoạn đầu (*"The highest-ranked events are fairly stable…"*) bằng phần sau. Hai đoạn về theo quý và timing phía sau giữ nguyên. Bảng ablation của P3 đặt ngay sau phần này.

```latex
\textbf{The surprise cutoff and the prior share set the catalog size, while the highest-ranked episodes change little at the neighbouring tested values.}
Each setting in Table~\ref{tab:params} was rerun through Kleinberg decoding, episode segmentation, ranking, and cross-branch linking. The settings for \(p_0\), \(\kappa\), and \(W\) also rebuilt the baselines. The reference rerun gives 1{,}080 event episodes; the frozen catalog has 1{,}079 because the current routine filter removes one more article. Two episodes match when they belong to the same event and their intervals overlap. Table~\ref{tab:sensitivity} and Figure~\ref{fig:sensitivity} report the five main parameters; Table~\ref{tab:sens-extra} and Figure~\ref{fig:sens-extra} report the rest.

The catalog size depends on the surprise cutoff and the prior share. Moving to the neighbouring tested value changes the number of episodes by 13--28\% (1{,}226 and 932 episodes for \(S\ge2.75\) and \(S\ge3.25\); 1{,}358 and 778 for \(p_0=0.0015\) and \(0.003\)), while Top-100 overlap stays between 95\% and 99\%. At the ends of the tested range, \(S\ge2\) and \(p_0=0.0005\) keep every reference episode and add 649 and 914 episodes, whereas \(S\ge5\) and \(p_0=0.008\) keep only 41.0\% and 31.7\% of them. The two parameters act together because \(p_0\) fixes the baseline of a new event, and the Poisson cutoff then decides how many first-day articles are surprising. The reported count of 1{,}079 episodes is therefore a consequence of these two settings rather than an absolute number of trends.

The Kleinberg ratio behaves asymmetrically. With \(s\le2.25\), the daily advantage \(y\log s-(s-1)\lambda\) is smaller, fewer days enter the burst state, and the catalog shrinks to between 669 and 1{,}065 episodes. With \(s\) between 2.75 and 4, nearly the same 1{,}082--1{,}083 episodes are found, but \(w\) is reweighted and Top-100 overlap falls to between 93\% and 98\%. A lift floor at or below 2.5 changes almost nothing. A floor of 3.0 or 4.0 removes days from events that already have a high baseline, which lowers their weight and drops Top-25 overlap to 88\% and 80\%. Minimum daily articles of 2 to 4 give an identical event catalog, and 5 removes 35 episodes outside the Top 100.

Among the remaining parameters, the baseline window (7--28 days), the floor on \(\lambda\), and share floors up to 0.75\% leave the catalog almost or exactly unchanged. In this corpus the share floor and the surprise rule already imply at least three articles, which agrees with the gate ablation below. A stricter cost \(\gamma\) of 1.5 or 2 removes weak episodes (889 and 645 remain) without changing the Top 100. Requiring three outlets removes 22\% of the episodes, and the prior strength \(\kappa\) and the bridging rule mainly move episodes in and out of the Top 25 (76\%--92\% overlap at the extreme values).

Detection timing is less sensitive than catalog size. The share of episodes whose forward filter qualifies strictly before the retrospective peak ranges from 7.4\% to 15.5\% over all settings and from 8.9\% to 10.5\% at the neighbouring values of the five main parameters. Every episode has a forward-filter qualification day. Matched episodes move their onset by at most 0.25 days on average, and at most 5.3\% change their peak day. Cross-branch corroboration of the Top 100 stays between 91\% and 98\%.

\begin{table}[htbp]
\centering
\caption{One-at-a-time sensitivity of the event detector, five main parameters (reference in bold). Retained: share of reference episodes matched anywhere in the variant catalog. Top-\(K\): share of the reference Top \(K\) found in the variant Top \(K\). Early: forward filter qualifies before the peak. Corr.: Top 100 corroborated by the term branch.}
\label{tab:sensitivity}
\small
\begin{tabular}{lrrrrrr}
\toprule
Setting & Episodes & Retained (\%) & Top-25 & Top-100 & Early (\%) & Corr. (\%) \\
\midrule
\textbf{Reference} & \textbf{1,080} & \textbf{100.0} & \textbf{100} & \textbf{100} & \textbf{9.4} & \textbf{96} \\
\(s=1.5\) & 669 & 61.9 & 92 & 95 & 15.2 & 96 \\
\(s=2\) & 1,018 & 94.3 & 96 & 97 & 10.0 & 97 \\
\(s=2.25\) & 1,065 & 98.6 & 100 & 97 & 9.6 & 97 \\
\(s=2.75\) & 1,082 & 100.0 & 100 & 98 & 9.4 & 97 \\
\(s=3\) & 1,083 & 100.0 & 100 & 97 & 9.4 & 98 \\
\(s=4\) & 1,083 & 100.0 & 96 & 93 & 9.4 & 98 \\
\(k\le 2.25\) & 1,081 & 100.0 & 100 & 99 & 9.4 & 97 \\
\(k=2.75\) & 1,078 & 99.8 & 96 & 98 & 9.4 & 96 \\
\(k=3\) & 1,074 & 99.4 & 88 & 96 & 9.1 & 95 \\
\(k=4\) & 1,037 & 95.7 & 80 & 81 & 7.4 & 94 \\
\(S\ge 2\) & 1,723 & 100.0 & 92 & 90 & 10.9 & 98 \\
\(S\ge 2.5\) & 1,446 & 100.0 & 92 & 96 & 9.4 & 98 \\
\(S\ge 2.75\) & 1,226 & 100.0 & 96 & 99 & 10.1 & 97 \\
\(S\ge 3.25\) & 932 & 86.2 & 96 & 98 & 9.4 & 97 \\
\(S\ge 3.5\) & 821 & 75.8 & 92 & 93 & 9.5 & 97 \\
\(S\ge 4\) & 664 & 61.2 & 84 & 85 & 8.6 & 95 \\
\(S\ge 5\) & 446 & 41.0 & 80 & 76 & 7.6 & 91 \\
\(y\ge 2\) or \(y\ge 4\) & 1,080 & 100.0 & 100 & 100 & 9.4 & 96 \\
\(y\ge 5\) & 1,045 & 96.8 & 100 & 100 & 9.6 & 96 \\
\(p_0=0.0005\) & 1,992 & 100.0 & 88 & 92 & 8.4 & 97 \\
\(p_0=0.001\) & 1,663 & 100.0 & 92 & 94 & 8.2 & 97 \\
\(p_0=0.0015\) & 1,358 & 100.0 & 96 & 98 & 8.9 & 97 \\
\(p_0=0.003\) & 778 & 71.9 & 92 & 95 & 10.5 & 96 \\
\(p_0=0.004\) & 629 & 58.1 & 88 & 89 & 11.0 & 96 \\
\(p_0=0.008\) & 343 & 31.7 & 84 & 76 & 10.8 & 91 \\
\bottomrule
\end{tabular}
\end{table}

\begin{figure}[htbp]
\centering
\includegraphics[width=\textwidth]{fig11_sensitivity_oat.png}
\caption{One-at-a-time sensitivity of the five main parameters. Rows show the number of event episodes, Top-\(K\) overlap with the reference catalog, and the share of episodes detected by the forward filter before their peak. The dashed line marks the reference value.}
\label{fig:sensitivity}
\end{figure}

\begin{table}[htbp]
\centering
\caption{Sensitivity of the remaining parameters (reference in bold). Columns as in Tables~\ref{tab:sensitivity} and~\ref{tab:sens-labels}. Share floors of 0\%, 0.25\%, and 0.5\% and \(\lambda_{\min}\) of 0.01, 0.1, and 0.2 give the reference catalog exactly.}
\label{tab:sens-extra}
\small
\begin{tabular}{lrrrrrrr}
\toprule
Setting & Episodes & Top-25 & Top-100 & Early (\%) & Pos. (\%) & TP ret. (\%) & FP rem. (\%) \\
\midrule
\textbf{Reference} & \textbf{1,080} & \textbf{100} & \textbf{100} & \textbf{9.4} & \textbf{90.6} & \textbf{100.0} & \textbf{0.0} \\
\(W=7\) days & 1,076 & 92 & 95 & 9.8 & 91.2 & 100.0 & 6.7 \\
\(W=10\) days & 1,075 & 100 & 98 & 9.7 & 90.6 & 100.0 & 0.0 \\
\(W=21\) days & 1,078 & 100 & 99 & 9.5 & 90.6 & 100.0 & 0.0 \\
\(W=28\) days & 1,077 & 100 & 99 & 9.5 & 90.6 & 100.0 & 0.0 \\
\(\kappa=1\) & 1,010 & 92 & 87 & 7.7 & 91.6 & 97.2 & 13.3 \\
\(\kappa=2\) & 1,037 & 92 & 92 & 8.4 & 91.1 & 98.6 & 6.7 \\
\(\kappa=5\) & 1,122 & 88 & 93 & 10.8 & 90.6 & 100.0 & 0.0 \\
\(\kappa=10\) & 1,201 & 76 & 84 & 12.4 & 90.6 & 99.3 & 0.0 \\
Share \(\ge 1\%\) & 1,037 & 100 & 99 & 9.4 & 90.5 & 98.6 & 0.0 \\
Share \(\ge 1.5\%\) & 773 & 96 & 88 & 10.1 & 90.0 & 93.1 & 0.0 \\
Outlets \(\ge 1\) & 1,194 & 100 & 97 & 9.3 & 90.6 & 100.0 & 0.0 \\
Outlets \(\ge 3\) & 838 & 92 & 91 & 10.4 & 92.1 & 80.7 & 33.3 \\
Bridge 0 days & 1,104 & 88 & 92 & 8.1 & 90.6 & 100.0 & 0.0 \\
Bridge 2 days & 1,044 & 88 & 91 & 11.4 & 90.6 & 100.0 & 0.0 \\
Bridge 3 days & 1,023 & 76 & 92 & 12.4 & 90.6 & 100.0 & 0.0 \\
\(\gamma=0.5\) & 1,083 & 100 & 100 & 9.4 & 90.6 & 100.0 & 0.0 \\
\(\gamma=1.5\) & 889 & 100 & 100 & 11.5 & 90.6 & 86.2 & 13.3 \\
\(\gamma=2\) & 645 & 100 & 100 & 15.5 & 90.5 & 79.3 & 20.0 \\
\bottomrule
\end{tabular}
\end{table}

\begin{figure}[htbp]
\centering
\includegraphics[width=\textwidth]{fig12_sensitivity_oat_supplementary.png}
\caption{One-at-a-time sensitivity of the remaining parameters, in the same layout as Figure~\ref{fig:sensitivity}.}
\label{fig:sens-extra}
\end{figure}
```

## (C) VI.5 – Precision theo nhãn Phase 7

**Thêm** đoạn và bảng sau ngay sau Figure `fig:sens-extra` ở trên.

```latex
\textbf{Within the labeled sample, no tested setting clearly improves precision over the reference.}
The 160 reviewed episodes (145 valid and 15 invalid by the primary label) were carried to each setting by the same interval matching. The positive rate among the labeled episodes that a setting retains ranges from 89.9\% to 93.5\% over all 64 settings, compared with 90.6\% for the reference (95\% Wilson interval 85.1\%--94.2\%). Because the sample mixes ranked and year-stratified items, this rate is descriptive and is not catalog-wide precision. Precision@100, computed over the labeled episodes in each setting's Top 100, stays between 90.5\% and 93.8\%. Stricter settings exchange valid trends for invalid ones: \(S\ge5\) removes 8 of the 15 invalid episodes but loses 30.3\% of the valid ones, and requiring three outlets removes 5 invalid episodes but loses 19.3\% of the valid ones. Looser settings keep every labeled episode and add up to 914 unreviewed episodes, whose precision is not measured. Only 15 episodes are invalid, so a single episode changes the false-positive removal rate by 6.7 percentage points.

The flat precision also reflects what the labels measure. Every negative judgment that states a reason describes a cluster that combines articles about different incidents, such as exam answers from several provinces or several finals on one day of a sports event. No episode was rejected for lacking a rise in coverage. The Phase 7 labels therefore mainly measure the coherence of the event clusters from Section~\ref{sec:clustering}, which the detection thresholds do not change. The labels support the conclusion that the reference values are not worse than nearby alternatives, but they cannot rank the alternatives.

\begin{table}[htbp]
\centering
\caption{Phase 7 labels carried to each setting of the five main parameters (160 labeled reference episodes: 145 valid, 15 invalid). Kept: labeled episodes still detected. Pos.: share of kept labeled episodes that are valid (descriptive, not catalog precision). TP ret.: valid episodes kept. FP rem.: invalid episodes removed. P@100: precision over labeled episodes in the setting's Top 100, with their number in parentheses.}
\label{tab:sens-labels}
\small
\begin{tabular}{lrrrrr}
\toprule
Setting & Kept & Pos. (\%) & TP ret. (\%) & FP rem. (\%) & P@100 (\%) \\
\midrule
\textbf{Reference} & 160 & 90.6 & 100.0 & 0.0 & 92.0 (100) \\
\(s=1.5\) & 129 & 90.7 & 80.7 & 20.0 & 91.6 (95) \\
\(s=2\) & 151 & 90.7 & 94.5 & 6.7 & 91.8 (97) \\
\(s=2.25\) & 157 & 90.5 & 97.9 & 0.0 & 91.8 (97) \\
\(s=2.75\) & 160 & 90.6 & 100.0 & 0.0 & 91.8 (98) \\
\(s=3\) & 160 & 90.6 & 100.0 & 0.0 & 92.8 (97) \\
\(s=4\) & 160 & 90.6 & 100.0 & 0.0 & 92.5 (93) \\
\(k\le 2.25\) & 160 & 90.6 & 100.0 & 0.0 & 91.9 (99) \\
\(k=2.75\) & 159 & 91.2 & 100.0 & 6.7 & 92.9 (98) \\
\(k=3\) & 159 & 91.2 & 100.0 & 6.7 & 92.7 (96) \\
\(k=4\) & 151 & 90.7 & 94.5 & 6.7 & 93.8 (81) \\
\(S\ge 2\) & 160 & 90.6 & 100.0 & 0.0 & 91.1 (90) \\
\(S\ge 2.5\) & 160 & 90.6 & 100.0 & 0.0 & 91.7 (96) \\
\(S\ge 2.75\) & 160 & 90.6 & 100.0 & 0.0 & 91.9 (99) \\
\(S\ge 3.25\) & 148 & 89.9 & 91.7 & 0.0 & 92.9 (98) \\
\(S\ge 3.5\) & 144 & 90.3 & 89.7 & 6.7 & 93.5 (93) \\
\(S\ge 4\) & 130 & 90.0 & 80.7 & 13.3 & 92.9 (85) \\
\(S\ge 5\) & 108 & 93.5 & 69.7 & 53.3 & 92.1 (76) \\
\(y\ge 5\) & 153 & 90.2 & 95.2 & 0.0 & 92.0 (100) \\
\(p_0=0.0005\) & 160 & 90.6 & 100.0 & 0.0 & 91.3 (92) \\
\(p_0=0.001\) & 160 & 90.6 & 100.0 & 0.0 & 91.5 (94) \\
\(p_0=0.0015\) & 160 & 90.6 & 100.0 & 0.0 & 91.8 (98) \\
\(p_0=0.003\) & 140 & 90.0 & 86.9 & 6.7 & 92.6 (95) \\
\(p_0=0.004\) & 129 & 89.9 & 80.0 & 13.3 & 93.3 (89) \\
\(p_0=0.008\) & 103 & 92.2 & 65.5 & 46.7 & 92.1 (76) \\
\bottomrule
\end{tabular}
\end{table}
```

Ghi chú:
- `\ref{sec:clustering}` cần trỏ tới mục VI.2 (Event clustering audit). Nếu mục đó chưa có `\label`, thêm `\label{sec:clustering}` ngay sau `\subsection{Event clustering audit}`.
- Các dòng `k = 1,5`, `k = 2` giống hệt `k = 2,25`, nên gộp thành `k ≤ 2.25`. Số liệu đầy đủ nằm trong `p5_sensitivity_oat.csv`.
