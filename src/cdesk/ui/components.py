"""Reusable Streamlit/plotly building blocks (CLAUDE.md §7 layout and chart conventions)."""

from __future__ import annotations

import importlib.util
import logging
from collections.abc import Sequence

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import BaseModel

from cdesk.core.stats import TRADING_DAYS_PER_YEAR, pct_rank, rolling_z
from cdesk.data.coverage import ProjectCoverage
from cdesk.projects.base import Kpi, ProjectResult, ProjectSpec, Snapshot
from cdesk.projects.inputs import ResolvedInputs
from cdesk.projects.params_io import assumptions_rows
from cdesk.projects.toolkit import ordinal
from cdesk.ui import theme

logger = logging.getLogger(__name__)
MAX_REGIME_SHAPES = 600
EXTREME_PCT = 10.0  # percentile at or beyond 10 / 90 reads as extreme vs history
STRETCHED_Z = 2.0
ORDINARY_Z = 1.0
SHORT_HISTORY_YEARS = 3.0


def fmt(v: float | None, digits: int = 2) -> str:
    """Number for display ('—' for None/NaN)."""
    if v is None or pd.isna(v):
        return "—"
    return f"{v:,.{digits}f}"


def d(ts: pd.Timestamp | None) -> str:
    """Date for display."""
    return "—" if ts is None or pd.isna(ts) else str(pd.Timestamp(ts).date())


# ------------------------------------------------------------------ cards & status
def error_card(title: str, exc: BaseException) -> None:
    """Per-page error card: the app keeps running."""
    st.error(f"**{title}**\n\n`{type(exc).__name__}`: {exc}")


def data_status(
    spec: ProjectSpec,
    inputs: ResolvedInputs,
    cov: ProjectCoverage,
    result: ProjectResult,
    stale: dict[str, int],
) -> None:
    """Data status bar: window, binding series, fills, staleness, provenance, warnings."""
    c1, c2, c3 = st.columns(3)
    c1.metric(
        "Effective window (required inputs)",
        f"{d(cov.start)} → {d(cov.end)}",
        f"{cov.years:.1f} years",
        delta_color="off",
    )
    c2.metric(
        "Binding series",
        f"start: {cov.binding_start or '—'}",
        f"end: {cov.binding_end or '—'}",
        delta_color="off",
    )
    fills = sum(result.fill_counts.values())
    c3.metric(
        "Forward-filled rows (≤3 days)",
        f"{fills:,}",
        ", ".join(f"{k} {v}" for k, v in result.fill_counts.items() if v) or "none",
        delta_color="off",
    )
    msgs: list[str] = []
    if cov.years and cov.years < SHORT_HISTORY_YEARS:
        msgs.append(f"Short history: required inputs overlap only {cov.years:.1f} years.")
    msgs += [
        f"`{a}` is stale: last print {n} business days behind the dataset."
        for a, n in stale.items()
    ]
    msgs += [
        f"Optional input `{a}` unavailable: {why}" for a, why in inputs.missing_optional.items()
    ]
    msgs += result.warnings
    with st.expander(
        f"Data status: {len(msgs)} warning(s), {len(inputs.notes())} data note(s)",
        expanded=bool(msgs),
    ):
        for m in msgs:
            st.warning(m, icon="⚠️")
        for n in inputs.notes():
            st.info(n, icon="ℹ️")
        if result.calc_windows:
            st.dataframe(windows_frame(result), hide_index=True, width="stretch")


def windows_frame(result: ProjectResult) -> pd.DataFrame:
    """One row per calculation: start, end, years."""
    rows = [
        {"calculation": k, "start": d(a), "end": d(b), "years": round((b - a).days / 365.25, 1)}
        for k, (a, b) in result.calc_windows.items()
    ]
    return pd.DataFrame(rows)


def z_vs_pct(z: float | None, pct: float | None) -> str:
    """Read the sliding 1-year z-score against the full-history percentile."""
    if z is None or pct is None:
        return "not enough history for a z-score"
    head = f"z {z:+.1f}, {ordinal(pct)} percentile: "
    extreme = pct <= EXTREME_PCT or pct >= 100 - EXTREME_PCT
    if extreme and abs(z) < ORDINARY_Z:
        return (
            head
            + "extreme against all history but ordinary against the last year, so the regime is unusual, not today's print"
        )
    if not extreme and abs(z) >= STRETCHED_Z:
        return (
            head
            + "a fresh move: stretched against the last year while unremarkable against all history"
        )
    if extreme and abs(z) >= STRETCHED_Z:
        return head + "unusual on both horizons: an extreme that is still building"
    return head + "within its usual range on both horizons"


def kpi_explainer(kpis: Sequence[Kpi]) -> None:
    """First-principles reading of the KPI row, with each tile's z-vs-percentile verdict."""
    if not kpis:
        return
    st.markdown(
        "**How the KPI row is computed.** Each tile is the last value of one calculation, computed only "
        "on days when every input of *that* calculation printed, so tiles can show different as-of "
        "dates. The **percentile** is the share of the calculation's full history at or below today. It "
        "is an empirical ranking, so no bell curve is assumed. The **z-score** is "
        f"`(today − mean of the last {TRADING_DAYS_PER_YEAR} observations) / their standard deviation`. "
        "It slides with time, so it measures surprise against the *recent* regime, while the percentile "
        "measures it against *all* history. Where they disagree, the market has moved to a new level."
    )
    st.markdown("\n".join(f"- **{k.label}**: {z_vs_pct(k.z, k.pct_rank)}." for k in kpis))


def kpi_row(kpis: Sequence[Kpi]) -> None:
    """Up to 5 KPIs per row with percentile and z context."""
    for i in range(0, len(kpis), 5):
        cols = st.columns(5)
        for col, k in zip(cols, kpis[i : i + 5], strict=False):
            pct = f"{ordinal(k.pct_rank)} pct" if k.pct_rank is not None else ""
            z = f"z {k.z:+.1f}" if k.z is not None else ""
            col.metric(
                f"{k.label} [{k.unit}]",
                fmt(k.value),
                " · ".join(x for x in (pct, z) if x),
                delta_color="off",
                help=f"as of {d(k.as_of)}",
            )


# ------------------------------------------------------------------ snapshot
def snapshot_markdown(spec: ProjectSpec, snap: Snapshot, result: ProjectResult) -> str:
    """Download blurb: headline, value, percentile, implication, as-of, window."""
    pct = (
        f"{ordinal(snap.pct_rank)} percentile of its history"
        if snap.pct_rank is not None
        else "n/a"
    )
    a, b = result.window
    return (
        f"## {snap.headline}\n\n**{fmt(snap.value)} {snap.unit}** ({pct})\n\n{snap.implication}\n\n"
        f"- As of: {d(snap.as_of)}\n- Data window: {d(a)} → {d(b)}\n- Source: {spec.title}\n"
    )


def snapshot_figure(snap: Snapshot, result: ProjectResult) -> go.Figure:
    """Chart of the snapshot metric with a zero line."""
    frame = result.frames.get(snap.frame_key, pd.DataFrame())
    col = snap.column or (frame.columns[0] if len(frame.columns) else None)
    cols = [col] if col is not None and col in frame else []
    return ts_chart(frame, cols, title=snap.headline, y_title=snap.unit, zero_line=True)


def snapshot_card(spec: ProjectSpec, result: ProjectResult) -> None:
    """Outreach card with PNG/HTML and Markdown downloads."""
    snap = result.snapshot
    with st.container(border=True):
        left, right = st.columns([1, 2])
        with left:
            st.caption("SNAPSHOT")
            st.subheader(snap.headline)
            st.markdown(f"### {fmt(snap.value)} {snap.unit}")
            if snap.pct_rank is not None:
                st.caption(
                    f"{ordinal(snap.pct_rank)} percentile of its history · as of {d(snap.as_of)}"
                )
            st.write(snap.implication)
        fig = snapshot_figure(snap, result)
        with right:
            st.plotly_chart(fig, width="stretch", key=f"snap-{spec.id}")
        _snapshot_explainer(result)
        _downloads(spec, snap, result, fig)


def _snapshot_explainer(result: ProjectResult) -> None:
    """How the headline number, its percentile and z-score are derived (live numbers)."""
    snap = result.snapshot
    frame = result.frames.get(snap.frame_key, pd.DataFrame())
    s = (
        frame[snap.column].dropna()
        if snap.column and snap.column in frame
        else pd.Series(dtype=float)
    )
    if s.empty:
        return
    a, b = result.window
    z = rolling_z(s).iloc[-1]
    zv = None if pd.isna(z) else float(z)
    st.markdown(
        f"**Context.** This is the page's headline: the number you would quote to a head of trading. "
        f"**Explanation.** The value is the last observation of the metric, {fmt(s.iloc[-1])} {snap.unit} on "
        f"{d(s.index[-1])}. It is computed only on days when every input of this calculation printed "
        f"({d(a)} → {d(b)}, {len(s):,} observations), so it never mixes a fresh price with a stale one. "
        f"Its percentile ranks today among those {len(s):,} days; its z-score compares today with the "
        f"mean and standard deviation of the last {TRADING_DAYS_PER_YEAR} observations. "
        f"**Insight.** {z_vs_pct(zv, pct_rank(s)).capitalize()}."
    )


def _downloads(spec: ProjectSpec, snap: Snapshot, result: ProjectResult, fig: go.Figure) -> None:
    c1, c2 = st.columns(2)
    c1.download_button(
        "Download blurb (.md)",
        snapshot_markdown(spec, snap, result),
        f"{spec.id}_snapshot.md",
        "text/markdown",
        key=f"md-{spec.id}",
    )
    if importlib.util.find_spec("kaleido") is not None:
        try:
            png = fig.to_image(format="png", width=1200, height=600, scale=2)
            c2.download_button(
                "Download chart (.png)",
                png,
                f"{spec.id}_snapshot.png",
                "image/png",
                key=f"png-{spec.id}",
            )
            return
        except Exception:  # kaleido present but unusable (e.g. no Chrome): fall back to HTML
            logger.warning("kaleido export failed; falling back to HTML", exc_info=True)
    html = fig.to_html(include_plotlyjs="cdn", full_html=True)
    c2.download_button(
        "Download chart (.html)",
        html,
        f"{spec.id}_snapshot.html",
        "text/html",
        key=f"html-{spec.id}",
        help="Install `kaleido` for PNG export",
    )


# ------------------------------------------------------------------ charts
def ts_chart(
    frame: pd.DataFrame,
    columns: Sequence[str],
    *,
    title: str,
    y_title: str,
    zero_line: bool = False,
    labels: dict[str, str] | None = None,
    regime: pd.Series | None = None,
    regime_labels: tuple[str, str] = ("positive", "negative"),
    rolls: Sequence[pd.Timestamp] = (),
    height: int = 380,
) -> go.Figure:
    """Time-series line chart: one y-axis, units in the axis title, optional zero line."""
    fig = go.Figure()
    for c in columns:
        if c in frame:
            s = frame[c].dropna()
            fig.add_trace(
                go.Scatter(x=s.index, y=s.values, name=(labels or {}).get(c, c), mode="lines")
            )
    fig.update_layout(title=title, yaxis_title=y_title, height=height, showlegend=len(columns) > 1)
    if zero_line:
        fig.add_hline(y=0, line_width=1, line_color=theme.INK_MUTED)
    if regime is not None:
        regime_shading(fig, regime, *regime_labels)
    for r in rolls:
        fig.add_vline(x=r, line_width=1, line_dash="dot", line_color=theme.GRID)
    return fig


def _runs(cond: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp, bool]]:
    c = cond.dropna().astype(bool)
    if c.empty:
        return []
    grp = (c != c.shift()).cumsum()
    return [(g.index[0], g.index[-1], bool(g.iloc[0])) for _, g in c.groupby(grp)]


def regime_shading(fig: go.Figure, cond: pd.Series, true_label: str, false_label: str) -> None:
    """Shade periods where `cond` is True (status good) / False (status critical), labelled."""
    runs = _runs(cond)
    if len(runs) > MAX_REGIME_SHAPES:  # keep the figure light: coarser weekly regime
        runs = _runs(cond.astype(float).resample("W").mean() > 0.5)
    shapes = [
        {
            "type": "rect",
            "xref": "x",
            "yref": "paper",
            "x0": a,
            "x1": b,
            "y0": 0,
            "y1": 1,
            "fillcolor": theme.STATUS_GOOD if t else theme.STATUS_CRITICAL,
            "opacity": 0.07,
            "line": {"width": 0},
            "layer": "below",
        }
        for a, b, t in runs
    ]
    fig.update_layout(shapes=[*fig.layout.shapes, *shapes])
    for label, color in ((true_label, theme.STATUS_GOOD), (false_label, theme.STATUS_CRITICAL)):
        fig.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                marker={"size": 10, "color": color, "symbol": "square", "opacity": 0.4},
                name=f"shaded: {label}",
            )
        )
    fig.update_layout(showlegend=True)


def chart_block(
    key: str,
    fig: go.Figure | None,
    *,
    title: str,
    context: str,
    explanation: str,
    formulas: Sequence[str] = (),
    insight: str = "",
) -> None:
    """One explained chart: Context -> Explanation -> formulas -> Chart -> Insight.

    Every chart in a project tab goes through this function, so no chart is shown without the
    reasoning behind its calculation. `fig=None` shows the insight as the reason for no data.
    """
    st.markdown(f"##### {title}")
    st.markdown(f"**Context.** {context}")
    st.markdown(f"**Explanation.** {explanation}")
    if formulas:
        st.markdown("  \n".join(f"`{f}`" for f in formulas))
    if fig is None:
        st.info(insight or "No data for this chart.")
        return
    show(fig, key)
    if insight:
        st.markdown(f"**Insight.** {insight}")


def show(fig: go.Figure, key: str) -> None:
    """Render a figure full-width."""
    st.plotly_chart(fig, width="stretch", key=key)


def table(frame: pd.DataFrame, key: str | None = None) -> None:
    """Plain data table (always offered next to charts for accessibility)."""
    st.dataframe(frame, width="stretch", key=key)


def assumptions_table(params: BaseModel) -> None:
    """⚠ ASSUMPTION parameters in use (value, unit, when used, source)."""
    rows = assumptions_rows(params)
    if not rows:
        st.write("No assumption parameters on this page.")
        return
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
