"""Mechanism charts and insight helpers for the in-tab explanations (no Streamlit).

A mechanism chart isolates one step of a calculation (a waterfall build-up, a difference
bridge, a sensitivity line). Insight helpers turn a series into a data-driven sentence, so an
insight never asserts what the numbers do not show. One y-axis per chart, palette slots in fixed
order, units in axis titles.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from cdesk.core.stats import pct_rank, regime_runs
from cdesk.projects.toolkit import ordinal
from cdesk.ui import theme


@dataclass(frozen=True)
class ChartInsight:
    """A figure and the data-driven sentence printed under it (figure None = no data)."""

    figure: go.Figure | None
    insight: str


Step = tuple[str, float, str]  # (label, value, "absolute" | "relative" | "total")
XValues = Sequence[float] | pd.Index | np.ndarray
YValues = Sequence[float] | pd.Series | np.ndarray


def annual_mean(s: pd.Series) -> pd.Series:
    """Calendar-year averages of a dated series (index = year)."""
    x = s.dropna()
    return x.groupby(pd.DatetimeIndex(x.index).year).mean()


def latest(frame: pd.DataFrame, *cols: str) -> tuple[pd.Timestamp, pd.Series] | None:
    """Last date on which every `cols` is present in `frame`, and that row."""
    if frame.empty or any(c not in frame for c in cols):
        return None
    sub = frame[list(cols)].dropna()
    if sub.empty:
        return None
    return pd.Timestamp(sub.index[-1]), sub.iloc[-1]


def waterfall(title: str, unit: str, steps: Sequence[Step]) -> go.Figure:
    """Build-up of a metric: additions (slot 1), deductions (slot 2), totals (ink)."""
    fig = go.Figure(
        go.Waterfall(
            x=[s[0] for s in steps],
            y=[s[1] for s in steps],
            measure=[s[2] for s in steps],
            text=[f"{s[1]:+,.2f}" if s[2] == "relative" else f"{s[1]:,.2f}" for s in steps],
            textposition="outside",
            connector={"line": {"color": theme.GRID, "width": 1}},
            increasing={"marker": {"color": theme.SERIES[0]}},
            decreasing={"marker": {"color": theme.SERIES[1]}},
            totals={"marker": {"color": theme.INK_SECONDARY}},
        )
    )
    fig.update_layout(title=title, yaxis_title=unit, showlegend=False, height=380)
    fig.add_hline(y=0, line_width=1, line_color=theme.INK_MUTED)
    return fig


def lines(
    x: XValues,
    ys: Mapping[str, YValues],
    *,
    title: str,
    x_title: str,
    y_title: str,
    vline: tuple[float, str] | None = None,
    hline: tuple[float, str] | None = None,
    step: bool = False,
) -> go.Figure:
    """Line chart on a numeric or date x-axis, optional reference lines; `step` for step data."""
    shape = "hv" if step else "linear"
    fig = go.Figure(
        [
            go.Scatter(x=list(x), y=list(y), name=k, mode="lines", line={"shape": shape})
            for k, y in ys.items()
        ]
    )
    fig.update_layout(
        title=title, xaxis_title=x_title, yaxis_title=y_title, height=380, showlegend=len(ys) > 1
    )
    if vline is not None:
        fig.add_vline(
            x=vline[0], line_dash="dot", line_color=theme.INK_MUTED, annotation_text=vline[1]
        )
    if hline is not None:
        fig.add_hline(
            y=hline[0], line_dash="dot", line_color=theme.INK_MUTED, annotation_text=hline[1]
        )
    return fig


def bars(labels: Sequence[str], values: Sequence[float], *, title: str, y_title: str) -> go.Figure:
    """Single-series bar chart (one colour: identity is carried by the axis labels)."""
    fig = go.Figure(
        go.Bar(
            x=list(labels),
            y=list(values),
            marker_color=theme.SERIES[0],
            text=[f"{v:,.2f}" for v in values],
            textposition="outside",
        )
    )
    fig.update_layout(title=title, yaxis_title=y_title, height=360, bargap=0.35, showlegend=False)
    fig.add_hline(y=0, line_width=1, line_color=theme.INK_MUTED)
    return fig


def stacked(
    categories: Sequence[str], parts: Mapping[str, Sequence[float]], *, title: str, y_title: str
) -> go.Figure:
    """Stacked bars: one bar per category, one segment per part (legend names the parts)."""
    fig = go.Figure([go.Bar(x=list(categories), y=list(v), name=k) for k, v in parts.items()])
    fig.update_layout(barmode="stack", title=title, yaxis_title=y_title, height=380, bargap=0.4)
    return fig


# ---------------------------------------------------------------- insight helpers
def level(s: pd.Series, unit: str, label: str, digits: int = 2) -> str:
    """'<label> is <v> <unit> on <date>, <Nth> percentile since <year>' (empty if no data)."""
    x = s.dropna()
    if x.empty:
        return f"No data for {label}."
    return f"{label} is {x.iloc[-1]:+,.{digits}f} {unit} on {pd.Timestamp(x.index[-1]).date()}, the {ordinal(pct_rank(x))} percentile of its history since {pd.Timestamp(x.index[0]).year}"


def sign_history(s: pd.Series, pos: str, neg: str) -> str:
    """Current sign regime, its run length and the share of history spent above zero."""
    r = regime_runs(s)
    if r is None:
        return ""
    now = pos if r.above else neg
    above = r.pct_time if r.above else 100 - r.pct_time
    return f"It has been {now} for {r.run_length:,} consecutive observations; over the full history it was {pos} {share(above)} of the time"


def share(pct: float) -> str:
    """Percent for prose: '<1 %' / '>99 %' instead of rounding a non-zero share to 0 or 100."""
    if 0 < pct < 1:
        return "<1 %"
    if 99 < pct < 100:
        return ">99 %"
    return f"{pct:.0f} %"


def change(s: pd.Series, days: int, unit: str) -> str:
    """'up/down X <unit> over the last N calendar days' (empty if not enough history)."""
    x = s.dropna()
    past = x[x.index <= x.index.max() - pd.Timedelta(days=days)]
    if x.empty or past.empty:
        return ""
    dv = float(x.iloc[-1] - past.iloc[-1])
    return f"{'up' if dv >= 0 else 'down'} {abs(dv):,.2f} {unit} over the last {days} days"
