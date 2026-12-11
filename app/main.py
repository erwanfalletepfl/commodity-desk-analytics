"""Commodity Desk Analytics by Erwan Fallet. Entry point: `uv run streamlit run app/main.py`.

Navigation is built from the project registry; the shell never imports a project by name.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from pathlib import Path

# Make `src/` importable when the package is not installed (e.g. Streamlit Community Cloud).
_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import streamlit as st  # noqa: E402

from cdesk.branding import APP_TITLE, sidebar_signature  # noqa: E402
from cdesk.metals.nav import build_pages as metals_pages  # noqa: E402
from cdesk.projects.base import ProjectSpec  # noqa: E402
from cdesk.ui import data_access as da  # noqa: E402
from cdesk.ui import theme  # noqa: E402
from cdesk.ui.builtin_pages import data_coverage, home  # noqa: E402
from cdesk.ui.page_template import render_project_page  # noqa: E402

METALS_GROUP = "Metals & Freight"

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")


def _page_fn(spec: ProjectSpec) -> Callable[[], None]:
    def page() -> None:
        render_project_page(spec)

    page.__name__ = f"page_{spec.id}"
    return page


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon="📈", layout="wide")
    theme.register()
    reg = da.registry()
    pages: dict[str, list[st.Page]] = {
        "Overview": [
            st.Page(home, title="Home", icon="🏠", url_path="home", default=True),
            st.Page(data_coverage, title="Data coverage", icon="🗂️", url_path="coverage"),
        ]
    }
    for group, specs in reg.groups().items():
        pages[group] = [
            st.Page(_page_fn(s), title=s.title, icon=s.icon, url_path=s.id) for s in specs
        ]
    pages.setdefault(METALS_GROUP, []).extend(metals_pages())
    sidebar_signature()
    st.navigation(pages).run()


main()
