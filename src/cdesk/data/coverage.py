"""Coverage and data-quality statistics (per ticker and per project).

Everything here is pure: inputs are already-loaded Series, outputs are dataclasses.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

STALE_BDAYS = 10  # series is stale if its last print is > this many bdays behind dataset max
LONG_GAP_DAYS = 15  # calendar-day gap reported as a hole in the history
MAGNITUDE_BREAK_RATIO = 10.0  # day-on-day ratio flagging a unit/scale break


@dataclass(frozen=True)
class TickerCoverage:
    """Coverage of one loaded series."""

    ticker: str
    first: pd.Timestamp
    last: pd.Timestamp
    rows: int
    median_gap_days: float
    pct_nan: float
    bdays_behind: int
    stale: bool


@dataclass(frozen=True)
class ProjectCoverage:
    """Effective window of a project = intersection of its required series."""

    start: pd.Timestamp | None
    end: pd.Timestamp | None
    binding_start: str  # alias whose first print is the latest
    binding_end: str  # alias whose last print is the earliest
    windows: dict[str, tuple[pd.Timestamp, pd.Timestamp]]
    missing_required: tuple[str, ...]

    @property
    def years(self) -> float:
        """Effective window length in years (0 if empty)."""
        if self.start is None or self.end is None or self.end < self.start:
            return 0.0
        return (self.end - self.start).days / 365.25


def bdays_between(a: pd.Timestamp, b: pd.Timestamp) -> int:
    """Number of business days from `a` to `b` (0 if b <= a)."""
    if b <= a:
        return 0
    return int(np.busday_count(a.date(), b.date()))


def ticker_coverage(s: pd.Series, dataset_max: pd.Timestamp, rows_raw: int) -> TickerCoverage:
    """Per-ticker stats. `rows_raw` = CSV rows before cleaning (for % NaN / dropped)."""
    idx = pd.DatetimeIndex(s.index)
    gaps = idx.to_series().diff().dt.days.dropna()
    first, last = pd.Timestamp(idx.min()), pd.Timestamp(idx.max())
    behind = bdays_between(last, dataset_max)
    return TickerCoverage(
        ticker=str(s.attrs.get("ticker", s.name)),
        first=first,
        last=last,
        rows=len(s),
        median_gap_days=float(gaps.median()) if len(gaps) else float("nan"),
        pct_nan=100.0 * (rows_raw - len(s)) / rows_raw if rows_raw else 0.0,
        bdays_behind=behind,
        stale=behind > STALE_BDAYS,
    )


def project_coverage(
    series: Mapping[str, pd.Series | None], required: frozenset[str]
) -> ProjectCoverage:
    """Intersection window over the *required* aliases; optional ones are reported only."""
    windows = {
        a: (pd.Timestamp(s.index.min()), pd.Timestamp(s.index.max()))
        for a, s in series.items()
        if s is not None and len(s)
    }
    missing = tuple(sorted(a for a in required if a not in windows))
    req = {a: w for a, w in windows.items() if a in required}
    if not req or missing:
        return ProjectCoverage(None, None, "", "", windows, missing)
    b_start = max(req, key=lambda a: req[a][0])
    b_end = min(req, key=lambda a: req[a][1])
    return ProjectCoverage(req[b_start][0], req[b_end][1], b_start, b_end, windows, missing)


def long_gaps(s: pd.Series, min_days: int = LONG_GAP_DAYS) -> list[tuple[pd.Timestamp, int]]:
    """Holes in the history: (date after the gap, gap length in calendar days)."""
    gaps = pd.DatetimeIndex(s.index).to_series().diff().dt.days
    hit = gaps[gaps > min_days]
    return [(pd.Timestamp(d), int(g)) for d, g in zip(hit.index, hit.to_numpy(), strict=True)]


def magnitude_breaks(s: pd.Series, ratio: float = MAGNITUDE_BREAK_RATIO) -> pd.Series:
    """Dates where |x_t / x_{t-1}| > ratio or < 1/ratio (unit or scale change suspects)."""
    pos = s[s > 0]
    r = pos / pos.shift(1)
    return r[(r > ratio) | (r < 1.0 / ratio)]


def largest_level_shifts(s: pd.Series, n: int = 5) -> pd.Series:
    """The `n` largest absolute day-on-day % moves (for eyeballing backfill splices)."""
    pos = s[s > 0]
    return (pos.pct_change().abs() * 100.0).dropna().nlargest(n)
