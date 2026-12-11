"""fx, freight and stats."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cdesk.core.freight import vlcc_tce, worldscale_to_usd_t
from cdesk.core.fx import from_usd, local_ccy, to_usd
from cdesk.core.stats import ccf_with_bands, pct_rank, regime_runs, rolling_z, sustained
from cdesk.data.catalog import Unit
from cdesk.data.errors import UnitError

IDX = pd.bdate_range("2024-01-01", periods=3)


def test_fx_conventions() -> None:
    local = pd.Series([700.0, 710.0, 720.0], index=IDX)
    cny = pd.Series([7.0, 7.1, 7.2], index=IDX)
    assert to_usd(local, cny, Unit.CNY_PER_USD, "CNY").tolist() == pytest.approx([100, 100, 100])
    assert from_usd(pd.Series([1.0] * 3, index=IDX), cny, Unit.CNY_PER_USD, "CNY").tolist() == [
        7.0,
        7.1,
        7.2,
    ]
    eur = pd.Series([1.1] * 3, index=IDX)
    assert to_usd(pd.Series([10.0] * 3, index=IDX), eur, Unit.USD_PER_EUR, "EUR").iloc[0] == (
        pytest.approx(11.0)
    )
    assert from_usd(pd.Series([11.0] * 3, index=IDX), eur, Unit.USD_PER_EUR, "EUR").iloc[0] == (
        pytest.approx(10.0)
    )
    assert local_ccy(Unit.USD_PER_GBP) == "GBP"
    with pytest.raises(UnitError):
        to_usd(local, cny, Unit.CNY_PER_USD, "MYR")
    with pytest.raises(UnitError):
        from_usd(local, cny, Unit.CNY_PER_USD, "MYR")
    with pytest.raises(UnitError):
        local_ccy(Unit.USD_MT)


def test_worldscale() -> None:
    ws = pd.Series([150.0, 200.0], index=pd.DatetimeIndex(["2024-06-03", "2025-06-02"]))
    usd, warns = worldscale_to_usd_t(ws, "TC2", {2024: {"TC2": 20.0}})
    assert usd.iloc[0] == pytest.approx(30.0)
    assert np.isnan(usd.iloc[1])
    assert warns and "2025" in warns[0]
    _, none = worldscale_to_usd_t(ws, "TC2", {2024: {"TC2": 20.0}, 2025: {"TC2": 21.0}})
    assert none == []


def test_vlcc_tce() -> None:
    f = pd.Series([20.0], index=IDX[:1])
    b = pd.Series([600.0], index=IDX[:1])
    # (20*270000 - 600*55*45 - 300000)/45 = (5.4e6 - 1.485e6 - 3e5)/45 = 80333.33
    assert vlcc_tce(f, 270_000, b, 55, 45, 300_000).iloc[0] == pytest.approx(80_333.3333)
    with pytest.raises(ValueError):
        vlcc_tce(f, 1, b, 1, 0, 0)


def test_pct_rank_and_z() -> None:
    s = pd.Series(np.arange(1.0, 11.0), index=pd.bdate_range("2015-01-01", periods=10))
    assert pct_rank(s) == 100.0
    assert pct_rank(s, value=5.0) == 50.0
    assert np.isnan(pct_rank(pd.Series(dtype=float)))
    long = pd.Series(
        [10.0] * 5 + [1.0, 2.0], index=pd.date_range("2010-01-01", periods=7, freq="YS")
    )
    assert pct_rank(long, trailing_years=1.5) == 100.0  # only the last 2 yearly obs
    z = rolling_z(pd.Series([1.0, 2.0, 3.0, 4.0]), window=4, min_periods=4)
    assert z.iloc[-1] == pytest.approx((4 - 2.5) / np.std([1, 2, 3, 4], ddof=1))


def test_regimes() -> None:
    s = pd.Series([1.0, -1.0, 2.0, 3.0, 4.0])
    r = regime_runs(s)
    assert r is not None and r.above and r.run_length == 3 and r.pct_time == 80.0
    assert regime_runs(pd.Series(dtype=float)) is None
    all_below = regime_runs(pd.Series([-1.0, -2.0]))
    assert all_below is not None and all_below.run_length == 2 and not all_below.above
    cond = pd.Series([True, True, False, True, True, True])
    assert sustained(cond, 2).tolist() == [False, True, False, False, True, True]


def test_ccf() -> None:
    rng = np.random.default_rng(0)
    x = pd.Series(np.cumsum(rng.normal(size=300)))
    y = x.shift(2)  # y lags x by 2
    out = ccf_with_bands(x, y, max_lag=5)
    assert out.loc[out["ccf"].idxmax(), "lag"] == 2
    assert out["band"].iloc[0] == pytest.approx(1.96 / np.sqrt(297))
