"""Alignment: ffill limits, last-print discipline, fill counts."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cdesk.data.align import align, shift_business_days
from cdesk.data.errors import DataSchemaError


def _s(dates: list[str], values: list[float]) -> pd.Series:
    return pd.Series(values, index=pd.DatetimeIndex(dates), dtype=float)


def test_window_ends_at_earliest_last_print() -> None:
    a = _s(["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"], [1, 2, 3, 4])
    b = _s(["2024-01-01", "2024-01-02"], [10, 20])  # stops earlier
    res = align({"a": a, "b": b})
    # b must NOT be forward-filled past its last print (2024-01-02).
    assert list(res.frame.index) == list(pd.DatetimeIndex(["2024-01-01", "2024-01-02"]))
    assert res.window == (pd.Timestamp("2024-01-01"), pd.Timestamp("2024-01-02"))


def test_ffill_limit_and_fill_counts() -> None:
    days = pd.bdate_range("2024-01-01", periods=10)
    a = pd.Series(np.arange(10.0), index=days)
    # b missing days 2..6 (5 bdays), present at 0,1,7,8,9
    b = pd.Series(100.0, index=days[[0, 1, 7, 8, 9]])
    res = align({"a": a, "b": b}, ffill_limit=3)
    # days 2,3,4 filled (limit 3); 5,6 dropped by inner join
    assert len(res.frame) == 8
    assert days[5] not in res.frame.index and days[6] not in res.frame.index
    assert res.fill_counts == {"a": 0, "b": 3}
    res0 = align({"a": a, "b": b}, ffill_limit=0)
    assert len(res0.frame) == 5 and res0.fill_counts["b"] == 0


def test_weekend_print_carried_to_monday_and_dropped() -> None:
    a = _s(["2024-01-05", "2024-01-08"], [1, 2])  # Fri, Mon
    b = _s(["2024-01-05", "2024-01-06"], [10, 11])  # Fri, Sat (no Monday print)
    res = align({"a": a, "b": b})
    # b's last print is Saturday: Monday is past its range -> not extended.
    assert list(res.frame.index) == [pd.Timestamp("2024-01-05")]
    c = _s(["2024-01-05", "2024-01-06", "2024-01-09"], [10, 11, 12])  # Fri, Sat, Tue
    res = align({"a": a, "c": c})
    assert res.frame.loc["2024-01-08", "c"] == 11  # Saturday print carried to Monday
    assert all(res.frame.index.dayofweek < 5)


def test_outer_and_errors() -> None:
    a = _s(["2024-01-01", "2024-01-02"], [1, 2])
    b = _s(["2024-01-03"], [3])
    res = align({"a": a, "b": b}, how="outer", ffill_limit=0)
    assert len(res.frame) == 3
    assert align({"a": a, "e": pd.Series(dtype=float)}).frame.empty
    assert align({"a": a, "e": pd.Series(dtype=float)}).window is None
    with pytest.raises(DataSchemaError):
        align({})
    with pytest.raises(ValueError):
        align({"a": a}, ffill_limit=-1)


def test_lags() -> None:
    a = _s(["2024-01-01", "2024-01-02", "2024-01-03"], [1, 2, 3])
    shifted = shift_business_days(a, 1)
    assert list(shifted.index) == list(pd.DatetimeIndex(["2024-01-02", "2024-01-03", "2024-01-04"]))
    assert shift_business_days(a, 0) is a
    res = align({"a": a, "b": a}, lags={"b": 1}, ffill_limit=0)
    assert res.frame.loc["2024-01-02"].tolist() == [2.0, 1.0]
