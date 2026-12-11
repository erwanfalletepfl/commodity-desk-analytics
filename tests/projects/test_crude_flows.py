"""crude_flows: synthetic constant inputs -> hand-computed outputs."""

from __future__ import annotations

import pytest

from cdesk.projects.crude_flows import SPEC
from cdesk.projects.crude_flows.params import CrudeFlowsParams
from tests.projects.helpers import const, last

INPUTS = {
    "brent": 80.0,
    "brent6": 82.5,  # contango 2.5 over 5 months = 0.5 USD/bbl/month
    "wti": 75.0,
    "dubai": 78.0,
    "oman": 79.0,
    "houston_diff": 1.5,
    "td25": 38.0,  # / 7.6 = 5.0 USD/bbl
    "td22": 76.0,  # / 7.6 = 10.0 USD/bbl
    "td3c": 36.5,  # / 7.3 = 5.0 USD/bbl
    "vlsfo": 600.0,
    "tsfr3m": 5.0,
    "libor3m": 5.5,  # ignored after 2023-06-30
}


def _run(**kw: object) -> object:
    return SPEC.compute({k: const(v) for k, v in INPUTS.items()}, CrudeFlowsParams(**kw))


def test_arbs() -> None:
    r = _run()
    assert last(r.frames["arb_europe"], "wti_europe_arb") == pytest.approx(80 - (75 + 1.5 + 5.0))
    assert last(r.frames["arb_china"], "wti_china_vs_dubai") == pytest.approx(
        (78 + 5.0) - (75 + 1.5 + 10.0)
    )
    assert last(r.frames["east_west"], "efs_proxy") == pytest.approx(2.0)
    assert last(r.frames["east_west"], "oman_dubai") == pytest.approx(1.0)


def test_tce_and_floating_storage() -> None:
    r = _run()
    tce = (36.5 * 270_000 - 600 * 55 * 45 - 300_000) / 45  # 179,333.33 USD/day
    assert last(r.frames["tce"], "tce") == pytest.approx(tce)
    s = r.frames["storage"]
    storage = tce * 30.4 / 2_000_000 + 80 * (5.0 + 0.26161 + 2.0) / 100 / 12 + 0.05
    assert last(s, "storage_cost") == pytest.approx(storage)
    assert last(s, "contango") == pytest.approx(0.5)
    assert last(s, "floating_storage_margin") == pytest.approx(0.5 - storage)
    assert r.snapshot.column == "floating_storage_margin"
    assert "no economic floating storage" in r.snapshot.implication


def test_houston_param_fallback_and_snapshot_choice() -> None:
    series = {k: const(v) for k, v in INPUTS.items() if k != "houston_diff"}
    r = SPEC.compute(series, CrudeFlowsParams(snapshot_metric="wti_europe_arb"))
    assert last(r.frames["arb_europe"], "wti_europe_arb") == pytest.approx(80 - (75 + 1.0 + 5.0))
    assert any("parameter value 1" in w for w in r.warnings)
    assert r.snapshot.headline == "WTI→Europe arb" and "shut" in r.snapshot.implication
