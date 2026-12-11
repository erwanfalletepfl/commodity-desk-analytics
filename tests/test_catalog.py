"""Catalog: real tickers.json validity, unit normalization, requirement tickers exist."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cdesk.data.catalog import (
    SeriesKind,
    Unit,
    infer_kind,
    load_catalog,
    normalize_unit,
    proxy_root,
    twin_key,
)
from cdesk.data.errors import DataSchemaError, MissingTickerError, UnitError


def test_real_catalog_loads() -> None:
    cat = load_catalog()
    assert len(cat) == 144  # 111 Phase 0 + 33 from the 2026-09-29 Bloomberg re-pull
    assert cat.get("CL1 Comdty").unit is Unit.USD_BBL
    assert cat.get("TD7 FFA 80kt North Sea to Continent USD/MT M1").unit is Unit.USD_MT


@pytest.mark.parametrize(
    ("raw", "unit"),
    [
        ("USD/bbl.", Unit.USD_BBL),
        ("  USD/bbl. ", Unit.USD_BBL),
        ("USd/gal.", Unit.USC_GAL),
        ("USD/gal.", Unit.USD_GAL),
        ("USc/lb", Unit.USC_LB),
        ("USD/metric tonne", Unit.USD_MT),
        ("Worldscale points", Unit.WORLDSCALE),
        ("Price (100 - rate)", Unit.PRICE_100_MINUS_RATE),
        ("%", Unit.PCT),
    ],
)
def test_normalize_unit(raw: str, unit: Unit) -> None:
    assert normalize_unit(raw) is unit


def test_unknown_unit_raises() -> None:
    with pytest.raises(UnitError):
        normalize_unit("furlongs/fortnight")


def test_kind_inference() -> None:
    assert infer_kind("TSFR3M Index", Unit.PCT) is SeriesKind.RATE
    assert infer_kind("TD3C FFA 270kt", Unit.USD_MT) is SeriesKind.FREIGHT
    assert infer_kind("TC2 FFA", Unit.WORLDSCALE) is SeriesKind.FREIGHT
    assert infer_kind("BDIY Index", Unit.POINTS) is SeriesKind.INDEX
    assert infer_kind("CO1 Comdty", Unit.USD_BBL) is SeriesKind.PRICE


def test_twin_key_and_twins() -> None:
    assert twin_key("CL1 COMB Comdty") == "CL1 Comdty"
    assert twin_key("USDBRL REGN Curncy") == "USDBRL Curncy"
    assert twin_key("EURUSD BGN Curncy") == "EURUSD Curncy"
    cat = load_catalog()
    assert cat.twins("BO1 Comdty") == ["BO1 COMB Comdty"]
    assert cat.twins("USDCNY Curncy") == []  # CNH is a proxy, not a twin


def test_proxy_root() -> None:
    assert proxy_root(Unit.CNH_PER_USD) is Unit.CNY_PER_USD
    assert proxy_root(Unit.USD_BBL) is Unit.USD_BBL


def test_missing_ticker_raises() -> None:
    with pytest.raises(MissingTickerError):
        load_catalog().get("NOT A TICKER")


def test_schema_errors(tmp_path: Path) -> None:
    p = tmp_path / "t.json"
    p.write_text(json.dumps({"X": {"csv_file": "x.csv"}}), encoding="utf-8")
    with pytest.raises(DataSchemaError, match="missing fields"):
        load_catalog(p, tmp_path)
    entry = {"csv_file": "x.csv", "description": "", "unit": "%", "price_type": "", "num_rows": 1}
    p.write_text(json.dumps({"A": entry, "B": entry}), encoding="utf-8")
    with pytest.raises(DataSchemaError, match="several tickers"):
        load_catalog(p, tmp_path)
    p.write_text("[]", encoding="utf-8")
    with pytest.raises(DataSchemaError):
        load_catalog(p, tmp_path)
