"""softs_processing compute (pure). Each formula is explained next to its chart in page.py."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd
from pydantic import BaseModel

from cdesk.core.fx import from_usd, to_usd
from cdesk.core.units import (
    LITRES_PER_M3,
    PCT,
    cents_lb_to_usd_t,
    ethanol_brl_m3_to_sugar_c_lb,
    usd_t_to_cents_lb,
)
from cdesk.data.catalog import Unit
from cdesk.projects.base import ProjectResult
from cdesk.projects.softs_processing.params import SoftsProcessingParams
from cdesk.projects.toolkit import Workbench, kpi, ordinal, sign_text, snapshot

BRL = Unit.BRL_PER_USD
STRUCTURE_PAIRS = {
    "sugar_1_2": ("sb1", "sb2"),
    "sugar_2_3": ("sb2", "sb3"),
    "arabica_1_2": ("kc1", "kc2"),
    "arabica_2_3": ("kc2", "kc3"),
    "robusta_1_2": ("df1", "df2"),
    "robusta_2_3": ("df2", "df3"),
    "cotton_1_2": ("ct1", "ct2"),
    "cotton_2_3": ("ct2", "ct3"),
}

STATIC_WARNINGS = [
    "QW1 and SB1 generic fronts reference different delivery months: the white premium is approximate around rolls.",
    "Ethanol parity compares a delivered Paulínia ethanol price with FOB Santos sugar: gross parity unless fobbing and taxes are set.",
    "London cocoa (QC) and New York cocoa (CC) differ in delivery months and deliverable origins.",
]


def _sugar(wb: Workbench, p: SoftsProcessingParams) -> pd.DataFrame:
    f = wb.frame("refining_margin", "qw", "sb1")
    f["sb_usd_t"] = cents_lb_to_usd_t(f["sb1"])
    f["white_premium"] = f["qw"] - f["sb_usd_t"]
    f["refining_margin"] = f["white_premium"] - p.refining_cost_usd_t
    return f


def _ethanol(wb: Workbench, p: SoftsProcessingParams) -> pd.DataFrame:
    f = wb.frame("sugar_ethanol_premium_c_lb", "sb1", "ethanol_br", "usdbrl")
    litres = p.atr_kg_per_t_sugar / p.atr_kg_per_m3_hydrous * LITRES_PER_M3
    net_eth = f["ethanol_br"] * (1 - p.ethanol_tax_share_pct / PCT)
    f["ethanol_parity_c_lb"] = ethanol_brl_m3_to_sugar_c_lb(net_eth, f["usdbrl"], litres)
    f["sugar_net_c_lb"] = f["sb1"] - usd_t_to_cents_lb(p.sugar_fobbing_usd_t)
    f["sugar_ethanol_premium_c_lb"] = f["sugar_net_c_lb"] - f["ethanol_parity_c_lb"]
    return f


def _coffee(wb: Workbench) -> pd.DataFrame:
    f = wb.frame("arabica_robusta_usd_t", "kc1", "df1")
    f["kc_usd_t"] = cents_lb_to_usd_t(f["kc1"])
    f["arabica_robusta_usd_t"] = f["kc_usd_t"] - f["df1"]
    f["arabica_robusta_ratio"] = f["kc_usd_t"] / f["df1"]
    return f


def _cocoa(wb: Workbench) -> pd.DataFrame:
    f = wb.frame("cocoa_london_ny_usd_t", "qc1", "gbpusd", "cc1")
    f["qc_usd_t"] = to_usd(f["qc1"], f["gbpusd"], Unit.USD_PER_GBP, "GBP")
    f["cocoa_london_ny_usd_t"] = f["qc_usd_t"] - f["cc1"]
    return f


def _brl(wb: Workbench) -> pd.DataFrame:
    s = wb.frame("sugar_brl_t", "sb1", "usdbrl")
    k = wb.frame("coffee_brl_t", "kc1", "usdbrl")
    return pd.concat(
        [
            from_usd(cents_lb_to_usd_t(s["sb1"]), s["usdbrl"], BRL, "BRL").rename("sb_brl_t"),
            from_usd(cents_lb_to_usd_t(k["kc1"]), k["usdbrl"], BRL, "BRL").rename("kc_brl_t"),
        ],
        axis=1,
        sort=True,
    )


def _structure(wb: Workbench) -> pd.DataFrame:
    cols = {}
    for name, (near, far) in STRUCTURE_PAIRS.items():
        f = wb.frame(name, near, far)
        cols[name] = (f[near] - f[far]) / f[far] * PCT
    return pd.DataFrame(cols)


def _implication(metric: str) -> Callable[[float, float], str]:
    def text(v: float, pct: float) -> str:
        rank = f"{ordinal(pct)} percentile"
        if metric == "refining_margin":
            return sign_text(
                v,
                f"Refining raw into white sugar earns {v:.0f} USD/t after costs ({rank}): destination refiners run hard.",
                f"The white premium is {-v:.0f} USD/t short of refining costs ({rank}): refiners cut runs and raw demand softens.",
            )
        if metric == "sugar_ethanol_premium_c_lb":
            return sign_text(
                v,
                f"Sugar pays {v:.2f} USc/lb more than hydrous ethanol ({rank}): Brazilian mills maximise sugar.",
                f"Ethanol pays {-v:.2f} USc/lb more than sugar ({rank}): mills shift cane to ethanol, a floor under SB.",
            )
        if metric == "cocoa_london_ny_usd_t":
            return sign_text(
                v,
                f"London cocoa trades {v:.0f} USD/t over New York ({rank}).",
                f"London cocoa trades {-v:.0f} USD/t under New York ({rank}).",
            )
        return f"Arabica trades {v:.0f} USD/t over robusta ({rank}): " + (
            "roasters have an incentive to blend more robusta."
            if pct >= 50
            else "arabica is relatively cheap versus robusta."
        )

    return text


def compute(series: dict[str, pd.Series], params: BaseModel) -> ProjectResult:
    """White premium, ethanol parity, coffee and cocoa arbs, BRL lens, curve structure."""
    assert isinstance(params, SoftsProcessingParams)
    p = params
    wb = Workbench(series)
    frames = {
        "sugar": _sugar(wb, p),
        "ethanol": _ethanol(wb, p),
        "coffee": _coffee(wb),
        "cocoa": _cocoa(wb),
        "brl": _brl(wb),
        "structure": _structure(wb),
    }
    where = {
        "refining_margin": ("sugar", "USD/t", "White sugar refining margin"),
        "sugar_ethanol_premium_c_lb": ("ethanol", "USc/lb", "Brazil sugar vs ethanol"),
        "arabica_robusta_usd_t": ("coffee", "USD/t", "Arabica − robusta"),
        "cocoa_london_ny_usd_t": ("cocoa", "USD/t", "London − New York cocoa"),
    }
    key, unit, headline = where[p.snapshot_metric]
    snap = snapshot(headline, frames, key, p.snapshot_metric, unit, _implication(p.snapshot_metric))
    st = frames["structure"]
    inverted = [c for c in st if not st[c].dropna().empty and st[c].dropna().iloc[-1] > 0]
    warnings = [
        *STATIC_WARNINGS,
        *(
            [f"Inverted curves (near above far) on the latest date: {', '.join(inverted)}"]
            if inverted
            else []
        ),
    ]
    kpis = [
        kpi("Refining margin", frames["sugar"]["refining_margin"], "USD/t"),
        kpi("Sugar vs ethanol", frames["ethanol"]["sugar_ethanol_premium_c_lb"], "USc/lb"),
        kpi("Arabica − robusta", frames["coffee"]["arabica_robusta_usd_t"], "USD/t"),
        kpi("London − NY cocoa", frames["cocoa"]["cocoa_london_ny_usd_t"], "USD/t"),
        kpi("Sugar in BRL", frames["brl"]["sb_brl_t"], "BRL/t"),
    ]
    return wb.result(frames, kpis, snap, p.snapshot_metric, warnings)
