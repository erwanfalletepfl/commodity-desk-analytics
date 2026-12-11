"""Parameters for gas_power (defaults in config/params/gas_power.yaml)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from cdesk.core.units import API2_MWH_TH_PER_T
from cdesk.projects.params_io import param


class GasPowerParams(BaseModel):
    """All inputs that are not in the data."""

    snapshot_metric: Literal["variable_netback", "full_margin", "eua_gap", "nbp_ttf"] = param(
        "variable_netback", unit="", description="Metric shown on the snapshot card"
    )
    hh_multiplier: float = param(
        1.15,
        unit="×HH",
        ge=0,
        source="standard US LNG SPA (115 % of Henry Hub)",
        description="Feed-gas price as a multiple of Henry Hub",
    )
    tolling_usd_mmbtu: float = param(
        2.75,
        unit="USD/MMBtu",
        ge=0,
        assumption=True,
        source="typical US liquefaction tolling fee (sunk)",
        description="Liquefaction fee (sunk once contracted)",
    )
    shipping_usd_mmbtu: float = param(
        1.2,
        unit="USD/MMBtu",
        ge=0,
        assumption=True,
        source="desk estimate, USG→NW Europe",
        description="LNG shipping",
    )
    regas_usd_mmbtu: float = param(
        0.4,
        unit="USD/MMBtu",
        ge=0,
        assumption=True,
        source="desk estimate",
        description="Regasification in Europe",
    )
    coal_eff: float = param(
        0.38,
        unit="MWh_e/MWh_th",
        ge=0.1,
        le=0.7,
        assumption=True,
        source="typical hard-coal plant",
        description="Coal plant efficiency",
    )
    gas_eff: float = param(
        0.55,
        unit="MWh_e/MWh_th",
        ge=0.1,
        le=0.7,
        assumption=True,
        source="typical CCGT",
        description="Gas plant efficiency",
    )
    api2_mwh_per_t: float = param(
        API2_MWH_TH_PER_T,
        unit="MWh_th/t",
        ge=1,
        source="6,000 kcal/kg NAR",
        description="Energy content of API2 coal",
    )
