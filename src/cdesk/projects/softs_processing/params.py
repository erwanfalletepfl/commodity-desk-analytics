"""Parameters for softs_processing (defaults in config/params/softs_processing.yaml)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from cdesk.projects.params_io import param

CONSECANA = "CONSECANA-SP ATR conversion factors"


class SoftsProcessingParams(BaseModel):
    """All inputs that are not in the data."""

    snapshot_metric: Literal[
        "refining_margin",
        "arabica_robusta_usd_t",
        "sugar_ethanol_premium_c_lb",
        "cocoa_london_ny_usd_t",
    ] = param("refining_margin", unit="", description="Metric shown on the snapshot card")
    refining_cost_usd_t: float = param(
        110.0,
        unit="USD/t",
        ge=0,
        assumption=True,
        source="desk estimate, destination refinery",
        description="Cost of refining raw into white sugar",
    )
    atr_kg_per_t_sugar: float = param(
        1049.5,
        unit="kg ATR/t",
        ge=900,
        le=1200,
        assumption=True,
        source=CONSECANA,
        description="Total recoverable sugar (ATR) needed per tonne of VHP raw sugar",
    )
    atr_kg_per_m3_hydrous: float = param(
        1691.3,
        unit="kg ATR/m³",
        ge=1400,
        le=2000,
        assumption=True,
        source=CONSECANA,
        description="ATR needed per m³ of hydrous ethanol",
    )
    ethanol_tax_share_pct: float = param(
        0.0,
        unit="%",
        ge=0,
        le=60,
        assumption=True,
        source="depends on the CEPEA indicator basis; 0 = use as quoted",
        description="Share of the CEPEA hydrous price that is taxes, stripped for a mill-gate comparison",
    )
    sugar_fobbing_usd_t: float = param(
        0.0,
        unit="USD/t",
        ge=0,
        assumption=True,
        source="desk estimate; 0 = gross parity",
        description="Mill-to-FOB Santos logistics deducted from SB1 for the ethanol parity",
    )
