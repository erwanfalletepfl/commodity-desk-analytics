"""USD 3-month funding rate: LIBOR until the splice date, then Term SOFR + ISDA spread."""

from __future__ import annotations

import pandas as pd

from cdesk.core.units import LIBOR_3M_FALLBACK_SPREAD

SPLICE_DATE = pd.Timestamp("2023-06-30")
SOURCE_LIBOR = "US0003M"
SOURCE_TSFR = "TSFR3M+0.26161"


def usd_3m_rate(
    libor: pd.Series, tsfr: pd.Series, splice: pd.Timestamp = SPLICE_DATE
) -> pd.DataFrame:
    """USD 3M rate in % p.a. with a `source` column.

    rate = US0003M                          for dates <= splice
         = TSFR3M + LIBOR_3M_FALLBACK_SPREAD for dates >  splice
    No filling across the splice: a date without its source print is simply absent.
    """
    lib = libor.dropna()
    lib = lib[pd.DatetimeIndex(lib.index) <= splice]
    ts = tsfr.dropna()
    ts = ts[pd.DatetimeIndex(ts.index) > splice] + LIBOR_3M_FALLBACK_SPREAD
    out = pd.DataFrame(
        {
            "rate_pct": pd.concat([lib, ts]),
            "source": [SOURCE_LIBOR] * len(lib) + [SOURCE_TSFR] * len(ts),
        }
    )
    out.index = pd.DatetimeIndex(out.index, name="date")
    return out.sort_index()
