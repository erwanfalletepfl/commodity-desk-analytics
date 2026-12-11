"""LIBOR -> Term SOFR splice."""

from __future__ import annotations

import pandas as pd
import pytest

from cdesk.core.rates import SOURCE_LIBOR, SOURCE_TSFR, usd_3m_rate


def test_splice() -> None:
    idx = pd.DatetimeIndex(["2023-06-29", "2023-06-30", "2023-07-03", "2023-07-05"])
    libor = pd.Series([5.5, 5.55, 5.6, 5.6], index=idx)
    tsfr = pd.Series([5.2, 5.25, 5.3, 5.31], index=idx)
    out = usd_3m_rate(libor, tsfr)
    assert out["rate_pct"].tolist() == pytest.approx([5.5, 5.55, 5.3 + 0.26161, 5.31 + 0.26161])
    assert out["source"].tolist() == [SOURCE_LIBOR, SOURCE_LIBOR, SOURCE_TSFR, SOURCE_TSFR]


def test_no_fill_across_splice() -> None:
    libor = pd.Series([5.0], index=pd.DatetimeIndex(["2023-01-02"]))
    tsfr = pd.Series([5.0], index=pd.DatetimeIndex(["2023-01-02"]))  # before splice: ignored
    out = usd_3m_rate(libor, tsfr)
    assert len(out) == 1 and out["source"].iloc[0] == SOURCE_LIBOR
