"""softs_processing mechanism charts for the in-tab explanations (no Streamlit): one figure + one data-driven insight each."""

from __future__ import annotations

import numpy as np

from cdesk.core.stats import pct_rank
from cdesk.core.units import LITRES_PER_M3, PCT, ethanol_brl_m3_to_sugar_c_lb
from cdesk.projects.base import ProjectResult
from cdesk.projects.softs_processing.params import SoftsProcessingParams
from cdesk.projects.toolkit import ordinal
from cdesk.ui import mechanism as mc
from cdesk.ui.mechanism import ChartInsight

FX_RANGE = 0.3  # parity chart spans USDBRL ± 30 % around today
FX_POINTS = 61
STRUCT_LABELS = {
    "sugar_1_2": "SB1/SB2",
    "sugar_2_3": "SB2/SB3",
    "arabica_1_2": "KC1/KC2",
    "arabica_2_3": "KC2/KC3",
    "robusta_1_2": "DF1/DF2",
    "robusta_2_3": "DF2/DF3",
    "cotton_1_2": "CT1/CT2",
    "cotton_2_3": "CT2/CT3",
}


def _none(why: str) -> ChartInsight:
    return ChartInsight(None, why)


def white_build(r: ProjectResult, p: SoftsProcessingParams) -> ChartInsight:
    row = mc.latest(r.frames["sugar"], "qw", "sb_usd_t", "white_premium", "refining_margin")
    if row is None:
        return _none("no QW1/SB1 overlap")
    when, x = row
    steps = [
        ("white sugar (QW1)", x["qw"], "absolute"),
        ("− raw sugar (SB1)", -x["sb_usd_t"], "relative"),
        ("= white premium", x["white_premium"], "total"),
        ("− refining cost", -p.refining_cost_usd_t, "relative"),
        ("= refining margin", x["refining_margin"], "total"),
    ]
    fig = mc.waterfall(f"Refining one tonne of raw sugar ({when.date()})", "USD/t", steps)
    return ChartInsight(
        fig,
        f"The white premium is {x['white_premium']:.0f} USD/t ({ordinal(pct_rank(r.frames['sugar']['white_premium']))} percentile) against a ⚠ {p.refining_cost_usd_t:.0f} USD/t refining cost, leaving {x['refining_margin']:+.0f} USD/t.",
    )


def parity_fx(r: ProjectResult, p: SoftsProcessingParams) -> ChartInsight:
    row = mc.latest(
        r.frames["ethanol"], "ethanol_br", "usdbrl", "sugar_net_c_lb", "ethanol_parity_c_lb"
    )
    if row is None:
        return _none("no CEPEA/SB1/BRL overlap")
    when, x = row
    litres = p.atr_kg_per_t_sugar / p.atr_kg_per_m3_hydrous * LITRES_PER_M3
    net = x["ethanol_br"] * (1 - p.ethanol_tax_share_pct / PCT)
    fx = np.linspace(x["usdbrl"] * (1 - FX_RANGE), x["usdbrl"] * (1 + FX_RANGE), FX_POINTS)
    parity = ethanol_brl_m3_to_sugar_c_lb(net, fx, litres)
    fig = mc.lines(
        fx,
        {
            "ethanol parity (sugar-equivalent)": parity,
            "raw sugar SB1 (net)": np.full_like(fx, x["sugar_net_c_lb"]),
        },
        title=f"Ethanol parity vs USDBRL at today's prices ({when.date()})",
        x_title="USDBRL (BRL per USD)",
        y_title="USc/lb",
        vline=(x["usdbrl"], "USDBRL today"),
    )
    switch_fx = x["usdbrl"] * x["ethanol_parity_c_lb"] / x["sugar_net_c_lb"]  # parity ∝ 1/usdbrl
    side = "sugar" if x["sugar_net_c_lb"] > x["ethanol_parity_c_lb"] else "ethanol"
    return ChartInsight(
        fig,
        f"One tonne of sugar's TRS makes {litres:.0f} l of hydrous ethanol, worth {x['ethanol_parity_c_lb']:.2f} c/lb against SB1 at {x['sugar_net_c_lb']:.2f}: mills favour **{side}**. Parity falls as 1/USDBRL, so the lines cross at USDBRL ≈ {switch_fx:.2f} (today {x['usdbrl']:.2f}); {'a stronger real below that level' if side == 'sugar' else 'a weaker real above that level'} would flip the mix.",
    )


def coffee_ratio(r: ProjectResult) -> ChartInsight:
    s = (
        r.frames["coffee"]["arabica_robusta_ratio"].dropna()
        if "arabica_robusta_ratio" in r.frames["coffee"]
        else None
    )
    if s is None or s.empty:
        return _none("no KC1/DF1 overlap")
    yearly = mc.annual_mean(s)
    fig = mc.bars(
        [str(y) for y in yearly.index],
        yearly.to_list(),
        title="Arabica / robusta price ratio, annual average",
        y_title="ratio (×)",
    )
    return ChartInsight(
        fig,
        f"Arabica costs {s.iloc[-1]:.2f}× robusta today ({ordinal(pct_rank(s))} percentile) vs a {yearly.median():.2f}× median of annual averages since {yearly.index[0]}: {'robusta is relatively cheap, so blends tilt to robusta' if s.iloc[-1] > yearly.median() else 'arabica is relatively cheap'}.",
    )


def structure_latest(r: ProjectResult) -> ChartInsight:
    s = r.frames["structure"]
    vals = {
        STRUCT_LABELS[c]: float(s[c].dropna().iloc[-1])
        for c in s
        if c in STRUCT_LABELS and not s[c].dropna().empty
    }
    if not vals:
        return _none("no curve data")
    fig = mc.bars(
        list(vals),
        list(vals.values()),
        title="Latest structure as % of the far contract (> 0 = inverted)",
        y_title="% of far contract",
    )
    inverted = [k for k, v in vals.items() if v > 0]
    return ChartInsight(
        fig,
        f"Inverted today: {', '.join(inverted) if inverted else 'none'}. "
        + (
            "These markets pay for prompt availability, a sign of nearby tightness."
            if inverted
            else "Every curve is in carry: no prompt shortage priced."
        ),
    )
