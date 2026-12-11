"""Scaffold a new project plugin: `uv run python scripts/new_project.py <id> [--title ...]`.

Creates src/cdesk/projects/<id>/{__init__,spec,params,compute,page}.py,
config/params/<id>.yaml and tests/projects/test_<id>.py. The page appears in the app
automatically (registry auto-discovery); edit SERIES, the params model and compute().
"""

from __future__ import annotations

import argparse
import logging
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
logger = logging.getLogger("new_project")

FILES: dict[str, str] = {
    "src/cdesk/projects/{id}/__init__.py": '''"""{title}."""

from cdesk.projects.{id}.spec import SPEC

__all__ = ["SPEC"]
''',
    "src/cdesk/projects/{id}/params.py": '''"""Parameters for {id} (defaults in config/params/{id}.yaml)."""

from __future__ import annotations

from pydantic import BaseModel

from cdesk.projects.params_io import param


class {cls}Params(BaseModel):
    """All inputs that are not in the data. Mark guesses with assumption=True."""

    scale: float = param(1.0, unit="×", description="Example parameter")
''',
    "src/cdesk/projects/{id}/compute.py": '''"""{id} compute (pure: no Streamlit). Each formula is explained next to its chart in page.py."""

from __future__ import annotations

import pandas as pd
from pydantic import BaseModel

from cdesk.projects.base import ProjectResult
from cdesk.projects.{id}.params import {cls}Params
from cdesk.projects.toolkit import Workbench, kpi, ordinal, snapshot


def compute(series: dict[str, pd.Series], params: BaseModel) -> ProjectResult:
    """Replace with the project's calculations."""
    assert isinstance(params, {cls}Params)
    wb = Workbench(series)
    f = wb.frame("spread", "a", "b")
    f["spread"] = (f["a"] - f["b"]) * params.scale
    frames = {{"main": f}}
    snap = snapshot("Spread", frames, "main", "spread", "USD", lambda v, p: f"Spread is {{v:.2f}} ({{ordinal(p)}} percentile).")
    return wb.result(frames, [kpi("Spread", f["spread"], "USD")], snap, "spread")
''',
    "src/cdesk/projects/{id}/charts.py": '''"""{id} mechanism charts (no Streamlit): one figure + one data-driven insight each."""

from __future__ import annotations

from cdesk.projects.base import ProjectResult
from cdesk.ui import mechanism as mc
from cdesk.ui.mechanism import ChartInsight


def spread_build(r: ProjectResult) -> ChartInsight:
    """Latest spread built up from its legs. Insights are computed, never asserted."""
    row = mc.latest(r.frames["main"], "a", "b", "spread")
    if row is None:
        return ChartInsight(None, "no data")
    when, x = row
    fig = mc.waterfall(f"Spread built up ({{when.date()}})", "USD", [("a", x["a"], "absolute"), ("− b", -x["b"], "relative"), ("= spread", x["spread"], "total")])
    return ChartInsight(fig, f"The spread is {{x['spread']:+.2f}} USD.")
''',
    "src/cdesk/projects/{id}/page.py": '''"""{id} tabs: every chart goes through ui.chart_block with its explanation."""

from __future__ import annotations

import streamlit as st
from pydantic import BaseModel

from cdesk.projects.base import ProjectResult
from cdesk.projects.{id} import charts
from cdesk.ui import components as ui
from cdesk.ui import mechanism as mc


def render(result: ProjectResult, params: BaseModel) -> None:
    """Project-specific tabs."""
    (tab,) = st.tabs(["Spread"])
    with tab:
        f = result.frames["main"]
        ui.chart_block(
            "{id}-1",
            ui.ts_chart(f, ["spread"], title="Spread", y_title="USD", zero_line=True),
            title="Spread",
            context="Who trades this and what decision it informs.",
            explanation="Why the formula is built this way, from first principles: units, sign convention, no-arbitrage logic.",
            formulas=["spread = (a − b) × scale"],
            insight=f"{{mc.level(f['spread'], 'USD', 'The spread')}}.",
        )
        b = charts.spread_build(result)
        ui.chart_block("{id}-2", b.figure, title="Spread built up", context="Which leg drives it today?", explanation="Start from a and subtract b.", insight=b.insight)
''',
    "src/cdesk/projects/{id}/spec.py": '''"""SPEC for {id}."""

from __future__ import annotations

from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.{id}.compute import compute
from cdesk.projects.{id}.page import render
from cdesk.projects.{id}.params import {cls}Params

SERIES = (
    SeriesReq("a", "CO1 Comdty"),  # replace with exact tickers.json keys
    SeriesReq("b", "CL1 Comdty", fallbacks=("CL1 COMB Comdty",)),
)

SPEC = ProjectSpec(
    id="{id}",
    title="{title}",
    group="{group}",
    order={order},
    icon="📈",
    thesis="One line: the question this page answers for a head of trading.",
    series=SERIES,
    params_model={cls}Params,
    compute=compute,
    render=render,
)
''',
    "config/params/{id}.yaml": """# Defaults for {id} (validated by {cls}Params). ⚠ = assumption.
scale: 1.0
""",
    "tests/projects/test_{id}.py": '''"""{id}: synthetic constant inputs -> hand-computed outputs."""

from __future__ import annotations

import pytest

from cdesk.projects.{id} import SPEC
from cdesk.projects.{id}.params import {cls}Params
from tests.projects.helpers import const


def test_spread() -> None:
    res = SPEC.compute({{"a": const(10.0), "b": const(4.0)}}, {cls}Params())
    assert res.frames["main"]["spread"].iloc[-1] == pytest.approx(6.0)
''',
}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("id", help="snake_case project id")
    ap.add_argument("--title", default=None)
    ap.add_argument("--group", default="Other")
    ap.add_argument("--order", type=int, default=100)
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", a.id):
        raise SystemExit("id must be snake_case")
    if (ROOT / "src/cdesk/projects" / a.id).exists():
        raise SystemExit(f"project {a.id!r} already exists")
    ctx = {
        "id": a.id,
        "title": a.title or a.id.replace("_", " ").capitalize(),
        "group": a.group,
        "order": a.order,
        "cls": "".join(w.capitalize() for w in a.id.split("_")),
    }
    created = []
    for rel, tpl in FILES.items():
        path = ROOT / rel.format(**ctx)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(tpl.format(**ctx), encoding="utf-8")
        created.append(str(path))
        logger.info("created %s", path.relative_to(ROOT))
    ruff = shutil.which("ruff")
    if ruff:  # import order depends on the project id: let ruff settle it
        py = [c for c in created if c.endswith(".py")]
        subprocess.run([ruff, "check", "--fix", "-q", *py], check=False)
        subprocess.run([ruff, "format", "-q", *py], check=False)
    logger.info("done: run `uv run pytest && uv run ruff check && uv run mypy`, then start the app")


if __name__ == "__main__":
    main()
