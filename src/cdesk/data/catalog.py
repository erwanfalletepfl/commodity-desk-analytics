"""Ticker catalog: load and validate `config/tickers.json` (the data source of truth).

Unit strings are normalized (trailing dots/whitespace stripped, known aliases mapped)
onto the `Unit` enum; an unknown unit raises `UnitError`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Any

from cdesk.data.errors import DataSchemaError, MissingTickerError, UnitError
from cdesk.data.overrides import Override, load_overrides, unknown_tickers

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CATALOG_PATH = PROJECT_ROOT / "config" / "tickers.json"
DEFAULT_DATA_DIR = PROJECT_ROOT / "standardized_data"
OVERRIDES_FILENAME = "data_overrides.yaml"  # looked up next to tickers.json

_REQUIRED_FIELDS = ("csv_file", "description", "unit", "price_type", "num_rows")


class Unit(StrEnum):
    """Canonical units. Value = display string used in axis titles and tables."""

    USD_BBL = "USD/bbl"
    USD_MT = "USD/MT"
    USD_SHORT_TON = "USD/short ton"
    USD_GAL = "USD/gal"
    USC_GAL = "USc/gal"
    USC_LB = "USc/lb"
    USC_BU = "USc/bu"
    USD_MMBTU = "USD/MMBtu"
    USD_CWT = "USD/cwt"
    USD_DAY = "USD/day"
    EUR_MT = "EUR/MT"
    EUR_MWH = "EUR/MWh"
    CNY_MT = "CNY/MT"
    MYR_MT = "MYR/MT"
    CAD_MT = "CAD/MT"
    GBP_MT = "GBP/MT"
    GBPENCE_THERM = "GBp/therm"
    PCT = "%"
    POINTS = "Points"
    WORLDSCALE = "Worldscale points"
    PRICE_100_MINUS_RATE = "Price (100 - rate)"
    USD_PER_EUR = "USD/EUR"
    USD_PER_GBP = "USD/GBP"
    ARS_PER_USD = "ARS/USD"
    BRL_PER_USD = "BRL/USD"
    CAD_PER_USD = "CAD/USD"
    CNH_PER_USD = "CNH/USD"
    CNY_PER_USD = "CNY/USD"
    MYR_PER_USD = "MYR/USD"
    BRL_PER_M3 = "BRL/m3"


# Raw spellings seen in tickers.json that differ from the canonical value.
# Bloomberg writes US cents as "USd"; both spellings map to USc.
_UNIT_ALIASES: dict[str, Unit] = {
    "USD/metric tonne": Unit.USD_MT,
    "USd/gal": Unit.USC_GAL,
    "USd/lb": Unit.USC_LB,
    "USd/bu": Unit.USC_BU,
}
_UNIT_BY_VALUE: dict[str, Unit] = {u.value: u for u in Unit}

# Units that may stand in for each other as primary/fallback *proxies* (never spliced
# unless identical). Offshore CNH tracks onshore CNY closely (~1 % max deviation) but is a
# different market: series resolved this way carry attrs["proxy"] = True.
PROXY_UNITS: dict[Unit, Unit] = {Unit.CNH_PER_USD: Unit.CNY_PER_USD}


def proxy_root(unit: Unit) -> Unit:
    """Canonical unit a proxy unit stands for (identity for non-proxy units)."""
    return PROXY_UNITS.get(unit, unit)


class SeriesKind(StrEnum):
    """Economic nature of a series; decides whether values <= 0 are impossible."""

    PRICE = "price"  # outright price or FX: <= 0 is impossible, dropped by loader
    RATE = "rate"  # interest rate in %: may be <= 0
    FREIGHT = "freight"  # FFA / freight assessment: may legitimately be <= 0 per spec
    INDEX = "index"  # Baltic points indices
    SPREAD = "spread"  # differential / basis / crack: may legitimately be <= 0


# Explicit kind overrides, keyed by exact ticker, for series `infer_kind`'s name/unit
# heuristics can't classify correctly. Kept as a small explicit map (audited here) rather
# than widening the heuristics, since these are differentials that must allow <= 0 values
# despite carrying an outright-price-looking unit (USD/bbl, USc/bu).
_KIND_OVERRIDES: dict[str, SeriesKind] = {
    "USGC Jet vs NYMEX WTI Crck M1 Index": SeriesKind.SPREAD,  # crack spread, can be < 0
    "Soy FOB Basis Paranagua M1 Index": SeriesKind.SPREAD,  # basis, can be < 0
    "WTI Houston vs Cushing Index": SeriesKind.SPREAD,  # differential, can be < 0
    "Pmax Santos to N China Index": SeriesKind.FREIGHT,  # freight index, name lacks "FFA"
}


def normalize_unit(raw: str) -> Unit:
    """Map a raw catalog unit string onto `Unit`.

    Rule: collapse whitespace, strip trailing dots/whitespace ("USD/bbl." -> "USD/bbl"),
    then exact match on canonical values or known aliases. Otherwise raise `UnitError`.
    """
    cleaned = re.sub(r"\s+", " ", raw).strip().rstrip(".").strip()
    if cleaned in _UNIT_BY_VALUE:
        return _UNIT_BY_VALUE[cleaned]
    if cleaned in _UNIT_ALIASES:
        return _UNIT_ALIASES[cleaned]
    raise UnitError(f"Unknown unit {raw!r} (normalized {cleaned!r})")


def infer_kind(ticker: str, unit: Unit) -> SeriesKind:
    """Classify a series from its ticker and unit (see `SeriesKind`, `_KIND_OVERRIDES`)."""
    if ticker in _KIND_OVERRIDES:
        return _KIND_OVERRIDES[ticker]
    if unit is Unit.PCT:
        return SeriesKind.RATE
    if "FFA" in ticker or unit in (Unit.WORLDSCALE, Unit.USD_DAY):
        return SeriesKind.FREIGHT
    if unit is Unit.POINTS:
        return SeriesKind.INDEX
    return SeriesKind.PRICE


@dataclass(frozen=True)
class TickerMeta:
    """One validated tickers.json entry."""

    ticker: str
    csv_file: str
    description: str
    unit: Unit
    raw_unit: str
    price_type: str
    num_rows: int
    kind: SeriesKind

    @property
    def allows_nonpositive(self) -> bool:
        """True if values <= 0 are economically possible (rates, freight, spreads)."""
        return self.kind in (SeriesKind.RATE, SeriesKind.FREIGHT, SeriesKind.SPREAD)


def _parse_entry(ticker: str, entry: Any) -> TickerMeta:
    if not isinstance(entry, dict):
        raise DataSchemaError(f"tickers.json entry {ticker!r} is not an object")
    missing = [f for f in _REQUIRED_FIELDS if f not in entry]
    if missing:
        raise DataSchemaError(f"tickers.json entry {ticker!r} missing fields {missing}")
    unit = normalize_unit(str(entry["unit"]))
    return TickerMeta(
        ticker=ticker,
        csv_file=str(entry["csv_file"]),
        description=str(entry["description"]),
        unit=unit,
        raw_unit=str(entry["unit"]),
        price_type=str(entry["price_type"]),
        num_rows=int(entry["num_rows"]),
        kind=infer_kind(ticker, unit),
    )


@dataclass(frozen=True)
class Catalog:
    """Read-only view over tickers.json."""

    entries: MappingProxyType[str, TickerMeta]
    data_dir: Path
    overrides: MappingProxyType[str, Override] = MappingProxyType({})

    def __contains__(self, ticker: object) -> bool:
        return ticker in self.entries

    def __len__(self) -> int:
        return len(self.entries)

    def get(self, ticker: str) -> TickerMeta:
        """Return metadata for `ticker` or raise `MissingTickerError`."""
        try:
            return self.entries[ticker]
        except KeyError:
            raise MissingTickerError(f"Ticker {ticker!r} is not in tickers.json") from None

    def csv_path(self, ticker: str) -> Path:
        """Absolute path of the CSV backing `ticker`."""
        return self.data_dir / self.get(ticker).csv_file

    def tickers(self) -> list[str]:
        """All catalog keys, in file order."""
        return list(self.entries)

    def twins(self, ticker: str) -> list[str]:
        """Other catalog tickers of the same instrument (see `twin_key`), same unit only."""
        meta = self.get(ticker)
        key = twin_key(ticker)
        return [
            t
            for t, m in self.entries.items()
            if t != ticker and twin_key(t) == key and m.unit == meta.unit
        ]


_TWIN_TOKENS = re.compile(r"\b(COMB|BGN|REGN)\b")


def twin_key(ticker: str) -> str:
    """Instrument key ignoring Bloomberg source/session suffixes.

    "CL1 COMB Comdty" -> "CL1 Comdty"; "USDBRL REGN Curncy" -> "USDBRL Curncy".
    Twins are candidate duplicates for the LATEST-PRINT rule; they are only ever used
    after `loader.is_identical_on_overlap` confirms they are the same series.
    """
    return re.sub(r"\s+", " ", _TWIN_TOKENS.sub("", ticker)).strip()


def load_catalog(path: Path = DEFAULT_CATALOG_PATH, data_dir: Path = DEFAULT_DATA_DIR) -> Catalog:
    """Load and validate tickers.json (+ sibling data_overrides.yaml if present).

    Raises `DataSchemaError` / `UnitError`.
    """
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DataSchemaError(f"Cannot read catalog {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise DataSchemaError(f"{path} must contain a JSON object keyed by ticker")
    entries = {t: _parse_entry(t, e) for t, e in raw.items()}
    files = [m.csv_file for m in entries.values()]
    dupes = sorted({f for f in files if files.count(f) > 1})
    if dupes:
        raise DataSchemaError(f"csv_file used by several tickers: {dupes}")
    overrides = load_overrides(path.parent / OVERRIDES_FILENAME)
    bad = unknown_tickers(overrides, set(entries))
    if bad:
        raise DataSchemaError(f"data_overrides.yaml references unknown tickers: {bad}")
    return Catalog(
        entries=MappingProxyType(entries),
        data_dir=data_dir,
        overrides=MappingProxyType(overrides),
    )
