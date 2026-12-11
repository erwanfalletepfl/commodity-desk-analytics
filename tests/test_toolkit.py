"""Workbench, KPI/snapshot helpers, inputs resolution and params IO."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pydantic import BaseModel

from cdesk.data.catalog import Catalog
from cdesk.data.errors import DataSchemaError, MissingTickerError
from cdesk.projects.base import SeriesReq
from cdesk.projects.inputs import apply_asia_lag, resolve_inputs
from cdesk.projects.params_io import assumptions_rows, load_params, param
from cdesk.projects.toolkit import Workbench, kpi, ordinal, sign_text, snapshot
from tests.conftest import WriteCsv

D = pd.bdate_range("2024-01-01", periods=40)


def test_frame_windows_fills_and_lag_warning() -> None:
    a = pd.Series(1.0, index=D)
    b = pd.Series(2.0, index=D[:20])  # stops early
    wb = Workbench({"a": a, "b": b})
    f = wb.frame("ab", "a", "b")
    assert len(f) == 20 and wb.windows["ab"] == (D[0], D[19])
    assert any("ab: ends" in w and "`b`" in w for w in wb.warnings)
    empty = wb.frame("ac", "a", "c")
    assert empty.empty and any("missing input(s) ['c']" in w for w in wb.warnings)
    assert wb.has("a") and not wb.has("c") and wb.missing("a", "c") == ["c"]


def test_attach_fallback_panel_record() -> None:
    a = pd.Series(1.0, index=D)
    b = pd.Series(5.0, index=D[10:20])
    wb = Workbench({"a": a, "b": b})
    att = wb.attach(D, "b")
    assert att.iloc[:10].isna().all() and att.iloc[10:20].eq(5).all() and att.iloc[20:].isna().all()
    filled, n = wb.with_fallback("x", D, "b", 9.0)
    assert n == 30 and filled.iloc[0] == 9 and filled.iloc[15] == 5
    assert wb.attach(D, "zzz").isna().all()
    panel = wb.panel("p", "a", "b", "zzz")
    assert list(panel.columns) == ["a", "b"] and len(panel) == 40
    assert wb.panel("none", "zzz").empty
    wb.record("r", panel.iloc[5:8])
    assert wb.windows["r"] == (D[5], D[7])
    wb.record("r", panel.iloc[0:0])
    assert "r" not in wb.windows


def test_kpi_snapshot_result() -> None:
    s = pd.Series(np.arange(1.0, 41.0), index=D)
    k = kpi("x", s, "USD")
    assert k is not None and k.value == 40 and k.pct_rank == 100 and k.as_of == D[-1]
    assert kpi("x", pd.Series(dtype=float), "USD") is None
    frames = {"f": s.to_frame("x")}
    snap = snapshot("H", frames, "f", "x", "USD", lambda v, p: f"{v:.0f}/{ordinal(p)}")
    assert snap.implication == "40/100th" and snap.as_of == D[-1]
    missing = snapshot("H", frames, "f", "nope", "USD", lambda v, p: "")
    assert np.isnan(missing.value) and missing.pct_rank is None
    wb = Workbench({"a": s})
    wb.frame("calc", "a")
    res = wb.result(frames, [k, None], snap, "calc", ["w1", "w1"])
    assert res.window == (D[0], D[-1]) and res.kpis == [k] and res.warnings == ["w1"]
    assert (
        ordinal(1) == "1st"
        and ordinal(2) == "2nd"
        and ordinal(3) == "3rd"
        and ordinal(11) == "11th"
    )
    assert sign_text(1, "p", "n") == "p" and sign_text(-1, "p", "n") == "n"


def test_resolve_inputs_and_asia_lag(
    make_catalog: Callable[[dict[str, str]], Catalog], write_csv: WriteCsv
) -> None:
    cat = make_catalog({"A Comdty": "USD/MT", "B Comdty": "USD/MT"})
    write_csv("A Comdty", [(str(d.date()), "1") for d in D[:5]])
    reqs = [SeriesReq("a", "A Comdty"), SeriesReq("b", "B Comdty", required=False)]
    res = resolve_inputs(reqs, cat)
    assert list(res.series) == ["a"] and "b" in res.missing_optional
    with pytest.raises(MissingTickerError):
        resolve_inputs([SeriesReq("b", "B Comdty")], cat)
    assert apply_asia_lag(res, cat, 0) is res
    unchanged = apply_asia_lag(res, cat, 1)  # description "A Comdty" is not an Asian exchange
    assert unchanged.series["a"].index[0] == D[0]


class _P(BaseModel):
    x: float = param(
        1.0, unit="USD", description="d", assumption=True, source="s", fallback_for="T"
    )
    y: int = param(2, unit="d", description="e")


def test_params_io(tmp_path: Path) -> None:
    (tmp_path / "p.yaml").write_text("x: 3.5\n", encoding="utf-8")
    p = load_params("p", _P, tmp_path)
    assert p.x == 3.5 and p.y == 2
    assert load_params("missing", _P, tmp_path).x == 1.0
    rows = assumptions_rows(p)
    assert len(rows) == 1 and rows[0]["used"] == "only where `T` has no print"
    (tmp_path / "bad.yaml").write_text("x: [\n", encoding="utf-8")
    with pytest.raises(DataSchemaError):
        load_params("bad", _P, tmp_path)
    (tmp_path / "lst.yaml").write_text("- 1\n", encoding="utf-8")
    with pytest.raises(DataSchemaError):
        load_params("lst", _P, tmp_path)
    (tmp_path / "inv.yaml").write_text("y: notanint\n", encoding="utf-8")
    with pytest.raises(DataSchemaError):
        load_params("inv", _P, tmp_path)
