"""Auto-discovery of project plugins (`cdesk.projects.<id>` subpackages exposing `SPEC`)."""

from __future__ import annotations

import importlib
import logging
import pkgutil
from dataclasses import dataclass, field
from types import ModuleType

from cdesk.data.catalog import Catalog
from cdesk.projects.base import ProjectSpec

logger = logging.getLogger(__name__)


@dataclass
class Registry:
    """Discovered specs (sorted by group order, then order) and per-package load errors."""

    specs: list[ProjectSpec] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)

    def get(self, project_id: str) -> ProjectSpec:
        """Spec by id (KeyError if absent)."""
        for s in self.specs:
            if s.id == project_id:
                return s
        raise KeyError(project_id)

    def groups(self) -> dict[str, list[ProjectSpec]]:
        """Specs grouped by `group`; groups ordered by their smallest `order`."""
        out: dict[str, list[ProjectSpec]] = {}
        for s in self.specs:
            out.setdefault(s.group, []).append(s)
        return dict(sorted(out.items(), key=lambda kv: min(s.order for s in kv[1])))


def _package() -> ModuleType:
    return importlib.import_module("cdesk.projects")


def discover(package: ModuleType | None = None) -> Registry:
    """Import every subpackage and collect its `SPEC`. Import errors are captured, not raised."""
    pkg = package or _package()
    reg = Registry()
    for info in pkgutil.iter_modules(pkg.__path__):
        if not info.ispkg:
            continue
        name = f"{pkg.__name__}.{info.name}"
        try:
            spec = importlib.import_module(name).SPEC
        except Exception as exc:  # a broken plugin must not take the app down
            logger.exception("project %s failed to load", name)
            reg.errors[info.name] = f"{type(exc).__name__}: {exc}"
            continue
        if not isinstance(spec, ProjectSpec):
            reg.errors[info.name] = "SPEC is not a ProjectSpec"
            continue
        reg.specs.append(spec)
    _check_unique(reg)
    reg.specs.sort(key=lambda s: (s.order, s.id))
    return reg


def _check_unique(reg: Registry) -> None:
    seen: dict[str, int] = {}
    for s in reg.specs:
        seen[s.id] = seen.get(s.id, 0) + 1
    dupes = sorted(i for i, n in seen.items() if n > 1)
    if dupes:
        raise ValueError(f"duplicate project ids: {dupes}")


def validate_tickers(specs: list[ProjectSpec], catalog: Catalog) -> dict[str, list[str]]:
    """Per project id, the tickers (primary or fallback) missing from tickers.json."""
    out: dict[str, list[str]] = {}
    for s in specs:
        missing = [c for r in s.series for c in r.candidates if c not in catalog]
        if missing:
            out[s.id] = missing
    return out
