"""carry_monitor: synthetic constant inputs -> hand-computed outputs."""

from __future__ import annotations

import pytest

from cdesk.projects.carry_monitor import SPEC
from cdesk.projects.carry_monitor.compute import regime, summary
from cdesk.projects.carry_monitor.params import CarryMonitorParams, CarryPair
from tests.projects.helpers import const, last

CORN = CarryPair(
    name="Corn",
    near="C 1 COMB Comdty",
    far="C 2 COMB Comdty",
    calendar="corn",
    unit="USc/bu",
    storage_per_month=5.0,
)
PALM = CarryPair(
    name="Palm",
    near="KO1 Comdty",
    far="KO2 Comdty",
    calendar="palm",
    unit="MYR/t",
    storage_per_month=15.0,
    financing="myr_klibor",
)
SERIES = {
    "C 1 COMB Comdty": const(400.0),
    "C 2 COMB Comdty": const(420.0),
    "KO1 Comdty": const(4000.0),
    "KO2 Comdty": const(4100.0),
    "rate_libor3m": const(5.5),
    "rate_tsfr3m": const(5.0),
}


def test_full_carry_corn_and_palm() -> None:
    p = CarryMonitorParams(snapshot_pair="Corn", pairs=[CORN, PALM])
    r = SPEC.compute(SERIES, p)
    f = r.frames["pair:Corn"]
    # March-2024 dates: H->K or K->N, both 2 months apart
    assert last(f, "months") == 2
    rate = 5.0 + 0.26161
    fc = 5 * 2 + 400 * rate / 100 * 2 / 12
    assert last(f, "full_carry") == pytest.approx(fc)
    assert last(f, "pct_full_carry") == pytest.approx(20 / fc * 100)
    assert last(f, "implied_yield_pct") == pytest.approx((420 / 400 - 1) * 12 / 2 * 100)
    palm = r.frames["pair:Palm"]  # no KLIBOR series -> 3 % fallback, 1 month apart
    assert last(palm, "full_carry") == pytest.approx(15 + 4000 * 0.03 / 12)
    assert any("MYR rate: parameter value 3" in w for w in r.warnings)
    table = summary(r.frames, p)
    assert table.loc[0, "regime"] == "pays to store" and table.loc[1, "pair"] == "Palm"


def test_regimes_and_missing_pair() -> None:
    p = CarryMonitorParams(snapshot_pair="Corn")
    assert regime(90, p) == "pays to store"
    assert regime(0, p) == "inverted / sell prompt"
    assert regime(40, p) == "partial carry"
    assert regime(float("nan"), p) == "n/a"
    bad = CarryPair(name="Ghost", near="X", far="Y", calendar="corn", unit="", storage_per_month=0)
    cal = CarryPair(name="Cal", near="X", far="Y", calendar="nope", unit="", storage_per_month=0)
    r = SPEC.compute(SERIES, CarryMonitorParams(snapshot_pair="Ghost", pairs=[bad, cal]))
    assert r.frames["pair:Ghost"].empty and any("unknown calendar" in w for w in r.warnings)
    assert summary(r.frames, CarryMonitorParams(pairs=[bad])).loc[0, "regime"] == "no data"


def test_spec_series_follow_yaml_pairs() -> None:
    aliases = {r.alias for r in SPEC.series}
    assert {"CO1 Comdty", "CO6 Comdty", "KLIB3M"} & aliases == {"CO1 Comdty", "CO6 Comdty"}
    assert {"rate_klibor3m", "rate_estr", "rate_tsfr3m"} <= aliases
    assert {r.alias for r in SPEC.series if r.required} == {"CO1 Comdty", "CO6 Comdty"}
