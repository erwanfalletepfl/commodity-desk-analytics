"""dry_bulk_iron: synthetic constant inputs -> hand-computed outputs."""

from __future__ import annotations

import pytest

from cdesk.projects.dry_bulk_iron import SPEC
from cdesk.projects.dry_bulk_iron.params import DryBulkIronParams
from tests.projects.helpers import const, last


def test_freight_spread_and_shares() -> None:
    r = SPEC.compute(
        {"ore": const(100.0), "c3": const(25.0), "c5": const(10.0)}, DryBulkIronParams()
    )
    assert last(r.frames["spread"], "c3_c5_spread") == pytest.approx(15.0)
    assert last(r.frames["spread"], "c3_c5_ratio") == pytest.approx(2.5)
    s = r.frames["shares"]
    assert last(s, "freight_share_c3") == pytest.approx(25.0)
    assert last(s, "freight_share_c5") == pytest.approx(10.0)
    assert last(s, "fob_brazil_equiv") == pytest.approx(75.0)
    assert last(s, "fob_aus_equiv") == pytest.approx(90.0)
    assert "15.00 USD/t more freight" in r.snapshot.implication
    assert r.frames["capesize"].empty
