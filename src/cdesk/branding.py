"""Author and app identity, shown in the page title, the home page and the sidebar."""

from __future__ import annotations

import streamlit as st

AUTHOR = "Erwan Fallet"
APP_TITLE = "Commodity Desk Analytics · Erwan Fallet"
APP_HEADLINE = "Commodity Desk Analytics"
TAGLINE = (
    "Physical-trading analytics across oil, gas & power, ags, softs, metals and freight: "
    "arbs, processing margins, carry, premia and freight regimes, built on Bloomberg data."
)


def sidebar_signature() -> None:
    """Author line at the bottom of the sidebar, on every page."""
    with st.sidebar:
        st.caption(f"Built by **{AUTHOR}**")
