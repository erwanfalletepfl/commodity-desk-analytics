"""Contract calendars, generic-to-contract mapping, tenor gaps and full-carry maths.

The generic N-th future on date d is taken to be the N-th listed contract whose approximate
last trading day (see config/contract_calendars.yaml) is on or after d. Monthly granularity.
"""

from __future__ import annotations

import calendar
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import numpy as np
import pandas as pd
import yaml

from cdesk.core.units import MONTHS_PER_YEAR, PCT
from cdesk.data.catalog import PROJECT_ROOT
from cdesk.data.errors import DataSchemaError

DEFAULT_CALENDARS_PATH = PROJECT_ROOT / "config" / "contract_calendars.yaml"
MONTH_CODES = "FGHJKMNQUVXZ"
X = TypeVar("X", float, pd.Series)


@dataclass(frozen=True)
class ContractCalendar:
    """Listed months (1..12) and the approximate last-trading-day rule."""

    name: str
    months: tuple[int, ...]
    month_offset: int
    day: int
    note: str = ""

    def expiry(self, year: int, month: int) -> pd.Timestamp:
        """Approximate last trading day of contract (year, month)."""
        y, m = divmod((year * 12 + month - 1) + self.month_offset, 12)
        m += 1
        return pd.Timestamp(y, m, min(self.day, calendar.monthrange(y, m)[1]))


def _parse(name: str, raw: Any) -> ContractCalendar:
    try:
        months = tuple(MONTH_CODES.index(c) + 1 for c in str(raw["months"]))
        return ContractCalendar(
            name, months, int(raw["month_offset"]), int(raw["day"]), str(raw.get("note", ""))
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise DataSchemaError(f"contract calendar {name!r} is invalid: {exc}") from exc


def load_calendars(path: Path = DEFAULT_CALENDARS_PATH) -> dict[str, ContractCalendar]:
    """Load all calendars from YAML."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, Mapping):
        raise DataSchemaError(f"{path} must be a mapping")
    return {str(k): _parse(str(k), v) for k, v in raw.items()}


def _contracts(cal: ContractCalendar, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """All listed contracts whose expiry can matter for dates in [start, end]."""
    rows = [
        (y, m, cal.expiry(y, m)) for y in range(start.year - 1, end.year + 4) for m in cal.months
    ]
    df = pd.DataFrame(rows, columns=["year", "month", "expiry"]).sort_values("expiry")
    df["mindex"] = df["year"] * 12 + df["month"] - 1
    return df.reset_index(drop=True)


def nth_contract_mindex(dates: pd.DatetimeIndex, cal: ContractCalendar, n: int) -> np.ndarray:
    """Month index (year*12 + month-1) of the generic n-th contract on each date (n >= 1)."""
    if n < 1:
        raise ValueError("generic position n must be >= 1")
    if len(dates) == 0:
        return np.array([], dtype=int)
    c = _contracts(cal, dates.min(), dates.max())
    first = np.searchsorted(c["expiry"].to_numpy(), dates.to_numpy(), side="left")
    return np.asarray(c["mindex"].to_numpy()[first + n - 1], dtype=int)


def tenor_months(dates: pd.DatetimeIndex, cal: ContractCalendar, n1: int, n2: int) -> pd.Series:
    """Calendar months between the generic n1-th and n2-th contracts on each date."""
    gap = nth_contract_mindex(dates, cal, n2) - nth_contract_mindex(dates, cal, n1)
    return pd.Series(gap, index=dates, name="months", dtype=float)


def roll_dates(cal: ContractCalendar, start: pd.Timestamp, end: pd.Timestamp) -> list[pd.Timestamp]:
    """Approximate expiries (front-month roll dates) inside [start, end]."""
    c = _contracts(cal, start, end)
    hit = c[(c["expiry"] >= start) & (c["expiry"] <= end)]
    return [pd.Timestamp(t) for t in hit["expiry"]]


def full_carry(price: X, storage_per_month: X | float, rate_pct: X | float, months: X) -> X:
    """Full carry in price units:  storage*months + price*rate/100*months/12."""
    return storage_per_month * months + price * rate_pct / PCT * months / MONTHS_PER_YEAR
