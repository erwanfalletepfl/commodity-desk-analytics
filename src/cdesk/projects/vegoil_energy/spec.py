"""SPEC for vegoil_energy."""

from __future__ import annotations

from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.vegoil_energy.compute import compute
from cdesk.projects.vegoil_energy.page import render
from cdesk.projects.vegoil_energy.params import VegoilEnergyParams

R = SeriesReq
SERIES = (
    R("palm", "KO1 Comdty"),
    R("usdmyr", "USDMYR REGN Curncy"),
    R("gasoil", "QS1 Comdty"),
    R("cn_olein", "PAL1 COMB Comdty", required=False),
    R("bo", "BO1 Comdty", required=False),
    R("cn_soyoil", "SH1 Comdty", required=False),
    R("rapeseed", "IJ1 Comdty", required=False),
    R("canola", "RS1 Comdty", required=False),
    R("usdcad", "USDCAD BGN Curncy", required=False),
    R("eurusd", "EURUSD Curncy", fallbacks=("EURUSD BGN Curncy",), required=False),
    R("ho", "HO1 Comdty", required=False),
    R("ethanol", "DL1 COMB Comdty", required=False),
    R("corn", "C 1 Comdty", required=False),
    R("ng", "NG1 Comdty", required=False),
)

SPEC = ProjectSpec(
    id="vegoil_energy",
    title="Veg-oil ↔ energy nexus",
    group="Ags",
    order=30,
    icon="🌴",
    thesis="Where vegetable oils trade against diesel and each other: blending economics (POGO, BOHO), oil spreads and the ethanol crush.",
    series=SERIES,
    params_model=VegoilEnergyParams,
    compute=compute,
    render=render,
)
