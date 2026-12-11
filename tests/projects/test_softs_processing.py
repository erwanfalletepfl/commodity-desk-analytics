"""softs_processing: synthetic constant inputs -> hand-computed outputs."""

from __future__ import annotations

import pytest

from cdesk.projects.softs_processing import SPEC
from cdesk.projects.softs_processing.params import SoftsProcessingParams
from tests.projects.helpers import const, last

LB = 2204.62262
INPUTS = {
    "sb1": 20.0,
    "sb2": 19.0,
    "sb3": 19.5,
    "qw": 600.0,
    "kc1": 300.0,
    "kc2": 290.0,
    "kc3": 280.0,
    "df1": 4000.0,
    "df2": 3900.0,
    "df3": 3950.0,
    "ct1": 70.0,
    "ct2": 72.0,
    "ct3": 74.0,
    "usdbrl": 5.0,
    "cc1": 6000.0,
    "qc1": 5000.0,
    "gbpusd": 1.25,
    "ethanol_br": 2000.0,
}


def _run(**kw: object) -> object:
    return SPEC.compute({k: const(v) for k, v in INPUTS.items()}, SoftsProcessingParams(**kw))


def test_sugar_and_ethanol_parity() -> None:
    r = _run()
    sb_t = 20 / 100 * LB
    assert last(r.frames["sugar"], "white_premium") == pytest.approx(600 - sb_t)
    assert last(r.frames["sugar"], "refining_margin") == pytest.approx(600 - sb_t - 110)
    litres = 1049.5 / 1691.3 * 1000
    parity = 2000 / 1000 * litres / 5 * 100 / LB
    assert last(r.frames["ethanol"], "ethanol_parity_c_lb") == pytest.approx(parity)
    assert last(r.frames["ethanol"], "sugar_ethanol_premium_c_lb") == pytest.approx(20 - parity)
    fob = _run(sugar_fobbing_usd_t=22.0462262, ethanol_tax_share_pct=10.0).frames["ethanol"]
    assert last(fob, "sugar_ethanol_premium_c_lb") == pytest.approx(20 - 1.0 - parity * 0.9)


def test_coffee_cocoa_brl_structure() -> None:
    r = _run(snapshot_metric="cocoa_london_ny_usd_t")
    kc_t = 3 * LB
    assert last(r.frames["coffee"], "arabica_robusta_usd_t") == pytest.approx(kc_t - 4000)
    assert last(r.frames["coffee"], "arabica_robusta_ratio") == pytest.approx(kc_t / 4000)
    assert last(r.frames["cocoa"], "cocoa_london_ny_usd_t") == pytest.approx(5000 * 1.25 - 6000)
    assert last(r.frames["brl"], "sb_brl_t") == pytest.approx(0.2 * LB * 5)
    s = r.frames["structure"]
    assert last(s, "sugar_1_2") == pytest.approx((20 - 19) / 19 * 100)
    assert last(s, "cotton_1_2") == pytest.approx((70 - 72) / 72 * 100)
    assert any("Inverted curves" in w and "sugar_1_2" in w for w in r.warnings)
    assert "London cocoa trades 250" in r.snapshot.implication
