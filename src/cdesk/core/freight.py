"""Freight conversions: Worldscale -> USD/t and an approximate VLCC time-charter equivalent."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd

from cdesk.core.units import PCT

FlatRates = Mapping[int, Mapping[str, float]]  # {year: {route: USD/t at WS100}}


def worldscale_to_usd_t(
    ws: pd.Series, route: str, flat_rates: FlatRates
) -> tuple[pd.Series, list[str]]:
    """Worldscale points -> USD/t:  WS / 100 * flat_rate[year][route].

    Years without a flat rate give NaN plus a warning; flat rates are never extrapolated.
    """
    years = pd.DatetimeIndex(ws.index).year
    rate = np.array([flat_rates.get(int(y), {}).get(route, np.nan) for y in years], dtype=float)
    missing = sorted({int(y) for y, r in zip(years, rate, strict=True) if np.isnan(r)})
    warnings = (
        [f"{route}: no Worldscale flat rate for {missing}; USD/t not shown for those years"]
        if missing
        else []
    )
    return pd.Series(ws.to_numpy() / PCT * rate, index=ws.index, name=f"{route}_usd_t"), warnings


def vlcc_tce(
    freight_usd_t: pd.Series,
    cargo_t: float,
    bunker_usd_t: pd.Series,
    bunker_t_per_day: float,
    voyage_days: float,
    port_costs_usd: float,
) -> pd.Series:
    """Approximate time-charter equivalent, USD/day.

    TCE = (freight * cargo_t - bunker * bunker_t_per_day * voyage_days - port_costs) / voyage_days
    """
    if voyage_days <= 0:
        raise ValueError("voyage_days must be > 0")
    revenue = freight_usd_t * cargo_t
    fuel = bunker_usd_t * bunker_t_per_day * voyage_days
    return (revenue - fuel - port_costs_usd) / voyage_days
