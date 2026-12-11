"""Data overrides: parsing, validation, application through the loader."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from cdesk.data.catalog import load_catalog
from cdesk.data.errors import DataSchemaError
from cdesk.data.loader import load_series
from cdesk.data.overrides import load_overrides


def _setup(tmp_path: Path, overrides: str) -> None:
    entry = {
        "csv_file": "A.csv",
        "description": "",
        "unit": "USD/bbl",
        "price_type": "",
        "num_rows": 1,
    }
    (tmp_path / "tickers.json").write_text(json.dumps({"A Comdty": entry}), encoding="utf-8")
    (tmp_path / "data_overrides.yaml").write_text(overrides, encoding="utf-8")
    (tmp_path / "data").mkdir()
    rows = "".join(
        f"2024-01-0{d},{p},,\n" for d, p in [(1, -5), (2, 10), (3, 11), (4, 12), (5, 13)]
    )
    (tmp_path / "data" / "A.csv").write_text("date,price,open_interest,sma_15\n" + rows, "utf-8")


def test_overrides_applied_and_reported(tmp_path: Path) -> None:
    _setup(
        tmp_path,
        "A Comdty:\n  valid_from: 2024-01-02\n  valid_to: 2024-01-04\n"
        "  exclude_dates: [2024-01-03]\n  allow_nonpositive: true\n  reason: test\n",
    )
    cat = load_catalog(tmp_path / "tickers.json", tmp_path / "data")
    s = load_series("A Comdty", cat)
    assert list(s.index) == [pd.Timestamp("2024-01-02"), pd.Timestamp("2024-01-04")]
    assert len(s.attrs["overrides"]) == 4
    assert all("test" in n for n in s.attrs["overrides"])


def test_nonpositive_kept_only_with_override(tmp_path: Path) -> None:
    _setup(tmp_path, "A Comdty:\n  allow_nonpositive: true\n  reason: real print\n")
    cat = load_catalog(tmp_path / "tickers.json", tmp_path / "data")
    assert load_series("A Comdty", cat).iloc[0] == -5


@pytest.mark.parametrize(
    "bad",
    [
        "B Comdty:\n  reason: x\n",  # unknown ticker
        "A Comdty:\n  valid_from: 2024-01-02\n",  # no reason
        "A Comdty:\n  foo: 1\n  reason: x\n",  # unknown key
        "A Comdty: 3\n",  # not a mapping
        "A Comdty:\n  valid_from: 5\n  reason: x\n",  # not a date
        "- 1\n",  # top level not a mapping
        "A Comdty: [\n",  # invalid yaml
    ],
)
def test_invalid_overrides(tmp_path: Path, bad: str) -> None:
    _setup(tmp_path, bad)
    with pytest.raises(DataSchemaError):
        load_catalog(tmp_path / "tickers.json", tmp_path / "data")


def test_missing_file_is_empty() -> None:
    assert load_overrides(None) == {}
    assert load_overrides(Path("/nonexistent/x.yaml")) == {}
