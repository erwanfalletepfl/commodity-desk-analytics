"""Single plotly template + palette for every chart (validated reference palette, light mode).

Categorical slots are assigned in fixed order, never cycled; status colours are reserved for
regime shading and always paired with a text label. One y-axis per chart (never dual-axis).
"""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

TEMPLATE_NAME = "cdesk"

SERIES = (
    "#2a78d6",  # 1 blue
    "#eb6834",  # 2 orange
    "#1baf7a",  # 3 aqua
    "#eda100",  # 4 yellow
    "#e87ba4",  # 5 magenta
    "#008300",  # 6 green
    "#4a3aa7",  # 7 violet
    "#e34948",  # 8 red
)
STATUS_GOOD = "#0ca30c"
STATUS_CRITICAL = "#d03b3b"
STATUS_WARNING = "#fab219"

SURFACE = "#fcfcfb"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRID = "#e1e0d9"
BASELINE = "#c3c2b7"

# Diverging blue <-> red with a neutral gray midpoint (for % of full carry and similar).
DIVERGING = [
    [0.0, "#e34948"],
    [0.25, "#f0a5a2"],
    [0.5, "#f0efec"],
    [0.75, "#86b6ef"],
    [1.0, "#1c5cab"],
]
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'


def _template() -> go.layout.Template:
    axis = {
        "gridcolor": GRID,
        "linecolor": BASELINE,
        "zerolinecolor": BASELINE,
        "tickfont": {"color": INK_MUTED},
        "title": {"font": {"color": INK_SECONDARY}},
    }
    return go.layout.Template(
        layout={
            "colorway": list(SERIES),
            "font": {"family": FONT, "color": INK_PRIMARY, "size": 13},
            "paper_bgcolor": SURFACE,
            "plot_bgcolor": SURFACE,
            "xaxis": axis,
            "yaxis": axis,
            "hovermode": "x unified",
            "legend": {"orientation": "h", "y": -0.18, "font": {"color": INK_SECONDARY}},
            "margin": {"l": 60, "r": 20, "t": 50, "b": 40},
            "title": {"font": {"size": 15, "color": INK_PRIMARY}},
        },
        data={"scatter": [go.Scatter(line={"width": 2})]},
    )


def register() -> str:
    """Register the template and make it the default. Returns its name."""
    pio.templates[TEMPLATE_NAME] = _template()
    pio.templates.default = TEMPLATE_NAME
    return TEMPLATE_NAME
