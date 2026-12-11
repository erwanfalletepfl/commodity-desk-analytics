"""oilseed_crush tabs: every chart is explained from first principles (ui.chart_block)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import BaseModel

from cdesk.projects.base import ProjectResult
from cdesk.projects.oilseed_crush import charts
from cdesk.projects.oilseed_crush.params import OilseedCrushParams
from cdesk.ui import components as ui
from cdesk.ui import mechanism as mc

EMPTY = pd.Series(dtype=float)


def _col(frame: pd.DataFrame, col: str) -> pd.Series:
    return frame[col].dropna() if col in frame else EMPTY


def _margins(r: ProjectResult, p: OilseedCrushParams) -> None:
    us, cn, ex = r.frames["us"], r.frames["china"], r.frames["china_ex_premium"]
    board = _col(us, "us_board_crush_usd_bu")
    ui.chart_block(
        "oc-us",
        ui.ts_chart(
            us, ["us_board_crush_usd_bu"], title="US board crush", y_title="USD/bu", zero_line=True
        ),
        title="US board crush",
        context="A US crusher buys soybeans and sells meal and oil. The CBOT 'board crush' is the margin it can lock in with futures.",
        explanation=(
            "One 60 lb bushel yields about 44 lb of 48 % protein meal and 11 lb of oil (the remaining ~5 lb is hulls and moisture). "
            "Meal trades in USD per short ton (2,000 lb), so 44 lb is 0.022 short tons; oil trades in cents per lb, so 11 lb is worth `oil × 11 / 100` dollars. "
            "Subtract the bean, which trades in cents per bushel (`soy / 100`). The result is the gross spread the futures market pays for turning one bushel into products, before plant costs."
        ),
        formulas=["us_board_crush_usd_bu = meal × 0.022 + oil × 11 / 100 − soy / 100"],
        insight=f"{mc.level(board, 'USD/bu', 'The board crush')}; {mc.change(board, 365, 'USD/bu')}.",
    )
    b = charts.us_build(r)
    ui.chart_block(
        "oc-us-b",
        b.figure,
        title="One bushel crushed at CBOT prices",
        context="Which product pays for the bean?",
        explanation="Value the meal and oil from one bushel, add them up, then subtract the bean. The split between meal and oil value tells you whether crush demand is driven by feed (meal) or by biofuel and food (oil).",
        insight=b.insight,
    )
    m = _col(cn, "cn_crush_usd_t")
    ui.chart_block(
        "oc-cn",
        ui.ts_chart(
            cn,
            ["cn_crush_usd_t"],
            title="China crush margin on imported Brazilian beans",
            y_title="USD/t",
            zero_line=True,
            regime=cn["buy_window"],
            regime_labels=("buying window", "no window"),
        )
        if len(m)
        else None,
        title="China crush margin (Brazilian beans)",
        context="China imports most of its soybeans and crushes them for meal (animal feed) and oil (cooking). Whether that crush pays drives Chinese buying of Brazilian and US cargoes.",
        explanation=(
            "Per tonne of beans, a Chinese crusher gets 78.5 % meal and 18.5 % oil (⚠ yields), sold on the Dalian exchange in CNY/t. "
            "From that product value, subtract the landed cost of the beans (built in the decomposition tab) and a ⚠ 150 CNY/t processing cost. "
            "The margin is computed in CNY, the crusher's currency, and divided by USDCNY only so it can be compared with other origins. "
            "Green shading marks a **buying window**: the margin has been above the threshold for at least 10 consecutive days."
        ),
        formulas=[
            "cn_crush_cny_t = meal_yield × cn_meal + oil_yield × cn_oil − landed_cny_t − processing",
            "cn_crush_usd_t = cn_crush_cny_t / usdcny",
        ],
        insight=f"{mc.level(m, 'USD/t', 'The China margin', 0)}. {mc.sign_history(m, 'positive', 'negative')}."
        if len(m)
        else "",
    )
    mb = charts.margin_build(r)
    ui.chart_block(
        "oc-cn-b",
        mb.figure,
        title="One tonne of Brazilian beans crushed in China",
        context="How far is the crusher from breaking even?",
        explanation="Product value (meal + oil) minus landed beans minus processing equals the margin. Setting the margin to zero gives the landed cost at which crushing breaks even, a number a seller of Brazilian cargoes can quote directly.",
        insight=mb.insight,
    )
    w = charts.window_mechanism(r, p)
    ui.chart_block(
        "oc-win",
        w.figure,
        title="How the buying window is triggered",
        context="One positive day is not a buying signal: crushers book cargoes six to eight weeks ahead and need a margin that holds.",
        explanation=(
            "A counter adds one for each day the margin is above the threshold and resets to zero on any day below it. "
            f"The window opens only once the counter reaches {p.buy_window_min_days} consecutive days. This filters out single-day noise, at the cost of a lag of that many days."
        ),
        formulas=[
            f"buy_window = margin > {p.buy_window_threshold_usd_t:g} USD/t for ≥ {p.buy_window_min_days} consecutive days"
        ],
        insight=w.insight,
    )
    e = _col(ex, "cn_crush_usd_t")
    ui.chart_block(
        "oc-ex",
        ui.ts_chart(
            ex,
            ["cn_crush_usd_t"],
            title="China crush margin ex-premium (longer history)",
            y_title="USD/t",
            zero_line=True,
        )
        if len(e)
        else None,
        title="China margin, ex-premium",
        context="The Paranaguá premium series only starts in 2018 and has gaps, while freight runs from 2016.",
        explanation="Dropping the FOB premium term gives a margin computable on the longer history. It overstates the true margin by exactly the premium, since the premium is a cost. Use it to compare *changes* across a longer period, not to read the level.",
        formulas=["landed_ex_premium = (soy_usd_t + freight) × usdcny × (1 + tariff) × (1 + vat)"],
        insight=f"{mc.level(e, 'USD/t', 'The ex-premium margin', 0)}." if len(e) else "",
    )


def _decomposition(r: ProjectResult, p: OilseedCrushParams) -> None:
    cn = r.frames["china"]
    lb = charts.landed_build(r, p)
    ui.chart_block(
        "oc-land",
        lb.figure,
        title="From CBOT to a Chinese crusher's gate",
        context="The landed cost of a Brazilian cargo is a chain of prices, FX and taxes. Each link is a lever a trader can negotiate or hedge.",
        explanation=(
            "Start from CBOT soybeans converted to USD per tonne (cents/bu ÷ 100 × 36.7437 bu/t). "
            "Add the **Paranaguá FOB basis**, the market price of Brazilian origin over CBOT, to get FOB Brazil. "
            "Add Santos→North China Panamax freight to get the delivered (CFR) price. "
            "Convert to CNY, then apply the 3 % tariff (MFN rate, Brazil origin) and 9 % VAT. VAT is charged on the duty-paid value, so the two taxes **compound**: `× 1.03 × 1.09`, not `× 1.12`."
        ),
        formulas=[
            "landed_cny_t = (soy_usd_t + premium + freight) × usdcny × (1 + tariff/100) × (1 + vat/100)"
        ],
        insight=lb.insight,
    )
    if cn.empty:
        return
    mo = cn[["meal_value", "oil_value", "landed_cny_t"]].resample("ME").mean()
    fig = go.Figure(
        [
            go.Bar(x=mo.index, y=mo["meal_value"], name="meal value (yield × DCE meal)"),
            go.Bar(x=mo.index, y=mo["oil_value"], name="oil value (yield × DCE oil)"),
            go.Scatter(
                x=mo.index,
                y=mo["landed_cny_t"],
                name="landed cost incl. tariff & VAT",
                mode="lines",
            ),
        ]
    )
    fig.update_layout(
        barmode="stack",
        title="What a crusher earns vs what beans cost (monthly average)",
        yaxis_title="CNY/t of beans",
        bargap=0.1,
    )
    gap = (mo["meal_value"] + mo["oil_value"] - mo["landed_cny_t"]).dropna()
    ui.chart_block(
        "oc-dec",
        fig,
        title="Product value vs landed cost over time",
        context="A margin can move because product prices moved or because bean costs moved. This chart shows which.",
        explanation="The stacked bars are the monthly averages of the meal and oil value per tonne of beans; the line is the landed bean cost. Where the bars sit above the line, the crusher earns more than processing costs on average. Daily values are averaged by month so the composition is readable.",
        insight=(
            f"In the last month, product value {'exceeded' if gap.iloc[-1] >= 0 else 'fell short of'} landed cost by {abs(gap.iloc[-1]):,.0f} CNY/t (before processing); the best month in this window was {gap.idxmax().strftime('%Y-%m')} at {gap.max():+,.0f}."
        )
        if len(gap)
        else "",
    )


def _origin(r: ProjectResult) -> None:
    o = r.frames["origin"]
    brl, fob = _col(o, "soy_brl_t"), _col(o, "fob_paranagua_brl_t")
    ui.chart_block(
        "oc-brl",
        ui.ts_chart(
            o,
            ["soy_brl_t", "fob_paranagua_brl_t"],
            title="Brazilian farmer lens",
            y_title="BRL/t",
            labels={
                "soy_brl_t": "CBOT in BRL",
                "fob_paranagua_brl_t": "Paranaguá FOB (CBOT + basis) in BRL",
            },
        ),
        title="What a Brazilian farmer is offered",
        context="Farmers sell when the price *in their own currency* is attractive. A weak real can make beans expensive in BRL even while CBOT falls.",
        explanation="Convert CBOT (USD/t) into reais with USDBRL (reais per dollar, so multiply). Adding the Paranaguá basis gives the export price at the Brazilian port, which is closer to what the farmer actually receives than CBOT alone. Rising BRL prices typically speed up farmer selling and pressure the Paranaguá premium.",
        formulas=[
            "soy_brl_t = soy_usd_t × usdbrl",
            "fob_paranagua_brl_t = (soy_usd_t + premium) × usdbrl",
        ],
        insight=(
            f"{mc.level(brl, 'BRL/t', 'CBOT in reais', 0)}; {mc.change(brl, 365, 'BRL/t')}."
            + (
                f" The port price adds {fob.iloc[-1] - brl.reindex(fob.index).iloc[-1]:+,.0f} BRL/t of premium."
                if len(fob)
                else ""
            )
        )
        if len(brl)
        else "",
    )
    ars = _col(o, "soy_ars_t")
    ui.chart_block(
        "oc-ars",
        ui.ts_chart(o, ["soy_ars_t"], title="Argentine farmer lens: CBOT in ARS", y_title="ARS/t"),
        title="What an Argentine farmer is offered",
        context="Argentina is the largest soymeal and soyoil exporter. Its farmers hoard beans as an inflation hedge and sell when the peso price jumps.",
        explanation="Same conversion with USDARS. The peso's repeated devaluations dominate this line, so read it for selling *triggers* (sharp peso jumps), not for levels. Export taxes and the official/parallel FX gap are not modelled.",
        formulas=["soy_ars_t = soy_usd_t × usdars"],
        insight=f"{mc.level(ars, 'ARS/t', 'CBOT in pesos', 0)}; {mc.change(ars, 365, 'ARS/t')}."
        if len(ars)
        else "",
    )


def _nongmo(r: ProjectResult) -> None:
    cn = r.frames["china"]
    ng = _col(cn, "nongmo_premium_cny_t")
    ui.chart_block(
        "oc-ng",
        ui.ts_chart(
            cn,
            ["nongmo_premium_cny_t"],
            title="DCE No.1 (non-GMO) beans minus landed imported beans",
            y_title="CNY/t",
            zero_line=True,
        )
        if len(ng)
        else None,
        title="Non-GMO premium",
        context="DCE No.1 soybeans (AK1) are domestic, non-GMO, food-grade beans; imported GMO beans are the crushing substitute.",
        explanation="Subtracting the landed cost of imported beans from the domestic non-GMO price gives the premium food buyers (tofu, soy milk) pay for non-GMO origin above crushing value. It responds to the Chinese harvest and state reserve policy, not to the import margin.",
        formulas=["nongmo_premium_cny_t = cn_soy1 − landed_cny_t"],
        insight=f"{mc.level(ng, 'CNY/t', 'The premium', 0)}." if len(ng) else "",
    )
    y = charts.nongmo_years(r)
    ui.chart_block(
        "oc-ng-y",
        y.figure,
        title="Non-GMO premium by year",
        context="Harvest cycles make this premium seasonal and year-dependent.",
        explanation="Calendar-year averages remove the within-year noise and show whether domestic food-grade beans are scarcer than usual relative to imports.",
        insight=y.insight,
    )


def _freight(r: ProjectResult) -> None:
    f = r.frames["freight_premium"]
    both = f[["pmax", "p8"]].dropna() if {"pmax", "p8"} <= set(f.columns) else pd.DataFrame()
    ui.chart_block(
        "oc-fr",
        ui.ts_chart(
            f,
            ["pmax", "p8"],
            title="Santos→China freight",
            y_title="USD/t",
            labels={"pmax": "Pmax Santos→N China (spot index)", "p8": "P8 FFA M0 (Santos→Qingdao)"},
        ),
        title="Santos → China freight: two measures",
        context="Freight is the second-largest component of landed cost after the bean itself, and it moves faster.",
        explanation=(
            "**Pmax Santos→North China** is a spot index (what a ship costs today) and is the freight input here, because it runs continuously since 2016. "
            "**P8** is the Baltic FFA for Santos→Qingdao (the market's price for this month's average). It is kept as a cross-check: it has no prints between November 2022 and January 2025, and its 2021 prints were in USD/day, which the data overrides remove."
        ),
        insight=(
            f"Where both exist ({len(both):,} days), Pmax averages {(both['pmax'] - both['p8']).mean():+.2f} USD/t vs P8. Levels correlate at {both['pmax'].corr(both['p8']):.2f} but weekly changes only at {both.resample('W').last().diff().corr().iloc[0, 1]:.2f}: the proxy tracks the freight *level* well, not its week-to-week moves."
        )
        if len(both)
        else "",
    )
    basis = _col(f, "paranagua_basis_usd_t")
    ui.chart_block(
        "oc-bas",
        ui.ts_chart(
            f,
            ["paranagua_basis_usd_t"],
            title="Paranaguá FOB basis over CBOT",
            y_title="USD/t",
            zero_line=True,
        ),
        title="Paranaguá FOB premium",
        context="CBOT is a US price; Brazilian beans trade at a premium or discount to it, set by Brazilian supply and Chinese demand.",
        explanation="The basis is quoted in US cents per bushel over the CBOT reference month. Multiplying by 36.7437 bu/t and dividing by 100 gives USD/t. It is usually high before the Brazilian harvest (Oct–Jan) and low at harvest peak (Mar–May). It references a specific CBOT month while we use the front month, so it is approximate around rolls.",
        formulas=["premium_usd_t = paranagua_basis / 100 × 36.7437"],
        insight=f"{mc.level(basis, 'USD/t', 'The Paranaguá premium')}." if len(basis) else "",
    )


def render(result: ProjectResult, params: BaseModel) -> None:
    """US vs China margin, decomposition, origin FX lens, non-GMO premium, freight & premium."""
    assert isinstance(params, OilseedCrushParams)
    tabs = st.tabs(
        [
            "US vs China margin",
            "China margin decomposition",
            "Origin FX lens",
            "Non-GMO premium",
            "Freight & premium",
        ]
    )
    with tabs[0]:
        _margins(result, params)
    with tabs[1]:
        _decomposition(result, params)
    with tabs[2]:
        _origin(result)
    with tabs[3]:
        _nongmo(result)
    with tabs[4]:
        _freight(result)
