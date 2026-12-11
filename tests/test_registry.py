"""Registry discovery + plugin contract checks for every project (no CSV needed)."""

from __future__ import annotations

import types

import pytest
from pydantic import BaseModel

from cdesk.data.catalog import load_catalog
from cdesk.projects.base import ProjectSpec
from cdesk.projects.params_io import PARAMS_DIR, assumptions_rows, field_extra, load_params
from cdesk.projects.registry import Registry, _check_unique, discover, validate_tickers

REG = discover()
EXPECTED = {
    "carry_monitor",
    "crude_flows",
    "oilseed_crush",
    "vegoil_energy",
    "products_arb",
    "gas_power",
    "softs_processing",
    "dry_bulk_iron",
}


def test_discovery() -> None:
    assert REG.errors == {}
    assert {s.id for s in REG.specs} == EXPECTED
    assert [s.order for s in REG.specs] == sorted(s.order for s in REG.specs)
    groups = list(REG.groups())
    assert groups[0] == "Cross-commodity"  # carry_monitor has the smallest order
    assert REG.get("crude_flows").group == "Oil"
    with pytest.raises(KeyError):
        REG.get("nope")


def test_every_series_ticker_exists_in_catalog() -> None:
    assert validate_tickers(REG.specs, load_catalog()) == {}


@pytest.mark.parametrize("spec", REG.specs, ids=lambda s: s.id)
def test_spec_contract(spec: ProjectSpec) -> None:
    aliases = [r.alias for r in spec.series]
    assert len(aliases) == len(set(aliases)), "aliases must be unique"
    assert spec.required_aliases, "at least one required input"
    assert (PARAMS_DIR / f"{spec.id}.yaml").exists()
    params = load_params(spec.id, spec.params_model)
    assert isinstance(params, BaseModel)
    for row in assumptions_rows(params):
        assert row["source"], f"{spec.id}.{row['parameter']}: assumption without a source"
    for name in spec.params_model.model_fields:
        assert "unit" in field_extra(spec.params_model, name), f"{spec.id}.{name}: no unit"


def test_broken_plugin_is_captured(tmp_path: object) -> None:
    pkg = types.ModuleType("fakepkg")
    pkg.__path__ = []  # type: ignore[attr-defined]
    assert discover(pkg).specs == []
    reg = Registry(specs=[REG.specs[0], REG.specs[0]])
    with pytest.raises(ValueError, match="duplicate"):
        _check_unique(reg)
