"""SPEC for gas_power."""

from __future__ import annotations

from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.gas_power.compute import compute
from cdesk.projects.gas_power.page import render
from cdesk.projects.gas_power.params import GasPowerParams

R = SeriesReq
SERIES = (
    R("ttf", "TZT1 Comdty"),
    R("hh", "NG1 Comdty", fallbacks=("NG1 COMB Comdty",)),
    R("eurusd", "EURUSD Curncy", fallbacks=("EURUSD BGN Curncy",)),
    R("coal", "XA1 Comdty"),
    R("eua", "MO1 Comdty"),
    R("ttf2", "TZT2 Comdty", required=False),
    R("hh2", "NG2 Comdty", required=False),
    R("ttf_phys", "TTFG1MON SONA Index", required=False),
    R("nbp", "SA1 Comdty", required=False),
    R("gbpusd", "GBP-USD X-RATE Curncy", required=False),
)

SPEC = ProjectSpec(
    id="gas_power",
    title="US LNG netback & EU fuel switching",
    group="Gas & Power",
    order=50,
    icon="🔥",
    thesis="Does a US LNG cargo still pay to go to Europe, and is gas or coal setting the European power margin?",
    series=SERIES,
    params_model=GasPowerParams,
    compute=compute,
    render=render,
)
