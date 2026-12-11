"""Parameters for dry_bulk_iron (defaults in config/params/dry_bulk_iron.yaml)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from cdesk.projects.params_io import param


class DryBulkIronParams(BaseModel):
    """Display choices only: this page uses no assumption parameters."""

    snapshot_metric: Literal["c3_c5_spread", "freight_share_c3", "fob_brazil_equiv"] = param(
        "c3_c5_spread", unit="", description="Metric shown on the snapshot card"
    )
