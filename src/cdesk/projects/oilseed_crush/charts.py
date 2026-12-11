"""oilseed_crush mechanism charts for the in-tab explanations (no Streamlit): one figure + one data-driven insight each."""

from __future__ import annotations

import pandas as pd

from cdesk.core.units import (
    BOARD_CRUSH_MEAL_ST_PER_BU,
    BOARD_CRUSH_OIL_LB_PER_BU,
    CENTS_PER_DOLLAR,
    PCT,
    cents_bu_to_usd_t,
)
from cdesk.projects.base import ProjectResult
from cdesk.projects.oilseed_crush.params import OilseedCrushParams
from cdesk.ui import mechanism as mc
from cdesk.ui.mechanism import ChartInsight

LOOKBACK_DAYS = 365


def _none(why: str) -> ChartInsight:
    return ChartInsight(None, why)


def us_build(r: ProjectResult) -> ChartInsight:
    row = mc.latest(r.frames["us"], "soy", "meal", "oil", "us_board_crush_usd_bu")
    if row is None:
        return _none("no CBOT data")
    when, x = row
    meal = x["meal"] * BOARD_CRUSH_MEAL_ST_PER_BU
    oil = x["oil"] * BOARD_CRUSH_OIL_LB_PER_BU / CENTS_PER_DOLLAR
    bean = x["soy"] / CENTS_PER_DOLLAR
    steps = [
        ("meal (44 lb)", meal, "relative"),
        ("oil (11 lb)", oil, "relative"),
        ("product value", meal + oil, "total"),
        ("− soybeans", -bean, "relative"),
        ("= board crush", x["us_board_crush_usd_bu"], "total"),
    ]
    fig = mc.waterfall(f"One bushel crushed at CBOT prices ({when.date()})", "USD/bu", steps)
    return ChartInsight(
        fig,
        f"Oil is {oil / (meal + oil) * PCT:.0f} % of product value per bushel (meal {meal:.2f}, oil {oil:.2f} USD/bu). Out of {meal + oil:.2f} of products, {bean:.2f} pays for the bean, leaving {x['us_board_crush_usd_bu']:.2f} USD/bu.",
    )


def landed_build(r: ProjectResult, p: OilseedCrushParams) -> ChartInsight:
    row = mc.latest(r.frames["china"], "soy", "usdcny", "freight", "premium_usd_t", "landed_cny_t")
    if row is None:
        return _none("no common window for beans, premium, freight and CNY")
    when, x = row
    fx = x["usdcny"]
    bean, prem, fr = (
        cents_bu_to_usd_t(x["soy"], "soy") * fx,
        x["premium_usd_t"] * fx,
        x["freight"] * fx,
    )
    cfr = bean + prem + fr
    tariff = cfr * p.tariff_pct / PCT
    vat = (cfr + tariff) * p.vat_pct / PCT
    steps = [
        ("CBOT beans", bean, "absolute"),
        ("+ Paranaguá premium", prem, "relative"),
        ("+ freight", fr, "relative"),
        ("= CFR China", cfr, "total"),
        ("+ tariff", tariff, "relative"),
        ("+ VAT", vat, "relative"),
        ("= landed", x["landed_cny_t"], "total"),
    ]
    fig = mc.waterfall(f"From CBOT to a Chinese crusher's gate ({when.date()})", "CNY/t", steps)
    taxes, logistics = tariff + vat, fr + prem
    cmp = "more than" if taxes > logistics else "less than"
    return ChartInsight(
        fig,
        f"Taxes add {taxes:,.0f} CNY/t ({taxes / x['landed_cny_t'] * PCT:.0f} % of landed cost), {cmp} freight ({fr:,.0f}) and the origin premium ({prem:,.0f}) combined ({logistics:,.0f}). The bean itself is {bean / x['landed_cny_t'] * PCT:.0f} % of the cost.",
    )


def margin_build(r: ProjectResult) -> ChartInsight:
    row = mc.latest(
        r.frames["china"],
        "meal_value",
        "oil_value",
        "landed_cny_t",
        "cn_crush_cny_t",
        "cn_crush_usd_t",
    )
    if row is None:
        return _none("China margin not computed")
    when, x = row
    processing = x["meal_value"] + x["oil_value"] - x["landed_cny_t"] - x["cn_crush_cny_t"]
    steps = [
        ("meal value", x["meal_value"], "relative"),
        ("oil value", x["oil_value"], "relative"),
        ("product value", x["meal_value"] + x["oil_value"], "total"),
        ("− landed beans", -x["landed_cny_t"], "relative"),
        ("− processing", -processing, "relative"),
        ("= margin", x["cn_crush_cny_t"], "total"),
    ]
    fig = mc.waterfall(
        f"One tonne of Brazilian beans crushed in China ({when.date()})", "CNY/t", steps
    )
    breakeven = x["meal_value"] + x["oil_value"] - processing
    return ChartInsight(
        fig,
        f"The margin is {x['cn_crush_cny_t']:+,.0f} CNY/t ({x['cn_crush_usd_t']:+.0f} USD/t). Crushing breaks even at a landed cost of {breakeven:,.0f} CNY/t, {breakeven - x['landed_cny_t']:+,.0f} from today's.",
    )


def window_mechanism(r: ProjectResult, p: OilseedCrushParams) -> ChartInsight:
    f = r.frames["china"]
    if f.empty or "cn_crush_usd_t" not in f:
        return _none("China margin not computed")
    recent = f[f.index >= f.index.max() - pd.Timedelta(days=LOOKBACK_DAYS)]
    on = recent["cn_crush_usd_t"].where(recent["buy_window"])
    fig = mc.lines(
        recent.index,
        {"margin": recent["cn_crush_usd_t"], "margin while the window is open": on},
        title="Margin vs threshold, last 12 months",
        x_title="",
        y_title="USD/t",
        hline=(p.buy_window_threshold_usd_t, "threshold"),
    )
    above = (f["cn_crush_usd_t"] > p.buy_window_threshold_usd_t).to_numpy()
    run = 0
    for v in above[::-1]:
        if not v:
            break
        run += 1
    left = max(p.buy_window_min_days - run, 0)
    if bool(f["buy_window"].iloc[-1]):
        state = f"The margin has been above {p.buy_window_threshold_usd_t:g} USD/t for {run} consecutive days, so the window is open."
    elif run:
        state = f"The margin has been above {p.buy_window_threshold_usd_t:g} USD/t for {run} day(s); {left} more are needed to open the window."
    else:
        state = f"The margin is below {p.buy_window_threshold_usd_t:g} USD/t today, so the counter is at zero and the window is closed."
    return ChartInsight(
        fig,
        f"{state} Over the last 12 months the window was open on {int(recent['buy_window'].sum())} of {len(recent)} observed days.",
    )


def nongmo_years(r: ProjectResult) -> ChartInsight:
    s = (
        r.frames["china"]["nongmo_premium_cny_t"].dropna()
        if "nongmo_premium_cny_t" in r.frames["china"]
        else None
    )
    if s is None or s.empty:
        return _none("AK1 or the landed cost has no data")
    yearly = mc.annual_mean(s)
    fig = mc.bars(
        [str(y) for y in yearly.index],
        yearly.to_list(),
        title="Non-GMO premium, annual average",
        y_title="CNY/t",
    )
    return ChartInsight(
        fig,
        f"{yearly.index[-1]} averages {yearly.iloc[-1]:,.0f} CNY/t against a median of {yearly.median():,.0f} across years: domestic food-grade beans are {'scarcer' if yearly.iloc[-1] > yearly.median() else 'more plentiful'} than usual relative to imports.",
    )
