"""SPEC for crude_flows."""

from __future__ import annotations

from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.crude_flows.compute import compute
from cdesk.projects.crude_flows.page import render
from cdesk.projects.crude_flows.params import HOUSTON, CrudeFlowsParams

R = SeriesReq
SERIES = (
    R("wti", "CL1 Comdty", fallbacks=("CL1 COMB Comdty",)),
    R("brent", "CO1 Comdty"),
    R("brent6", "CO6 Comdty"),
    R("dubai", "Middle East Dubai Crude FOB Fateh Cargo Spot"),
    R("houston_diff", HOUSTON, required=False),
    R("oman", "OQA1 Comdty", required=False),
    R("td25", "TD25 FFA USD/MT M1 Index", required=False),
    R("td22", "TD22 FFA USD/MT M1 Index", required=False),
    R("td3c", "TD3C FFA 270kt Middle East Gulf to China USD/MT M0", required=False),
    R("td20", "TD20 FFA M1 Index", required=False),
    R("td7", "TD7 FFA 80kt North Sea to Continent USD/MT M1", required=False),
    R("vlsfo", "Singapore VLSFO Index", required=False),
    R("tsfr3m", "TSFR3M Index", required=False),
    R("libor3m", "US0003M Index", required=False),
    R("brent5", "CO5 Comdty", required=False),
    R("brent12", "CO12 Comdty", required=False),
    R("wti3", "CL3 Comdty", required=False),
    R("wti4", "CL4 Comdty", required=False),
    R("wti5", "CL5 Comdty", required=False),
    R("wti12", "CL12 Comdty", required=False),
)

SPEC = ProjectSpec(
    id="crude_flows",
    title="Crude arbs & floating storage",
    group="Oil",
    order=10,
    icon="🛢️",
    thesis="Where US crude can flow (Europe, China), what Brent-Dubai says about East-West, and whether contango pays for floating storage.",
    series=SERIES,
    params_model=CrudeFlowsParams,
    compute=compute,
    render=render,
)
