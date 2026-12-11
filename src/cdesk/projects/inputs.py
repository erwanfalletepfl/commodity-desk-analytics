"""Resolve a spec's SeriesReq tuple into loaded series (pure; the UI adds caching)."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field

import pandas as pd

from cdesk.data.align import shift_business_days
from cdesk.data.catalog import Catalog
from cdesk.data.errors import CdeskDataError, MissingTickerError
from cdesk.data.loader import load_resolved
from cdesk.projects.base import SeriesReq

logger = logging.getLogger(__name__)


@dataclass
class ResolvedInputs:
    """Loaded series by alias, plus what could not be loaded and why."""

    series: dict[str, pd.Series] = field(default_factory=dict)
    missing_optional: dict[str, str] = field(default_factory=dict)

    def notes(self) -> list[str]:
        """Human-readable provenance notes: proxies, splices, data overrides."""
        out: list[str] = []
        for alias, s in self.series.items():
            src = s.attrs.get("sources", [])
            if s.attrs.get("proxy"):
                out.append(f"`{alias}` uses proxy {src[0]} (latest print; not identical)")
            elif len(src) > 1:
                out.append(f"`{alias}`: {src[0]} back-filled from identical {', '.join(src[1:])}")
            out.extend(s.attrs.get("overrides", []))
        return list(dict.fromkeys(out))


def resolve_inputs(reqs: Iterable[SeriesReq], catalog: Catalog) -> ResolvedInputs:
    """Load every SeriesReq. Missing required -> `MissingTickerError`; optional -> recorded."""
    out = ResolvedInputs()
    for r in reqs:
        try:
            s = load_resolved(r.candidates, catalog)
        except CdeskDataError as exc:
            if r.required:
                raise MissingTickerError(f"required input `{r.alias}`: {exc}") from exc
            out.missing_optional[r.alias] = str(exc)
            continue
        out.series[r.alias] = s
    return out


# Catalog description markers of exchanges that close before US/EU settlement (CLAUDE.md §4).
ASIAN_EXCHANGE_MARKERS = ("DCE", "Dalian", "Bursa")


def is_asian_close(ticker: str, catalog: Catalog) -> bool:
    """True if the ticker's catalog description names an Asian exchange (DCE, Bursa)."""
    desc = catalog.get(ticker).description
    return any(m in desc for m in ASIAN_EXCHANGE_MARKERS)


def apply_asia_lag(inputs: ResolvedInputs, catalog: Catalog, days: int) -> ResolvedInputs:
    """Shift Asian-close series by `days` business days (global `asia_lag_days`, default 0)."""
    if days == 0:
        return inputs
    out = ResolvedInputs(series={}, missing_optional=dict(inputs.missing_optional))
    for alias, s in inputs.series.items():
        if is_asian_close(str(s.attrs.get("ticker", "")), catalog):
            shifted = shift_business_days(s, days)
            shifted.attrs = {
                **s.attrs,
                "overrides": [
                    *s.attrs.get("overrides", []),
                    f"`{alias}` lagged {days} business day(s) (Asian close)",
                ],
            }
            out.series[alias] = shifted
        else:
            out.series[alias] = s
    return out
