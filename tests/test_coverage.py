"""Coverage statistics."""

from __future__ import annotations

import pandas as pd

from cdesk.data.coverage import (
    bdays_between,
    largest_level_shifts,
    long_gaps,
    magnitude_breaks,
    project_coverage,
    ticker_coverage,
)


def test_ticker_coverage_and_stale() -> None:
    s = pd.Series(1.0, index=pd.bdate_range("2024-01-01", periods=20), name="X")
    cov = ticker_coverage(s, pd.Timestamp("2024-02-28"), rows_raw=25)
    assert cov.rows == 20 and cov.median_gap_days == 1
    assert cov.pct_nan == 20.0
    assert cov.stale and cov.bdays_behind == bdays_between(cov.last, pd.Timestamp("2024-02-28"))
    fresh = ticker_coverage(s, cov.last + pd.offsets.BDay(10), rows_raw=20)
    assert not fresh.stale and fresh.bdays_behind == 10


def test_project_coverage_binding() -> None:
    a = pd.Series(1.0, index=pd.bdate_range("2020-01-01", "2024-12-31"))
    b = pd.Series(1.0, index=pd.bdate_range("2022-01-03", "2025-06-30"))
    c = pd.Series(1.0, index=pd.bdate_range("2010-01-01", "2023-01-02"))  # optional
    cov = project_coverage({"a": a, "b": b, "c": c}, frozenset({"a", "b"}))
    assert (cov.start, cov.end) == (pd.Timestamp("2022-01-03"), pd.Timestamp("2024-12-31"))
    assert (cov.binding_start, cov.binding_end) == ("b", "a")
    assert 2.9 < cov.years < 3.0
    miss = project_coverage({"a": a, "b": None}, frozenset({"a", "b"}))
    assert miss.missing_required == ("b",) and miss.start is None and miss.years == 0.0


def test_quality_detectors() -> None:
    idx = pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-02-01", "2024-02-02"])
    s = pd.Series([30000.0, 31000.0, 50.0, 51.0], index=idx)
    assert long_gaps(s) == [(pd.Timestamp("2024-02-01"), 30)]
    assert list(magnitude_breaks(s).index) == [pd.Timestamp("2024-02-01")]
    assert largest_level_shifts(s, 1).index[0] == pd.Timestamp("2024-02-01")
    assert bdays_between(pd.Timestamp("2024-01-05"), pd.Timestamp("2024-01-01")) == 0
