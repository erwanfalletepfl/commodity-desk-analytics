"""products_arb compute (pure). Each formula is explained next to its chart in page.py."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd
from pydantic import BaseModel

from cdesk.core.freight import worldscale_to_usd_t
from cdesk.core.units import PCT, cents_gal_to_usd_bbl, usd_t_to_usd_bbl
from cdesk.projects.base import ProjectResult
from cdesk.projects.products_arb.params import ProductsArbParams
from cdesk.projects.toolkit import Workbench, kpi, ordinal, sign_text, snapshot

BBL = "USD/bbl"

STATIC_WARNINGS = [
    "USGC ULSD is not in the data: the diesel arb uses HO (NY Harbor) minus the ⚠ NYH–USGC diff.",
    "TC2/TC14 cover ~3.5 years and need user-supplied Worldscale flat rates to convert to USD/t.",
    "VLSFO crack compares a Singapore product with Brent: cross-region.",
]


def _freight(wb: Workbench, p: ProductsArbParams) -> tuple[pd.DataFrame, list[str]]:
    ws = wb.panel("freight_ws", "tc14", "tc2")
    warns: list[str] = []
    for route, col in (("TC14", "tc14"), ("TC2", "tc2")):
        if col in ws:
            ws[f"{col}_usd_t"], w = worldscale_to_usd_t(ws[col], route, p.worldscale_flat_rates)
            warns += w
    return ws, warns


def _arbs(
    wb: Workbench, p: ProductsArbParams, ws: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if "tc14_usd_t" in ws:
        wb.series["tc14_usd_t"] = ws["tc14_usd_t"].dropna()
    if "tc2_usd_t" in ws:
        wb.series["tc2_usd_t"] = ws["tc2_usd_t"].dropna()
    d = wb.frame("diesel_usgc_ara_arb_usd_bbl", "gasoil", "ho", "tc14_usd_t")
    d["diesel_usgc_ara_arb_usd_bbl"] = (
        usd_t_to_usd_bbl(d["gasoil"], p.bbl_per_t_gasoil)
        - cents_gal_to_usd_bbl(d["ho"] - p.nyh_usgc_ulsd_diff_c_gal)
        - usd_t_to_usd_bbl(d["tc14_usd_t"], p.bbl_per_t_gasoil)
    )
    g = wb.frame("eurobob_max_usd_bbl", "rbob", "tc2_usd_t")
    g["eurobob_max_usd_bbl"] = cents_gal_to_usd_bbl(g["rbob"]) - usd_t_to_usd_bbl(
        g["tc2_usd_t"], p.bbl_per_t_gasoline
    )
    return d, g


def _cracks(wb: Workbench, p: ProductsArbParams) -> pd.DataFrame:
    go = wb.frame("gasoil_crack", "gasoil", "brent")
    c3 = wb.frame("crack_321", "rbob", "ho", "wti")
    vl = wb.frame("vlsfo_crack", "vlsfo", "brent")
    gasoil_bbl = usd_t_to_usd_bbl(go["gasoil"], p.bbl_per_t_gasoil)
    basket = cents_gal_to_usd_bbl(2 * c3["rbob"] + c3["ho"]) / 3
    return pd.concat(
        [
            (gasoil_bbl - go["brent"]).rename("gasoil_crack"),
            (basket - c3["wti"]).rename("crack_321"),
            (usd_t_to_usd_bbl(vl["vlsfo"], p.bbl_per_t_fuel_oil) - vl["brent"]).rename(
                "vlsfo_crack"
            ),
            gasoil_bbl.rename("gasoil_usd_bbl"),
            basket.rename("basket_321_usd_bbl"),
            cents_gal_to_usd_bbl(c3["rbob"]).rename("rbob_usd_bbl"),
            cents_gal_to_usd_bbl(c3["ho"]).rename("ho_usd_bbl"),
            c3["wti"].rename("wti_321"),
        ],
        axis=1,
        sort=True,
    )


def _diesel_breakeven(wb: Workbench, p: ProductsArbParams) -> pd.DataFrame:
    """Highest TC14 flat rate at which the diesel arb is open (needs no flat-rate guess).

    arb = A − (ws/100 × flat)/7.45 > 0  <=>  flat < A × 7.45 / (ws/100),
    with A = gasoil/7.45 − (ho − diff) × 0.42 the arb before freight.
    """
    f = wb.frame("diesel_breakeven", "gasoil", "ho", "tc14")
    f["arb_ex_freight_usd_bbl"] = usd_t_to_usd_bbl(
        f["gasoil"], p.bbl_per_t_gasoil
    ) - cents_gal_to_usd_bbl(f["ho"] - p.nyh_usgc_ulsd_diff_c_gal)
    f["breakeven_flat_rate_usd_t"] = (
        f["arb_ex_freight_usd_bbl"] * p.bbl_per_t_gasoil / (f["tc14"] / PCT)
    )
    return f


def _jet(wb: Workbench) -> pd.DataFrame:
    f = wb.frame("jet_regrade_usd_bbl", "jet_crack", "ho", "wti")
    f["ulsd_crack_vs_wti"] = cents_gal_to_usd_bbl(f["ho"]) - f["wti"]
    f["jet_regrade_usd_bbl"] = f["jet_crack"] - f["ulsd_crack_vs_wti"]
    return f


def _structure(wb: Workbench, p: ProductsArbParams) -> pd.DataFrame:
    qs = wb.frame("gasoil_m1_m2", "gasoil", "gasoil2")
    ho = wb.frame("ho_m1_m2", "ho", "ho2")
    rb = wb.frame("rbob_m1_m2", "rbob", "rbob2")
    return pd.concat(
        [
            usd_t_to_usd_bbl(qs["gasoil"] - qs["gasoil2"], p.bbl_per_t_gasoil).rename(
                "gasoil_m1_m2"
            ),
            cents_gal_to_usd_bbl(ho["ho"] - ho["ho2"]).rename("ho_m1_m2"),
            cents_gal_to_usd_bbl(rb["rbob"] - rb["rbob2"]).rename("rbob_m1_m2"),
        ],
        axis=1,
        sort=True,
    )


def _implication(metric: str) -> Callable[[float, float], str]:
    def text(v: float, pct: float) -> str:
        rank = f"{ordinal(pct)} percentile"
        if metric == "diesel_usgc_ara_arb_usd_bbl":
            return sign_text(
                v,
                f"US Gulf diesel into ARA clears freight by {v:.2f} USD/bbl ({rank}): the eastbound arb is open.",
                f"US Gulf diesel into ARA is {-v:.2f} USD/bbl short of covering freight ({rank}): the arb is shut.",
            )
        if metric == "jet_regrade_usd_bbl":
            return sign_text(
                v,
                f"USGC jet trades {v:.2f} USD/bbl over NYH ULSD ({rank}): jet is the premium middle distillate.",
                f"USGC jet trades {-v:.2f} USD/bbl under NYH ULSD ({rank}).",
            )
        names = {
            "gasoil_crack": "The ICE gasoil crack vs Brent",
            "crack_321": "The US 3-2-1 crack vs WTI",
            "vlsfo_crack": "The Singapore VLSFO crack vs Brent",
        }
        level = "strong" if pct >= 70 else "weak" if pct <= 30 else "middling"
        return f"{names[metric]} is {v:.2f} USD/bbl ({rank}): refining margins are {level} versus history."

    return text


def compute(series: dict[str, pd.Series], params: BaseModel) -> ProjectResult:
    """Diesel arb, gasoline breakeven, cracks, jet, prompt structure."""
    assert isinstance(params, ProductsArbParams)
    p = params
    wb = Workbench(series)
    ws, ws_warns = _freight(wb, p)
    diesel, gasoline = _arbs(wb, p, ws)
    cracks, jet = _cracks(wb, p), _jet(wb)
    frames = {
        "freight": ws,
        "diesel_arb": diesel,
        "gasoline_breakeven": gasoline,
        "cracks": cracks,
        "jet": jet,
        "structure": _structure(wb, p),
        "diesel_breakeven": _diesel_breakeven(wb, p),
    }
    where = {
        "gasoil_crack": "cracks",
        "crack_321": "cracks",
        "vlsfo_crack": "cracks",
        "diesel_usgc_ara_arb_usd_bbl": "diesel_arb",
        "jet_regrade_usd_bbl": "jet",
    }
    titles = {
        "gasoil_crack": "Gasoil crack",
        "crack_321": "3-2-1 crack",
        "vlsfo_crack": "VLSFO crack",
        "diesel_usgc_ara_arb_usd_bbl": "USGC→ARA diesel arb",
        "jet_regrade_usd_bbl": "Jet regrade (USGC jet − NYH ULSD)",
    }
    snap = snapshot(
        titles[p.snapshot_metric],
        frames,
        where[p.snapshot_metric],
        p.snapshot_metric,
        BBL,
        _implication(p.snapshot_metric),
    )
    kpis = [
        kpi("Gasoil crack", cracks["gasoil_crack"], BBL),
        kpi("3-2-1 crack", cracks["crack_321"], BBL),
        kpi("Jet regrade", jet["jet_regrade_usd_bbl"], BBL),
        kpi("Diesel arb USGC→ARA", diesel["diesel_usgc_ara_arb_usd_bbl"], BBL),
        kpi("Gasoil M1−M2", frames["structure"]["gasoil_m1_m2"], BBL),
    ]
    return wb.result(frames, kpis, snap, p.snapshot_metric, [*STATIC_WARNINGS, *ws_warns])
