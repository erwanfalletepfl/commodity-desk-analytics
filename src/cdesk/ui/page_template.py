"""Standard project page (CLAUDE.md §7). Every failure is caught per page."""

from __future__ import annotations

import logging

import streamlit as st
from pydantic import BaseModel

from cdesk.data.errors import CdeskDataError
from cdesk.projects.base import ProjectSpec
from cdesk.ui import components as ui
from cdesk.ui import data_access as da
from cdesk.ui.params_form import render_params

logger = logging.getLogger(__name__)


def render_project_page(spec: ProjectSpec) -> None:
    """Title, status bar, snapshot, KPIs, explained project tabs, assumptions."""
    st.title(f"{spec.icon} {spec.title}")
    st.caption(spec.thesis)
    try:
        defaults = da.default_params(spec)
        assert isinstance(defaults, BaseModel)
        params = render_params(spec.id, defaults)
        inputs = da.inputs(spec)
        result = da.result(spec, params.model_dump_json())
        cov, stale = da.coverage(spec, inputs)
    except CdeskDataError as exc:
        ui.error_card("Data error: this page cannot be computed", exc)
        return
    except Exception as exc:
        logger.exception("unexpected error on %s", spec.id)
        ui.error_card("Unexpected error while computing this page", exc)
        return
    ui.data_status(spec, inputs, cov, result, stale)
    ui.snapshot_card(spec, result)
    ui.kpi_row(result.kpis)
    ui.kpi_explainer(result.kpis)
    try:
        spec.render(result, params)
    except Exception as exc:
        logger.exception("render failed on %s", spec.id)
        ui.error_card("A chart on this page failed to render", exc)
    with st.expander("Assumptions (⚠ parameters not in the data)"):
        ui.assumptions_table(params)
