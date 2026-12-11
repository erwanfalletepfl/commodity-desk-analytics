"""dry_bulk_iron compute (pure). Each formula is explained next to its chart in page.py."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd
from pydantic import BaseModel

from cdesk.core.units import PCT
from cdesk.projects.base import ProjectResult
from cdesk.projects.dry_bulk_iron.params import DryBulkIronParams
from cdesk.projects.toolkit import Workbench, kpi, ordinal, snapshot

STATIC_WARNINGS = [
    "No continuous 65 % Fe series: Vale's grade premium is not captured, only the freight difference.",
    "SCO1 diverges from the 'SGX IODEX (61%)' catalog series on overlapping dates: a different contract/fixing, not spliced.",
    "The benchmark index basis moved from 62 % to 61 % Fe; SCO1 levels straddle that change.",
]


def _implication(metric: str) -> Callable[[float, float], str]:
    def text(v: float, pct: float) -> str:
        rank = f"{ordinal(pct)} percentile"
        if metric == "c3_c5_spread":
            return (
                f"Brazilian ore pays {v:.2f} USD/t more freight to China than Australian ore ({rank}): "
                + (
                    "a wide gap weighs on Brazilian FOB netbacks."
                    if pct >= 50
                    else "a narrow gap helps Brazilian ore compete in China."
                )
            )
        if metric == "freight_share_c3":
            return f"Freight from Brazil is {v:.1f} % of the delivered iron ore price ({rank})."
        return f"The FOB-equivalent netback for Brazilian ore is {v:.2f} USD/t ({rank})."

    return text


def compute(series: dict[str, pd.Series], params: BaseModel) -> ProjectResult:
    """Freight spread, freight share of CFR, FOB-equivalent netbacks."""
    assert isinstance(params, DryBulkIronParams)
    p = params
    wb = Workbench(series)
    sp = wb.frame("c3_c5_spread", "c3", "c5")
    sp["c3_c5_spread"] = sp["c3"] - sp["c5"]
    sp["c3_c5_ratio"] = sp["c3"] / sp["c5"]
    b = wb.frame("freight_share_c3", "ore", "c3")
    b["freight_share_c3"] = b["c3"] / b["ore"] * PCT
    b["fob_brazil_equiv"] = b["ore"] - b["c3"]
    if "freight_share_c3" in wb.windows:  # same inputs, same window
        wb.windows["fob_brazil_equiv"] = wb.windows["freight_share_c3"]
    a = wb.frame("freight_share_c5", "ore", "c5")
    a["freight_share_c5"] = a["c5"] / a["ore"] * PCT
    a["fob_aus_equiv"] = a["ore"] - a["c5"]
    shares = b[["ore", "c3", "freight_share_c3", "fob_brazil_equiv"]].join(
        a[["c5", "freight_share_c5", "fob_aus_equiv"]], how="outer"
    )
    frames = {"spread": sp, "shares": shares, "capesize": wb.panel("capesize", "cape_5tc")}
    where = {
        "c3_c5_spread": ("spread", "USD/t", "Brazil vs Australia freight to China (C3 − C5)"),
        "freight_share_c3": ("shares", "%", "Freight share of delivered ore (Brazil)"),
        "fob_brazil_equiv": ("shares", "USD/t", "Brazil FOB-equivalent netback"),
    }
    key, unit, headline = where[p.snapshot_metric]
    snap = snapshot(headline, frames, key, p.snapshot_metric, unit, _implication(p.snapshot_metric))
    kpis = [
        kpi("C3 − C5", sp["c3_c5_spread"], "USD/t"),
        kpi("C3 / C5", sp["c3_c5_ratio"], "×"),
        kpi("Freight share, Brazil", shares["freight_share_c3"], "%"),
        kpi("Freight share, Australia", shares["freight_share_c5"], "%"),
        kpi("Iron ore CFR (SCO1)", shares["ore"], "USD/t"),
    ]
    return wb.result(frames, kpis, snap, p.snapshot_metric, STATIC_WARNINGS)
