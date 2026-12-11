"""Parameters for oilseed_crush (defaults in config/params/oilseed_crush.yaml)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from cdesk.projects.params_io import param

PARANAGUA = "Soy FOB Basis Paranagua M1 Index"
PMAX = "Pmax Santos to N China Index"


class OilseedCrushParams(BaseModel):
    """All inputs that are not in the data."""

    snapshot_metric: Literal["cn_crush_usd_t", "us_board_crush_usd_bu", "nongmo_premium_cny_t"] = (
        param("cn_crush_usd_t", unit="", description="Metric shown on the snapshot card")
    )
    premium_source: Literal["paranagua_basis", "parameter"] = param(
        "paranagua_basis",
        unit="",
        description="FOB premium: Paranaguá basis series, or the fixed parameter below",
    )
    fob_premium_usd_t: float = param(
        0.0,
        unit="USD/t",
        assumption=True,
        source="desk estimate",
        description="FOB premium over CBOT; used only when premium_source = parameter",
    )
    freight_source: Literal["pmax_santos_n_china", "p8_ffa"] = param(
        "pmax_santos_n_china",
        unit="",
        description="Freight series: Pmax Santos→N China spot index (2016+) or P8 FFA M0 (holes 2022-11→2025-01)",
    )
    use_freight_fallback: bool = param(
        False, unit="", description="Fill days without a freight print with freight_fallback_usd_t"
    )
    freight_fallback_usd_t: float = param(
        45.0,
        unit="USD/t",
        ge=0,
        assumption=True,
        fallback_for=PMAX,
        source="desk estimate",
        description="Santos→China Panamax freight where the freight series has no print (only if the toggle is on)",
    )
    meal_yield_cn: float = param(
        0.785,
        unit="t/t beans",
        ge=0,
        le=1,
        assumption=True,
        source="industry average crush yield",
        description="Meal yield of a Chinese crusher",
    )
    oil_yield_cn: float = param(
        0.185,
        unit="t/t beans",
        ge=0,
        le=1,
        assumption=True,
        source="industry average crush yield",
        description="Oil yield of a Chinese crusher",
    )
    tariff_pct: float = param(
        3.0,
        unit="%",
        ge=0,
        assumption=True,
        source="China MFN tariff on soybeans (Brazil origin); US origin faces additional retaliatory tariffs",
        description="Import tariff (policy dependent, origin specific)",
    )
    vat_pct: float = param(
        9.0, unit="%", ge=0, source="China VAT on agricultural imports", description="Import VAT"
    )
    processing_cost_cny_t: float = param(
        150.0,
        unit="CNY/t",
        ge=0,
        assumption=True,
        source="desk estimate",
        description="Crushing cost",
    )
    buy_window_threshold_usd_t: float = param(
        0.0, unit="USD/t", description="Margin above which Chinese crushers buy"
    )
    buy_window_min_days: int = param(
        10,
        unit="days",
        ge=1,
        description="Consecutive days above the threshold to flag a buying window",
    )
