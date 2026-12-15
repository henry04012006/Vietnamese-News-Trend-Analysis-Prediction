"""Phase 8: Interactive Streamlit + Plotly Dashboard for Vietnamese News Trend Analysis.

Run with:
    PYTHONPATH=src /usr/local/bin/python3.13 -m streamlit run dashboard/app.py
or:
    make dashboard
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from dashboard.data_loader import (
    filter_trend_catalog,
    get_daily_online_replay_alerts,
    get_event_articles_and_sources,
    load_dashboard_bundle,
)

PALETTE = {
    "navy": "#1B365D",
    "blue": "#0072B2",
    "sky": "#56B4E9",
    "teal": "#009E73",
    "amber": "#E69F00",
    "red": "#D55E00",
    "purple": "#CC79A7",
    "grey": "#7F8C8D",
}

SOURCE_COLORS = {
    "Thanh Niên": "#0072B2",
    "Tuổi Trẻ": "#009E73",
    "VietnamNet": "#E69F00",
}

st.set_page_config(
    page_title="VN News Trend Analysis (Unsupervised)",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner="Đang tải dữ liệu chuỗi thời gian & danh mục Trend...")
def _cached_bundle():
    return load_dashboard_bundle()


def _render_sidebar(bundle: dict) -> dict:
    st.sidebar.title("📈 VN News Trend Radar")
    st.sidebar.caption("100% Unsupervised · Time-Series Burst Detection (2023–2026)")
    st.sidebar.divider()

    branch = st.sidebar.radio(
        "Nhánh phân tích",
        options=["event", "term"],
        format_func=lambda x: "Nhánh B: Event Trends (Sự kiện)" if x == "event" else "Nhánh A: Term/Entity Bursts",
        index=0,
    )

    min_d = pd.Timestamp("2023-01-01").date()
    max_d = pd.Timestamp("2026-11-07").date()
    date_range = st.sidebar.date_input(
        "Khoảng thời gian (onset_date)",
        value=(min_d, max_d),
        min_value=min_d,
        max_value=max_d,
    )
    if isinstance(date_range, tuple) and len(date_range) == 2:
        d_start, d_end = str(date_range[0]), str(date_range[1])
    else:
        d_start, d_end = str(min_d), str(max_d)

    catalog = bundle["catalog"]
    archetypes_selected = None
    if branch == "event":
        arch_opts = sorted(
            [a for a in catalog.loc[catalog["branch"] == "event", "archetype_name"].dropna().unique()]
        )
        archetypes_selected = st.sidebar.multiselect(
            "Hình thái vòng đời (Phase 6)",
            options=arch_opts,
            default=arch_opts,
        )

    confirmed_only = st.sidebar.checkbox("Chỉ hiện Trend đã xác nhận chéo (A ↔ B)", value=False)
    query = st.sidebar.text_input("Tìm kiếm sự kiện / thực thể", placeholder="VD: bão, lớp 10, world cup...")

    st.sidebar.divider()
    st.sidebar.markdown(
        "**Cơ chế Unsupervised:**\n"
        "- Đường nền nhân quả $\\hat{\\lambda}_e(t) = N(t)\\cdot \\hat{p}_e(t)$\n"
        "- Kiểm định Poisson ($\\alpha=10^{-3}$) + Kleinberg 2-state\n"
        "- Phân cụm vòng đời K-SC / k-Shape"
    )

    return {
        "branch": branch,
        "date_start": d_start,
        "date_end": d_end,
        "archetypes": archetypes_selected,
        "confirmed_only": confirmed_only,
        "query": query,
    }


def _render_tab_overview(bundle: dict, filtered: pd.DataFrame, filters: dict) -> None:
    corpus_ts = bundle["corpus_ts"]
    catalog = bundle["catalog"]
    s_p5 = bundle["summaries"].get("p5", {})
    s_p6 = bundle["summaries"].get("p6", {})
    s_p7 = bundle["summaries"].get("p7", {})

    ev_total = int((catalog["branch"] == "event").sum())
    tm_total = int((catalog["branch"] == "term").sum())
    top100_conf = s_p5.get("event_cross_branch_confirmed_pct_top100", 0.0)
    sel_k = s_p6.get("selected_K", 0)
    valid_days = int(corpus_ts["is_valid_corpus_day"].sum())
    masked_days = int((~corpus_ts["is_valid_corpus_day"]).sum())

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Event Trends (Nhánh B)", f"{ev_total:,}", f"Đang lọc: {len(filtered):,}")
    c2.metric("Term Bursts (Nhánh A)", f"{tm_total:,}")
    c3.metric("Xác nhận chéo Top-100", f"{top100_conf:.1f}%", "Nhánh B ↔ Nhánh A")
    c4.metric("Hình thái vòng đời", f"K = {sel_k}", "K-SC / k-Shape")
    c5.metric("Lịch Time Series chuẩn", f"{valid_days:,} ngày", f"{masked_days} ngày mask M(t)=0")

    # Corpus trajectory + monthly trend bar overlay
    st.subheader("Diễn biến Lưu lượng Kho báo N(t) & Mật độ Trend theo Tháng (2023–2026)")
    corp = corpus_ts.copy()
    corp["dt"] = pd.to_datetime(corp["date"])
    corp["roll14"] = corp["non_routine_articles"].where(corp["is_valid_corpus_day"]).rolling(14, min_periods=1).mean()

    ev_df = filtered.copy()
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=corp["dt"],
            y=corp["roll14"],
            name="Trung bình 14 ngày bài non-routine N(t)",
            line=dict(color=PALETTE["navy"], width=2.2),
        ),
        secondary_y=False,
    )
    inv = corp[~corp["is_valid_corpus_day"]]
    if len(inv) > 0:
        fig.add_trace(
            go.Scatter(
                x=inv["dt"],
                y=inv["total_articles"],
                mode="markers",
                name=f"Ngày lỗi crawl / mask M(t)=0 (n={len(inv)})",
                marker=dict(color=PALETTE["red"], size=8, symbol="x"),
            ),
            secondary_y=False,
        )

    if len(ev_df) > 0:
        ev_df["month"] = pd.to_datetime(ev_df["onset_date"]).dt.to_period("M").dt.to_timestamp()
        mo_cnt = ev_df.groupby("month", as_index=False).size().rename(columns={"size": "n_trends"})
        fig.add_trace(
            go.Bar(
                x=mo_cnt["month"],
                y=mo_cnt["n_trends"],
                name="Số Trend phát hiện / tháng",
                marker_color=PALETTE["teal"],
                opacity=0.42,
            ),
            secondary_y=True,
        )

    fig.update_layout(
        height=390,
        margin=dict(l=20, r=20, t=30, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified",
    )
    fig.update_yaxes(title_text="Bài báo / ngày (3 báo)", secondary_y=False)
    fig.update_yaxes(title_text="Số Trend / tháng", secondary_y=True)
    st.plotly_chart(fig, width="stretch")

    st.subheader(f"Danh mục Trend xếp hạng theo Kleinberg Burst Weight ({len(filtered):,} kết quả)")
    disp_cols = [
        "trend_id",
        "object_id",
        "name",
        "onset_date",
        "peak_date",
        "end_date",
        "duration_days",
        "total_burst_articles",
        "peak_daily_articles",
        "n_sources",
        "burst_weight",
        "max_surprise_score",
        "cross_branch_confirmed",
        "archetype_name",
        "confirmed_links",
    ]
    st.dataframe(
        filtered[disp_cols],
        width="stretch",
        height=420,
        hide_index=True,
    )

    csv_bytes = filtered[disp_cols].to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Tải xuống danh mục Trend đã lọc (.csv)",
        data=csv_bytes,
        file_name=f"trend_catalog_{filters['branch']}_filtered.csv",
        mime="text/csv",
    )


def _render_tab_anatomy(bundle: dict, filtered: pd.DataFrame) -> None:
    ev_filtered = filtered[filtered["branch"] == "event"]
    if len(ev_filtered) == 0:
        st.info("Vui lòng chọn Nhánh B (Event Trends) ở thanh bên trái và đảm bảo có ít nhất 1 kết quả để giải phẫu.")
        return

    options = ev_filtered.head(200).apply(
        lambda r: f"{r['trend_id']} | {r['onset_date']} | W={r['burst_weight']:.1f} | {str(r['name'])[:72]}",
        axis=1,
    ).tolist()
    choice_idx = st.selectbox("Chọn một Event Trend để giải phẫu chuỗi thời gian & bài báo gốc:", range(len(options)), format_func=lambda i: options[i])
    row = ev_filtered.iloc[choice_idx]
    eid = str(row["object_id"])

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Giai đoạn Burst", f"{row['onset_date']} → {row['end_date']}", f"{int(row['duration_days'])} ngày")
    c2.metric("Tổng bài trong Burst", f"{int(row['total_burst_articles'])} bài", f"Đỉnh: {int(row['peak_daily_articles'])}/ngày")
    c3.metric("Kleinberg Weight", f"{row['burst_weight']:.2f}", f"Surprise: {row['max_surprise_score']:.1f}")
    c4.metric("Độ vọt cực đại", f"{row['max_lift_ratio']:.1f}×", f"{int(row['n_sources'])}/3 tòa soạn")
    c5.metric("Xác nhận chéo A↔B", "Có" if row["cross_branch_confirmed"] else "Chưa", str(row["archetype_name"]).split("(")[0].strip())

    if row["confirmed_links"]:
        st.success(f"**Thực thể / Từ khóa Nhánh A xác nhận chéo:** `{row['confirmed_links']}`")

    bursts_ev = bundle["bursts_event"]
    sub = bursts_ev[bursts_ev["event_id"] == eid].sort_values("date").reset_index(drop=True)
    source_daily, articles_tbl = get_event_articles_and_sources(eid, bundle["paths"])

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.10,
        row_heights=[0.62, 0.38],
        subplot_titles=(
            "Chuỗi bài báo y_e(t) vs. Đường nền kỳ vọng nhân quả λ̂_e(t) & Vùng Burst Kleinberg",
            "Điểm bất thường Poisson Surprise S_Pois(e, t) & Phân rã 3 tờ báo",
        ),
    )

    bar_colors = [PALETTE["red"] if b else PALETTE["sky"] for b in sub["is_burst_day"]]
    fig.add_trace(
        go.Bar(
            x=sub["date"],
            y=sub["article_count"].fillna(0),
            name="Số bài/ngày y_e(t) (Đỏ = Burst Day)",
            marker_color=bar_colors,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=sub["date"],
            y=sub["expected_baseline"],
            name="Đường nền kỳ vọng λ̂_e(t)",
            line=dict(color=PALETTE["navy"], width=2.4, dash="dash"),
            mode="lines+markers",
        ),
        row=1,
        col=1,
    )
    fig.add_vrect(
        x0=str(row["onset_date"]),
        x1=str(row["end_date"]),
        fillcolor=PALETTE["amber"],
        opacity=0.18,
        layer="below",
        line_width=0,
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Scatter(
            x=sub["date"],
            y=sub["poisson_surprise"].fillna(0),
            name="Poisson Surprise -log10(p)",
            line=dict(color=PALETTE["purple"], width=2.2),
            mode="lines+markers",
        ),
        row=2,
        col=1,
    )
    fig.add_hline(y=3.0, line_dash="dot", line_color=PALETTE["red"], annotation_text="Ngưỡng α=0.001 (S=3.0)", row=2, col=1)

    fig.update_layout(height=540, margin=dict(l=20, r=20, t=40, b=20), hovermode="x unified")
    fig.update_yaxes(title_text="Bài báo / ngày", row=1, col=1)
    fig.update_yaxes(title_text="S_Pois (-log10 p)", row=2, col=1)
    st.plotly_chart(fig, width="stretch")

    col_left, col_right = st.columns([1.0, 1.5])
    with col_left:
        st.markdown("**Đóng góp theo từng tòa soạn báo**")
        if len(source_daily) > 0:
            fig_src = px.bar(
                source_daily,
                x="date",
                y="articles",
                color="source",
                color_discrete_map=SOURCE_COLORS,
                barmode="stack",
                height=320,
            )
            fig_src.update_layout(margin=dict(l=10, r=10, t=10, b=10), legend_title_text="Nguồn báo")
            st.plotly_chart(fig_src, width="stretch")
        else:
            st.caption("Không có dữ liệu phân rã nguồn.")

    with col_right:
        st.markdown(f"**Danh sách bài báo gốc thuộc sự kiện `{eid}` ({len(articles_tbl)} bài hiển thị)**")
        if len(articles_tbl) > 0:
            st.dataframe(
                articles_tbl,
                width="stretch",
                height=320,
                hide_index=True,
                column_config={"url": st.column_config.LinkColumn("Link bài gốc")},
            )


def _render_tab_lifecycles(bundle: dict) -> None:
    s_p6 = bundle["summaries"].get("p6", {})
    profiles = s_p6.get("archetype_profiles", [])
    centroids = s_p6.get("centroids", {})
    offsets = s_p6.get("window_offsets", list(range(-5, 10)))
    k_table = s_p6.get("k_evaluation_table", [])

    if not profiles:
        st.warning("Chưa có dữ liệu Phase 6 (`phase6_patterns_summary.json`).")
        return

    st.subheader(f"Các Hình thái Vòng đời Trend (K-SC / k-Shape, K = {s_p6.get('selected_K')})")
    fig_c = go.Figure()
    colors = [PALETTE["red"], PALETTE["navy"], PALETTE["teal"], PALETTE["amber"], PALETTE["purple"], PALETTE["blue"]]
    for idx, prof in enumerate(profiles):
        cid = prof["cluster_id"]
        c_vec = centroids.get(f"cluster_{cid}", [])
        fig_c.add_trace(
            go.Scatter(
                x=offsets,
                y=c_vec,
                mode="lines+markers",
                name=f"C{cid}: {prof['archetype_name']} ({prof['share_pct']:.1f}%, n={prof['n_trends']})",
                line=dict(color=colors[idx % len(colors)], width=2.8),
            )
        )
    fig_c.add_vline(x=0, line_dash="dash", line_color=PALETTE["grey"], annotation_text="Ngày đạt đỉnh (τ = 0)")
    fig_c.update_layout(
        height=420,
        xaxis_title="Số ngày tương đối so với ngày đạt đỉnh (τ)",
        yaxis_title="Cường độ chuẩn hóa L2",
        hovermode="x unified",
        margin=dict(l=20, r=20, t=20, b=20),
    )
    st.plotly_chart(fig_c, width="stretch")

    c1, c2 = st.columns([1.2, 1.0])
    with c1:
        st.markdown("**Thống kê đặc trưng từng Hình thái**")
        prof_df = pd.DataFrame([
            {
                "Cluster": f"C{p['cluster_id']}",
                "Hình thái": p["archetype_name"],
                "Số Trend": p["n_trends"],
                "Tỷ trọng (%)": p["share_pct"],
                "Độ dài TB (ngày)": p["mean_duration_days"],
                "Burst Weight TB": p["mean_burst_weight"],
            }
            for p in profiles
        ])
        st.dataframe(prof_df, width="stretch", hide_index=True)

    with c2:
        st.markdown("**Chọn số cụm K không giám sát (Silhouette & Davies-Bouldin)**")
        if k_table:
            st.dataframe(pd.DataFrame(k_table), width="stretch", hide_index=True)


def _render_tab_validation_and_replay(bundle: dict) -> None:
    s_p7 = bundle["summaries"].get("p7", {})
    bursts_ev = bundle["bursts_event"]
    catalog = bundle["catalog"]

    st.subheader("1. Mô phỏng Vận hành Trực tuyến theo Ngày (Daily Causal Replay)")
    st.caption(
        "Chọn một ngày bất kỳ t: hệ thống chỉ dùng bộ lọc nhân quả tiến (`kleinberg_state_online == 1` tính đến đúng ngày t) "
        "để phát cảnh báo Trend đang bùng phát trong ngày đó — không dùng bất kỳ thông tin nào sau ngày t."
    )
    replay_date = st.date_input(
        "Chọn ngày mô phỏng cảnh báo (As-of Date t)",
        value=pd.Timestamp("2026-06-01").date(),
        min_value=pd.Timestamp("2023-01-01").date(),
        max_value=pd.Timestamp("2026-11-06").date(),
    )
    alerts = get_daily_online_replay_alerts(bursts_ev, catalog, str(replay_date))
    if len(alerts) > 0:
        st.success(f"Ngày **{replay_date}** ghi nhận **{len(alerts)}** sự kiện đang ở trạng thái bùng phát trực tuyến:")
        st.dataframe(alerts, width="stretch", hide_index=True)
    else:
        st.info(f"Ngày **{replay_date}** không có sự kiện nào vượt ngưỡng bùng phát trực tuyến (hoặc là ngày mask M(t)=0).")

    st.divider()
    st.subheader("2. Tổng hợp Kiểm chứng Hệ thống (Phase 7 Unsupervised Evaluation)")

    q_rows = s_p7.get("pillar_4_quarterly_rolling_origin", [])
    sens_rows = s_p7.get("pillar_4b_parameter_sensitivity", [])
    hp = s_p7.get("pillar_2_human_precision_at_k", {})
    lat = s_p7.get("pillar_5_online_detection_latency", {})

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Rolling-Origin 16 Quý (2023Q1–2026Q4)**")
        if q_rows:
            q_df = pd.DataFrame(q_rows)
            fig_q = make_subplots(specs=[[{"secondary_y": True}]])
            fig_q.add_trace(go.Bar(x=q_df["quarter"], y=q_df["event_trends"], name="Event Trends/Quý", marker_color=PALETTE["sky"]), secondary_y=False)
            fig_q.add_trace(
                go.Scatter(
                    x=q_df["quarter"],
                    y=q_df["trends_per_1k_articles"],
                    name="Trends / 1.000 bài",
                    line=dict(color=PALETTE["navy"], width=2.4),
                    mode="lines+markers",
                ),
                secondary_y=True,
            )
            fig_q.update_layout(height=340, margin=dict(l=10, r=10, t=20, b=10), legend=dict(orientation="h", y=1.12))
            st.plotly_chart(fig_q, width="stretch")

    with col2:
        st.markdown("**Độ bền vững Tham số (Top-100 Overlap %)**")
        if sens_rows:
            s_df = pd.DataFrame(sens_rows)
            fig_s = px.bar(
                s_df,
                y="setting",
                x="top100_overlap_pct",
                orientation="h",
                text="top100_overlap_pct",
                color_discrete_sequence=[PALETTE["teal"]],
                height=340,
            )
            fig_s.update_layout(yaxis=dict(autorange="reversed"), xaxis_range=[0, 110], margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig_s, width="stretch")

    st.markdown("**Trạng thái Đánh giá Thủ công Precision@K & Độ trễ Online**")
    c_a, c_b = st.columns(2)
    with c_a:
        st.json({"human_precision_at_k": hp})
    with c_b:
        st.json({"online_detection_latency": lat})


def main() -> None:
    bundle = _cached_bundle()
    filters = _render_sidebar(bundle)
    filtered = filter_trend_catalog(
        bundle["catalog"],
        branch=filters["branch"],
        date_start=filters["date_start"],
        date_end=filters["date_end"],
        archetypes=filters["archetypes"],
        confirmed_only=filters["confirmed_only"],
        query=filters["query"],
    )

    st.title("Vietnamese News Trend Analysis — Unsupervised Time-Series Dashboard")
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 Tổng quan & Trend Catalog",
        "🔍 Giải phẫu Đột biến & Bài báo gốc",
        "🌀 Hình thái Vòng đời (Phase 6)",
        "✅ Kiểm chứng & Mô phỏng Hằng ngày",
    ])

    with tab1:
        _render_tab_overview(bundle, filtered, filters)
    with tab2:
        _render_tab_anatomy(bundle, filtered)
    with tab3:
        _render_tab_lifecycles(bundle)
    with tab4:
        _render_tab_validation_and_replay(bundle)


if __name__ == "__main__":
    main()
