# Mathematical Specification: Unsupervised Trend Definition

Tài liệu khóa định nghĩa toán học duy nhất cho toàn dự án (đồng bộ với `configs/trend_detection.yaml`).

1. **Chuỗi thời gian đều & Mask $M(t)$:**
   - $y_e(t) = \text{count}(e, t)$ nếu $M(t) = 1$ (điền `0` nếu không có bài); $y_e(t) = \text{NaN}$ nếu $M(t) = 0$ (gián đoạn crawl hoặc ngày thu thập dở dang).
2. **Chuẩn hóa xuyên năm:** $p_e(t) = y_e(t) / N(t)$.
3. **Đường nền kỳ vọng nhân quả (Causal Empirical Bayes Baseline):**
   - Cửa sổ quá khứ hợp lệ $\mathcal{W}(t) = \{\tau \in [t-14, t-1] \mid M(\tau)=1\}$:
   $$\hat{p}_e(t) = \frac{\sum_{\tau \in \mathcal{W}_e(t)} y_e(\tau) + \kappa \cdot p_0(t)\cdot \bar{N}_{\mathcal{W}(t)}}{\sum_{\tau \in \mathcal{W}_e(t)} N(\tau) + \kappa \cdot \bar{N}_{\mathcal{W}(t)}}, \qquad \hat{\lambda}_e(t) = N(t)\cdot \hat{p}_e(t)$$
4. **3 Bộ Phát hiện Đột biến Không giám sát:**
   - **Poisson Surprise** (Fung et al., VLDB 2005; Neill, IJF 2009): $S_{\text{Pois}}(e,t) = -\log_{10}\mathbb{P}(Y \ge y_e(t) \mid Y\sim\text{Poisson}(\hat{\lambda}_e(t)))$.
   - **Kleinberg 2-State Automaton** (Kleinberg, DMKD 2003): trạng thái $q_t \in \{q_0, q_1\}$ với $\lambda_{q_1}(t) = s\cdot\hat{\lambda}_e(t)$, chi phí chuyển $\tau(q_0\to q_1)=\gamma\ln L$.
   - **Causal Robust MAD Z-Score** (Leys et al., JESP 2013): $Z_{\text{rob}}(e,t)$ trên $\ln(p_e(\tau)+\epsilon)$ với hệ số $1.4826$.
5. **Điều kiện ngày bùng phát & Trend Episode:**
   - $S_{\text{Pois}}(e,t) \ge 3.0$ ($\alpha=10^{-3}$) **VÀ** $q_t^* = q_1$ **VÀ** $\text{Lift}_e(t) \ge 2.5$ **VÀ** $y_e(t) \ge 3$ (và $\ge 2$ nguồn báo tích lũy cho cấp Sự kiện).
   - Gom các ngày burst liên tiếp (cầu nối tối đa 1 ngày) thành `[onset_date, peak_date, end_date]`, xếp hạng theo trọng số Kleinberg $W_{\text{trend}}$.
