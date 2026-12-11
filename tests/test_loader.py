"""Loader: schema enforcement, cleaning rules, LATEST-PRINT resolution."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest

from cdesk.data.catalog import Catalog, Unit
from cdesk.data.errors import DataSchemaError, MissingTickerError, UnitError
from cdesk.data.loader import is_identical_on_overlap, load_resolved, load_series
from tests.conftest import WriteCsv

MakeCatalog = Callable[[dict[str, str]], Catalog]


def _days(n: int, start: str = "2024-01-01") -> list[str]:
    return [str(d.date()) for d in pd.bdate_range(start, periods=n)]


def test_clean_rules(make_catalog: MakeCatalog, write_csv: WriteCsv) -> None:
    cat = make_catalog({"P1 Comdty": "USD/bbl."})
    write_csv(
        "P1 Comdty",
        [
            ("2024-01-03", "3"),
            ("2024-01-02", "1"),
            ("2024-01-02", "2"),
            ("2024-01-04", ""),
            ("2024-01-05", "-5"),
            ("2024-01-08", "0"),
        ],
    )
    s = load_series("P1 Comdty", cat)
    assert s.to_dict() == {pd.Timestamp("2024-01-02"): 2.0, pd.Timestamp("2024-01-03"): 3.0}
    st = s.attrs["load_stats"]
    assert (st["duplicates_dropped"], st["nan_dropped"], st["nonpositive_dropped"]) == (1, 1, 2)
    assert s.attrs["unit"] is Unit.USD_BBL
    assert s.index.is_monotonic_increasing


@pytest.mark.parametrize(("ticker", "unit"), [("R Index", "%"), ("TD3C FFA x", "USD/MT")])
def test_nonpositive_kept_for_rates_and_freight(
    make_catalog: MakeCatalog, write_csv: WriteCsv, ticker: str, unit: str
) -> None:
    cat = make_catalog({ticker: unit})
    write_csv(ticker, [("2024-01-02", "-0.5"), ("2024-01-03", "0")])
    assert len(load_series(ticker, cat)) == 2


def test_schema_violations(make_catalog: MakeCatalog, tmp_path: Path) -> None:
    cat = make_catalog({"X Comdty": "USD/MT"})
    f = tmp_path / "data" / "X_Comdty.csv"
    f.write_text("Date,PX_LAST\n2024-01-02,1\n", encoding="utf-8")
    with pytest.raises(DataSchemaError, match="expected columns"):
        load_series("X Comdty", cat)
    f.write_text("date,price,foo\n2024-01-02,1,2\n", encoding="utf-8")
    with pytest.raises(DataSchemaError, match="unexpected columns"):
        load_series("X Comdty", cat)
    f.write_text("date,price\n02/01/2024,1\n", encoding="utf-8")
    with pytest.raises(DataSchemaError, match="unparseable dates"):
        load_series("X Comdty", cat)
    f.write_text("date,price\n2024-01-02,abc\n", encoding="utf-8")
    with pytest.raises(DataSchemaError, match="non-numeric"):
        load_series("X Comdty", cat)
    f.unlink()
    with pytest.raises(MissingTickerError):
        load_series("X Comdty", cat)


def test_latest_print_with_identical_backfill(
    make_catalog: MakeCatalog, write_csv: WriteCsv
) -> None:
    cat = make_catalog({"A Comdty": "USD/MT", "A COMB Comdty": "USD/MT"})
    days = _days(60)
    write_csv("A Comdty", [(d, str(100 + i)) for i, d in enumerate(days[:50])])  # older, stops
    write_csv("A COMB Comdty", [(d, str(100 + i)) for i, d in enumerate(days) if i >= 10])
    # Primary alone: its twin is auto-discovered and has the latest print.
    s = load_resolved(["A Comdty"], cat)
    assert s.attrs["ticker"] == "A COMB Comdty"
    assert s.attrs["sources"] == ["A COMB Comdty", "A Comdty"]
    assert len(s) == 60 and s.iloc[0] == 100 and s.iloc[-1] == 159
    assert s.attrs["proxy"] is False


def test_non_identical_fallback_is_not_spliced(
    make_catalog: MakeCatalog, write_csv: WriteCsv
) -> None:
    cat = make_catalog({"USDCNY Curncy": "CNY/USD", "USDCNH BGN Curncy": "CNH/USD"})
    days = _days(40)
    write_csv("USDCNY Curncy", [(d, "7.0") for d in days[:30]])
    write_csv("USDCNH BGN Curncy", [(d, "7.1") for d in days[5:]])
    s = load_resolved(["USDCNY Curncy", "USDCNH BGN Curncy"], cat)
    assert s.attrs["ticker"] == "USDCNH BGN Curncy"
    assert s.attrs["sources"] == ["USDCNH BGN Curncy"]
    assert s.attrs["proxy"] is True
    assert len(s) == 35


def test_tie_prefers_primary_and_missing_fallback(
    make_catalog: MakeCatalog, write_csv: WriteCsv
) -> None:
    cat = make_catalog({"B Comdty": "USD/MT", "C Comdty": "USD/MT"})
    days = _days(30)
    write_csv("B Comdty", [(d, "1") for d in days])
    write_csv("C Comdty", [(d, "2") for d in days])
    assert load_resolved(["B Comdty", "C Comdty"], cat).attrs["ticker"] == "B Comdty"
    (cat.data_dir / "B_Comdty.csv").unlink()
    assert load_resolved(["B Comdty", "C Comdty"], cat).attrs["ticker"] == "C Comdty"
    (cat.data_dir / "C_Comdty.csv").unlink()
    with pytest.raises(MissingTickerError):
        load_resolved(["B Comdty", "C Comdty"], cat)
    with pytest.raises(MissingTickerError):
        load_resolved(["Unknown"], cat)


def test_unit_mismatch_raises(make_catalog: MakeCatalog, write_csv: WriteCsv) -> None:
    cat = make_catalog({"D Comdty": "USD/MT", "E Comdty": "USD/bbl"})
    write_csv("D Comdty", [("2024-01-02", "1")])
    write_csv("E Comdty", [("2024-01-02", "1")])
    with pytest.raises(UnitError):
        load_resolved(["D Comdty", "E Comdty"], cat)


def test_identical_requires_min_overlap() -> None:
    idx = pd.bdate_range("2024-01-01", periods=10)
    a = pd.Series(1.0, index=idx)
    assert not is_identical_on_overlap(a, a)  # < MIN_OVERLAP_FOR_SPLICE
    idx = pd.bdate_range("2024-01-01", periods=30)
    a = pd.Series(range(30), index=idx, dtype=float)
    assert is_identical_on_overlap(a, a)
    assert not is_identical_on_overlap(a, a + 0.01)
