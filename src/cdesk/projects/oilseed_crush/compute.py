"""oilseed_crush compute (pure). Each formula is explained next to its chart in page.py."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd
from pydantic import BaseModel

from cdesk.core.fx import from_usd, to_usd
from cdesk.core.stats import sustained
from cdesk.core.units import PCT, board_crush_usd_bu, cents_bu_to_usd_t
from cdesk.data.catalog import Unit
from cdesk.projects.base import ProjectResult
from cdesk.projects.oilseed_crush.params import OilseedCrushParams
from cdesk.projects.toolkit import Workbench, kpi, ordinal, sign_text, snapshot

CNY = Unit.CNY_PER_USD
FREIGHT_ALIAS = {"pmax_santos_n_china": "pmax", "p8_ffa": "p8"}

STATIC_WARNINGS = [
    "The China margin prices Brazilian beans (CBOT + Paranaguá basis + Santos freight); US-origin beans face different tariffs.",
    "Pmax Santos→N China is a spot freight index used as a proxy for Santos→Qingdao (P8).",
    "DCE (AE1/SH1/AK1) close before CBOT: same-date matching unless asia_lag_days is set in config/app.yaml.",
]


def _freight(wb: Workbench, p: OilseedCrushParams, index: pd.Index) -> pd.Series:
    alias = FREIGHT_ALIAS[p.freight_source]
    if p.use_freight_fallback:
        return wb.with_fallback("freight", index, alias, p.freight_fallback_usd_t)[0]
    return wb.attach(index, alias)


def _landed(f: pd.DataFrame, p: OilseedCrushParams, premium: pd.Series | float) -> pd.Series:
    usd = cents_bu_to_usd_t(f["soy"], "soy") + premium + f["freight"]
    return from_usd(usd, f["usdcny"], CNY, "CNY") * (1 + p.tariff_pct / PCT) * (1 + p.vat_pct / PCT)


def _margin(f: pd.DataFrame, p: OilseedCrushParams, landed: pd.Series) -> pd.DataFrame:
    f["meal_value"] = p.meal_yield_cn * f["cn_meal"]
    f["oil_value"] = p.oil_yield_cn * f["cn_oil"]
    f["landed_cny_t"] = landed
    f["cn_crush_cny_t"] = f["meal_value"] + f["oil_value"] - landed - p.processing_cost_cny_t
    f["cn_crush_usd_t"] = to_usd(f["cn_crush_cny_t"], f["usdcny"], CNY, "CNY")
    return f


def _china(wb: Workbench, p: OilseedCrushParams) -> tuple[pd.DataFrame, pd.DataFrame]:
    base = wb.frame("cn_crush_base", "soy", "usdcny", "cn_meal", "cn_oil")
    base["freight"] = _freight(wb, p, base.index)
    base = base.dropna(subset=["freight"])
    ex = _margin(base.copy(), p, _landed(base, p, 0.0))
    wb.record("cn_crush_ex_premium", ex, ("soy", "usdcny", "cn_meal", "cn_oil"))
    full = base.copy()
    if p.premium_source == "paranagua_basis":
        full["fob_basis"] = wb.attach(full.index, "fob_basis")
        full = full.dropna(subset=["fob_basis"])
        premium: pd.Series | float = cents_bu_to_usd_t(full["fob_basis"], "soy")
    else:
        premium = p.fob_premium_usd_t
    full["premium_usd_t"] = premium
    full = _margin(full, p, _landed(full, p, premium))
    full["cn_soy1"] = wb.attach(full.index, "cn_soy1")
    full["nongmo_premium_cny_t"] = full["cn_soy1"] - full["landed_cny_t"]
    full["buy_window"] = sustained(
        full["cn_crush_usd_t"] > p.buy_window_threshold_usd_t, p.buy_window_min_days
    )
    wb.record(
        "cn_crush_usd_t",
        full,
        ("soy", "usdcny", "cn_meal", "cn_oil", FREIGHT_ALIAS[p.freight_source]),
    )
    wb.record("nongmo_premium_cny_t", full.dropna(subset=["nongmo_premium_cny_t"]))
    return full, ex


def _origin(wb: Workbench) -> pd.DataFrame:
    f = wb.frame("origin_fx", "soy", "usdbrl")
    usd_t = cents_bu_to_usd_t(f["soy"], "soy")
    f["soy_brl_t"] = from_usd(usd_t, f["usdbrl"], Unit.BRL_PER_USD, "BRL")
    basis = wb.attach(f.index, "fob_basis")
    f["fob_paranagua_brl_t"] = from_usd(
        usd_t + cents_bu_to_usd_t(basis, "soy"), f["usdbrl"], Unit.BRL_PER_USD, "BRL"
    )
    f["soy_ars_t"] = from_usd(usd_t, wb.attach(f.index, "usdars"), Unit.ARS_PER_USD, "ARS")
    return f


def _implication(metric: str) -> Callable[[float, float], str]:
    def text(v: float, pct: float) -> str:
        rank = f"{ordinal(pct)} percentile"
        if metric == "cn_crush_usd_t":
            return sign_text(
                v,
                f"Crushing imported Brazilian beans in China earns {v:.0f} USD/t ({rank}): crushers have a reason to book cargoes.",
                f"Chinese crushers lose {-v:.0f} USD/t on imported Brazilian beans ({rank}): expect slower buying and cancellations.",
            )
        if metric == "us_board_crush_usd_bu":
            return f"The US board crush is {v:.2f} USD/bu ({rank}): " + (
                "strong US crush margins support domestic demand for beans."
                if pct >= 50
                else "weak US crush margins leave more beans for export."
            )
        return f"DCE non-GMO beans trade {v:.0f} CNY/t over landed imported beans ({rank})."

    return text


def compute(series: dict[str, pd.Series], params: BaseModel) -> ProjectResult:
    """US vs China crush, decomposition, origin FX lens, non-GMO premium."""
    assert isinstance(params, OilseedCrushParams)
    p = params
    wb = Workbench(series)
    us = wb.frame("us_board_crush_usd_bu", "soy", "meal", "oil")
    us["us_board_crush_usd_bu"] = board_crush_usd_bu(us["meal"], us["oil"], us["soy"])
    china, ex = _china(wb, p)
    freight = wb.panel("freight_panel", "pmax", "p8")
    freight["paranagua_basis_usd_t"] = cents_bu_to_usd_t(
        wb.attach(freight.index, "fob_basis"), "soy"
    )
    frames = {
        "us": us,
        "china": china,
        "china_ex_premium": ex,
        "origin": _origin(wb),
        "freight_premium": freight,
    }
    where = {
        "cn_crush_usd_t": ("china", "USD/t", "China crush margin (Brazil beans)"),
        "us_board_crush_usd_bu": ("us", "USD/bu", "US board crush"),
        "nongmo_premium_cny_t": ("china", "CNY/t", "DCE non-GMO premium over imports"),
    }
    key, unit, headline = where[p.snapshot_metric]
    if p.premium_source == "parameter" and p.fob_premium_usd_t == 0 and key == "china":
        headline += " (ex-premium)"
    snap = snapshot(headline, frames, key, p.snapshot_metric, unit, _implication(p.snapshot_metric))
    kpis = [
        kpi("China crush margin", china["cn_crush_usd_t"], "USD/t"),
        kpi("China margin ex-premium", ex["cn_crush_usd_t"], "USD/t"),
        kpi("US board crush", us["us_board_crush_usd_bu"], "USD/bu"),
        kpi(
            "Paranaguá premium",
            china["premium_usd_t"] if "premium_usd_t" in china else pd.Series(dtype=float),
            "USD/t",
        ),
        kpi("Non-GMO premium", china["nongmo_premium_cny_t"], "CNY/t"),
    ]
    return wb.result(frames, kpis, snap, p.snapshot_metric, STATIC_WARNINGS)
