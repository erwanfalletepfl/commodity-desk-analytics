"""Unit conversions: every function against a hand-computed value (100 % coverage target)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cdesk.core import units as u


def test_constants() -> None:
    assert u.LB_PER_MT == pytest.approx(2204.62262)
    assert u.ST_PER_MT == pytest.approx(1.10231131)
    assert u.BU_PER_MT_SOY == u.BU_PER_MT_WHEAT == pytest.approx(36.7437)
    assert u.BU_PER_MT_CORN == pytest.approx(39.3679)
    assert u.GAL_PER_BBL == 42
    assert u.MMBTU_PER_MWH == pytest.approx(3.41214)
    assert u.MMBTU_PER_THERM == pytest.approx(0.1)
    assert u.API2_MWH_TH_PER_T == pytest.approx(6.978)
    assert u.EF_COAL == pytest.approx(0.3406)
    assert u.EF_GAS == pytest.approx(0.2020)
    assert u.LIBOR_3M_FALLBACK_SPREAD == pytest.approx(0.26161)


def test_mass_conversions() -> None:
    assert u.cents_lb_to_usd_t(50.0) == pytest.approx(0.5 * 2204.62262)
    assert u.usd_t_to_cents_lb(1102.31131) == pytest.approx(50.0)
    assert u.cents_bu_to_usd_t(1000.0, "soy") == pytest.approx(367.437)
    assert u.cents_bu_to_usd_t(1000.0, "wheat") == pytest.approx(367.437)
    assert u.cents_bu_to_usd_t(500.0, "corn") == pytest.approx(196.8395)
    assert u.usd_st_to_usd_t(300.0) == pytest.approx(330.693393)
    with pytest.raises(ValueError, match="unknown crop"):
        u.cents_bu_to_usd_t(1.0, "rice")  # type: ignore[arg-type]


def test_volume_conversions() -> None:
    assert u.cents_gal_to_usd_bbl(250.0) == pytest.approx(105.0)
    assert u.usd_bbl_to_cents_gal(105.0) == pytest.approx(250.0)
    assert u.usd_t_to_usd_bbl(745.0, 7.45) == pytest.approx(100.0)
    with pytest.raises(ValueError):
        u.usd_t_to_usd_bbl(1.0, 0.0)


def test_energy_conversions() -> None:
    assert u.eur_mwh_to_usd_mmbtu(34.1214, 1.1) == pytest.approx(11.0)
    # 100 p/th = 1 GBP/th = 10 GBP/MMBtu; * 1.25 USD/GBP = 12.5 USD/MMBtu
    assert u.gbp_pence_therm_to_usd_mmbtu(100.0, 1.25) == pytest.approx(12.5)


def test_board_crush() -> None:
    # meal 300 USD/st, oil 50 c/lb, beans 1000 c/bu: 6.6 + 5.5 - 10 = 2.1 USD/bu
    assert u.board_crush_usd_bu(300.0, 50.0, 1000.0) == pytest.approx(2.1)


def test_ethanol_sugar_parity() -> None:
    # 2000 BRL/m3 = 2 BRL/l; * 620 l/t = 1240 BRL/t; / 5 = 248 USD/t = 11.2491 c/lb
    assert u.ethanol_brl_m3_to_sugar_c_lb(2000.0, 5.0, 620.0) == pytest.approx(
        248.0 * 100 / 2204.62262
    )
    with pytest.raises(ValueError):
        u.ethanol_brl_m3_to_sugar_c_lb(1.0, 1.0, 0.0)


def test_vectorised_on_series_and_arrays() -> None:
    s = pd.Series([100.0, 200.0])
    pd.testing.assert_series_equal(u.cents_gal_to_usd_bbl(s), pd.Series([42.0, 84.0]))
    arr = np.array([100.0, 200.0])
    np.testing.assert_allclose(u.cents_gal_to_usd_bbl(arr), [42.0, 84.0])  # type: ignore[type-var]
