"""vegoil_energy mechanism charts for the in-tab explanations (no Streamlit): one figure + one data-driven insight each."""

from __future__ import annotations

import pandas as pd

from cdesk.core.stats import pct_rank
from cdesk.core.units import CENTS_PER_DOLLAR
from cdesk.projects.base import ProjectResult
from cdesk.projects.toolkit import ordinal
from cdesk.projects.vegoil_energy.params import VegoilEnergyParams
from cdesk.ui import mechanism as mc
from cdesk.ui.mechanism import ChartInsight

ATTRIBUTION_DAYS = 365


def _none(why: str) -> ChartInsight:
    return ChartInsight(None, why)


def pogo_attribution(r: ProjectResult) -> ChartInsight:
    f = r.frames["pogo"].dropna(subset=["palm", "usdmyr", "gasoil", "pogo"])
    if len(f) < 2:
        return _none("no palm/MYR/gasoil overlap")
    t1 = f.index[-1]
    past = f[f.index <= t1 - pd.Timedelta(days=ATTRIBUTION_DAYS)]
    if past.empty:
        return _none("less than one year of history")
    x0, x1 = past.iloc[-1], f.iloc[-1]
    price = (x1["palm"] - x0["palm"]) / x0["usdmyr"]
    fx = x1["palm"] * (1 / x1["usdmyr"] - 1 / x0["usdmyr"])
    gas = -(x1["gasoil"] - x0["gasoil"])
    steps = [
        (f"POGO {past.index[-1].date()}", x0["pogo"], "absolute"),
        ("palm price (MYR)", price, "relative"),
        ("ringgit", fx, "relative"),
        ("gasoil", gas, "relative"),
        (f"POGO {t1.date()}", x1["pogo"], "total"),
    ]
    fig = mc.waterfall("What moved POGO over the last year", "USD/t", steps)
    drivers = sorted(
        (("palm price", price), ("ringgit", fx), ("gasoil", gas)), key=lambda t: -abs(t[1])
    )
    return ChartInsight(
        fig,
        f"POGO moved {x1['pogo'] - x0['pogo']:+,.0f} USD/t in a year. The largest driver was {drivers[0][0]} ({drivers[0][1]:+,.0f}), then {drivers[1][0]} ({drivers[1][1]:+,.0f}) and {drivers[2][0]} ({drivers[2][1]:+,.0f}). A rising gasoil price shows up as a negative bar because it pushes POGO down.",
    )


def boho_build(r: ProjectResult) -> ChartInsight:
    row = mc.latest(r.frames["boho"], "bo_c_gal", "ho", "boho_usd_gal")
    if row is None:
        return _none("no soyoil/heating-oil overlap")
    when, x = row
    steps = [
        ("soybean oil (c/lb × 7.5)", x["bo_c_gal"], "absolute"),
        ("− heating oil", -x["ho"], "relative"),
        ("= BOHO", x["bo_c_gal"] - x["ho"], "total"),
    ]
    fig = mc.waterfall(f"Feedstock vs fuel, per gallon ({when.date()})", "USc/gal", steps)
    v = x["boho_usd_gal"]
    msg = (
        f"Credits must be worth at least {v:.2f} USD/gal for soybean-oil biodiesel to break even against heating oil."
        if v > 0
        else f"Soybean oil is {-v:.2f} USD/gal cheaper than heating oil: blending pays even before credits."
    )
    return ChartInsight(fig, f"BOHO is {v * CENTS_PER_DOLLAR:+.1f} c/gal. {msg}")


def spreads_latest(r: ProjectResult) -> ChartInsight:
    o = r.frames["oils"]
    labels, vals, notes = [], [], []
    for col, name in (
        ("soy_palm_usd_t", "soyoil − palm"),
        ("rapeseed_canola_usd_t", "rapeseed − canola"),
    ):
        s = o[col].dropna() if col in o else pd.Series(dtype=float)
        if len(s):
            labels.append(name)
            vals.append(float(s.iloc[-1]))
            notes.append(f"{name} {s.iloc[-1]:+,.0f} USD/t ({ordinal(pct_rank(s))} percentile)")
    if not labels:
        return _none("no spread data")
    fig = mc.bars(labels, vals, title="Latest oilseed spreads", y_title="USD/t")
    return ChartInsight(
        fig,
        "; ".join(notes)
        + ". A high percentile means the first oil is expensive relative to its substitute, so buyers switch away from it.",
    )


def ethanol_build(r: ProjectResult, p: VegoilEnergyParams) -> ChartInsight:
    row = mc.latest(r.frames["ethanol"], "revenue", "corn_cost", "gas_cost", "ethanol_crush_usd_bu")
    if row is None:
        return _none("DL1 ethanol has no data")
    when, x = row
    steps = [
        (f"ethanol ({p.ethanol_gal_per_bu} gal)", x["revenue"] - p.ddgs_credit_usd_bu, "relative"),
        ("DDGS credit", p.ddgs_credit_usd_bu, "relative"),
        ("revenue", x["revenue"], "total"),
        ("− corn", -x["corn_cost"], "relative"),
        ("− natural gas", -x["gas_cost"], "relative"),
        ("= crush", x["ethanol_crush_usd_bu"], "total"),
    ]
    fig = mc.waterfall(
        f"One bushel of corn through a dry mill ({when.date()}, last DL1 print)", "USD/bu", steps
    )
    return ChartInsight(
        fig,
        f"Corn takes {x['corn_cost'] / x['revenue'] * 100:.0f} % of revenue and gas {x['gas_cost'] / x['revenue'] * 100:.0f} %. With DDGS at the ⚠ default of {p.ddgs_credit_usd_bu:g}, the margin understates a real mill's, which also sells grains and corn oil.",
    )
