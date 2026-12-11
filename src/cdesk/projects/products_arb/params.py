"""Parameters for products_arb (defaults in config/params/products_arb.yaml).

Worldscale flat rates come from config/worldscale_flat_rates.yaml (user input).
"""

from __future__ import annotations

from typing import Literal

import yaml
from pydantic import BaseModel, Field

from cdesk.data.catalog import PROJECT_ROOT
from cdesk.projects.params_io import param

FLAT_RATES_PATH = PROJECT_ROOT / "config" / "worldscale_flat_rates.yaml"


def load_flat_rates() -> dict[int, dict[str, float]]:
    """{year: {route: USD/t}} from the user-maintained YAML ({} if absent/empty)."""
    if not FLAT_RATES_PATH.exists():
        return {}
    raw = yaml.safe_load(FLAT_RATES_PATH.read_text(encoding="utf-8")) or {}
    return {int(y): {str(k): float(v) for k, v in routes.items()} for y, routes in raw.items()}


class ProductsArbParams(BaseModel):
    """All inputs that are not in the data."""

    snapshot_metric: Literal[
        "gasoil_crack",
        "crack_321",
        "diesel_usgc_ara_arb_usd_bbl",
        "jet_regrade_usd_bbl",
        "vlsfo_crack",
    ] = param("gasoil_crack", unit="", description="Metric shown on the snapshot card")
    bbl_per_t_gasoil: float = param(
        7.45,
        unit="bbl/t",
        ge=6,
        le=9,
        source="standard conversion factor",
        description="Gasoil/ULSD density",
    )
    bbl_per_t_gasoline: float = param(
        8.45,
        unit="bbl/t",
        ge=7,
        le=10,
        source="standard conversion factor",
        description="Gasoline density",
    )
    bbl_per_t_fuel_oil: float = param(
        6.35,
        unit="bbl/t",
        ge=5,
        le=8,
        source="standard conversion factor",
        description="Fuel oil density",
    )
    nyh_usgc_ulsd_diff_c_gal: float = param(
        5.0,
        unit="USc/gal",
        assumption=True,
        source="desk estimate; USGC ULSD is not in the data",
        description="NY Harbor ULSD (HO) minus US Gulf Coast ULSD",
    )
    worldscale_flat_rates: dict[int, dict[str, float]] = Field(
        default_factory=load_flat_rates,
        description="Worldscale flat rates by year and route (edit config/worldscale_flat_rates.yaml)",
        json_schema_extra={
            "unit": "USD/t at WS100",
            "assumption": True,
            "source": "config/worldscale_flat_rates.yaml (user input)",
        },
    )
