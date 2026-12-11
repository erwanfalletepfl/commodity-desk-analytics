"""crude_flows compute (pure). Each formula is explained next to its chart in page.py."""

from __future__ import annotations

import pandas as pd
from pydantic import BaseModel

from cdesk.core.curves import load_calendars, tenor_months
from cdesk.core.freight import vlcc_tce
from cdesk.core.rates import usd_3m_rate
from cdesk.core.units import AVG_DAYS_PER_MONTH, MONTHS_PER_YEAR, PCT, usd_t_to_usd_bbl
from cdesk.projects.base import ProjectResult
from cdesk.projects.crude_flows.params import CrudeFlowsParams
from cdesk.projects.toolkit import Workbench, kpi, ordinal, sign_text, snapshot

UNIT_BBL = "USD/bbl"
UNIT_STORAGE = "USD/bbl/month"

STATIC_WARNINGS = [
    "CL1 prices at Cushing; Houston export parity uses the Houston–Cushing index.",
    "Dubai is a spot assessment while CO1 is a futures front month: month-timing mismatch.",
    "TCE is an approximation (fixed voyage days, bunkers, port costs), not a Baltic TCE.",
    "TD22/TD25 are next-month (M1) FFAs; TD3C is the current month (M0).",
]


def _europe(wb: Workbench, p: CrudeFlowsParams) -> pd.DataFrame:
    f = wb.frame("wti_europe_arb", "brent", "wti", "td25")
    diff, _ = wb.with_fallback(
        "houston diff (Europe arb)", f.index, "houston_diff", p.cushing_houston_diff
    )
    f["houston_diff"] = diff
    f["td25_usd_bbl"] = usd_t_to_usd_bbl(f["td25"], p.bbl_per_t_wti)
    f["wti_europe_arb"] = f["brent"] - (f["wti"] + diff + f["td25_usd_bbl"])
    return f


def _china(wb: Workbench, p: CrudeFlowsParams) -> pd.DataFrame:
    f = wb.frame("wti_china_vs_dubai", "dubai", "td3c", "wti", "td22")
    diff, _ = wb.with_fallback(
        "houston diff (China arb)", f.index, "houston_diff", p.cushing_houston_diff
    )
    f["dubai_delivered"] = (
        f["dubai"] + usd_t_to_usd_bbl(f["td3c"], p.bbl_per_t_dubai) + p.quality_adj_wti_vs_dubai
    )
    f["wti_delivered"] = f["wti"] + diff + usd_t_to_usd_bbl(f["td22"], p.bbl_per_t_wti)
    f["wti_china_vs_dubai"] = f["dubai_delivered"] - f["wti_delivered"]
    return f


def _east_west(wb: Workbench) -> pd.DataFrame:
    efs = wb.frame("efs_proxy", "brent", "dubai")
    om = wb.frame("oman_dubai", "oman", "dubai")
    return pd.concat(
        [
            (efs["brent"] - efs["dubai"]).rename("efs_proxy"),
            (om["oman"] - om["dubai"]).rename("oman_dubai"),
        ],
        axis=1,
        sort=True,
    )


def _storage(wb: Workbench, p: CrudeFlowsParams) -> tuple[pd.DataFrame, pd.DataFrame]:
    tce_f = wb.frame("tce", "td3c", "vlsfo")
    tce = vlcc_tce(
        tce_f["td3c"], p.cargo_t, tce_f["vlsfo"], p.bunker_t_per_day, p.voyage_days, p.port_costs
    )
    if wb.has("libor3m", "tsfr3m"):
        wb.series["usd3m"] = usd_3m_rate(wb.series["libor3m"], wb.series["tsfr3m"])["rate_pct"]
    wb.series["tce"] = tce
    f = wb.frame("floating_storage_margin", "brent", "brent6", "tce", "usd3m")
    months = tenor_months(pd.DatetimeIndex(f.index), load_calendars()["brent"], 1, 6)
    f["contango"] = (f["brent6"] - f["brent"]) / months
    f["freight_cost"] = f["tce"] * AVG_DAYS_PER_MONTH / p.cargo_bbl
    f["financing_cost"] = f["brent"] * (f["usd3m"] + p.financing_spread_pct) / PCT / MONTHS_PER_YEAR
    f["insurance"] = p.insurance_usd_bbl_month
    f["storage_cost"] = f["freight_cost"] + f["financing_cost"] + f["insurance"]
    f["floating_storage_margin"] = f["contango"] - f["storage_cost"]
    tce_f["tce"] = tce
    return f, tce_f


def _curves(wb: Workbench) -> tuple[pd.DataFrame, pd.DataFrame]:
    levels = wb.panel(
        "curve_levels",
        "brent",
        "brent5",
        "brent6",
        "brent12",
        "wti",
        "wti3",
        "wti4",
        "wti5",
        "wti12",
    )
    pairs = {
        "brent_1_6": ("brent", "brent6"),
        "brent_6_12": ("brent6", "brent12"),
        "wti_1_12": ("wti", "wti12"),
        "brent_wti_m1": ("brent", "wti"),
        "brent_wti_m12": ("brent12", "wti12"),
    }
    cols = {}
    for name, (a, b) in pairs.items():
        f = wb.frame(name, a, b)
        cols[name] = f[a] - f[b]
    return levels, pd.DataFrame(cols)


def _implication(metric: str):  # type: ignore[no-untyped-def]
    def text(v: float, pct: float) -> str:
        rank = f"{ordinal(pct)} percentile"
        if metric == "floating_storage_margin":
            return sign_text(
                v,
                f"Brent contango more than pays for a VLCC in storage: {v:+.2f} USD/bbl/month ({rank}). Floating storage is in the money.",
                f"Contango does not cover floating-storage costs ({v:+.2f} USD/bbl/month, {rank}): no economic floating storage.",
            )
        if metric == "wti_europe_arb":
            return sign_text(
                v,
                f"WTI delivered to Europe is {v:.2f} USD/bbl under Brent ({rank}): the transatlantic arb is open.",
                f"WTI delivered to Europe is {-v:.2f} USD/bbl over Brent ({rank}): the arb is shut.",
            )
        if metric == "wti_china_vs_dubai":
            return sign_text(
                v,
                f"US crude lands in China {v:.2f} USD/bbl under Dubai-linked crude ({rank}): US barrels are competitive in Asia.",
                f"US crude lands in China {-v:.2f} USD/bbl over Dubai-linked crude ({rank}): Middle East barrels win.",
            )
        wide = pct >= 50
        return f"Brent trades {v:.2f} USD/bbl over Dubai ({rank}): " + (
            "a wide EFS makes Dubai-linked crude cheap for Asian buyers and closes the West-to-East arb."
            if wide
            else "a narrow EFS supports Atlantic-basin crude flowing to Asia."
        )

    return text


def compute(series: dict[str, pd.Series], params: BaseModel) -> ProjectResult:
    """All crude_flows metrics; each on its own aligned window."""
    assert isinstance(params, CrudeFlowsParams)
    p = params
    wb = Workbench(series)
    europe, china, ew = _europe(wb, p), _china(wb, p), _east_west(wb)
    storage, tce = _storage(wb, p)
    levels, curve_spreads = _curves(wb)
    frames = {
        "arb_europe": europe,
        "arb_china": china,
        "east_west": ew,
        "freight": wb.panel("freight", "td3c", "td22", "td25", "td20", "td7"),
        "storage": storage,
        "tce": tce,
        "curve_levels": levels,
        "curve_spreads": curve_spreads,
    }
    where = {
        "floating_storage_margin": ("storage", UNIT_STORAGE, "Floating storage margin"),
        "wti_europe_arb": ("arb_europe", UNIT_BBL, "WTI→Europe arb"),
        "wti_china_vs_dubai": ("arb_china", UNIT_BBL, "US crude into China vs Dubai"),
        "efs_proxy": ("east_west", UNIT_BBL, "Brent–Dubai (EFS proxy)"),
    }
    key, unit, headline = where[p.snapshot_metric]
    snap = snapshot(headline, frames, key, p.snapshot_metric, unit, _implication(p.snapshot_metric))
    kpis = [
        kpi("Floating storage margin", storage["floating_storage_margin"], UNIT_STORAGE),
        kpi("WTI→Europe arb", europe["wti_europe_arb"], UNIT_BBL),
        kpi("US crude into China vs Dubai", china["wti_china_vs_dubai"], UNIT_BBL),
        kpi("Brent–Dubai", ew["efs_proxy"], UNIT_BBL),
        kpi("VLCC TCE (approx.)", tce["tce"], "USD/day"),
    ]
    return wb.result(frames, kpis, snap, p.snapshot_metric, STATIC_WARNINGS)
