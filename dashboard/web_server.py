"""Real-data Starlette + Uvicorn web server for Vietnamese News Burst Detection."""

from __future__ import annotations

import io
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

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

DASHBOARD_DIR = Path(__file__).resolve().parent
WEB_DIR = DASHBOARD_DIR / "web"
ASSETS_DIR = DASHBOARD_DIR / "assets"

# Load real dataset bundle once at startup
BUNDLE: dict[str, Any] = load_dashboard_bundle()
CORPUS_TS: pd.DataFrame = BUNDLE["corpus_ts"].copy()
CATALOG: pd.DataFrame = BUNDLE["catalog"].copy()
BURSTS_EVENT: pd.DataFrame = BUNDLE["bursts_event"].copy()
SUMMARIES: dict[str, Any] = BUNDLE["summaries"]
PATHS: dict[str, Path] = BUNDLE["paths"]

# Pre-compute event-branch index for fast event drill-down
EVENT_BURSTS_BY_ID: dict[str, pd.DataFrame] = {
    str(eid): grp.sort_values("date").reset_index(drop=True)
    for eid, grp in BURSTS_EVENT.groupby("event_id", sort=False)
}

ARCHETYPE_OPTIONS: list[str] = sorted(
    [
        str(a)
        for a in CATALOG.loc[CATALOG["branch"] == "event", "archetype_name"]
        .dropna()
        .unique()
    ]
)

# Pre-compute corpus daily 14-day rolling mean
_corp = CORPUS_TS.copy()
_corp["dt"] = pd.to_datetime(_corp["date"])
_corp = _corp.sort_values("dt").reset_index(drop=True)
_corp["date_str"] = _corp["dt"].dt.strftime("%Y-%m-%d")
_corp["roll14"] = (
    _corp["non_routine_articles"]
    .where(_corp["is_valid_corpus_day"])
    .rolling(14, min_periods=1)
    .mean()
)
CORPUS_PREP = _corp


def _clean_val(v: Any) -> Any:
    """Convert numpy/pandas scalars and NaN/Inf to JSON-safe Python values."""
    if v is None:
        return None
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    if isinstance(v, (pd.Timestamp,)):
        return v.strftime("%Y-%m-%d")
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return v


def _df_to_records(df: pd.DataFrame, cols: list[str] | None = None) -> list[dict[str, Any]]:
    if df is None or len(df) == 0:
        return []
    sub = df[cols] if cols else df
    return [
        {k: _clean_val(val) for k, val in row.items()}
        for row in sub.to_dict(orient="records")
    ]


def _parse_overview_filters(params: Any) -> dict[str, Any]:
    branch = params.get("branch", "event")
    if branch not in ("event", "term"):
        branch = "event"
    date_start = params.get("date_start") or None
    date_end = params.get("date_end") or None
    arch_raw = (params.get("archetypes") or "").strip()
    archetypes = [a for a in arch_raw.split("||") if a] if arch_raw else None
    confirmed_only = str(params.get("confirmed_only", "")).lower() in ("1", "true", "yes")
    query = params.get("query", "")
    return {
        "branch": branch,
        "date_start": date_start,
        "date_end": date_end,
        "archetypes": archetypes,
        "confirmed_only": confirmed_only,
        "query": query,
    }


async def index_page(request: Request) -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


async def api_overview(request: Request) -> JSONResponse:
    q = request.query_params
    f = _parse_overview_filters(q)
    limit = min(max(int(q.get("limit", "100")), 1), 500)
    offset = max(int(q.get("offset", "0")), 0)

    filtered = filter_trend_catalog(
        CATALOG,
        branch=f["branch"],
        date_start=f["date_start"],
        date_end=f["date_end"],
        archetypes=f["archetypes"] if f["branch"] == "event" else None,
        confirmed_only=f["confirmed_only"],
        query=f["query"],
    )

    s_p5 = SUMMARIES.get("p5", {})
    s_p6 = SUMMARIES.get("p6", {})

    ev_total = int((CATALOG["branch"] == "event").sum())
    tm_total = int((CATALOG["branch"] == "term").sum())
    valid_days = int(CORPUS_PREP["is_valid_corpus_day"].sum())
    masked_days = int((~CORPUS_PREP["is_valid_corpus_day"]).sum())

    # Monthly trend count overlay from filtered data
    months: list[str] = []
    counts: list[int] = []
    if len(filtered) > 0:
        tmp = pd.to_datetime(filtered["onset_date"]).dt.to_period("M").dt.to_timestamp()
        mo = tmp.value_counts().sort_index()
        months = [d.strftime("%Y-%m-%d") for d in mo.index]
        counts = [int(c) for c in mo.values]

    inv = CORPUS_PREP[~CORPUS_PREP["is_valid_corpus_day"]]

    disp_cols = [
        "trend_id",
        "object_id",
        "branch",
        "name",
        "category",
        "onset_date",
        "peak_date",
        "end_date",
        "duration_days",
        "total_burst_articles",
        "peak_daily_articles",
        "n_sources",
        "burst_weight",
        "max_surprise_score",
        "max_lift_ratio",
        "cross_branch_confirmed",
        "archetype_name",
        "confirmed_links",
    ]
    available_cols = [c for c in disp_cols if c in filtered.columns]
    page_df = filtered.iloc[offset : offset + limit]

    return JSONResponse(
        {
            "kpis": {
                "event_trends": ev_total,
                "term_bursts": tm_total,
                "filtered_count": int(len(filtered)),
                "top100_confirmed_pct": float(
                    s_p5.get("event_cross_branch_confirmed_pct_top100", 0.0)
                ),
                "selected_k": int(s_p6.get("selected_K", 0)),
                "valid_days": valid_days,
                "masked_days": masked_days,
                "min_date": str(CORPUS_PREP["date_str"].min()),
                "max_date": str(CORPUS_PREP["date_str"].max()),
            },
            "corpus_ts": {
                "dates": CORPUS_PREP["date_str"].tolist(),
                "roll14": [_clean_val(x) for x in CORPUS_PREP["roll14"].tolist()],
                "masked_dates": inv["date_str"].tolist(),
                "masked_totals": [_clean_val(x) for x in inv["total_articles"].tolist()],
            },
            "monthly_trends": {
                "months": months,
                "counts": counts,
            },
            "archetype_options": ARCHETYPE_OPTIONS,
            "total_rows": int(len(filtered)),
            "rows": _df_to_records(page_df, available_cols),
        }
    )


async def api_export_csv(request: Request) -> Response:
    f = _parse_overview_filters(request.query_params)
    filtered = filter_trend_catalog(
        CATALOG,
        branch=f["branch"],
        date_start=f["date_start"],
        date_end=f["date_end"],
        archetypes=f["archetypes"] if f["branch"] == "event" else None,
        confirmed_only=f["confirmed_only"],
        query=f["query"],
    )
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
        "max_lift_ratio",
        "cross_branch_confirmed",
        "archetype_name",
        "confirmed_links",
    ]
    available_cols = [c for c in disp_cols if c in filtered.columns]
    buf = io.StringIO()
    filtered[available_cols].to_csv(buf, index=False)
    data = buf.getvalue().encode("utf-8-sig")
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="trend_catalog_{f["branch"]}_filtered.csv"'
        },
    )


async def api_events_list(request: Request) -> JSONResponse:
    limit = min(max(int(request.query_params.get("limit", "300")), 1), 1100)
    ev = filter_trend_catalog(CATALOG, branch="event").head(limit)
    cols = [
        "trend_id",
        "object_id",
        "name",
        "onset_date",
        "peak_date",
        "end_date",
        "burst_weight",
        "archetype_name",
    ]
    return JSONResponse({"events": _df_to_records(ev, cols)})


async def api_event_detail(request: Request) -> JSONResponse:
    event_id = str(request.path_params["event_id"])
    ev_rows = CATALOG[(CATALOG["branch"] == "event") & (CATALOG["object_id"] == event_id)]
    if len(ev_rows) == 0:
        return JSONResponse({"error": "Event not found"}, status_code=404)

    # Pick highest burst_weight episode for this event_id (or matching trend_id query param)
    trend_id = request.query_params.get("trend_id")
    if trend_id and (ev_rows["trend_id"] == trend_id).any():
        row = ev_rows[ev_rows["trend_id"] == trend_id].iloc[0]
    else:
        row = ev_rows.sort_values("burst_weight", ascending=False).iloc[0]

    meta = {k: _clean_val(v) for k, v in row.to_dict().items()}

    # Daily burst series
    sub = EVENT_BURSTS_BY_ID.get(event_id)
    if sub is None or len(sub) == 0:
        series = {
            "dates": [],
            "article_count": [],
            "expected_baseline": [],
            "poisson_surprise": [],
            "is_burst_day": [],
            "lift_ratio": [],
        }
    else:
        series = {
            "dates": [str(x) for x in sub["date"].tolist()],
            "article_count": [_clean_val(x) for x in sub["article_count"].tolist()],
            "expected_baseline": [_clean_val(x) for x in sub["expected_baseline"].tolist()],
            "poisson_surprise": [_clean_val(x) for x in sub["poisson_surprise"].tolist()],
            "is_burst_day": [bool(x) for x in sub["is_burst_day"].tolist()],
            "lift_ratio": [_clean_val(x) for x in sub["lift_ratio"].tolist()],
        }

    # Source breakdown & original articles
    source_daily, articles_tbl = get_event_articles_and_sources(
        event_id, PATHS, max_rows=200
    )

    source_totals: dict[str, int] = {}
    if len(source_daily) > 0:
        grp = source_daily.groupby("source")["articles"].sum()
        source_totals = {str(k): int(v) for k, v in grp.items()}

    return JSONResponse(
        {
            "meta": meta,
            "series": series,
            "source_daily": _df_to_records(source_daily),
            "source_totals": source_totals,
            "articles": _df_to_records(articles_tbl),
            "articles_total_shown": int(len(articles_tbl)),
        }
    )


async def api_lifecycles(request: Request) -> JSONResponse:
    s_p6 = SUMMARIES.get("p6", {})
    return JSONResponse(
        {
            "selected_K": s_p6.get("selected_K", 4),
            "window_offsets": s_p6.get("window_offsets", list(range(-5, 10))),
            "centroids": s_p6.get("centroids", {}),
            "archetype_profiles": s_p6.get("archetype_profiles", []),
            "k_evaluation_table": s_p6.get("k_evaluation_table", []),
            "n_event_trends_clustered": s_p6.get("n_event_trends_clustered", 0),
        }
    )


async def api_validation(request: Request) -> JSONResponse:
    as_of = request.query_params.get("as_of_date", "2026-06-01")
    alerts_df = get_daily_online_replay_alerts(BURSTS_EVENT, CATALOG, as_of)
    s_p7 = SUMMARIES.get("p7", {})

    # Attach source breakdown count per alerted event if available
    alerts_records = _df_to_records(alerts_df)

    return JSONResponse(
        {
            "as_of_date": as_of,
            "alerts": alerts_records,
            "quarterly": s_p7.get("pillar_4_quarterly_rolling_origin", []),
            "sensitivity": s_p7.get("pillar_4b_parameter_sensitivity", []),
            "human_precision": s_p7.get("pillar_2_human_precision_at_k", {}),
            "online_latency": s_p7.get("pillar_5_online_detection_latency", {}),
        }
    )


routes = [
    Route("/", index_page),
    Route("/api/overview", api_overview),
    Route("/api/catalog/export.csv", api_export_csv),
    Route("/api/events/list", api_events_list),
    Route("/api/events/{event_id}", api_event_detail),
    Route("/api/lifecycles", api_lifecycles),
    Route("/api/validation", api_validation),
    Mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets"),
    Mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static"),
]

app = Starlette(debug=False, routes=routes)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8501)
