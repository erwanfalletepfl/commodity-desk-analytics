"""Parameters for carry_monitor. Pairs are config-driven: new pairs are YAML only."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from cdesk.projects.params_io import param

Financing = Literal["usd_3m", "myr_klibor", "eur_estr"]


class CarryPair(BaseModel):
    """One near/far pair. Storage is in the pair's native price unit per month (⚠)."""

    name: str
    near: str = Field(description="tickers.json key of the near leg")
    far: str = Field(description="tickers.json key of the far leg")
    calendar: str = Field(description="key in config/contract_calendars.yaml")
    n_near: int = Field(1, ge=1, description="generic position of the near leg")
    n_far: int = Field(2, ge=2, description="generic position of the far leg")
    unit: str = Field(description="native price unit, e.g. USc/bu")
    storage_per_month: float = Field(ge=0, description="⚠ storage cost per month in native units")
    financing: Financing = "usd_3m"


class CarryMonitorParams(BaseModel):
    """Pair list + regime thresholds + financing assumptions."""

    snapshot_pair: str = param(
        "Brent CO1/CO6",
        unit="",
        description="Pair shown on the snapshot card (must be a pair name)",
    )
    pays_to_store_pct: float = param(
        80.0, unit="% of full carry", description="At or above: 'pays to store'"
    )
    inverted_pct: float = param(
        0.0, unit="% of full carry", description="At or below: 'inverted / sell prompt'"
    )
    financing_spread_pct: float = param(
        0.0,
        unit="% p.a.",
        ge=0,
        assumption=True,
        source="desk estimate; 0 = benchmark rate only",
        description="Funding spread added to the benchmark rate",
    )
    myr_rate_fallback_pct: float = param(
        3.0,
        unit="% p.a.",
        assumption=True,
        fallback_for="KLIB3M",
        source="desk estimate",
        description="MYR financing rate where KLIBOR 3M has no print",
    )
    eur_rate_fallback_pct: float = param(
        2.0,
        unit="% p.a.",
        assumption=True,
        fallback_for="ESTRON Index",
        source="desk estimate",
        description="EUR financing rate where €STR has no print (before 2019-10)",
    )
    pairs: list[CarryPair] = Field(
        default_factory=list,
        description="Near/far pairs (edit config/params/carry_monitor.yaml to add tickers)",
        json_schema_extra={
            "unit": "",
            "assumption": False,
            "source": "config/params/carry_monitor.yaml",
        },
    )
