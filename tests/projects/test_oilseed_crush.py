"""oilseed_crush: synthetic constant inputs -> hand-computed outputs."""

from __future__ import annotations

import pytest

from cdesk.projects.oilseed_crush import SPEC
from cdesk.projects.oilseed_crush.params import OilseedCrushParams
from tests.projects.helpers import const, last

INPUTS = {
    "soy": 1000.0,  # c/bu -> 367.437 USD/t
    "meal": 300.0,
    "oil": 50.0,
    "cn_meal": 3000.0,
    "cn_oil": 8000.0,
    "cn_soy1": 4000.0,
    "usdcny": 7.0,
    "pmax": 40.0,
    "p8": 45.0,
    "fob_basis": 100.0,  # c/bu -> 36.7437 USD/t
    "usdbrl": 5.0,
    "usdars": 1000.0,
}
SOY_T, PREM_T = 367.437, 36.7437
TAX = 1.03 * 1.09
REVENUE = 0.785 * 3000 + 0.185 * 8000  # 3835 CNY/t


def _run(**kw: object) -> object:
    return SPEC.compute({k: const(v) for k, v in INPUTS.items()}, OilseedCrushParams(**kw))


def test_us_board_crush() -> None:
    assert last(_run().frames["us"], "us_board_crush_usd_bu") == pytest.approx(
        300 * 0.022 + 50 * 0.11 - 10
    )


def test_china_margin_with_and_without_premium() -> None:
    r = _run()
    landed = (SOY_T + PREM_T + 40) * 7 * TAX
    cn = r.frames["china"]
    assert last(cn, "landed_cny_t") == pytest.approx(landed)
    assert last(cn, "cn_crush_cny_t") == pytest.approx(REVENUE - landed - 150)
    assert last(cn, "cn_crush_usd_t") == pytest.approx((REVENUE - landed - 150) / 7)
    assert last(cn, "nongmo_premium_cny_t") == pytest.approx(4000 - landed)
    ex_landed = (SOY_T + 40) * 7 * TAX
    assert last(r.frames["china_ex_premium"], "cn_crush_cny_t") == pytest.approx(
        REVENUE - ex_landed - 150
    )
    assert bool(cn["buy_window"].iloc[-1]) and not bool(cn["buy_window"].iloc[5])


def test_origin_lens_and_options() -> None:
    o = _run().frames["origin"]
    assert last(o, "soy_brl_t") == pytest.approx(SOY_T * 5)
    assert last(o, "fob_paranagua_brl_t") == pytest.approx((SOY_T + PREM_T) * 5)
    assert last(o, "soy_ars_t") == pytest.approx(SOY_T * 1000)
    r = _run(premium_source="parameter", fob_premium_usd_t=0.0, freight_source="p8_ffa")
    landed = (SOY_T + 45) * 7 * TAX
    assert last(r.frames["china"], "landed_cny_t") == pytest.approx(landed)
    assert r.snapshot.headline.endswith("(ex-premium)")
