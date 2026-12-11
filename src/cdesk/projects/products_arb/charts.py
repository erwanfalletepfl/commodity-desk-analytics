"""products_arb mechanism charts for the in-tab explanations (no Streamlit): one figure + one data-driven insight each."""

from __future__ import annotations

import pandas as pd

from cdesk.core.stats import pct_rank
from cdesk.projects.base import ProjectResult
from cdesk.projects.products_arb.params import ProductsArbParams
from cdesk.projects.toolkit import ordinal
from cdesk.ui import mechanism as mc
from cdesk.ui.mechanism import ChartInsight

BBL = "USD/bbl"
STRUCTURE = {"gasoil_m1_m2": "ICE gasoil", "ho_m1_m2": "NYMEX ULSD", "rbob_m1_m2": "NYMEX RBOB"}


def _none(why: str) -> ChartInsight:
    return ChartInsight(None, why)


def crack_build(r: ProjectResult) -> ChartInsight:
    c = r.frames["cracks"]
    row = mc.latest(c, "rbob_usd_bbl", "ho_usd_bbl", "basket_321_usd_bbl", "wti_321", "crack_321")
    if row is None:
        return _none("no RBOB/HO/WTI overlap")
    when, x = row
    steps = [
        ("2/3 × RBOB", 2 * x["rbob_usd_bbl"] / 3, "relative"),
        ("1/3 × ULSD", x["ho_usd_bbl"] / 3, "relative"),
        ("product basket", x["basket_321_usd_bbl"], "total"),
        ("− WTI", -x["wti_321"], "relative"),
        ("= 3-2-1 crack", x["crack_321"], "total"),
    ]
    fig = mc.waterfall(f"One barrel of crude through a 3-2-1 refinery ({when.date()})", BBL, steps)
    go = c["gasoil_crack"].dropna()
    return ChartInsight(
        fig,
        f"The 3-2-1 crack is {x['crack_321']:.2f} USD/bbl ({ordinal(pct_rank(c['crack_321']))} percentile) and the gasoil crack {go.iloc[-1]:.2f} ({ordinal(pct_rank(go))}): distillates earn {'more' if go.iloc[-1] > x['crack_321'] else 'less'} than the US gasoline-heavy barrel.",
    )


def diesel_breakeven(r: ProjectResult, p: ProductsArbParams) -> ChartInsight:
    f = r.frames.get("diesel_breakeven", pd.DataFrame())
    row = mc.latest(f, "breakeven_flat_rate_usd_t", "arb_ex_freight_usd_bbl", "tc14")
    if row is None:
        return _none("no gasoil/HO/TC14 overlap")
    when, x = row
    fig = mc.lines(
        f.index,
        {"breakeven TC14 flat rate": f["breakeven_flat_rate_usd_t"]},
        title="Highest TC14 flat rate at which US diesel still flows to ARA",
        x_title="",
        y_title="USD/t at WS100",
        hline=(0, "arb shut at any freight below this line"),
    )
    known = [y for y in sorted(p.worldscale_flat_rates) if "TC14" in p.worldscale_flat_rates[y]]
    tail = (
        f" The {known[-1]} flat rate in the config is {p.worldscale_flat_rates[known[-1]]['TC14']:.2f} USD/t."
        if known
        else " No TC14 flat rate is configured yet, so compare this line with the official rate once you have it."
    )
    if x["arb_ex_freight_usd_bbl"] <= 0:
        return ChartInsight(
            fig,
            f"Even with free freight the arb is shut: European gasoil is {-x['arb_ex_freight_usd_bbl']:.2f} USD/bbl below US Gulf diesel ({when.date()}).{tail}",
        )
    return ChartInsight(
        fig,
        f"At WS{x['tc14']:.0f}, the arb is open as long as the TC14 flat rate is below {x['breakeven_flat_rate_usd_t']:.2f} USD/t ({when.date()}); before freight, Europe pays {x['arb_ex_freight_usd_bbl']:.2f} USD/bbl over US Gulf diesel.{tail}",
    )


def jet_build(r: ProjectResult) -> ChartInsight:
    row = mc.latest(r.frames["jet"], "jet_crack", "ulsd_crack_vs_wti", "jet_regrade_usd_bbl")
    if row is None:
        return _none("no jet crack data")
    when, x = row
    fig = mc.bars(
        ["jet crack vs WTI", "ULSD crack vs WTI", "regrade = difference"],
        [x["jet_crack"], x["ulsd_crack_vs_wti"], x["jet_regrade_usd_bbl"]],
        title=f"Two cracks sharing a WTI leg ({when.date()})",
        y_title=BBL,
    )
    side = "premium" if x["jet_regrade_usd_bbl"] > 0 else "discount"
    return ChartInsight(
        fig,
        f"USGC jet trades at a {abs(x['jet_regrade_usd_bbl']):.2f} USD/bbl {side} to NY Harbor ULSD ({ordinal(pct_rank(r.frames['jet']['jet_regrade_usd_bbl']))} percentile). Part of that gap is location, since Gulf Coast product typically prices under New York Harbor.",
    )


def structure_latest(r: ProjectResult) -> ChartInsight:
    s = r.frames["structure"]
    names, vals, notes = [], [], []
    for col, name in STRUCTURE.items():
        x = s[col].dropna() if col in s else pd.Series(dtype=float)
        if len(x):
            names.append(name)
            vals.append(float(x.iloc[-1]))
            notes.append((name, float(x.iloc[-1]), pct_rank(x)))
    if not names:
        return _none("no M2 contracts")
    fig = mc.bars(names, vals, title="Latest M1 − M2 (> 0 = backwardation)", y_title=BBL)
    tight = max(notes, key=lambda t: t[2])
    return ChartInsight(
        fig,
        f"The tightest prompt relative to its own history is {tight[0]}: {tight[1]:+.2f} USD/bbl, {ordinal(tight[2])} percentile. "
        + "; ".join(f"{n} {v:+.2f} ({ordinal(q)})" for n, v, q in notes)
        + ".",
    )
