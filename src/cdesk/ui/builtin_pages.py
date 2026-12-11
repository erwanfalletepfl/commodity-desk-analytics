"""Home (card grid) and Data Coverage pages."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import BaseModel

from cdesk.branding import APP_HEADLINE, AUTHOR, TAGLINE
from cdesk.data.coverage import ticker_coverage
from cdesk.data.errors import CdeskDataError
from cdesk.data.loader import load_series
from cdesk.metals import nav as metals_nav
from cdesk.projects.base import ProjectSpec
from cdesk.projects.registry import validate_tickers
from cdesk.projects.toolkit import ordinal
from cdesk.ui import components as ui
from cdesk.ui import data_access as da

CARDS_PER_ROW = 3


def home() -> None:
    """Card grid: title, thesis, latest snapshot (default parameters)."""
    st.title(APP_HEADLINE)
    st.markdown(f"**{AUTHOR}** · {TAGLINE}")
    reg = da.registry()
    n_pages = len(reg.specs) + len(metals_nav.ENTRIES)
    st.caption(
        f"{n_pages} desk monitors. Energy, ags and cross-commodity cards show a live snapshot "
        "computed with each page's default parameters; open a page to change them."
    )
    st.subheader("Energy, ags & cross-commodity")
    for pid, err in reg.errors.items():
        st.error(f"Project `{pid}` failed to load: {err}")
    for i in range(0, len(reg.specs), CARDS_PER_ROW):
        for col, spec in zip(
            st.columns(CARDS_PER_ROW), reg.specs[i : i + CARDS_PER_ROW], strict=False
        ):
            with col, st.container(border=True):
                st.markdown(f"**{spec.icon} {spec.title}**")
                st.caption(f"{spec.group} · {spec.thesis}")
                _card_snapshot(spec)
    _metals_cards()


def _metals_cards() -> None:
    """Cards for the metals monitors (standalone pages, no precomputed snapshot)."""
    st.subheader("Base & battery metals")
    keys = list(metals_nav.ENTRIES)
    for i in range(0, len(keys), CARDS_PER_ROW):
        for col, key in zip(st.columns(CARDS_PER_ROW), keys[i : i + CARDS_PER_ROW], strict=False):
            _file, title, icon, _url = metals_nav.ENTRIES[key]
            with col, st.container(border=True):
                st.markdown(f"**{icon} {title}**")
                st.caption(metals_nav.THESES[key])
                page = metals_nav.PAGES.get(key)
                if page is not None:
                    st.page_link(page, label="Open the monitor", icon="➡️")


def _card_snapshot(spec: ProjectSpec) -> None:
    try:
        params = da.default_params(spec)
        assert isinstance(params, BaseModel)
        res = da.result(spec, params.model_dump_json())
    except CdeskDataError as exc:
        st.warning(f"Data error: {exc}")
        return
    except Exception as exc:
        st.warning(f"Unavailable: {type(exc).__name__}: {exc}")
        return
    snap = res.snapshot
    pct = f" · {ordinal(snap.pct_rank)} pct" if snap.pct_rank is not None else ""
    st.metric(
        snap.headline,
        f"{ui.fmt(snap.value)} {snap.unit}",
        f"as of {ui.d(snap.as_of)}{pct}",
        delta_color="off",
    )
    st.write(snap.implication)


@st.cache_data(show_spinner="Scanning the catalog…")
def _coverage_table(_key: tuple[float, float]) -> pd.DataFrame:
    cat = da.catalog()
    dmax = da.dataset_max()
    rows = []
    for t in cat.tickers():
        try:
            s = load_series(t, cat)
        except CdeskDataError as exc:
            rows.append({"ticker": t, "status": f"ERROR {exc}"})
            continue
        if s.empty:
            rows.append({"ticker": t, "status": "EMPTY"})
            continue
        c = ticker_coverage(s, dmax, s.attrs["load_stats"]["rows_raw"])
        rows.append(
            {
                "ticker": t,
                "unit": cat.get(t).unit.value,
                "kind": cat.get(t).kind.value,
                "first": c.first.date(),
                "last": c.last.date(),
                "rows": c.rows,
                "median gap (d)": c.median_gap_days,
                "dropped %": round(c.pct_nan, 1),
                "bdays behind": c.bdays_behind,
                "status": "STALE" if c.stale else "ok",
                "override": "yes" if t in cat.overrides else "",
            }
        )
    return pd.DataFrame(rows)


def data_coverage() -> None:
    """Per-ticker coverage, overrides, per-project ticker validation."""
    st.title("Data coverage")
    cat = da.catalog()
    st.caption(
        f"{len(cat)} tickers · dataset max date {ui.d(da.dataset_max())} · stale = > 10 business days behind it"
    )
    df = _coverage_table(da.catalog_key())
    only_stale = st.toggle("Show stale / problem tickers only")
    st.dataframe(df[df["status"] != "ok"] if only_stale else df, hide_index=True, width="stretch")
    st.subheader("Data overrides (config/data_overrides.yaml)")
    ov = [
        {
            "ticker": o.ticker,
            "valid_from": o.valid_from,
            "valid_to": o.valid_to,
            "excluded dates": ", ".join(str(x.date()) for x in o.exclude_dates),
            "keeps ≤0": o.allow_nonpositive,
            "reason": o.reason,
        }
        for o in cat.overrides.values()
    ]
    st.dataframe(pd.DataFrame(ov), hide_index=True, width="stretch")
    st.subheader("Project inputs missing from the catalog")
    bad = validate_tickers(da.registry().specs, cat)
    st.write(bad or "None: every project input exists in tickers.json.")
