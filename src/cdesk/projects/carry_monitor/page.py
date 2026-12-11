"""carry_monitor: heatmap, table and click-through, every chart explained from first principles."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import BaseModel

from cdesk.projects.base import ProjectResult
from cdesk.projects.carry_monitor import charts
from cdesk.projects.carry_monitor.compute import summary
from cdesk.projects.carry_monitor.params import CarryMonitorParams
from cdesk.ui import components as ui
from cdesk.ui import mechanism as mc
from cdesk.ui import theme

HEATMAP_MONTHS = 36
CLIP = 150.0  # colour scale clipped to ±150 % so outliers do not wash out the map

FULL_CARRY_EXPLANATION = (
    "A merchant with storage can buy the near contract, store the commodity and deliver it against the far contract. That trade earns the calendar spread `far − near`. "
    "Its cost is storage (⚠ per month × months) plus financing (the near price × the funding rate × months / 12). That total is **full carry**, the most contango that no-arbitrage allows: "
    "if the spread were wider, everyone would buy near, store and deliver, which closes the gap. So **% of full carry** measures how much of that ceiling the market is paying. "
    "Near 100 % means storage is full and the market pays to hold the surplus; at or below 0 the curve is inverted and the market wants the commodity *now*. "
    "There is no matching floor on the downside, because nobody can borrow inventory from the future, which is why inversions can reach −400 % while carry stalls near 100 %."
)


def _heatmap(r: ProjectResult, p: CarryMonitorParams) -> tuple[go.Figure, pd.DataFrame]:
    rows = {}
    for pair in p.pairs:
        f = r.frames.get(f"pair:{pair.name}")
        if f is not None and not f.empty:
            rows[pair.name] = f["pct_full_carry"].resample("ME").mean().iloc[-HEATMAP_MONTHS:]
    m = pd.DataFrame(rows).T
    fig = go.Figure(
        go.Heatmap(
            z=m.clip(-CLIP, CLIP).to_numpy(),
            x=[c.strftime("%Y-%m") for c in m.columns],
            y=list(m.index),
            colorscale=theme.DIVERGING,
            zmid=0,
            zmin=-CLIP,
            zmax=CLIP,
            customdata=np.round(m.to_numpy(), 1),
            hovertemplate="%{y}<br>%{x}: %{customdata} % of full carry<extra></extra>",
            colorbar={"title": "% full carry"},
            xgap=2,
            ygap=2,
        )
    )
    fig.update_layout(
        title=f"% of full carry, monthly average (last {HEATMAP_MONTHS} months; blue = carry, red = inverted)",
        height=max(420, 26 * len(m)),
        yaxis={"autorange": "reversed"},
    )
    return fig, m


def _overview(r: ProjectResult, p: CarryMonitorParams) -> None:
    fig, m = _heatmap(r, p)
    last = m.iloc[:, -1].dropna() if not m.empty else pd.Series(dtype=float)
    inverted = int((last <= p.inverted_pct).sum())
    paying = int((last >= p.pays_to_store_pct).sum())
    ui.chart_block(
        "cm-hm",
        fig,
        title="% of full carry across all curves",
        context="One screen to see where the market pays you to store and where it wants prompt delivery, across grains, softs and energy.",
        explanation=(
            FULL_CARRY_EXPLANATION
            + " Each cell is the monthly average for one pair. The colour scale is clipped at ±150 % so one extreme inversion does not wash out the rest; hover shows the true value. "
            "Storage costs are ⚠ placeholders in each pair's native unit, except CBOT grains (5 c/bu/month)."
        ),
        formulas=[
            "full_carry = storage × months + near × rate / 100 × months / 12",
            "pct_full_carry = (far − near) / full_carry × 100",
        ],
        insight=f"In the latest month, {paying} of {len(last)} pairs pay to store (≥ {p.pays_to_store_pct:.0f} %) and {inverted} are inverted (≤ {p.inverted_pct:.0f} %)."
        if len(last)
        else "",
    )
    st.markdown(
        "**The summary table.** One row per pair on its latest date: % of full carry, its percentile against the pair's own history, the regime label "
        f"(≥ {p.pays_to_store_pct:.0f} % pays to store, ≤ {p.inverted_pct:.0f} % inverted, otherwise partial carry), the raw spread, the months between the legs, "
        "and the **implied annual yield** `(far / near − 1) × 12 / months × 100`, the curve's own interest rate."
    )
    st.dataframe(summary(r.frames, p), hide_index=True, width="stretch")


def _detail(r: ProjectResult, p: CarryMonitorParams, name: str) -> None:
    f = r.frames.get(f"pair:{name}")
    if f is None or f.empty:
        st.warning(f"No data for {name}.")
        return
    pair = next(x for x in p.pairs if x.name == name)
    pct = f["pct_full_carry"]
    ui.chart_block(
        "cm-d1",
        ui.ts_chart(
            f,
            ["pct_full_carry"],
            title=f"{name}: % of full carry",
            y_title="% of full carry",
            zero_line=True,
            regime=pct >= p.pays_to_store_pct,
            regime_labels=("pays to store", "below full-carry threshold"),
        ),
        title=f"{name}: % of full carry over time",
        context="The history shows whether today's structure is normal for this market or a regime change.",
        explanation="Spread ÷ full carry × 100 on each day. Both legs are generic futures, so the ratio jumps when either leg rolls into a new contract month. Green shading marks days above the 'pays to store' threshold.",
        formulas=["pct_full_carry = (far − near) / full_carry × 100"],
        insight=f"{mc.level(pct, '%', name, 0)}.",
    )
    b = charts.carry_build(r, p, name)
    ui.chart_block(
        "cm-d2",
        b.figure,
        title=f"{name}: full carry vs the actual spread",
        context="What would it cost to carry this commodity, and what does the market pay?",
        explanation="The left bar stacks the two costs of carry (⚠ storage, financing) over the months between the legs; the right bar is the spread the market pays. Their ratio is the % of full carry.",
        insight=b.insight,
    )
    sp = f["spread"]
    ui.chart_block(
        "cm-d3",
        ui.ts_chart(
            f,
            ["spread", "full_carry"],
            title=f"{name}: spread vs full carry",
            y_title=pair.unit,
            zero_line=True,
            labels={"spread": "far − near", "full_carry": "full carry (storage + financing)"},
        ),
        title=f"{name}: spread vs full carry, in {pair.unit}",
        context="The ratio can move because the spread moved or because the cost of carry moved (rates, price level, months between legs).",
        explanation="Plotting both in native units separates the two. Full carry rises with the price level and interest rates (financing is proportional to both) and steps when the months between legs change.",
        formulas=["spread = far − near"],
        insight=f"{mc.level(sp, pair.unit, 'The spread')}.",
    )
    ms = charts.months_steps(r, p, name)
    ui.chart_block(
        "cm-d4",
        ms.figure,
        title="Months between the legs: a sliding contract window",
        context="Generic futures are not fixed contracts: 'generic 1' is whichever listed contract is nearest, and it rolls at expiry.",
        explanation="With an irregular calendar (corn trades H-K-N-U-Z), the gap between the 1st and 2nd contracts alternates between 2 and 3 months, and Dec → Mar is 3. Full carry scales with months, so the gap is recomputed on every date from `config/contract_calendars.yaml` (approximate last-trading-day rule). A fixed gap would mis-scale the ratio after every roll.",
        formulas=["months = tenor_months(date, calendar, n_near, n_far)"],
        insight=ms.insight,
    )
    y = charts.yield_vs_rate(r, p, name)
    ui.chart_block(
        "cm-d5",
        y.figure,
        title=f"{name}: implied yield vs funding rate",
        context="Storers compare the curve's return with their cost of money.",
        explanation="`(far / near − 1) × 12 / months` annualises the return from buying near and selling far. Comparing it with the funding rate (USD LIBOR→SOFR, KLIBOR for palm, €STR for TTF) isolates the financing half of full carry, before storage.",
        formulas=["implied_annual_yield = (far / near − 1) × 12 / months × 100"],
        insight=y.insight,
    )


def render(result: ProjectResult, params: BaseModel) -> None:
    """Heatmap + table + click-through."""
    assert isinstance(params, CarryMonitorParams)
    _overview(result, params)
    names = [x.name for x in params.pairs]
    default = names.index(params.snapshot_pair) if params.snapshot_pair in names else 0
    choice = st.selectbox("Pair detail", names, index=default)
    _detail(result, params, choice)
