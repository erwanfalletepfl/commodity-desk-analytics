"""Explicit, audited per-ticker data corrections (`config/data_overrides.yaml`).

The loader never "fixes" data on its own. Every correction lives in the YAML file with a
mandatory `reason`, is applied by `apply_override`, and returns a human-readable note that
the UI shows in the data status bar of every page using the ticker.

Supported keys per ticker:
    valid_from: YYYY-MM-DD      drop prints before this date
    valid_to: YYYY-MM-DD        drop prints after this date
    exclude_dates: [dates]      drop individual bad prints
    allow_nonpositive: bool     keep <= 0 prints for a PRICE-kind series (real events)
    reason: str                 required, shown to the user
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from cdesk.data.errors import DataSchemaError

_KEYS = frozenset({"valid_from", "valid_to", "exclude_dates", "allow_nonpositive", "reason"})


@dataclass(frozen=True)
class Override:
    """One ticker's corrections."""

    ticker: str
    reason: str
    valid_from: pd.Timestamp | None = None
    valid_to: pd.Timestamp | None = None
    exclude_dates: tuple[pd.Timestamp, ...] = ()
    allow_nonpositive: bool = False


def _ts(value: Any, ticker: str, key: str) -> pd.Timestamp:
    if not isinstance(value, dt.date | str):
        raise DataSchemaError(f"data_overrides[{ticker!r}].{key}: expected a date, got {value!r}")
    return pd.Timestamp(value)


def _parse(ticker: str, raw: Any) -> Override:
    if not isinstance(raw, dict):
        raise DataSchemaError(f"data_overrides[{ticker!r}] must be a mapping")
    unknown = set(raw) - _KEYS
    if unknown:
        raise DataSchemaError(f"data_overrides[{ticker!r}]: unknown keys {sorted(unknown)}")
    if not str(raw.get("reason", "")).strip():
        raise DataSchemaError(f"data_overrides[{ticker!r}]: 'reason' is required")
    return Override(
        ticker=ticker,
        reason=str(raw["reason"]).strip(),
        valid_from=_ts(raw["valid_from"], ticker, "valid_from") if "valid_from" in raw else None,
        valid_to=_ts(raw["valid_to"], ticker, "valid_to") if "valid_to" in raw else None,
        exclude_dates=tuple(_ts(d, ticker, "exclude_dates") for d in raw.get("exclude_dates", [])),
        allow_nonpositive=bool(raw.get("allow_nonpositive", False)),
    )


def load_overrides(path: Path | None) -> dict[str, Override]:
    """Parse the overrides YAML (missing file or None -> no overrides)."""
    if path is None or not path.exists():
        return {}
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise DataSchemaError(f"Cannot parse {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise DataSchemaError(f"{path} must be a mapping keyed by ticker")
    return {str(t): _parse(str(t), v) for t, v in raw.items()}


def apply_override(s: pd.Series, ov: Override | None) -> tuple[pd.Series, list[str]]:
    """Apply date filters of `ov` to a clean series. Returns (series, notes for the UI)."""
    if ov is None:
        return s, []
    notes: list[str] = []
    idx = pd.DatetimeIndex(s.index)
    if ov.valid_from is not None:
        n = int((idx < ov.valid_from).sum())
        s = s[idx >= ov.valid_from]
        notes.append(f"{ov.ticker}: {n} prints before {ov.valid_from.date()} dropped ({ov.reason})")
        idx = pd.DatetimeIndex(s.index)
    if ov.valid_to is not None:
        n = int((idx > ov.valid_to).sum())
        s = s[idx <= ov.valid_to]
        notes.append(f"{ov.ticker}: {n} prints after {ov.valid_to.date()} dropped ({ov.reason})")
        idx = pd.DatetimeIndex(s.index)
    if ov.exclude_dates:
        hit = idx.isin(pd.DatetimeIndex(ov.exclude_dates))
        s = s[~hit]
        days = ", ".join(str(d.date()) for d in ov.exclude_dates)
        notes.append(f"{ov.ticker}: {int(hit.sum())} bad prints excluded [{days}] ({ov.reason})")
    if ov.allow_nonpositive:
        notes.append(f"{ov.ticker}: prints <= 0 kept ({ov.reason})")
    return s, notes


def unknown_tickers(overrides: Mapping[str, Override], known: set[str]) -> list[str]:
    """Override keys that are not catalog tickers (a configuration error)."""
    return sorted(t for t in overrides if t not in known)
