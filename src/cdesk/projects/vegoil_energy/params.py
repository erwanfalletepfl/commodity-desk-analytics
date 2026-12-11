"""Parameters for vegoil_energy (defaults in config/params/vegoil_energy.yaml)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from cdesk.projects.params_io import param


class VegoilEnergyParams(BaseModel):
    """All inputs that are not in the data."""

    snapshot_metric: Literal["pogo", "boho_usd_gal", "soy_palm_usd_t", "ethanol_crush_usd_bu"] = (
        param("pogo", unit="", description="Metric shown on the snapshot card")
    )
    soyoil_lb_per_gal: float = param(
        7.5,
        unit="lb/gal",
        ge=6,
        le=9,
        source="standard soybean-oil density",
        description="Converts soybean oil USc/lb to USc/gal for BOHO",
    )
    ethanol_gal_per_bu: float = param(
        2.8,
        unit="gal/bu",
        ge=2,
        le=3.2,
        assumption=True,
        source="typical US dry-mill yield",
        description="Ethanol yield per bushel of corn",
    )
    ddgs_credit_usd_bu: float = param(
        0.0,
        unit="USD/bu",
        ge=0,
        assumption=True,
        source="not in the data",
        description="DDGS co-product credit",
    )
    ng_mmbtu_per_bu: float = param(
        0.07,
        unit="MMBtu/bu",
        ge=0,
        assumption=True,
        source="typical dry-mill gas use",
        description="Natural gas used per bushel",
    )
