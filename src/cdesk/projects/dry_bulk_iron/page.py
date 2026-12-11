"""dry_bulk_iron tabs: every chart is explained from first principles (ui.chart_block)."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import BaseModel

from cdesk.projects.base import ProjectResult
from cdesk.projects.dry_bulk_iron import charts
from cdesk.ui import components as ui
from cdesk.ui import mechanism as mc

EMPTY = pd.Series(dtype=float)


def _col(frame: pd.DataFrame, col: str) -> pd.Series:
    return frame[col].dropna() if col in frame else EMPTY


def _freight(r: ProjectResult) -> None:
    s = r.frames["spread"]
    c3, c5 = _col(s, "c3"), _col(s, "c5")
    ui.chart_block(
        "db-f1",
        ui.ts_chart(
            s,
            ["c3", "c5"],
            title="Capesize freight to Qingdao",
            y_title="USD/t",
            labels={"c3": "C3 Tubarão (Brazil)", "c5": "C5 W. Australia"},
        ),
        title="Capesize freight from Brazil and Australia",
        context="China buys iron ore delivered to its ports. Brazil (Vale) and Australia (Rio Tinto, BHP, FMG) compete on that delivered price.",
        explanation="C3 (Tubarão → Qingdao) and C5 (West Australia → Qingdao) are the Baltic Capesize routes for these two trades, in USD per tonne of ore. The Brazilian voyage is roughly three times longer (about 11,000 vs 3,600 nautical miles), so it needs more ship-days per tonne, and C3 is structurally higher and swings more when Capesize rates move.",
        insight=f"C3 is {c3.iloc[-1]:.2f} and C5 {c5.iloc[-1]:.2f} USD/t on their last common date."
        if len(s.dropna())
        else "",
    )
    sp = _col(s, "c3_c5_spread")
    ui.chart_block(
        "db-f2",
        ui.ts_chart(
            s,
            ["c3_c5_spread"],
            title="Brazil freight disadvantage (C3 − C5)",
            y_title="USD/t",
            zero_line=True,
        ),
        title="Brazil's freight disadvantage",
        context="For the same delivered price, every extra dollar of freight is a dollar less for the Brazilian miner.",
        explanation="C3 − C5 is the extra freight a Brazilian tonne pays to reach China. When Capesize rates rise, this gap widens in dollars because the longer voyage absorbs more ship time, so Brazilian ore loses competitiveness exactly when freight is expensive. C5 stops on 2026-08-07, so this series ends there.",
        formulas=["c3_c5_spread = c3 − c5", "c3_c5_ratio = c3 / c5"],
        insight=f"{mc.level(sp, 'USD/t', 'The gap')}." if len(sp) else "",
    )


def _shares(r: ProjectResult) -> None:
    sh = r.frames["shares"]
    split = charts.netback_split(r)
    ui.chart_block(
        "db-s0",
        split.figure,
        title="One delivered price, split between miner and shipowner",
        context="What does each miner keep at its own port?",
        explanation="The delivered price (SCO1, the SGX iron ore future, CFR China) minus each route's freight gives each origin's FOB netback. Both bars total the same CFR price; only the split differs. No continuous 65 % Fe series is in the data, so Vale's grade premium is ignored: this isolates the freight effect.",
        formulas=["fob_brazil_equiv = ore − c3", "fob_aus_equiv = ore − c5"],
        insight=split.insight,
    )
    share = _col(sh, "freight_share_c3")
    ui.chart_block(
        "db-s1",
        ui.ts_chart(
            sh,
            ["freight_share_c3", "freight_share_c5"],
            title="Freight as a share of delivered iron ore",
            y_title="% of CFR price",
            labels={"freight_share_c3": "Brazil (C3)", "freight_share_c5": "Australia (C5)"},
        ),
        title="Freight as a share of the delivered price",
        context="When freight is a large slice of the CFR price, the cheaper-to-deliver origin wins market share.",
        explanation="Dividing freight by the ore price removes the price level: 30 USD/t of freight matters far more at 90 USD/t ore than at 200. A rising share means freight, not mining cost, is deciding which origin competes.",
        formulas=["freight_share_c3 = c3 / ore × 100", "freight_share_c5 = c5 / ore × 100"],
        insight=f"{mc.level(share, '%', 'Brazil’s freight share', 1)}." if len(share) else "",
    )
    y = charts.share_years(r)
    ui.chart_block(
        "db-s2",
        y.figure,
        title="Brazil's freight share by year",
        context="Is today's share a regime or a spike?",
        explanation="Calendar-year averages of the Brazilian freight share, with the median year as the reference.",
        insight=y.insight,
    )
    ui.chart_block(
        "db-s3",
        ui.ts_chart(
            sh,
            ["fob_brazil_equiv", "fob_aus_equiv"],
            title="FOB-equivalent netbacks (same benchmark grade)",
            y_title="USD/t",
            labels={
                "fob_brazil_equiv": "Brazil (ore − C3)",
                "fob_aus_equiv": "Australia (ore − C5)",
            },
        ),
        title="FOB netbacks over time",
        context="Netbacks show what each origin's mine actually earns per tonne at its port.",
        explanation="The gap between the two lines is exactly C3 − C5, the freight gap, because both start from the same CFR price.",
        insight=f"{mc.level(_col(sh, 'fob_brazil_equiv'), 'USD/t', 'The Brazilian netback')}.",
    )


def _cape(r: ProjectResult) -> None:
    c = r.frames["capesize"]
    t = _col(c, "cape_5tc")
    ui.chart_block(
        "db-c1",
        ui.ts_chart(c, ["cape_5tc"], title="Capesize 5TC (time-charter average)", y_title="USD/day")
        if len(t)
        else None,
        title="Capesize 5TC",
        context="Route rates in USD/t and time-charter rates in USD/day describe the same ships from two angles.",
        explanation="The 5TC is the average of five Capesize time-charter routes: what a ship earns per day. It is the GFI FFA for the first month, with history only from September 2025. It moves with C3 and C5 because both are priced off the same pool of ships.",
        insight=f"{mc.level(t, 'USD/day', 'The 5TC', 0)}."
        if len(t)
        else "Capesize 5TC FFA not available.",
    )


def render(result: ProjectResult, params: BaseModel) -> None:
    """Freight spread, freight share & netbacks, Capesize time-charter."""
    tabs = st.tabs(["C3 vs C5", "Freight share & netbacks", "Capesize 5TC"])
    with tabs[0]:
        _freight(result)
    with tabs[1]:
        _shares(result)
    with tabs[2]:
        _cape(result)
