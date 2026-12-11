"""vegoil_energy: synthetic constant inputs -> hand-computed outputs."""

from __future__ import annotations

import pytest

from cdesk.projects.vegoil_energy import SPEC
from cdesk.projects.vegoil_energy.params import VegoilEnergyParams
from tests.projects.helpers import const, last

INPUTS = {
    "palm": 4000.0,
    "usdmyr": 4.0,  # -> 1000 USD/t
    "gasoil": 800.0,
    "bo": 50.0,
    "ho": 300.0,
    "cn_soyoil": 8000.0,
    "cn_olein": 7500.0,
    "rapeseed": 500.0,
    "eurusd": 1.1,
    "canola": 700.0,
    "usdcad": 1.4,
    "ethanol": 2.0,
    "corn": 400.0,
    "ng": 3.0,
}


def test_all_spreads() -> None:
    r = SPEC.compute({k: const(v) for k, v in INPUTS.items()}, VegoilEnergyParams())
    assert last(r.frames["pogo"], "pogo") == pytest.approx(1000 - 800)
    assert last(r.frames["boho"], "boho_usd_gal") == pytest.approx((50 * 7.5 - 300) / 100)
    o = r.frames["oils"]
    assert last(o, "soy_palm_usd_t") == pytest.approx(0.5 * 2204.62262 - 1000)
    assert last(o, "cn_soy_olein_cny_t") == pytest.approx(500)
    assert last(o, "rapeseed_canola_usd_t") == pytest.approx(550 - 500)
    assert last(r.frames["ethanol"], "ethanol_crush_usd_bu") == pytest.approx(
        2.8 * 2 + 0 - 4 - 0.07 * 3
    )
    assert "does not pay" in r.snapshot.implication


def test_optional_inputs_missing() -> None:
    core = {k: const(INPUTS[k]) for k in ("palm", "usdmyr", "gasoil")}
    r = SPEC.compute(core, VegoilEnergyParams())
    assert r.frames["ethanol"].empty and any(
        "ethanol_crush_usd_bu: not computed" in w for w in r.warnings
    )
    assert last(r.frames["pogo"], "pogo") == pytest.approx(200)
