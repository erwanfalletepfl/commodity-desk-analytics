"""Align series with different calendars and different last-print dates.

Rules (CLAUDE.md §1, §4):
- Index = business days spanning the union of all inputs. Weekend prints are kept long
  enough to be carried onto the next business day, then weekend rows are dropped.
- Each series is forward-filled up to `ffill_limit` rows, **only inside its own
  [first print, last print] range**, so a series is never extended past its last print.
- `how="inner"` keeps only dates where every series has a (possibly filled) value, so the
  window ends at the latest date on which *all* inputs are available.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd

from cdesk.data.errors import DataSchemaError

DEFAULT_FFILL_LIMIT = 3


@dataclass(frozen=True)
class AlignResult:
    """Aligned frame plus the bookkeeping shown in the data status bar."""

    frame: pd.DataFrame
    fill_counts: dict[str, int] = field(default_factory=dict)

    @property
    def window(self) -> tuple[pd.Timestamp, pd.Timestamp] | None:
        """(first, last) date of the aligned frame, or None if empty."""
        if self.frame.empty:
            return None
        return pd.Timestamp(self.frame.index.min()), pd.Timestamp(self.frame.index.max())


def _union_index(series: Mapping[str, pd.Series]) -> pd.DatetimeIndex:
    starts = [s.index.min() for s in series.values()]
    ends = [s.index.max() for s in series.values()]
    bdays = pd.bdate_range(min(starts), max(ends))
    idx = bdays
    for s in series.values():
        idx = idx.union(pd.DatetimeIndex(s.index))
    return pd.DatetimeIndex(idx)


def _fill_within_range(s: pd.Series, idx: pd.DatetimeIndex, limit: int) -> pd.Series:
    """Reindex to `idx` and ffill up to `limit` rows, never past the series' last print."""
    re = s.reindex(idx)
    filled = re.ffill(limit=limit) if limit > 0 else re
    outside = (idx < s.index.min()) | (idx > s.index.max())
    filled[outside] = float("nan")
    return filled


def shift_business_days(s: pd.Series, days: int) -> pd.Series:
    """Relabel observations `days` business days later (e.g. `asia_lag_days`)."""
    if days == 0:
        return s
    out = s.copy()
    out.index = pd.DatetimeIndex(s.index) + pd.offsets.BDay(days)
    return out


def align(
    series: Mapping[str, pd.Series],
    how: Literal["inner", "outer"] = "inner",
    ffill_limit: int = DEFAULT_FFILL_LIMIT,
    lags: Mapping[str, int] | None = None,
) -> AlignResult:
    """Align `series` (alias -> Series) on a business-day index.

    Returns the aligned DataFrame (columns = aliases) and, per alias, the number of rows in
    the output whose value was forward-filled rather than observed.
    """
    if not series:
        raise DataSchemaError("align() called with no series")
    if ffill_limit < 0:
        raise ValueError("ffill_limit must be >= 0")
    lags = lags or {}
    inputs = {k: shift_business_days(s.dropna(), lags.get(k, 0)) for k, s in series.items()}
    empty = [k for k, s in inputs.items() if s.empty]
    if empty and how == "inner":
        return AlignResult(frame=pd.DataFrame(columns=list(inputs)), fill_counts={})
    inputs = {k: s for k, s in inputs.items() if not s.empty}
    idx = _union_index(inputs)
    filled = {k: _fill_within_range(s, idx, ffill_limit) for k, s in inputs.items()}
    observed = {k: s.reindex(idx).notna() for k, s in inputs.items()}
    frame = pd.DataFrame(filled, index=idx)
    is_bday = pd.DatetimeIndex(frame.index).dayofweek < 5
    frame = frame.loc[is_bday]
    frame = frame.dropna(how="any") if how == "inner" else frame.dropna(how="all")
    fills = {k: int((~observed[k].reindex(frame.index)).sum()) for k in inputs}
    fills = {k: v - int(frame[k].isna().sum()) for k, v in fills.items()}
    frame.index.name = "date"
    return AlignResult(frame=frame, fill_counts=fills)
