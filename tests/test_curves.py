"""Contract calendars, tenor gaps, roll dates, full carry."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from cdesk.core.curves import full_carry, load_calendars, roll_dates, tenor_months
from cdesk.data.errors import DataSchemaError

CAL = load_calendars()


@pytest.mark.parametrize(
    ("commodity", "date", "n1", "n2", "months"),
    [
        ("corn", "2024-03-01", 1, 2, 2),  # H24 -> K24
        ("corn", "2024-08-01", 1, 2, 3),  # U24 -> Z24
        ("corn", "2024-11-20", 1, 2, 3),  # Z24 -> H25 (Dec -> Mar)
        ("soybeans", "2024-07-20", 1, 2, 1),  # N24 expired 7/14: Q24 -> U24
        ("sugar11", "2024-02-15", 1, 2, 2),  # H24 (exp 2024-02-29) -> K24
        ("sugar11", "2024-03-01", 1, 2, 2),  # K24 -> N24
        ("sugar11", "2024-07-01", 1, 2, 5),  # V24 -> H25
        ("brent", "2024-01-15", 1, 6, 5),  # Mar24 (exp 2024-01-31) -> Aug24
        ("robusta", "2024-02-01", 1, 2, 2),  # H24 -> K24
    ],
)
def test_tenor_months(commodity: str, date: str, n1: int, n2: int, months: int) -> None:
    got = tenor_months(pd.DatetimeIndex([date]), CAL[commodity], n1, n2)
    assert got.iloc[0] == months


def test_roll_dates_and_errors(tmp_path: Path) -> None:
    rolls = roll_dates(CAL["corn"], pd.Timestamp("2024-01-01"), pd.Timestamp("2024-12-31"))
    assert [r.month for r in rolls] == [3, 5, 7, 9, 12]
    with pytest.raises(ValueError):
        tenor_months(pd.DatetimeIndex(["2024-01-02"]), CAL["corn"], 0, 1)
    assert tenor_months(pd.DatetimeIndex([]), CAL["corn"], 1, 2).empty
    bad = tmp_path / "c.yaml"
    bad.write_text("x: {months: ABC, month_offset: 0, day: 1}\n", encoding="utf-8")
    with pytest.raises(DataSchemaError):
        load_calendars(bad)


def test_full_carry() -> None:
    # 5 c/bu * 2 months + 500 * 6 % * 2/12 = 10 + 5 = 15 c/bu
    assert full_carry(500.0, 5.0, 6.0, 2.0) == pytest.approx(15.0)
