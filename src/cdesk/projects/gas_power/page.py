"""gas_power tabs: every chart is explained from first principles (ui.chart_block)."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import BaseModel

from cdesk.core.units import EF_COAL, EF_GAS
from cdesk.projects.base import ProjectResult
from cdesk.projects.gas_power import charts
from cdesk.projects.gas_power.params import GasPowerParams
from cdesk.ui import components as ui
from cdesk.ui import mechanism as mc

EMPTY = pd.Series(dtype=float)


def _col(frame: pd.DataFrame, col: str) -> pd.Series:
    return frame[col].dropna() if col in frame else EMPTY


def _lng(r: ProjectResult, p: GasPowerParams) -> None:
    f = r.frames["lng"]
    ttf, cost = _col(f, "ttf_usd"), _col(f, "delivered_cost")
    ui.chart_block(
        "gp-l1",
        ui.ts_chart(
            f,
            ["ttf_usd", "delivered_cost"],
            title="TTF vs delivered cost of US LNG (ex-tolling)",
            y_title="USD/MMBtu",
            labels={"ttf_usd": "TTF in USD", "delivered_cost": "1.15×HH + shipping + regas"},
        ),
        title="TTF vs the variable cost of US LNG",
        context="A US LNG offtaker buys feed gas at Henry Hub, liquefies it, ships it to Europe and sells it at the Dutch TTF hub.",
        explanation=(
            "First put both prices in the same unit. TTF trades in EUR per MWh; one MWh is 3.41214 MMBtu and EURUSD is dollars per euro, so `TTF × EURUSD ÷ 3.41214` gives USD/MMBtu. "
            f"The variable cost of a cargo is the feed gas at {p.hh_multiplier:g} × Henry Hub (the standard US contract formula; the extra 15 % covers fuel used in liquefaction), plus ⚠ shipping and ⚠ regasification. "
            "The tolling fee is left out on purpose (see below)."
        ),
        formulas=[
            "ttf_usd = ttf × eurusd / 3.41214",
            f"delivered_cost = {p.hh_multiplier:g} × hh + shipping + regas",
        ],
        insight=f"TTF is {ttf.iloc[-1]:.2f} USD/MMBtu against a variable cost of {cost.iloc[-1]:.2f}, so Europe pays {ttf.iloc[-1] / cost.iloc[-1]:.1f}× what it costs to deliver a US cargo."
        if len(ttf) and len(cost)
        else "",
    )
    nb = _col(f, "variable_netback")
    ui.chart_block(
        "gp-l2",
        ui.ts_chart(
            f,
            ["variable_netback", "full_margin"],
            title="US LNG netback to Europe",
            y_title="USD/MMBtu",
            zero_line=True,
            regime=f["variable_netback"] > 0,
            regime_labels=("cargo lifts", "cancellation zone"),
            labels={
                "variable_netback": "variable netback",
                "full_margin": "full margin (after tolling)",
            },
        ),
        title="Netback: lift or cancel?",
        context="When Europe pays too little, US offtakers cancel cargoes, as in summer 2020, when US offtakers cancelled well over a hundred cargoes.",
        explanation=(
            "The **tolling fee** (⚠ 2.75 USD/MMBtu) is paid to the liquefaction plant whether or not the cargo lifts: once contracted, it is sunk. "
            "A sunk cost cannot change a decision, so lifting depends only on the **variable netback** = TTF − variable cost. Below zero, it is cheaper to pay the fee and cancel (red shading). "
            "The **full margin**, after tolling, answers a different question: does the contract as a whole make money?"
        ),
        formulas=[
            "variable_netback = ttf_usd − delivered_cost",
            "full_margin = variable_netback − tolling",
        ],
        insight=f"{mc.level(nb, 'USD/MMBtu', 'The variable netback')}. {mc.sign_history(nb, 'positive (cargoes lift)', 'negative (cancellation zone)')}."
        if len(nb)
        else "",
    )
    b = charts.netback_build(r, p)
    ui.chart_block(
        "gp-l3",
        b.figure,
        title="One MMBtu of US LNG sold at TTF",
        context="Which cost would have to move to put cargoes at risk?",
        explanation="Start from TTF in USD and subtract each cost per MMBtu: feed gas, shipping and regas give the variable netback; subtracting the sunk tolling fee gives the full margin. Inverting the formula gives the TTF level at which cargoes would start being cancelled.",
        insight=b.insight,
    )


def _srmc(r: ProjectResult, p: GasPowerParams) -> None:
    f = r.frames["switching"]
    gas, coal = _col(f, "srmc_gas"), _col(f, "srmc_coal")
    ui.chart_block(
        "gp-s1",
        ui.ts_chart(
            f,
            ["srmc_gas", "srmc_coal"],
            title="Short-run marginal cost of power incl. carbon",
            y_title="EUR/MWh_e",
            labels={"srmc_gas": "gas (CCGT)", "srmc_coal": "coal"},
        ),
        title="Short-run marginal cost of a gas and a coal plant",
        context="European power is dispatched cheapest-first, so whether gas or coal runs is decided by their short-run marginal cost (SRMC): the cash cost of one more MWh of power.",
        explanation=(
            f"A plant with efficiency η burns 1/η MWh of fuel per MWh of power. The gas cost is TTF ÷ {p.gas_eff:g}. Coal is quoted in USD per tonne, so convert to EUR and divide by the energy in a tonne (6.978 MWh for API2 6,000 kcal/kg coal) and by {p.coal_eff:g}. "
            f"Burning fuel emits CO₂ (0.3406 t per MWh of coal heat, 0.2020 for gas), and each tonne needs one EUA permit, so carbon adds `EUA × emission factor ÷ η`. "
            "The efficiencies are ⚠ typical-plant values."
        ),
        formulas=[
            "coal_fuel = coal / eurusd / 6.978 / coal_eff",
            "gas_fuel = ttf / gas_eff",
            "srmc = fuel + eua × emission_factor / efficiency",
        ],
        insight=f"Gas costs {gas.iloc[-1]:.1f} and coal {coal.iloc[-1]:.1f} EUR/MWh_e: {'coal' if coal.iloc[-1] < gas.iloc[-1] else 'gas'} is cheaper to run by {abs(gas.iloc[-1] - coal.iloc[-1]):.1f} EUR/MWh_e."
        if len(gas) and len(coal)
        else "",
    )
    gf, cf = _col(f, "gas_fuel"), _col(f, "coal_fuel")
    ui.chart_block(
        "gp-s2",
        ui.ts_chart(
            f,
            ["gas_fuel", "coal_fuel"],
            title="Fuel cost only (no carbon)",
            y_title="EUR/MWh_e",
            labels={"gas_fuel": "gas", "coal_fuel": "coal"},
        ),
        title="Fuel cost only",
        context="Separating fuel from carbon shows how much of the gas–coal gap carbon pricing is closing.",
        explanation="The same SRMC with the carbon term removed. The vertical gap between these lines is the fuel disadvantage of gas, which carbon has to overcome for gas to run first.",
        formulas=["fuel_gap = gas_fuel − coal_fuel"],
        insight=f"On fuel alone gas is {gf.iloc[-1] - cf.iloc[-1]:+.1f} EUR/MWh_e versus coal."
        if len(gf) and len(cf)
        else "",
    )


def _switching(r: ProjectResult, p: GasPowerParams) -> None:
    f = r.frames["switching"]
    ic, ig = EF_COAL / p.coal_eff, EF_GAS / p.gas_eff
    lines = charts.srmc_lines(r, p)
    ui.chart_block(
        "gp-w0",
        lines.figure,
        title="Why there is a switching price",
        context="The SRMC of each plant is a straight line in the carbon price, and the two lines cross.",
        explanation=(
            f"`SRMC = fuel + EUA × emission factor / efficiency` is linear in the EUA price. The intercept is the fuel cost; the slope is the carbon intensity per MWh of power: {ic:.2f} t/MWh for coal against {ig:.2f} for gas. "
            "Coal starts cheaper but rises faster, so the lines cross at one EUA price, the **switching price**. Above it gas is cheaper to run; below it coal is."
        ),
        formulas=["switch_eua = (gas_fuel − coal_fuel) / (int_coal − int_gas)"],
        insight=lines.insight,
    )
    eua, sw = _col(f, "eua"), _col(f, "switch_eua")
    ui.chart_block(
        "gp-w1",
        ui.ts_chart(
            f,
            ["eua", "switch_eua"],
            title="EUA price vs coal-to-gas switching price",
            y_title="EUR/t CO₂",
            labels={"eua": "EUA (MO1)", "switch_eua": "switching price"},
        ),
        title="EUA vs the switching price over time",
        context="The switching price moves every day with gas and coal prices, while the EUA price moves with the carbon market.",
        explanation="The orange line solves `srmc_gas = srmc_coal` for the EUA price on each day. When TTF spikes, it shoots up, because carbon would need to be very expensive for gas to beat coal. EUA prints before April 2008 (Phase I permits, which collapsed to €0.01) are excluded by a data override.",
        insight=f"EUA {eua.iloc[-1]:.0f} vs switching price {sw.iloc[-1]:.0f} EUR/t."
        if len(eua) and len(sw)
        else "",
    )
    gap = _col(f, "eua_gap")
    ui.chart_block(
        "gp-w2",
        ui.ts_chart(
            f,
            ["eua_gap"],
            title="EUA − switching price",
            y_title="EUR/t CO₂",
            zero_line=True,
            regime=f["eua_gap"] > 0,
            regime_labels=("gas ahead of coal", "coal ahead of gas"),
        ),
        title="EUA gap: who runs first",
        context="One number tells a power trader which fuel sets the margin.",
        explanation="Gap = EUA − switching price. Positive means carbon is expensive enough that gas runs ahead of coal (green); negative means coal is cheaper even after paying for its extra CO₂ (red).",
        formulas=["eua_gap = eua − switch_eua"],
        insight=f"{mc.level(gap, 'EUR/t', 'The EUA gap', 0)}. {mc.sign_history(gap, 'positive (gas first)', 'negative (coal first)')}."
        if len(gap)
        else "",
    )


def _spreads(r: ProjectResult) -> None:
    s = r.frames["spreads"]
    nbp = _col(s, "nbp_ttf")
    ui.chart_block(
        "gp-x1",
        ui.ts_chart(s, ["nbp_ttf"], title="NBP − TTF", y_title="USD/MMBtu", zero_line=True),
        title="NBP − TTF",
        context="The UK (NBP) and Dutch (TTF) hubs are linked by interconnectors and compete for the same LNG cargoes.",
        explanation=(
            "NBP trades in pence per therm. Divide by 100 to get pounds, multiply by GBPUSD to get dollars, and divide by 0.1 because a therm is 0.1 MMBtu; that gives USD/MMBtu, the same unit as TTF in USD. "
            "The spread is the price of moving gas between the two systems: a lasting discount pushes UK gas to the Continent. "
            "SA1 is a *seasonal* UK contract while TZT1 is month-ahead, so the level mixes delivery periods. Read changes more than levels. SA1 stops on 2026-08-07."
        ),
        formulas=["nbp_usd = nbp / 100 × gbpusd / 0.1", "nbp_ttf = nbp_usd − ttf_usd"],
        insight=f"{mc.level(nbp, 'USD/MMBtu', 'NBP − TTF')}." if len(nbp) else "",
    )
    y = charts.nbp_years(r)
    ui.chart_block(
        "gp-x1y",
        y.figure,
        title="NBP − TTF by year",
        context="Interconnector flows and UK LNG imports set a yearly regime for the spread.",
        explanation="Calendar-year averages smooth out seasonal swings, and the median year gives a reference for 'normal'.",
        insight=y.insight,
    )
    t = _col(s, "ttf_m1_m2")
    ui.chart_block(
        "gp-x2",
        ui.ts_chart(
            s,
            ["ttf_m1_m2", "ttf_phys_basis"],
            title="TTF prompt spread and physical basis (> 0 = prompt premium)",
            y_title="EUR/MWh",
            zero_line=True,
            labels={"ttf_m1_m2": "TTF M1 − M2", "ttf_phys_basis": "physical month-ahead − TZT1"},
        ),
        title="TTF prompt spread and physical basis",
        context="The front of the gas curve prices storage: European storage is filled in summer and drawn in winter.",
        explanation=(
            "M1 − M2 > 0 (backwardation) means the market pays more for gas now than next month, which rewards withdrawing from storage. Contango (< 0) pays whoever injects gas and holds it. "
            "The physical basis compares a physical month-ahead assessment (TTFG1MON) with the futures front month (TZT1): close to zero when futures and physical delivery agree. It has only about one year of history."
        ),
        formulas=["ttf_m1_m2 = ttf − ttf2", "ttf_phys_basis = ttf_phys − ttf"],
        insight=f"{mc.level(t, 'EUR/MWh', 'TTF M1 − M2')}." if len(t) else "",
    )
    h = _col(s, "hh_m1_m2")
    ui.chart_block(
        "gp-x3",
        ui.ts_chart(
            s,
            ["hh_m1_m2"],
            title="Henry Hub M1 − M2 (> 0 = prompt premium)",
            y_title="USD/MMBtu",
            zero_line=True,
        ),
        title="Henry Hub prompt spread",
        context="The same storage logic applies to US gas, which also sets the feed-gas cost of every US LNG cargo.",
        explanation="Henry Hub front month minus second month. Positive means prompt tightness (cold snaps, LNG feed-gas demand); negative means a surplus that pays storage injection. It jumps at every monthly roll.",
        formulas=["hh_m1_m2 = hh − hh2"],
        insight=f"{mc.level(h, 'USD/MMBtu', 'HH M1 − M2', 3)}." if len(h) else "",
    )


def render(result: ProjectResult, params: BaseModel) -> None:
    """LNG netback, clean spark vs dark SRMC, switching, NBP−TTF & prompt spreads."""
    assert isinstance(params, GasPowerParams)
    tabs = st.tabs(
        [
            "LNG netback",
            "Clean spark vs dark SRMC",
            "Switching EUA vs MO1",
            "NBP−TTF & prompt spreads",
        ]
    )
    with tabs[0]:
        _lng(result, params)
    with tabs[1]:
        _srmc(result, params)
    with tabs[2]:
        _switching(result, params)
    with tabs[3]:
        _spreads(result)
