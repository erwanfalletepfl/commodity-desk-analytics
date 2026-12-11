"""Plugin contract shared by every project (CLAUDE.md §3).

A project is a subpackage of `cdesk.projects` exposing `SPEC: ProjectSpec`. The registry
discovers it; the app shell never imports a project by name.

Extensions to the §3 contract (all defaulted, so the contract stays backward compatible):
- `Snapshot.as_of` / `Snapshot.column`: as-of date for the download blurb, column to chart.
- `ProjectResult.calc_windows`: effective window of each individual calculation.
- `ProjectResult.fill_counts`: forward-filled rows per input alias (data status bar).

Every chart a page renders goes through `ui.components.chart_block`, which pairs it with its
first-principles explanation (Context -> Explanation -> formulas -> Chart -> Insight).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import pandas as pd
from pydantic import BaseModel

Window = tuple[pd.Timestamp, pd.Timestamp]


@dataclass(frozen=True)
class SeriesReq:
    """One input series of a project.

    `ticker` and `fallbacks` are exact tickers.json keys. Resolution follows the
    latest-print rule (`cdesk.data.loader.load_resolved`).
    """

    alias: str
    ticker: str
    required: bool = True
    fallbacks: tuple[str, ...] = ()

    @property
    def candidates(self) -> tuple[str, ...]:
        """Primary ticker followed by fallbacks, in priority order."""
        return (self.ticker, *self.fallbacks)


@dataclass(frozen=True)
class Kpi:
    """One headline number with its context."""

    label: str
    value: float
    unit: str
    pct_rank: float | None  # vs the calculation's full window, 0-100
    z: float | None  # 1y rolling z-score
    as_of: pd.Timestamp


@dataclass(frozen=True)
class Snapshot:
    """The outreach card."""

    headline: str
    value: float
    unit: str
    pct_rank: float | None
    implication: str  # deterministic template text, no LLM
    frame_key: str  # key in ProjectResult.frames to chart
    column: str | None = None  # column of that frame (default: first)
    as_of: pd.Timestamp | None = None


@dataclass
class ProjectResult:
    """Everything a page needs to render."""

    frames: dict[str, pd.DataFrame]
    kpis: list[Kpi]
    snapshot: Snapshot
    warnings: list[str]
    window: Window  # window of the snapshot calculation
    calc_windows: dict[str, Window] = field(default_factory=dict)
    fill_counts: dict[str, int] = field(default_factory=dict)


ComputeFn = Callable[[dict[str, pd.Series], BaseModel], ProjectResult]
RenderFn = Callable[[ProjectResult, BaseModel], None]


@dataclass(frozen=True)
class ProjectSpec:
    """Static description of a project page."""

    id: str
    title: str
    group: str
    order: int
    icon: str
    thesis: str
    series: tuple[SeriesReq, ...]
    params_model: type[BaseModel]
    compute: ComputeFn
    render: RenderFn

    @property
    def required_aliases(self) -> frozenset[str]:
        """Aliases whose absence aborts the page."""
        return frozenset(r.alias for r in self.series if r.required)
