"""SPEC for products_arb."""

from __future__ import annotations

from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.products_arb.compute import compute
from cdesk.projects.products_arb.page import render
from cdesk.projects.products_arb.params import ProductsArbParams

R = SeriesReq
SERIES = (
    R("gasoil", "QS1 Comdty"),
    R("ho", "HO1 Comdty", fallbacks=("HO1 COMB Comdty",)),
    R("rbob", "XB1 Comdty", fallbacks=("XB1 COMB Comdty",)),
    R("brent", "CO1 Comdty"),
    R("wti", "CL1 Comdty", fallbacks=("CL1 COMB Comdty",)),
    R("gasoil2", "QS2 Comdty", required=False),
    R("ho2", "HO2 Comdty", required=False),
    R("rbob2", "XB2 Comdty", required=False),
    R("tc14", "TC14 FFA 38kt US Gulf to Cont Worldscale M1", required=False),
    R("tc2", "TC2 FFA 37kt Continent to USAC Worldscale M1", required=False),
    R("vlsfo", "Singapore VLSFO Index", required=False),
    R("jet_crack", "USGC Jet vs NYMEX WTI Crck M1 Index", required=False),
)

SPEC = ProjectSpec(
    id="products_arb",
    title="Transatlantic products arb & cracks",
    group="Oil",
    order=40,
    icon="⛽",
    thesis="Which way do diesel and gasoline flow across the Atlantic, and where are refining margins and prompt product tightness?",
    series=SERIES,
    params_model=ProductsArbParams,
    compute=compute,
    render=render,
)
