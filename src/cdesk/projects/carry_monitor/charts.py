"""carry_monitor mechanism charts for the in-tab explanations (no Streamlit): one figure + one data-driven insight each."""

from __future__ import annotations

import pandas as pd

from cdesk.core.units import MONTHS_PER_YEAR, PCT
from cdesk.projects.base import ProjectResult
from cdesk.projects.carry_monitor.compute import regime
from cdesk.projects.carry_monitor.params import CarryMonitorParams, CarryPair
from cdesk.ui import mechanism as mc
from cdesk.ui.mechanism import ChartInsight

STEP_YEARS = 2
YIELD_YEARS = 3


def _none(why: str) -> ChartInsight:
    return ChartInsight(None, why)


def _pair(
    r: ProjectResult, p: CarryMonitorParams, name: str
) -> tuple[CarryPair, pd.DataFrame] | None:
    pair = next((x for x in p.pairs if x.name == name), None)
    f = r.frames.get(f"pair:{name}")
    if pair is None or f is None or f.empty:
        return None
    return pair, f


def carry_build(r: ProjectResult, p: CarryMonitorParams, name: str) -> ChartInsight:
    got = _pair(r, p, name)
    if got is None:
        return _none(f"no data for {name}")
    pair, f = got
    x = f.iloc[-1]
    storage = pair.storage_per_month * x["months"]
    financing = x["near"] * x["rate_pct"] / PCT * x["months"] / MONTHS_PER_YEAR
    parts = {
        "⚠ storage": [storage, 0.0],
        "financing": [financing, 0.0],
        "far − near": [0.0, x["spread"]],
    }
    fig = mc.stacked(
        ["full carry (maximum contango)", "what the market pays"],
        parts,
        title=f"{pair.name}: full carry vs the actual spread ({f.index[-1].date()})",
        y_title=pair.unit,
    )
    return ChartInsight(
        fig,
        f"Over {int(x['months'])} month(s), carrying {pair.name} costs {storage:.2f} of storage + {financing:.2f} of financing at {x['rate_pct']:.2f} % = {x['full_carry']:.2f} {pair.unit}. The market pays {x['spread']:+.2f}, i.e. {x['pct_full_carry']:.0f} % of full carry: {regime(float(x['pct_full_carry']), p)}.",
    )


def months_steps(r: ProjectResult, p: CarryMonitorParams, name: str) -> ChartInsight:
    names = list(dict.fromkeys([p.pairs[0].name if p.pairs else "", name]))
    series = {}
    for n in names:
        got = _pair(r, p, n)
        if got is not None:
            f = got[1]
            series[f"{n} (calendar {got[0].calendar})"] = f["months"][
                f.index >= f.index.max() - pd.DateOffset(years=STEP_YEARS)
            ]
    if not series:
        return _none("no pair data")
    first = next(iter(series.values()))
    fig = mc.lines(
        first.index,
        {k: v.reindex(first.index) for k, v in series.items()},
        title=f"Months between the two legs, last {STEP_YEARS} years",
        x_title="",
        y_title="months",
        step=True,
    )
    notes = [
        f"{k.split(' (')[0]} changes gap {int((v.diff().fillna(0) != 0).sum())} time(s), ranging {int(v.min())}–{int(v.max())} months"
        for k, v in series.items()
    ]
    return ChartInsight(
        fig,
        "; ".join(notes) + ". Each step is a roll: full carry and the ratio rescale on that date.",
    )


def yield_vs_rate(r: ProjectResult, p: CarryMonitorParams, name: str) -> ChartInsight:
    got = _pair(r, p, name)
    if got is None:
        return _none(f"no data for {name}")
    _, f = got
    v = f[f.index >= f.index.max() - pd.DateOffset(years=YIELD_YEARS)]
    fig = mc.lines(
        v.index,
        {"implied annual yield": v["implied_yield_pct"], "funding rate": v["rate_pct"]},
        title=f"{name}: curve yield vs cost of money, last {YIELD_YEARS} years",
        x_title="",
        y_title="% p.a.",
        hline=(0, ""),
    )
    x = f.iloc[-1]
    gap = x["implied_yield_pct"] - x["rate_pct"]
    return ChartInsight(
        fig,
        f"The curve yields {x['implied_yield_pct']:+.1f} % p.a. against {x['rate_pct']:.1f} % funding ({gap:+.1f} pts): "
        + (
            "the curve pays more than money costs, before storage."
            if gap > 0
            else "holding inventory loses money on financing alone."
        ),
    )
