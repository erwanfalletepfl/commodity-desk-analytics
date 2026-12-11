"""Descriptive statistics used for KPIs, regimes and lead/lag panels.

Nothing here claims statistical significance beyond what is computed: percentiles and
z-scores are descriptive; CCF bands are the usual +/-1.96/sqrt(n) white-noise bands.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from cdesk.core.units import PCT

TRADING_DAYS_PER_YEAR = 252
BARTLETT_Z = 1.96


def pct_rank(
    s: pd.Series, value: float | None = None, trailing_years: float | None = None
) -> float:
    """Percentile (0-100) of `value` (default: last obs) within `s`.

    pct = 100 * #{x <= value} / n, over the full window or the trailing N calendar years.
    Returns NaN if the window is empty.
    """
    x = s.dropna()
    if trailing_years is not None and len(x):
        start = pd.Timestamp(x.index.max()) - pd.DateOffset(days=round(365.25 * trailing_years))
        x = x[pd.DatetimeIndex(x.index) > start]
    if x.empty:
        return float("nan")
    v = float(x.iloc[-1]) if value is None else value
    return float(PCT * (x <= v).sum() / len(x))


def rolling_z(
    s: pd.Series, window: int = TRADING_DAYS_PER_YEAR, min_periods: int | None = None
) -> pd.Series:
    """Rolling z-score:  (x - rolling_mean) / rolling_std  over `window` observations."""
    mp = window // 2 if min_periods is None else min_periods
    roll = s.rolling(window, min_periods=mp)
    return (s - roll.mean()) / roll.std()


@dataclass(frozen=True)
class RegimeStats:
    """Current regime (above/below threshold) and how long / how often."""

    above: bool
    run_length: int  # consecutive observations in the current regime, up to the last obs
    pct_time: float  # % of all observations in the current regime


def regime_runs(s: pd.Series, threshold: float = 0.0) -> RegimeStats | None:
    """Regime = s > threshold. Returns None for an empty series."""
    x = s.dropna()
    if x.empty:
        return None
    above = (x > threshold).to_numpy()
    now = bool(above[-1])
    flips = np.flatnonzero(above != now)
    run = len(above) - (int(flips[-1]) + 1 if len(flips) else 0)
    return RegimeStats(above=now, run_length=run, pct_time=float(PCT * (above == now).mean()))


def sustained(cond: pd.Series, min_len: int) -> pd.Series:
    """True on days where `cond` has held for at least `min_len` consecutive observations."""
    c = cond.fillna(False).astype(bool)
    run_id = (~c).cumsum()
    run_len = c.astype(int).groupby(run_id).cumsum()
    return pd.Series(run_len.to_numpy() >= min_len, index=cond.index)


def ccf_with_bands(x: pd.Series, y: pd.Series, max_lag: int = 20) -> pd.DataFrame:
    """Cross-correlation of first differences: corr(dx_t, dy_{t+lag}) for |lag| <= max_lag.

    Inputs must already be roll-safe (spreads or roll-adjusted series): this function only
    differences them. Band = 1.96 / sqrt(n) with n = overlapping differenced observations.
    """
    d = pd.concat([x, y], axis=1, join="inner").diff().dropna()
    dx, dy = d.iloc[:, 0], d.iloc[:, 1]
    lags = range(-max_lag, max_lag + 1)
    ccf = [float(dx.corr(dy.shift(-k))) for k in lags]
    band = BARTLETT_Z / np.sqrt(len(d)) if len(d) else float("nan")
    return pd.DataFrame({"lag": list(lags), "ccf": ccf, "band": band})
