"""Cached data access for the UI (the only place Streamlit caching touches the data layer).

Cache keys include file modification times, so editing a CSV, tickers.json, the overrides or
a params YAML invalidates the cache automatically.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

from cdesk.data.catalog import (
    DEFAULT_CATALOG_PATH,
    OVERRIDES_FILENAME,
    PROJECT_ROOT,
    Catalog,
    load_catalog,
)
from cdesk.data.coverage import STALE_BDAYS, ProjectCoverage, bdays_between, project_coverage
from cdesk.data.loader import load_series
from cdesk.projects.base import ProjectResult, ProjectSpec
from cdesk.projects.inputs import ResolvedInputs, apply_asia_lag, resolve_inputs
from cdesk.projects.params_io import PARAMS_DIR, load_params
from cdesk.projects.registry import Registry, discover

APP_CONFIG = PROJECT_ROOT / "config" / "app.yaml"


@dataclass(frozen=True)
class AppSettings:
    """Global settings (config/app.yaml)."""

    asia_lag_days: int = 0


def _mtime(p: Path) -> float:
    return p.stat().st_mtime if p.exists() else 0.0


def settings() -> AppSettings:
    """Global settings; missing file -> defaults."""
    raw = yaml.safe_load(APP_CONFIG.read_text(encoding="utf-8")) if APP_CONFIG.exists() else {}
    return AppSettings(asia_lag_days=int((raw or {}).get("asia_lag_days", 0)))


def catalog_key() -> tuple[float, float]:
    return _mtime(DEFAULT_CATALOG_PATH), _mtime(DEFAULT_CATALOG_PATH.parent / OVERRIDES_FILENAME)


@st.cache_resource(show_spinner=False)
def _catalog(_key: tuple[float, float]) -> Catalog:
    return load_catalog()


def catalog() -> Catalog:
    """Catalog, reloaded when tickers.json or data_overrides.yaml change."""
    return _catalog(catalog_key())


@st.cache_resource(show_spinner=False)
def registry() -> Registry:
    """Discovered project specs (import once per process)."""
    return discover()


def _data_key(spec: ProjectSpec) -> tuple[float, ...]:
    cat = catalog()
    paths = [
        cat.data_dir / cat.get(c).csv_file for r in spec.series for c in r.candidates if c in cat
    ]
    twins = [
        cat.data_dir / cat.get(t).csv_file
        for r in spec.series
        for c in r.candidates
        if c in cat
        for t in cat.twins(c)
    ]
    return (*catalog_key(), *(_mtime(p) for p in paths + twins), _mtime(APP_CONFIG))


@st.cache_data(show_spinner="Loading data…", max_entries=64)
def _inputs(spec_id: str, _key: tuple[float, ...]) -> ResolvedInputs:
    spec = registry().get(spec_id)
    out = resolve_inputs(spec.series, catalog())
    return apply_asia_lag(out, catalog(), settings().asia_lag_days)


def inputs(spec: ProjectSpec) -> ResolvedInputs:
    """Resolved inputs of a spec (cached; raises CdeskDataError if a required input is missing)."""
    return _inputs(spec.id, _data_key(spec))


def default_params(spec: ProjectSpec) -> object:
    """Params from config/params/<id>.yaml (reloaded when the file changes)."""
    return _default_params(spec.id, _mtime(PARAMS_DIR / f"{spec.id}.yaml"))


@st.cache_data(show_spinner=False)
def _default_params(spec_id: str, _mtime_key: float) -> object:
    spec = registry().get(spec_id)
    return load_params(spec_id, spec.params_model)


@st.cache_data(show_spinner="Computing…", max_entries=128)
def _result(spec_id: str, params_json: str, _key: tuple[float, ...]) -> ProjectResult:
    spec = registry().get(spec_id)
    params = spec.params_model.model_validate_json(params_json)
    return spec.compute(dict(_inputs(spec_id, _key).series), params)


def result(spec: ProjectSpec, params_json: str) -> ProjectResult:
    """Cached compute() for (spec, params)."""
    return _result(spec.id, params_json, _data_key(spec))


@st.cache_data(show_spinner=False)
def _dataset_max(_key: tuple[float, float]) -> pd.Timestamp:
    cat = catalog()
    lasts = []
    for t in cat.tickers():
        s = load_series(t, cat)
        if len(s):
            lasts.append(s.index.max())
    return pd.Timestamp(max(lasts))


def dataset_max() -> pd.Timestamp:
    """Latest print across the whole catalog (reference for stale flags)."""
    return _dataset_max(catalog_key())


def coverage(spec: ProjectSpec, res: ResolvedInputs) -> tuple[ProjectCoverage, dict[str, int]]:
    """Effective window over required inputs + stale aliases (bdays behind dataset max)."""
    cov = project_coverage(dict(res.series), spec.required_aliases)
    dmax = dataset_max()
    stale = {
        a: n
        for a, s in res.series.items()
        if (n := bdays_between(s.index.max(), dmax)) > STALE_BDAYS
    }
    return cov, stale
