"""SPEC for carry_monitor: series are derived from the pairs in the default YAML."""

from __future__ import annotations

from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.carry_monitor.compute import RATE_SERIES, compute
from cdesk.projects.carry_monitor.page import render
from cdesk.projects.carry_monitor.params import CarryMonitorParams
from cdesk.projects.params_io import load_params


def _series() -> tuple[SeriesReq, ...]:
    p = load_params("carry_monitor", CarryMonitorParams)
    snap = next((x for x in p.pairs if x.name == p.snapshot_pair), None)
    required = {snap.near, snap.far} if snap else set()
    tickers = list(dict.fromkeys(t for x in p.pairs for t in (x.near, x.far)))
    legs = tuple(SeriesReq(t, t, required=t in required) for t in tickers)
    rates = tuple(SeriesReq(alias, ticker, required=False) for alias, ticker in RATE_SERIES.items())
    return legs + rates


SPEC = ProjectSpec(
    id="carry_monitor",
    title="Carry monitor: % of full carry",
    group="Cross-commodity",
    order=5,
    icon="📦",
    thesis="Across ags, softs and energy curves: where does the market pay you to store, and where is it inverted and asking for prompt barrels?",
    series=_series(),
    params_model=CarryMonitorParams,
    compute=compute,
    render=render,
)
