"""Navigation entries for the metals section.

The metals monitors are standalone Streamlit scripts (one per file in `pages/`). The app shell
registers them with `st.navigation`; cross-page links go through `PAGES` so they resolve to the
same `st.Page` objects.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

PAGES_DIR = Path(__file__).resolve().parent / "pages"

# key -> (file, title, icon, url_path). Keys keep the original page numbering used in the
# methodology notes ("pages 1/2/4" refer to copper, lithium and zinc).
ENTRIES: dict[str, tuple[str, str, str, str]] = {
    "1_Copper_East_West": ("copper_east_west.py", "Copper East-West arb", "🟠", "copper-east-west"),
    "2_Lithium_Conversion_Margin": ("lithium_conversion.py", "Lithium conversion margin", "🔋", "lithium-conversion"),
    "3_Aluminium_Premia": ("aluminium_premia.py", "Aluminium premia & carry", "⚪", "aluminium-premia"),
    "4_Zinc_Smelter_Margin": ("zinc_smelter.py", "Zinc smelter margin", "🏭", "zinc-smelter"),
    "5_Freight_Overlay": ("freight_overlay.py", "Metals freight overlay", "⚓", "metals-freight"),
}

THESES: dict[str, str] = {
    "1_Copper_East_West": "SHFE-LME import arb, Yangshan premium lead-lag vs SHFE destocking, US scrap-discount tightness check.",
    "2_Lithium_Conversion_Margin": "Spodumene-to-carbonate Chinese converter margin through the 2023-25 crash, with a curtailment-risk signal.",
    "3_Aluminium_Premia": "Rotterdam / US Midwest premia vs a carry fair value, and the 2009-14 warehouse cash-and-carry trade.",
    "4_Zinc_Smelter_Margin": "Concentrate TC into a China custom-smelter margin cycle, trader vs smelter P&L, acid-credit sensitivity.",
    "5_Freight_Overlay": "Baltic vessel-class indices as a freight regime signal and a scaler on the freight legs of the metals pages.",
}

PAGES: dict[str, Any] = {}


def build_pages() -> list[Any]:
    """Create (once per run) the `st.Page` objects of the metals section."""
    PAGES.clear()
    for key, (file, title, icon, url) in ENTRIES.items():
        PAGES[key] = st.Page(PAGES_DIR / file, title=title, icon=icon, url_path=url)
    return list(PAGES.values())
