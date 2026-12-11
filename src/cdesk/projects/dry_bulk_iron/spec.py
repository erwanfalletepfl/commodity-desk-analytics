"""SPEC for dry_bulk_iron."""

from __future__ import annotations

from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.dry_bulk_iron.compute import compute
from cdesk.projects.dry_bulk_iron.page import render
from cdesk.projects.dry_bulk_iron.params import DryBulkIronParams

R = SeriesReq
SERIES = (
    R("ore", "SCO1 Comdty"),
    R("c3", "CPC3BOM SSYF Index"),
    R("c5", "C5 FFA USD/MT M0 Index", required=False),
    R("cape_5tc", "C5TCM1 GFII Index", required=False),
)

SPEC = ProjectSpec(
    id="dry_bulk_iron",
    title="Iron ore freight: Brazil vs Australia",
    group="Metals & Freight",
    order=70,
    icon="⛏️",
    thesis="How much extra it costs to ship Brazilian ore to China than Australian ore, and how much of the delivered ore price is freight.",
    series=SERIES,
    params_model=DryBulkIronParams,
    compute=compute,
    render=render,
)
