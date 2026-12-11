"""Pure helpers shared by project `compute()` functions (no Streamlit).

`Workbench` aligns the inputs of each calculation separately (so a short series only limits
the calculations that use it), records each calculation's window and fill counts, and flags
calculations that end well before the freshest input (CLAUDE.md §1, latest-print rule).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

import numpy as np
import pandas as pd

from cdesk.core.stats import pct_rank, rolling_z
from cdesk.data.align import DEFAULT_FFILL_LIMIT, align
from cdesk.data.coverage import STALE_BDAYS, bdays_between
from cdesk.projects.base import Kpi, ProjectResult, Snapshot, Window

EMPTY_WINDOW: Window = (pd.NaT, pd.NaT)  # type: ignore[assignment]


class Workbench:
    """Per-calculation alignment + bookkeeping for one compute() call."""

    def __init__(self, series: Mapping[str, pd.Series], ffill_limit: int = DEFAULT_FFILL_LIMIT):
        self.series = {k: v.dropna() for k, v in series.items() if v is not None}
        self.ffill_limit = ffill_limit
        self.windows: dict[str, Window] = {}
        self.fills: dict[str, int] = {}
        self.warnings: list[str] = []
        lasts = [s.index.max() for s in self.series.values() if len(s)]
        self.freshest = pd.Timestamp(max(lasts)) if lasts else None

    def has(self, *aliases: str) -> bool:
        """True if every alias was loaded and is non-empty."""
        return all(a in self.series and len(self.series[a]) for a in aliases)

    def missing(self, *aliases: str) -> list[str]:
        """Aliases that are absent or empty."""
        return [a for a in aliases if not self.has(a)]

    def frame(self, name: str, *aliases: str) -> pd.DataFrame:
        """Inner-aligned frame of `aliases` (empty frame + warning if any input is missing)."""
        miss = self.missing(*aliases)
        if miss:
            self.warnings.append(f"{name}: not computed, missing input(s) {miss}")
            return pd.DataFrame(columns=list(aliases), dtype=float)
        res = align({a: self.series[a] for a in aliases}, ffill_limit=self.ffill_limit)
        for a, n in res.fill_counts.items():
            self.fills[a] = max(self.fills.get(a, 0), n)
        if res.window is not None:
            self.windows[name] = res.window
            self._check_lag(name, res.window[1], aliases)
        return res.frame

    def panel(self, name: str, *aliases: str) -> pd.DataFrame:
        """Outer-aligned frame of the available `aliases` (for multi-line display panels)."""
        avail = [a for a in aliases if self.has(a)]
        if not avail:
            return pd.DataFrame(columns=list(aliases), dtype=float)
        res = align({a: self.series[a] for a in avail}, how="outer", ffill_limit=0)
        if res.window is not None:
            self.windows[name] = res.window
        return res.frame

    def attach(self, index: pd.Index, alias: str) -> pd.Series:
        """Series `alias` on `index`, ffilled <= limit inside its own range, NaN elsewhere."""
        idx = pd.DatetimeIndex(index)
        if not self.has(alias):
            return pd.Series(np.nan, index=idx, dtype=float)
        src = self.series[alias]
        union = pd.DatetimeIndex(src.index).union(idx)
        s = src.reindex(union).ffill(limit=self.ffill_limit).reindex(idx)
        s[(idx < src.index.min()) | (idx > src.index.max())] = np.nan
        return s.astype(float)

    def with_fallback(
        self, name: str, index: pd.Index, alias: str, fallback: float
    ) -> tuple[pd.Series, int]:
        """Series `alias` on `index` (ffill <= limit), `fallback` where it has no print.

        Returns (values, number of rows that used the fallback) and records a warning.
        """
        s = self.attach(index, alias)
        n = int(s.isna().sum())
        if n:
            self.warnings.append(
                f"{name}: parameter value {fallback:g} used on {n} of {len(index)} days "
                f"where `{alias}` has no print"
            )
        return s.fillna(fallback), n

    def record(self, name: str, frame: pd.DataFrame, aliases: tuple[str, ...] = ()) -> None:
        """Record the window of a derived frame (after extra joins / dropna)."""
        if frame.empty:
            self.windows.pop(name, None)
            return
        end = pd.Timestamp(frame.index.max())
        self.windows[name] = (pd.Timestamp(frame.index.min()), end)
        if aliases:
            self._check_lag(name, end, aliases)

    def _check_lag(self, name: str, end: pd.Timestamp, aliases: tuple[str, ...]) -> None:
        if self.freshest is None or bdays_between(end, self.freshest) <= STALE_BDAYS:
            return
        binding = min(aliases, key=lambda a: self.series[a].index.max())
        self.warnings.append(
            f"{name}: ends {end.date()} ({bdays_between(end, self.freshest)} business days "
            f"before the freshest input) because `{binding}` stops there"
        )

    def result(
        self,
        frames: dict[str, pd.DataFrame],
        kpis: list[Kpi | None],
        snapshot: Snapshot,
        snapshot_calc: str,
        warnings: list[str] | None = None,
    ) -> ProjectResult:
        """Assemble the ProjectResult (window = snapshot calculation's window)."""
        return ProjectResult(
            frames=frames,
            kpis=[k for k in kpis if k is not None],
            snapshot=snapshot,
            warnings=list(dict.fromkeys([*(warnings or []), *self.warnings])),
            window=self.windows.get(snapshot_calc, EMPTY_WINDOW),
            calc_windows=dict(self.windows),
            fill_counts=dict(self.fills),
        )


def last(s: pd.Series) -> tuple[float, pd.Timestamp | None]:
    """(last valid value, its date) or (nan, None)."""
    x = s.dropna()
    if x.empty:
        return float("nan"), None
    return float(x.iloc[-1]), pd.Timestamp(x.index[-1])


def kpi(label: str, s: pd.Series, unit: str) -> Kpi | None:
    """KPI from a series: last value, percentile vs full window, 1y rolling z."""
    v, as_of = last(s)
    if as_of is None:
        return None
    z = rolling_z(s.dropna()).iloc[-1]
    return Kpi(label, v, unit, pct_rank(s), None if np.isnan(z) else float(z), as_of)


def snapshot(
    headline: str,
    frames: Mapping[str, pd.DataFrame],
    frame_key: str,
    column: str,
    unit: str,
    implication: Callable[[float, float], str],
) -> Snapshot:
    """Snapshot of `frames[frame_key][column]`; `implication(value, pct)` is template text."""
    s = frames[frame_key][column] if frame_key in frames and column in frames[frame_key] else None
    if s is None or s.dropna().empty:
        return Snapshot(
            headline, float("nan"), unit, None, "No data for this metric.", frame_key, column
        )
    v, as_of = last(s)
    pct = pct_rank(s)
    return Snapshot(headline, v, unit, pct, implication(v, pct), frame_key, column, as_of)


def ordinal(p: float) -> str:
    """Percentile as '83rd' (rounded)."""
    n = max(round(p), 1) if p > 0 else 0  # a non-zero share never reads as "0th"
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def sign_text(v: float, pos: str, neg: str) -> str:
    """Pick the template wording by sign."""
    return pos if v > 0 else neg
