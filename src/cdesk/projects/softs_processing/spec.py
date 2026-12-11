"""SPEC for softs_processing."""

from __future__ import annotations

from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.softs_processing.compute import compute
from cdesk.projects.softs_processing.page import render
from cdesk.projects.softs_processing.params import SoftsProcessingParams

R = SeriesReq
OPT = {"required": False}
SERIES = (
    R("sb1", "SB1 Comdty"),
    R("qw", "QW1 Comdty"),
    R("sb2", "SB2 Comdty", **OPT),
    R("sb3", "SB3 Comdty", **OPT),
    R("kc1", "KC1 Comdty", **OPT),
    R("kc2", "KC2 Comdty", **OPT),
    R("kc3", "KC3 Comdty", **OPT),
    R("df1", "DF1 Comdty", **OPT),
    R("df2", "DF2 Comdty", **OPT),
    R("df3", "DF3 Comdty", **OPT),
    R("ct1", "CT1 Comdty", **OPT),
    R("ct2", "CT2 Comdty", **OPT),
    R("ct3", "CT3 Comdty", **OPT),
    R("usdbrl", "USDBRL Curncy", **OPT),
    R("cc1", "CC1 Comdty", **OPT),
    R("qc1", "QC1 Comdty", **OPT),
    R("gbpusd", "GBP-USD X-RATE Curncy", **OPT),
    R(
        "ethanol_br",
        "CEPEA ESALQ Ethanol Hydrous Fuel Delivered Paulinia(SP) Daily BVM&F BRL",
        **OPT,
    ),
)

SPEC = ProjectSpec(
    id="softs_processing",
    title="Softs: sugar refining, ethanol parity, coffee & cocoa arbs",
    group="Softs",
    order=60,
    icon="☕",
    thesis="Where softs processing and origin choices pay: white premium, Brazil sugar vs ethanol, arabica vs robusta, London vs New York cocoa, and producer FX.",
    series=SERIES,
    params_model=SoftsProcessingParams,
    compute=compute,
    render=render,
)
