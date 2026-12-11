"""Shared fixtures: a tiny synthetic catalog + CSV directory (no real data needed)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from cdesk.data.catalog import Catalog, load_catalog

HEADER = "date,price,open_interest,sma_15\n"

WriteCsv = Callable[[str, list[tuple[str, str]]], None]


@pytest.fixture
def make_catalog(tmp_path: Path) -> Callable[[dict[str, str]], Catalog]:
    """Build a catalog from {ticker: unit}; csv_file = ticker with spaces -> '_'."""

    def _make(tickers: dict[str, str]) -> Catalog:
        entries = {
            t: {
                "csv_file": f"{t.replace(' ', '_').replace('/', '')}.csv",
                "description": t,
                "unit": u,
                "price_type": "Last Price",
                "num_rows": 0,
            }
            for t, u in tickers.items()
        }
        path = tmp_path / "tickers.json"
        path.write_text(json.dumps(entries), encoding="utf-8")
        (tmp_path / "data").mkdir(exist_ok=True)
        return load_catalog(path, tmp_path / "data")

    return _make


@pytest.fixture
def write_csv(tmp_path: Path) -> WriteCsv:
    """Write rows [(date, price)] for `ticker` in the observed schema."""

    def _write(ticker: str, rows: list[tuple[str, str]]) -> None:
        name = f"{ticker.replace(' ', '_').replace('/', '')}.csv"
        body = "".join(f"{d},{p},,\n" for d, p in rows)
        (tmp_path / "data").mkdir(exist_ok=True)
        (tmp_path / "data" / name).write_text(HEADER + body, encoding="utf-8")

    return _write
