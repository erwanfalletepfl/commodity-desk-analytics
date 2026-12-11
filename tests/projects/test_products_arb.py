"""products_arb: synthetic constant inputs -> hand-computed outputs."""

from __future__ import annotations

import pytest

from cdesk.projects.products_arb import SPEC
from cdesk.projects.products_arb.params import ProductsArbParams
from tests.projects.helpers import const, last

INPUTS = {
    "gasoil": 745.0,  # /7.45 = 100 USD/bbl
    "gasoil2": 730.0,
    "ho": 300.0,
    "ho2": 290.0,
    "rbob": 250.0,
    "rbob2": 240.0,
    "brent": 80.0,
    "wti": 75.0,
    "vlsfo": 635.0,  # /6.35 = 100 USD/bbl
    "jet_crack": 30.0,
    "tc14": 200.0,
    "tc2": 150.0,
}
FLAT = {2024: {"TC14": 20.0, "TC2": 20.0}}


def _run(**kw: object) -> object:
    return SPEC.compute({k: const(v) for k, v in INPUTS.items()}, ProductsArbParams(**kw))


def test_cracks_jet_structure() -> None:
    r = _run(worldscale_flat_rates={})
    c = r.frames["cracks"]
    assert last(c, "gasoil_crack") == pytest.approx(20.0)
    assert last(c, "crack_321") == pytest.approx((2 * 250 + 300) * 0.42 / 3 - 75)
    assert last(c, "vlsfo_crack") == pytest.approx(20.0)
    assert last(r.frames["jet"], "jet_regrade_usd_bbl") == pytest.approx(30 - (300 * 0.42 - 75))
    s = r.frames["structure"]
    assert last(s, "gasoil_m1_m2") == pytest.approx(15 / 7.45)
    assert last(s, "ho_m1_m2") == pytest.approx(4.2)
    assert last(s, "rbob_m1_m2") == pytest.approx(4.2)


def test_arbs_need_flat_rates() -> None:
    r = _run(worldscale_flat_rates={})
    assert r.frames["diesel_arb"].empty and any("no Worldscale flat rate" in w for w in r.warnings)
    r = _run(worldscale_flat_rates=FLAT, snapshot_metric="diesel_usgc_ara_arb_usd_bbl")
    tc14 = 200 / 100 * 20  # 40 USD/t
    expected = 100 - (300 - 5) * 0.42 - tc14 / 7.45
    assert last(r.frames["diesel_arb"], "diesel_usgc_ara_arb_usd_bbl") == pytest.approx(expected)
    assert last(r.frames["gasoline_breakeven"], "eurobob_max_usd_bbl") == pytest.approx(
        250 * 0.42 - 30 / 8.45
    )
    assert "shut" in r.snapshot.implication
