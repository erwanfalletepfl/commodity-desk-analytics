"""Acceptance: every page renders headlessly on the real data without errors (Streamlit AppTest)."""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from cdesk.data.catalog import DEFAULT_DATA_DIR
from cdesk.projects.registry import discover

pytestmark = [
    pytest.mark.data,
    pytest.mark.skipif(
        not any(DEFAULT_DATA_DIR.glob("*.csv")), reason="no CSVs in standardized_data/"
    ),
]
TIMEOUT = 300

PROJECT_SCRIPT = """
from cdesk.ui import data_access as da, theme
from cdesk.ui.page_template import render_project_page
theme.register()
render_project_page(da.registry().get({pid!r}))
"""


@pytest.mark.parametrize("pid", [s.id for s in discover().specs])
def test_project_page_renders(pid: str) -> None:
    at = AppTest.from_string(PROJECT_SCRIPT.format(pid=pid), default_timeout=TIMEOUT).run()
    assert not at.exception, at.exception
    assert not at.error, [e.value for e in at.error]  # error cards are st.error
    assert at.title[0].value.endswith(discover().get(pid).title)
    labels = [b.label for b in at.get("download_button")]
    assert any(".md" in lab for lab in labels) and any(
        ("png" in lab) or ("html" in lab) for lab in labels
    )
    assert any("Assumptions" in e.label for e in at.expander)
    assert not any(
        "Methodology" in e.label for e in at.expander
    )  # explanations live next to charts


@pytest.mark.parametrize("fn", ["home", "data_coverage"])
def test_builtin_pages_render(fn: str) -> None:
    script = (
        "from cdesk.ui import theme\n"
        f"from cdesk.ui.builtin_pages import {fn}\n"
        f"theme.register()\n{fn}()\n"
    )
    at = AppTest.from_string(script, default_timeout=TIMEOUT).run()
    assert not at.exception, at.exception
    assert not at.error, [e.value for e in at.error]


def test_main_navigation_runs() -> None:
    at = AppTest.from_file("../app/main.py", default_timeout=TIMEOUT).run()
    assert not at.exception, at.exception
