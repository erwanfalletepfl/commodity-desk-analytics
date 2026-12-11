"""Synthetic inputs for project tests."""

from __future__ import annotations

import pandas as pd

DATES = pd.bdate_range("2024-03-01", periods=30)


def const(value: float, dates: pd.DatetimeIndex = DATES) -> pd.Series:
    """A constant series on business days (after the LIBOR->SOFR splice)."""
    return pd.Series(float(value), index=dates)


def last(frame: pd.DataFrame, col: str) -> float:
    """Last value of a column."""
    return float(frame[col].dropna().iloc[-1])
