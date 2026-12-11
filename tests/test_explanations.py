"""Every chart is explained: pages draw charts only through chart_block; insights are computed."""

from __future__ import annotations

import importlib
import inspect
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from cdesk.data.catalog import DEFAULT_DATA_DIR, load_catalog
from cdesk.projects.base import ProjectSpec
from cdesk.projects.inputs import resolve_inputs
from cdesk.projects.params_io import load_params
from cdesk.projects.registry import discover
from cdesk.projects.toolkit import ordinal
from cdesk.ui import mechanism as mc
from cdesk.ui.components import z_vs_pct

REG = discover()
PROJECTS = Path(__file__).resolve().parents[1] / "src" / "cdesk" / "projects"
HAS_DATA = any(DEFAULT_DATA_DIR.glob("*.csv"))
BARE_CHART = re.compile(r"\b(ui\.show|st\.plotly_chart)\(")


@pytest.mark.parametrize("spec", REG.specs, ids=lambda s: s.id)
def test_pages_only_draw_explained_charts(spec: ProjectSpec) -> None:
    src = (PROJECTS / spec.id / "page.py").read_text(encoding="utf-8")
    assert not BARE_CHART.findall(src), (
        "draw charts with ui.chart_block so they carry their explanation"
    )
    assert "chart_block(" in src


@pytest.mark.parametrize(
    ("z", "pct", "phrase"),
    [
        (-0.4, 5.0, "regime is unusual"),
        (2.5, 50.0, "fresh move"),
        (-2.5, 3.0, "still building"),
        (0.3, 50.0, "usual range"),
        (None, 50.0, "not enough"),
    ],
)
def test_z_vs_percentile_reading(z: float | None, pct: float, phrase: str) -> None:
    assert phrase in z_vs_pct(z, pct)


def test_insight_helpers() -> None:
    idx = pd.bdate_range("2020-01-01", periods=400)
    s = pd.Series(np.r_[np.ones(300), -np.ones(100)], index=idx)
    assert "on 2021-07-13" in mc.level(s, "USD", "X") and "since 2020" in mc.level(s, "USD", "X")
    assert "negative for 100 consecutive" in mc.sign_history(s, "positive", "negative")
    assert "positive 75 %" in mc.sign_history(s, "positive", "negative")
    assert mc.change(s, 365, "USD").startswith("down 2.00 USD")
    assert mc.change(s.iloc[:5], 365, "USD") == ""
    assert mc.share(0.4) == "<1 %" and mc.share(99.6) == ">99 %" and mc.share(50) == "50 %"
    assert mc.level(pd.Series(dtype=float), "USD", "X") == "No data for X."
    assert ordinal(0.29) == "1st" and ordinal(0) == "0th" and ordinal(100) == "100th"
    got = mc.latest(pd.DataFrame({"a": [1.0, np.nan]}, index=idx[:2]), "a")
    assert got is not None and got[0] == idx[0] and got[1]["a"] == 1.0


def _builders(pid: str) -> list[tuple[str, object]]:
    mod = importlib.import_module(f"cdesk.projects.{pid}.charts")
    return [
        (n, f)
        for n, f in inspect.getmembers(mod, inspect.isfunction)
        if f.__module__ == mod.__name__ and not n.startswith("_")
    ]


@pytest.mark.data
@pytest.mark.skipif(not HAS_DATA, reason="no CSVs")
@pytest.mark.parametrize("spec", REG.specs, ids=lambda s: s.id)
def test_mechanism_charts_on_real_data(spec: ProjectSpec) -> None:
    params = load_params(spec.id, spec.params_model)
    res = spec.compute(dict(resolve_inputs(spec.series, load_catalog()).series), params)
    builders = _builders(spec.id)
    assert builders, "each project has mechanism charts"
    for name, fn in builders:
        n_args = len(inspect.signature(fn).parameters)  # type: ignore[arg-type]
        args = [res, params, getattr(params, "snapshot_pair", None)][:n_args]
        out = fn(*args)  # type: ignore[operator]
        assert isinstance(out, mc.ChartInsight) and out.insight, f"{spec.id}.{name}"


SCRIPT = """
from cdesk.ui import data_access as da, theme
from cdesk.ui.page_template import render_project_page
theme.register()
render_project_page(da.registry().get({pid!r}))
"""


@pytest.mark.data
@pytest.mark.skipif(not HAS_DATA, reason="no CSVs")
@pytest.mark.parametrize("pid", [s.id for s in REG.specs])
def test_every_rendered_chart_is_explained(pid: str) -> None:
    at = AppTest.from_string(SCRIPT.format(pid=pid), default_timeout=300).run()
    assert not at.exception and not at.error
    md = [m.value for m in at.markdown]
    charts = len(at.get("plotly_chart"))
    assert sum("**Explanation.**" in m for m in md) >= charts, "a chart without its explanation"
    assert sum("**Insight.**" in m for m in md) + len(at.info) >= charts - 1
    assert any("How the KPI row is computed" in m for m in md)
    assert not any("Methodology" in e.label for e in at.expander)
