"""Generic sidebar form built from a pydantic params model (field metadata drives the widgets)."""

from __future__ import annotations

import enum
import typing
from typing import Any, TypeVar

import pandas as pd
import streamlit as st
from pydantic import BaseModel, ValidationError

from cdesk.projects.params_io import field_extra

M = TypeVar("M", bound=BaseModel)


def _bounds(info: Any) -> tuple[float | None, float | None]:
    lo = hi = None
    for m in info.metadata:
        lo = getattr(m, "ge", lo)
        hi = getattr(m, "le", hi)
    return lo, hi


def _label(model: type[BaseModel], name: str) -> str:
    extra = field_extra(model, name)
    badge = "⚠ " if extra.get("assumption") else ""
    unit = f" [{extra['unit']}]" if extra.get("unit") else ""
    return f"{badge}{name}{unit}"


def _help(model: type[BaseModel], name: str) -> str:
    extra = field_extra(model, name)
    info = model.model_fields[name]
    parts = [info.description or ""]
    if extra.get("fallback_for"):
        parts.append(f"Used only where `{extra['fallback_for']}` has no print.")
    if extra.get("source"):
        parts.append(f"Source: {extra['source']}")
    if extra.get("assumption"):
        parts.append("ASSUMPTION: not in the data.")
    return "  \n".join(p for p in parts if p)


def _widget(model: type[BaseModel], name: str, value: Any, key: str) -> Any:  # noqa: PLR0911 (one return per field type)
    info = model.model_fields[name]
    ann = info.annotation
    label, help_ = _label(model, name), _help(model, name)
    origin = typing.get_origin(ann)
    if ann is bool:
        return st.checkbox(label, value=value, key=key, help=help_)
    if origin is typing.Literal:
        opts = list(typing.get_args(ann))
        return st.selectbox(label, opts, index=opts.index(value), key=key, help=help_)
    if isinstance(ann, type) and issubclass(ann, enum.Enum):
        opts = list(ann)
        return st.selectbox(label, opts, index=opts.index(value), key=key, help=help_)
    if ann in (int, float):
        lo, hi = _bounds(info)
        cast = int if ann is int else float
        return st.number_input(
            label,
            value=cast(value),
            min_value=None if lo is None else cast(lo),
            max_value=None if hi is None else cast(hi),
            key=key,
            help=help_,
        )
    if origin is list:
        return _list_editor(label, value, key, help_)
    if origin is dict:  # structured config (e.g. flat rates): edited in its YAML, shown read-only
        st.markdown(f"**{label}**", help=help_)
        st.json(value or {}, expanded=False)
        return value
    return st.text_input(label, value=str(value), key=key, help=help_)


def _list_editor(label: str, value: list[Any], key: str, help_: str) -> list[dict[str, Any]]:
    st.markdown(f"**{label}**", help=help_)
    rows = [v.model_dump() if isinstance(v, BaseModel) else v for v in value]
    edited = st.data_editor(pd.DataFrame(rows), num_rows="dynamic", key=key, width="stretch")
    return [
        {k: v for k, v in r.items() if not (isinstance(v, float) and pd.isna(v))}
        for r in edited.to_dict("records")
    ]


def render_params(project_id: str, defaults: M) -> M:
    """Sidebar form. Returns validated params; on invalid input shows an error and uses defaults."""
    model = type(defaults)
    st.sidebar.header("Parameters")
    st.sidebar.caption("⚠ = assumption (not in the data)")
    if st.sidebar.button("Reset to defaults", key=f"{project_id}.__reset"):
        for name in model.model_fields:
            st.session_state.pop(f"{project_id}.{name}", None)
    values: dict[str, Any] = {}
    with st.sidebar:
        for name in model.model_fields:
            values[name] = _widget(model, name, getattr(defaults, name), f"{project_id}.{name}")
    try:
        return model.model_validate(values)
    except ValidationError as exc:
        st.sidebar.error(f"Invalid parameters, defaults used:\n\n{exc}")
        return defaults
