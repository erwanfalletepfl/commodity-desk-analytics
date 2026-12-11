"""Parameters for crude_flows (defaults in config/params/crude_flows.yaml)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from cdesk.projects.params_io import param

HOUSTON = "WTI Houston vs Cushing Index"
DENSITY_SRC = "standard conversion factor"


class CrudeFlowsParams(BaseModel):
    """All inputs that are not in the data."""

    snapshot_metric: Literal[
        "floating_storage_margin", "wti_europe_arb", "wti_china_vs_dubai", "efs_proxy"
    ] = param("floating_storage_margin", unit="", description="Metric shown on the snapshot card")
    cushing_houston_diff: float = param(
        1.0,
        unit="USD/bbl",
        assumption=True,
        fallback_for=HOUSTON,
        source="desk estimate",
        description="WTI Houston minus Cushing, used only where the Houston index has no print",
    )
    bbl_per_t_wti: float = param(
        7.6, unit="bbl/t", ge=5, le=9, source=DENSITY_SRC, description="WTI density"
    )
    bbl_per_t_dubai: float = param(
        7.3, unit="bbl/t", ge=5, le=9, source=DENSITY_SRC, description="Dubai density"
    )
    bbl_per_t_brent: float = param(
        7.5, unit="bbl/t", ge=5, le=9, source=DENSITY_SRC, description="Brent density"
    )
    quality_adj_wti_vs_dubai: float = param(
        0.0,
        unit="USD/bbl",
        assumption=True,
        source="desk estimate",
        description="Refinery value of WTI over Dubai in China (added to the Dubai side)",
    )
    cargo_t: float = param(270_000, unit="t", ge=1, description="VLCC cargo size (TD3C/TD22 basis)")
    cargo_bbl: float = param(
        2_000_000, unit="bbl", ge=1, description="VLCC cargo in barrels (floating storage)"
    )
    voyage_days: float = param(
        45,
        unit="days",
        ge=1,
        assumption=True,
        source="desk estimate, MEG-China round voyage",
        description="Round-voyage days for the TCE approximation",
    )
    bunker_t_per_day: float = param(
        55,
        unit="t/day",
        ge=0,
        assumption=True,
        source="desk estimate, eco VLCC laden/ballast average",
        description="Bunker consumption",
    )
    port_costs: float = param(
        300_000,
        unit="USD",
        ge=0,
        assumption=True,
        source="desk estimate",
        description="Port costs per voyage",
    )
    financing_spread_pct: float = param(
        2.0,
        unit="% p.a.",
        ge=0,
        assumption=True,
        source="desk estimate",
        description="Trader funding spread over USD 3M",
    )
    insurance_usd_bbl_month: float = param(
        0.05,
        unit="USD/bbl/month",
        ge=0,
        assumption=True,
        source="desk estimate",
        description="Cargo insurance while stored",
    )
