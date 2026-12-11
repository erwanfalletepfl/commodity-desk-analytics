"""gas_power mechanism charts for the in-tab explanations (no Streamlit): one figure + one data-driven insight each."""

from __future__ import annotations

import numpy as np

from cdesk.core.units import EF_COAL, EF_GAS, MMBTU_PER_MWH
from cdesk.projects.base import ProjectResult
from cdesk.projects.gas_power.params import GasPowerParams
from cdesk.ui import mechanism as mc
from cdesk.ui.mechanism import ChartInsight

USD_MMBTU = "USD/MMBtu"
EUA_AXIS_FLOOR = 150.0  # EUR/t: minimum width of the EUA axis in the switching chart
EUA_AXIS_HEADROOM = 1.4  # axis extends 40 % past the larger of current EUA and switch price
EUA_POINTS = 61


def _none(why: str) -> ChartInsight:
    return ChartInsight(None, why)


def netback_build(r: ProjectResult, p: GasPowerParams) -> ChartInsight:
    row = mc.latest(
        r.frames["lng"],
        "ttf_usd",
        "feedgas",
        "variable_netback",
        "full_margin",
        "eurusd",
        "delivered_cost",
    )
    if row is None:
        return _none("no TTF/HH/EURUSD overlap")
    when, x = row
    steps = [
        ("TTF in USD", x["ttf_usd"], "absolute"),
        ("− 1.15 × HH", -x["feedgas"], "relative"),
        ("− shipping", -p.shipping_usd_mmbtu, "relative"),
        ("− regas", -p.regas_usd_mmbtu, "relative"),
        ("= variable netback", x["variable_netback"], "total"),
        ("− tolling (sunk)", -p.tolling_usd_mmbtu, "relative"),
        ("= full margin", x["full_margin"], "total"),
    ]
    fig = mc.waterfall(f"One MMBtu of US LNG sold at TTF ({when.date()})", USD_MMBTU, steps)
    cancel_ttf = x["delivered_cost"] * MMBTU_PER_MWH / x["eurusd"]
    return ChartInsight(
        fig,
        f"Cargoes lift as long as TTF stays above {cancel_ttf:.1f} EUR/MWh (the variable cost of {x['delivered_cost']:.2f} USD/MMBtu at today's FX); TTF is {x['ttf_usd'] * MMBTU_PER_MWH / x['eurusd']:.1f}. The sunk tolling fee does not move that threshold.",
    )


def srmc_lines(r: ProjectResult, p: GasPowerParams) -> ChartInsight:
    row = mc.latest(r.frames["switching"], "coal_fuel", "gas_fuel", "eua", "switch_eua")
    if row is None:
        return _none("no TTF/API2/EUA overlap")
    when, x = row
    ic, ig = EF_COAL / p.coal_eff, EF_GAS / p.gas_eff
    top = max(EUA_AXIS_FLOOR, EUA_AXIS_HEADROOM * max(x["eua"], x["switch_eua"]))
    eua = np.linspace(0, top, EUA_POINTS)
    fig = mc.lines(
        eua,
        {"gas (CCGT)": x["gas_fuel"] + eua * ig, "coal": x["coal_fuel"] + eua * ic},
        title=f"SRMC as a function of the carbon price, today's fuel prices ({when.date()})",
        x_title="EUA price (EUR/t CO₂)",
        y_title="EUR/MWh_e",
        vline=(x["eua"], "EUA today"),
    )
    if 0 < x["switch_eua"] < top:
        fig.add_vline(
            x=x["switch_eua"],
            line_dash="dash",
            annotation_text="switching price",
            annotation_position="bottom right",
        )
    lead = "gas" if x["eua"] > x["switch_eua"] else "coal"
    return ChartInsight(
        fig,
        f"Each EUR of carbon adds {ic:.2f} EUR/MWh to coal but only {ig:.2f} to gas. Today gas costs {x['gas_fuel'] - x['coal_fuel']:.1f} EUR/MWh more in fuel, so the lines cross at {x['switch_eua']:.0f} EUR/t; with EUAs at {x['eua']:.0f}, **{lead}** is ahead in the merit order.",
    )


def nbp_years(r: ProjectResult) -> ChartInsight:
    s = r.frames["spreads"]["nbp_ttf"].dropna() if "nbp_ttf" in r.frames["spreads"] else None
    if s is None or s.empty:
        return _none("NBP or GBPUSD has no data")
    yearly = mc.annual_mean(s)
    fig = mc.bars(
        [str(y) for y in yearly.index],
        yearly.to_list(),
        title="NBP − TTF, annual average",
        y_title=USD_MMBTU,
    )
    return ChartInsight(
        fig,
        f"{yearly.index[-1]} averages {yearly.iloc[-1]:+.2f} USD/MMBtu against a {yearly.median():+.2f} median of annual averages: NBP has been at a {'discount' if yearly.iloc[-1] < 0 else 'premium'} to TTF this year, which pushes UK gas {'towards the Continent' if yearly.iloc[-1] < 0 else 'to stay at home'}.",
    )
