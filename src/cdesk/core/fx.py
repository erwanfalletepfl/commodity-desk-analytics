"""FX conversions driven by the catalog quote convention of the FX series (CLAUDE.md §5).

- "XXX/USD" series (USDxxx tickers) quote XXX per USD  -> USD = local / fx.
- "USD/XXX" series (EURUSD, GBPUSD) quote USD per XXX  -> USD = local * fx.
"""

from __future__ import annotations

import re

import pandas as pd

from cdesk.data.catalog import Unit
from cdesk.data.errors import UnitError

USD = "USD"
_CCY = re.compile(r"^[A-Z]{3}$")


def quote_parts(fx_unit: Unit) -> tuple[str, str]:
    """Split an FX unit "A/B" into (A, B); raises `UnitError` if it is not an FX quote."""
    parts = fx_unit.value.split("/")
    is_fx = len(parts) == 2 and all(_CCY.match(p) for p in parts)
    if not is_fx or USD not in parts or parts[0] == parts[1]:
        raise UnitError(f"{fx_unit.value!r} is not a USD FX quote")
    return parts[0], parts[1]


def local_ccy(fx_unit: Unit) -> str:
    """The non-USD currency of an FX quote ("CNY/USD" -> "CNY", "USD/EUR" -> "EUR")."""
    a, b = quote_parts(fx_unit)
    return b if a == USD else a


def to_usd(local: pd.Series, fx: pd.Series, fx_unit: Unit, ccy: str) -> pd.Series:
    """Convert a local-currency series to USD using an FX series on the same index.

    XXX/USD quote:  usd = local / fx.   USD/XXX quote:  usd = local * fx.
    Raises `UnitError` if `ccy` is not the currency of `fx_unit`.
    """
    if local_ccy(fx_unit) != ccy:
        raise UnitError(f"FX series {fx_unit.value!r} cannot convert {ccy}")
    a, _ = quote_parts(fx_unit)
    return local * fx if a == USD else local / fx


def from_usd(usd: pd.Series, fx: pd.Series, fx_unit: Unit, ccy: str) -> pd.Series:
    """Inverse of `to_usd`:  XXX/USD -> usd * fx;  USD/XXX -> usd / fx."""
    if local_ccy(fx_unit) != ccy:
        raise UnitError(f"FX series {fx_unit.value!r} cannot convert to {ccy}")
    a, _ = quote_parts(fx_unit)
    return usd / fx if a == USD else usd * fx
