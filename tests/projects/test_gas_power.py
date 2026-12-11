"""gas_power: synthetic constant inputs -> hand-computed outputs."""

from __future__ import annotations

import pytest

from cdesk.projects.gas_power import SPEC
from cdesk.projects.gas_power.params import GasPowerParams
from tests.projects.helpers import const, last

INPUTS = {
    "ttf": 34.1214,  # EUR/MWh -> 11.0 USD/MMBtu at 1.1
    "ttf2": 35.0,
    "ttf_phys": 34.5,
    "hh": 3.0,
    "hh2": 3.2,
    "eurusd": 1.1,
    "coal": 100.0,
    "eua": 80.0,
    "nbp": 100.0,  # p/th -> 12.5 USD/MMBtu at 1.25
    "gbpusd": 1.25,
}


def test_lng_netback() -> None:
    r = SPEC.compute({k: const(v) for k, v in INPUTS.items()}, GasPowerParams())
    f = r.frames["lng"]
    assert last(f, "ttf_usd") == pytest.approx(11.0)
    assert last(f, "variable_netback") == pytest.approx(11.0 - 1.15 * 3.0 - 1.2 - 0.4)
    assert last(f, "full_margin") == pytest.approx(11.0 - 3.45 - 1.6 - 2.75)
    assert "cargoes lift" in r.snapshot.implication


def test_switching() -> None:
    f = SPEC.compute({k: const(v) for k, v in INPUTS.items()}, GasPowerParams()).frames["switching"]
    coal_fuel = 100 / 1.1 / 6.978 / 0.38
    gas_fuel = 34.1214 / 0.55
    ic, ig = 0.3406 / 0.38, 0.2020 / 0.55
    assert last(f, "coal_fuel") == pytest.approx(coal_fuel)
    assert last(f, "srmc_gas") == pytest.approx(gas_fuel + 80 * ig)
    switch = (gas_fuel - coal_fuel) / (ic - ig)
    assert last(f, "switch_eua") == pytest.approx(switch)
    assert last(f, "eua_gap") == pytest.approx(80 - switch)


def test_spreads() -> None:
    s = SPEC.compute(
        {k: const(v) for k, v in INPUTS.items()}, GasPowerParams(snapshot_metric="nbp_ttf")
    ).frames["spreads"]
    assert last(s, "nbp_ttf") == pytest.approx(12.5 - 11.0)
    assert last(s, "ttf_m1_m2") == pytest.approx(34.1214 - 35.0)
    assert last(s, "hh_m1_m2") == pytest.approx(-0.2)
    assert last(s, "ttf_phys_basis") == pytest.approx(34.5 - 34.1214)
