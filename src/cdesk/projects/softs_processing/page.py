"""softs_processing tabs: every chart is explained from first principles (ui.chart_block)."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import BaseModel

from cdesk.core.curves import load_calendars, roll_dates
from cdesk.projects.base import ProjectResult
from cdesk.projects.softs_processing import charts
from cdesk.projects.softs_processing.params import SoftsProcessingParams
from cdesk.ui import components as ui
from cdesk.ui import mechanism as mc

EMPTY = pd.Series(dtype=float)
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
RECENT_YEARS = 3


def _col(frame: pd.DataFrame, col: str) -> pd.Series:
    return frame[col].dropna() if col in frame else EMPTY


def _white(r: ProjectResult, p: SoftsProcessingParams) -> None:
    f = r.frames["sugar"]
    if f.empty:
        st.warning("No QW1/SB1 overlap.")
        return
    cal = load_calendars()
    start = max(
        pd.Timestamp(f.index.max()) - pd.DateOffset(years=RECENT_YEARS), pd.Timestamp(f.index.min())
    )
    rolls = [
        *roll_dates(cal["sugar11"], start, f.index.max()),
        *roll_dates(cal["white_sugar"], start, f.index.max()),
    ]
    wp = _col(f, "white_premium")
    ui.chart_block(
        "sp-w1",
        ui.ts_chart(
            f[f.index >= start],
            ["white_premium", "refining_margin"],
            title="White premium and refining margin (last 3 years, dotted = SB/QW rolls)",
            y_title="USD/t",
            zero_line=True,
            rolls=rolls,
            labels={
                "white_premium": "white premium (QW1 − SB1)",
                "refining_margin": "refining margin",
            },
        ),
        title="White premium and refining margin",
        context="A destination refinery (Middle East, Asia, North Africa) buys raw cane sugar and sells refined white sugar. Its margin decides how much raw sugar it takes.",
        explanation=(
            "Raw sugar (ICE #11) trades in cents per lb; white sugar (ICE London #5) in USD per tonne. Convert raw to USD/t with `c/lb ÷ 100 × 2,204.62 lb/t`. "
            f"The white premium (white − raw) is the market's price for the refining step. Subtracting the ⚠ {p.refining_cost_usd_t:.0f} USD/t refining cost (energy, sugar losses, capital) gives the refiner's margin. "
            "The two generic fronts point to different delivery months (white H-K-Q-V-Z, raw H-K-N-V), so the premium jumps at rolls; the dotted lines mark the approximate roll dates."
        ),
        formulas=[
            "sb_usd_t = sb1 / 100 × 2204.62262",
            "white_premium = qw − sb_usd_t",
            "refining_margin = white_premium − refining_cost",
        ],
        insight=f"{mc.level(wp, 'USD/t', 'The white premium', 0)}.",
    )
    b = charts.white_build(r, p)
    ui.chart_block(
        "sp-w-b",
        b.figure,
        title="Refining one tonne, today",
        context="How far is the white premium from covering the refining cost?",
        explanation="Start from white sugar, subtract raw sugar to get the premium, then subtract the refining cost to get the margin.",
        insight=b.insight,
    )
    m = _col(f, "refining_margin")
    ui.chart_block(
        "sp-w2",
        ui.ts_chart(
            f,
            ["refining_margin"],
            title="Refining margin, full history",
            y_title="USD/t",
            zero_line=True,
            regime=f["refining_margin"] > 0,
            regime_labels=("refining pays", "refining loses"),
        ),
        title="Refining margin since 1990",
        context="Over the long run, refiners cut runs when the margin is negative, which weakens raw-sugar demand.",
        explanation="The same margin over the full history. The green and red shading shows the regimes where refining paid or lost money. The refining cost is a constant ⚠ parameter, so a structural change in energy costs shifts the true zero line.",
        insight=f"{mc.sign_history(m, 'positive', 'negative')}.",
    )


def _ethanol(r: ProjectResult, p: SoftsProcessingParams) -> None:
    f = r.frames["ethanol"]
    sug, par = _col(f, "sugar_net_c_lb"), _col(f, "ethanol_parity_c_lb")
    ui.chart_block(
        "sp-e1",
        ui.ts_chart(
            f,
            ["sugar_net_c_lb", "ethanol_parity_c_lb"],
            title="Raw sugar vs hydrous-ethanol parity",
            y_title="USc/lb",
            labels={
                "sugar_net_c_lb": "SB1 (net of fobbing)",
                "ethanol_parity_c_lb": "ethanol parity (sugar-equivalent)",
            },
        ),
        title="Sugar vs ethanol parity",
        context="Each day, Brazilian mills choose how much of their cane's sugar content (TRS, or ATR in Portuguese) to turn into sugar and how much into hydrous ethanol. That choice sets the floor under world sugar prices.",
        explanation=(
            "Compare both products **per unit of the same raw material**. The CONSECANA factors (⚠) say one tonne of raw sugar needs 1,049.5 kg of TRS and one m³ of hydrous ethanol needs 1,691.3 kg. "
            "So the TRS in one tonne of sugar could instead make `1049.5 / 1691.3 × 1000 ≈ 620` litres of ethanol. "
            "Value those litres at the CEPEA Paulínia price (BRL/m³ ÷ 1000 = BRL/l), convert to USD with USDBRL and to cents/lb: that is the sugar price at which the mill is indifferent, the **parity**."
        ),
        formulas=[
            "litres_per_t = atr_kg_per_t_sugar / atr_kg_per_m3_hydrous × 1000",
            "ethanol_parity_c_lb = ethanol × (1 − tax) / 1000 × litres_per_t / usdbrl × 100 / 2204.62262",
        ],
        insight=f"SB1 is {sug.iloc[-1]:.2f} vs an ethanol parity of {par.iloc[-1]:.2f} USc/lb."
        if len(sug) and len(par)
        else "",
    )
    prem = _col(f, "sugar_ethanol_premium_c_lb")
    ui.chart_block(
        "sp-e2",
        ui.ts_chart(
            f,
            ["sugar_ethanol_premium_c_lb"],
            title="Sugar minus ethanol parity",
            y_title="USc/lb",
            zero_line=True,
            regime=f["sugar_ethanol_premium_c_lb"] > 0,
            regime_labels=("sugar pays more", "ethanol pays more"),
        ),
        title="Sugar premium over ethanol",
        context="The sign of this spread is the mill's production-mix signal.",
        explanation="Sugar (net of ⚠ fobbing costs) minus ethanol parity. Positive means sugar pays more, so mills maximise sugar and add to world supply. Negative means ethanol pays more, so mills divert cane to ethanol, removing sugar supply. That is why ethanol parity acts as a floor under SB. The comparison is gross: Paulínia ethanol is a delivered domestic price and SB1 is FOB Santos.",
        formulas=["sugar_ethanol_premium_c_lb = sb1 − fobbing − ethanol_parity_c_lb"],
        insight=f"{mc.level(prem, 'USc/lb', 'The sugar premium')}. {mc.sign_history(prem, 'positive (sugar-max)', 'negative (ethanol-max)')}."
        if len(prem)
        else "",
    )
    fx = charts.parity_fx(r, p)
    ui.chart_block(
        "sp-e3",
        fx.figure,
        title="The FX lever: parity as a function of USDBRL",
        context="Ethanol is sold in **reais** at home while sugar is exported in **dollars**, so the exchange rate shifts the mix.",
        explanation="Hold today's ethanol and sugar prices and vary USDBRL. Parity in USD is the BRL ethanol value divided by USDBRL, so it falls as 1/USDBRL: a weaker real lowers ethanol's dollar value and tilts mills to sugar. The crossing with SB1 is the exchange rate at which mills would switch.",
        insight=fx.insight,
    )


def _coffee(r: ProjectResult) -> None:
    f = r.frames["coffee"]
    sp = _col(f, "arabica_robusta_usd_t")
    ui.chart_block(
        "sp-c1",
        ui.ts_chart(
            f, ["arabica_robusta_usd_t"], title="Arabica − robusta", y_title="USD/t", zero_line=True
        ),
        title="Arabica − robusta",
        context="Roasters blend the two species. Arabica is the premium bean; robusta is cheaper and harsher.",
        explanation="Arabica (ICE KC) trades in cents per lb, robusta (ICE London) in USD per tonne. Convert arabica with `c/lb ÷ 100 × 2,204.62` and subtract. The spread is the dollar cost of quality.",
        formulas=["arabica_robusta_usd_t = kc1 / 100 × 2204.62262 − df1"],
        insight=f"{mc.level(sp, 'USD/t', 'The arabica premium', 0)}." if len(sp) else "",
    )
    ratio = _col(f, "arabica_robusta_ratio")
    ui.chart_block(
        "sp-c2",
        ui.ts_chart(
            f, ["arabica_robusta_ratio"], title="Arabica / robusta ratio", y_title="ratio (×)"
        ),
        title="Arabica / robusta ratio",
        context="Roasters substitute on *relative* price, not on the dollar gap.",
        explanation="A 2,000 USD/t spread means little when both prices have doubled. The ratio is scale-free, so it can be compared across decades of very different price levels. A high ratio pushes blends towards robusta.",
        formulas=["ratio = kc_usd_t / df1"],
        insight=f"{mc.level(ratio, '×', 'The ratio')}." if len(ratio) else "",
    )
    y = charts.coffee_ratio(r)
    ui.chart_block(
        "sp-c3",
        y.figure,
        title="The ratio by year",
        context="Is today's relative price unusual?",
        explanation="Calendar-year averages of the ratio, with the median year as the reference.",
        insight=y.insight,
    )


def _cocoa(r: ProjectResult) -> None:
    f = r.frames["cocoa"]
    ui.chart_block(
        "sp-k1",
        ui.ts_chart(
            f,
            ["qc_usd_t", "cc1"],
            title="London vs New York cocoa",
            y_title="USD/t",
            labels={"qc_usd_t": "London (QC1) in USD", "cc1": "New York (CC1)"},
        ),
        title="London vs New York cocoa, in one currency",
        context="Cocoa trades on two exchanges: London in GBP/t and New York in USD/t.",
        explanation="Multiply London by GBPUSD (dollars per pound) to put both in USD/t. Without that conversion the two lines are not comparable, which is why this spread needed the GBPUSD series.",
        formulas=["qc_usd_t = qc1 × gbpusd"],
    )
    sp = _col(f, "cocoa_london_ny_usd_t")
    ui.chart_block(
        "sp-k2",
        ui.ts_chart(
            f,
            ["cocoa_london_ny_usd_t"],
            title="London − New York cocoa",
            y_title="USD/t",
            zero_line=True,
        ),
        title="London − New York spread",
        context="The spread tells merchants which exchange to deliver into.",
        explanation="London's deliverable is mostly West African main crop while New York accepts a wider range of origins, and the two exchanges list different delivery months. The spread therefore reflects origin mix and timing as well as arbitrage.",
        formulas=["cocoa_london_ny_usd_t = qc1 × gbpusd − cc1"],
        insight=f"{mc.level(sp, 'USD/t', 'The spread', 0)}; {mc.change(sp, 365, 'USD/t')}."
        if len(sp)
        else "",
    )


def _structure(r: ProjectResult) -> None:
    s = r.frames["structure"]
    b = charts.structure_latest(r)
    ui.chart_block(
        "sp-s0",
        b.figure,
        title="Today's curve structure, all softs",
        context="Front spreads tell whether a market is short now (inverted) or oversupplied (carry).",
        explanation="Each bar is `(near − far) / far × 100`. Dividing by the far leg puts sugar at 18 c/lb and robusta at 3,000 USD/t on the same scale. Positive means an inversion: the market pays for prompt availability.",
        formulas=["structure = (near − far) / far × 100"],
        insight=b.insight,
    )
    ui.chart_block(
        "sp-s1",
        ui.ts_chart(
            s,
            ["sugar_1_2", "arabica_1_2", "robusta_1_2", "cotton_1_2"],
            title="Front spreads as % of the second month (> 0 = inverted)",
            y_title="% of far contract",
            zero_line=True,
            labels=STRUCT_LABELS,
        ),
        title="Front structure over time",
        context="How long a market stays inverted shows how persistent the shortage is.",
        explanation="The first-to-second-month spread of each soft as a percentage of the second month. These are generic contracts, so each line jumps when the front rolls into the next listed month.",
        insight=f"{mc.level(_col(s, 'arabica_1_2'), '%', 'Arabica KC1/KC2')}."
        if "arabica_1_2" in s
        else "",
    )


def _brl(r: ProjectResult) -> None:
    b = r.frames["brl"]
    sb, kc = _col(b, "sb_brl_t"), _col(b, "kc_brl_t")
    ui.chart_block(
        "sp-b1",
        ui.ts_chart(
            b, ["sb_brl_t"], title="Raw sugar in BRL (producer hedge-selling lens)", y_title="BRL/t"
        ),
        title="Raw sugar in reais",
        context="Brazilian mills sell and hedge sugar in dollars but pay costs in reais. They hedge most actively when the BRL price is high.",
        explanation="Raw sugar in USD/t times USDBRL (reais per dollar). A weaker real lifts the BRL price without any move in New York, which tends to trigger mill hedge selling and pressure SB.",
        formulas=["sb_brl_t = sb1 / 100 × 2204.62262 × usdbrl"],
        insight=f"{mc.level(sb, 'BRL/t', 'Sugar in reais', 0)}; {mc.change(sb, 365, 'BRL/t')}."
        if len(sb)
        else "",
    )
    ui.chart_block(
        "sp-b2",
        ui.ts_chart(b, ["kc_brl_t"], title="Arabica in BRL", y_title="BRL/t"),
        title="Arabica in reais",
        context="Brazil is the largest arabica producer. Farmers sell more when the price in reais is high.",
        explanation="Arabica in USD/t times USDBRL, the price a Brazilian farmer is offered before local basis.",
        formulas=["kc_brl_t = kc1 / 100 × 2204.62262 × usdbrl"],
        insight=f"{mc.level(kc, 'BRL/t', 'Arabica in reais', 0)}." if len(kc) else "",
    )


def render(result: ProjectResult, params: BaseModel) -> None:
    """White premium, ethanol parity, coffee arb, cocoa arb, curve structure, BRL lens."""
    assert isinstance(params, SoftsProcessingParams)
    tabs = st.tabs(
        [
            "White premium",
            "Sugar vs ethanol",
            "Coffee arb",
            "Cocoa London−NY",
            "Curve structure",
            "BRL lens",
        ]
    )
    with tabs[0]:
        _white(result, params)
    with tabs[1]:
        _ethanol(result, params)
    with tabs[2]:
        _coffee(result)
    with tabs[3]:
        _cocoa(result)
    with tabs[4]:
        _structure(result)
    with tabs[5]:
        _brl(result)
