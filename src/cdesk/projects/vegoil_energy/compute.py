"""vegoil_energy compute (pure). Each formula is explained next to its chart in page.py."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd
from pydantic import BaseModel

from cdesk.core.fx import to_usd
from cdesk.core.units import CENTS_PER_DOLLAR, cents_lb_to_usd_t
from cdesk.data.catalog import Unit
from cdesk.projects.base import ProjectResult
from cdesk.projects.toolkit import Workbench, kpi, ordinal, sign_text, snapshot
from cdesk.projects.vegoil_energy.params import VegoilEnergyParams

STATIC_WARNINGS = [
    "Spreads mix delivery locations and grades (Bursa CPO, CBOT soyoil, ICE gasoil): not like-for-like.",
    "BOHO excludes RIN, LCFS and 45Z credits: it is a gross signal.",
    "DL1 (CBOT ethanol) stopped printing on 2025-04-03: the ethanol crush ends there.",
]


def _pogo(wb: Workbench) -> pd.DataFrame:
    f = wb.frame("pogo", "palm", "usdmyr", "gasoil")
    f["palm_usd_t"] = to_usd(f["palm"], f["usdmyr"], Unit.MYR_PER_USD, "MYR")
    f["pogo"] = f["palm_usd_t"] - f["gasoil"]
    return f


def _boho(wb: Workbench, p: VegoilEnergyParams) -> pd.DataFrame:
    f = wb.frame("boho_usd_gal", "bo", "ho")
    f["bo_c_gal"] = f["bo"] * p.soyoil_lb_per_gal
    f["boho_usd_gal"] = (f["bo_c_gal"] - f["ho"]) / CENTS_PER_DOLLAR
    return f


def _oils(wb: Workbench) -> pd.DataFrame:
    sp = wb.frame("soy_palm_usd_t", "bo", "palm", "usdmyr")
    soy_palm = cents_lb_to_usd_t(sp["bo"]) - to_usd(
        sp["palm"], sp["usdmyr"], Unit.MYR_PER_USD, "MYR"
    )
    cn = wb.frame("cn_soy_olein_cny_t", "cn_soyoil", "cn_olein")
    rc = wb.frame("rapeseed_canola_usd_t", "rapeseed", "eurusd", "canola", "usdcad")
    rape = to_usd(rc["rapeseed"], rc["eurusd"], Unit.USD_PER_EUR, "EUR") - to_usd(
        rc["canola"], rc["usdcad"], Unit.CAD_PER_USD, "CAD"
    )
    return pd.concat(
        [
            soy_palm.rename("soy_palm_usd_t"),
            (cn["cn_soyoil"] - cn["cn_olein"]).rename("cn_soy_olein_cny_t"),
            rape.rename("rapeseed_canola_usd_t"),
        ],
        axis=1,
        sort=True,
    )


def _ethanol(wb: Workbench, p: VegoilEnergyParams) -> pd.DataFrame:
    f = wb.frame("ethanol_crush_usd_bu", "ethanol", "corn", "ng")
    f["revenue"] = p.ethanol_gal_per_bu * f["ethanol"] + p.ddgs_credit_usd_bu
    f["corn_cost"] = f["corn"] / CENTS_PER_DOLLAR
    f["gas_cost"] = p.ng_mmbtu_per_bu * f["ng"]
    f["ethanol_crush_usd_bu"] = f["revenue"] - f["corn_cost"] - f["gas_cost"]
    return f


def _implication(metric: str) -> Callable[[float, float], str]:
    def text(v: float, pct: float) -> str:
        rank = f"{ordinal(pct)} percentile"
        if metric == "pogo":
            return sign_text(
                v,
                f"Palm oil is {v:.0f} USD/t over gasoil ({rank}): discretionary palm biodiesel blending does not pay.",
                f"Palm oil is {-v:.0f} USD/t under gasoil ({rank}): discretionary palm blending pays.",
            )
        if metric == "boho_usd_gal":
            return sign_text(
                v,
                f"Soybean oil is {v:.2f} USD/gal over heating oil ({rank}): US biodiesel blending needs credits to work.",
                f"Soybean oil is {-v:.2f} USD/gal under heating oil ({rank}): blending pays before credits.",
            )
        if metric == "soy_palm_usd_t":
            return f"CBOT soybean oil trades {v:.0f} USD/t over Malaysian palm ({rank})."
        return sign_text(
            v,
            f"The ethanol crush earns {v:.2f} USD/bu ({rank}).",
            f"The ethanol crush loses {-v:.2f} USD/bu ({rank}).",
        )

    return text


def compute(series: dict[str, pd.Series], params: BaseModel) -> ProjectResult:
    """POGO, BOHO, oil spreads, ethanol crush."""
    assert isinstance(params, VegoilEnergyParams)
    p = params
    wb = Workbench(series)
    frames = {
        "pogo": _pogo(wb),
        "boho": _boho(wb, p),
        "oils": _oils(wb),
        "ethanol": _ethanol(wb, p),
    }
    where = {
        "pogo": ("pogo", "USD/t", "POGO (palm − gasoil)"),
        "boho_usd_gal": ("boho", "USD/gal", "BOHO (soyoil − heating oil)"),
        "soy_palm_usd_t": ("oils", "USD/t", "Soy–palm spread"),
        "ethanol_crush_usd_bu": ("ethanol", "USD/bu", "Ethanol crush"),
    }
    key, unit, headline = where[p.snapshot_metric]
    snap = snapshot(headline, frames, key, p.snapshot_metric, unit, _implication(p.snapshot_metric))
    o = frames["oils"]
    kpis = [
        kpi("POGO", frames["pogo"]["pogo"], "USD/t"),
        kpi("BOHO", frames["boho"]["boho_usd_gal"], "USD/gal"),
        kpi("Soy–palm", o["soy_palm_usd_t"], "USD/t"),
        kpi("Rapeseed–canola", o["rapeseed_canola_usd_t"], "USD/t"),
        kpi("Ethanol crush", frames["ethanol"]["ethanol_crush_usd_bu"], "USD/bu"),
    ]
    return wb.result(frames, kpis, snap, p.snapshot_metric, STATIC_WARNINGS)
