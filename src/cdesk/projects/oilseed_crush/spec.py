"""SPEC for oilseed_crush."""

from __future__ import annotations

from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.oilseed_crush.compute import compute
from cdesk.projects.oilseed_crush.page import render
from cdesk.projects.oilseed_crush.params import PARANAGUA, PMAX, OilseedCrushParams

R = SeriesReq
SERIES = (
    R("soy", "S 1 Comdty", fallbacks=("S 1 COMB Comdty",)),
    R("meal", "SM1 Comdty"),
    R("oil", "BO1 Comdty"),
    R("cn_meal", "AE1 Comdty", fallbacks=("AE1 COMB Comdty",)),
    R("cn_oil", "SH1 Comdty", fallbacks=("SH1 COMB Comdty",)),
    R("usdcny", "USD-CNY X-RATE Curncy", fallbacks=("USDCNY Curncy", "USDCNH BGN Curncy")),
    R("cn_soy1", "AK1 COMB Comdty", required=False),
    R("pmax", PMAX, required=False),
    R("p8", "P8 FFA 66kt Santos to Qingdao M0", required=False),
    R("fob_basis", PARANAGUA, required=False),
    R("usdbrl", "USDBRL Curncy", required=False),
    R("usdars", "USDARS BGN Curncy", required=False),
)

SPEC = ProjectSpec(
    id="oilseed_crush",
    title="China soy import crush vs US board crush",
    group="Ags",
    order=20,
    icon="🌱",
    thesis="Is it profitable for a Chinese crusher to import Brazilian beans today, and how does that compare with the US board crush?",
    series=SERIES,
    params_model=OilseedCrushParams,
    compute=compute,
    render=render,
)
