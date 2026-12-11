"""Project parameters: field helper, YAML defaults, assumptions table (pure, no Streamlit).

Every field carries `json_schema_extra` = {unit, assumption, source, fallback_for}:
- assumption=True  -> ⚠ badge + row in the assumptions table (CLAUDE.md §6).
- fallback_for=<ticker> -> the parameter is only used where that series has no print.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, Field

from cdesk.data.catalog import PROJECT_ROOT
from cdesk.data.errors import DataSchemaError

PARAMS_DIR = PROJECT_ROOT / "config" / "params"
M = TypeVar("M", bound=BaseModel)


def param(
    default: Any,
    *,
    unit: str,
    description: str,
    assumption: bool = False,
    source: str = "",
    fallback_for: str | None = None,
    ge: float | None = None,
    le: float | None = None,
) -> Any:
    """Pydantic Field with the metadata the sidebar form and assumptions table need."""
    extra: dict[str, Any] = {"unit": unit, "assumption": assumption, "source": source}
    if fallback_for:
        extra["fallback_for"] = fallback_for
    return Field(default, ge=ge, le=le, description=description, json_schema_extra=extra)


def field_extra(model: type[BaseModel], name: str) -> dict[str, Any]:
    """The json_schema_extra dict of a field ({} if none)."""
    extra = model.model_fields[name].json_schema_extra
    return dict(extra) if isinstance(extra, dict) else {}


def load_params(project_id: str, model: type[M], params_dir: Path = PARAMS_DIR) -> M:
    """Model defaults overridden by config/params/<id>.yaml. Raises `DataSchemaError`."""
    path = params_dir / f"{project_id}.yaml"
    raw: Any = {}
    if path.exists():
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            raise DataSchemaError(f"cannot parse {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise DataSchemaError(f"{path} must be a mapping of parameter -> value")
    try:
        return model.model_validate(raw)
    except ValueError as exc:
        raise DataSchemaError(f"invalid parameters in {path}: {exc}") from exc


def assumptions_rows(params: BaseModel) -> list[dict[str, Any]]:
    """Rows for the assumptions table: every assumption=True field with value/unit/source."""
    model = type(params)
    rows = []
    for name, info in model.model_fields.items():
        extra = field_extra(model, name)
        if not extra.get("assumption"):
            continue
        rows.append(
            {
                "parameter": name,
                "value": str(getattr(params, name)),
                "unit": extra.get("unit", ""),
                "used": (
                    f"only where `{extra['fallback_for']}` has no print"
                    if extra.get("fallback_for")
                    else "always"
                ),
                "source": extra.get("source", ""),
                "description": info.description or "",
            }
        )
    return rows
