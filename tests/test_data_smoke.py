"""Smoke test on the real CSVs (skipped when standardized_data/ is empty)."""

from __future__ import annotations

import pytest

from cdesk.data.catalog import DEFAULT_DATA_DIR, load_catalog
from cdesk.data.loader import load_resolved, load_series
from cdesk.projects.inputs import resolve_inputs
from cdesk.projects.params_io import load_params
from cdesk.projects.registry import discover

pytestmark = [
    pytest.mark.data,
    pytest.mark.skipif(
        not any(DEFAULT_DATA_DIR.glob("*.csv")), reason="no CSVs in standardized_data/"
    ),
]

# Known-empty series (all NaN / zero); unused in v1 (CLAUDE.md §4 risk #4).
KNOWN_EMPTY = {"SGX Capesize C3 F Aug26"}


def test_every_catalog_csv_matches_schema() -> None:
    cat = load_catalog()
    for t in cat.tickers():
        s = load_series(t, cat)
        assert s.index.is_monotonic_increasing and s.index.is_unique, t
        assert s.dtype == float, t
        assert len(s) > 0 or t in KNOWN_EMPTY, t


def test_every_project_input_resolves() -> None:
    cat = load_catalog()
    for spec in discover().specs:
        for r in spec.series:
            if not r.required:
                continue
            s = load_resolved(r.candidates, cat)
            assert len(s) > 0, r
            # LATEST-PRINT: no candidate may end later than the chosen series.
            for c in s.attrs["candidates"]:
                assert load_series(c, cat).index.max() <= s.index.max(), (r, c)


def test_every_project_computes_on_real_data() -> None:
    cat = load_catalog()
    for spec in discover().specs:
        inputs = resolve_inputs(spec.series, cat)
        res = spec.compute(dict(inputs.series), load_params(spec.id, spec.params_model))
        assert res.frames, spec.id
        assert res.snapshot.frame_key in res.frames, spec.id
        assert res.kpis, spec.id
