"""carry_monitor compute (pure). Each formula is explained next to its chart in page.py."""

from __future__ import annotations

import pandas as pd
from pydantic import BaseModel

from cdesk.core.curves import ContractCalendar, full_carry, load_calendars, tenor_months
from cdesk.core.rates import usd_3m_rate
from cdesk.core.stats import pct_rank
from cdesk.core.units import MONTHS_PER_YEAR, PCT
from cdesk.projects.base import Kpi, ProjectResult
from cdesk.projects.carry_monitor.params import CarryMonitorParams, CarryPair
from cdesk.projects.toolkit import Workbench, kpi, ordinal, snapshot

RATE_SERIES = {
    "rate_libor3m": "US0003M Index",
    "rate_tsfr3m": "TSFR3M Index",
    "rate_klibor3m": "KLIB3M",
    "rate_estr": "ESTRON Index",
}
PCT_UNIT = "% of full carry"


def regime(pct: float, p: CarryMonitorParams) -> str:
    """Label for a % of full carry value."""
    if pd.isna(pct):
        return "n/a"
    if pct >= p.pays_to_store_pct:
        return "pays to store"
    if pct <= p.inverted_pct:
        return "inverted / sell prompt"
    return "partial carry"


def _rates(wb: Workbench) -> None:
    if wb.has("rate_libor3m", "rate_tsfr3m"):
        wb.series["rate_usd_3m"] = usd_3m_rate(wb.series["rate_libor3m"], wb.series["rate_tsfr3m"])[
            "rate_pct"
        ]


def _rate(wb: Workbench, pair: CarryPair, index: pd.Index, p: CarryMonitorParams) -> pd.Series:
    if pair.financing == "myr_klibor":
        return wb.with_fallback(
            f"{pair.name} MYR rate", index, "rate_klibor3m", p.myr_rate_fallback_pct
        )[0]
    if pair.financing == "eur_estr":
        return wb.with_fallback(
            f"{pair.name} EUR rate", index, "rate_estr", p.eur_rate_fallback_pct
        )[0]
    return wb.attach(index, "rate_usd_3m")


def _pair(
    wb: Workbench, pair: CarryPair, cal: ContractCalendar, p: CarryMonitorParams
) -> pd.DataFrame:
    f = wb.frame(pair.name, pair.near, pair.far)
    if f.empty:
        return f
    out = pd.DataFrame(index=f.index)
    out["near"], out["far"] = f[pair.near], f[pair.far]
    out["months"] = tenor_months(pd.DatetimeIndex(f.index), cal, pair.n_near, pair.n_far)
    out["rate_pct"] = _rate(wb, pair, f.index, p) + p.financing_spread_pct
    out = out.dropna(subset=["rate_pct"])
    out["spread"] = out["far"] - out["near"]
    out["full_carry"] = full_carry(
        out["near"], pair.storage_per_month, out["rate_pct"], out["months"]
    )
    out["pct_full_carry"] = out["spread"] / out["full_carry"] * PCT
    out["implied_yield_pct"] = (
        (out["far"] / out["near"] - 1) * MONTHS_PER_YEAR / out["months"] * PCT
    )
    wb.record(pair.name, out, (pair.near, pair.far))
    return out


def summary(frames: dict[str, pd.DataFrame], p: CarryMonitorParams) -> pd.DataFrame:
    """One row per pair: latest % of full carry, percentile, regime, spread, months."""
    rows = []
    for pair in p.pairs:
        f = frames.get(f"pair:{pair.name}")
        if f is None or f.empty:
            rows.append({"pair": pair.name, "regime": "no data"})
            continue
        last = f.iloc[-1]
        v = float(last["pct_full_carry"])
        rows.append(
            {
                "pair": pair.name,
                "as of": f.index[-1].date(),
                "% full carry": round(v, 1),
                "percentile": round(pct_rank(f["pct_full_carry"]), 0),
                "regime": regime(v, p),
                "spread": round(float(last["spread"]), 3),
                "unit": pair.unit,
                "months": int(last["months"]),
                "implied yield % p.a.": round(float(last["implied_yield_pct"]), 2),
            }
        )
    return pd.DataFrame(rows)


def compute(series: dict[str, pd.Series], params: BaseModel) -> ProjectResult:
    """% of full carry for every configured pair."""
    assert isinstance(params, CarryMonitorParams)
    p = params
    wb = Workbench(series)
    _rates(wb)
    cals = load_calendars()
    frames: dict[str, pd.DataFrame] = {}
    warnings: list[str] = []
    for pair in p.pairs:
        if pair.calendar not in cals:
            warnings.append(f"{pair.name}: unknown calendar {pair.calendar!r}")
            continue
        frames[f"pair:{pair.name}"] = _pair(wb, pair, cals[pair.calendar], p)
    key = f"pair:{p.snapshot_pair}"

    def text(v: float, pct: float) -> str:
        return f"{p.snapshot_pair} is at {v:.0f} % of full carry ({ordinal(pct)} percentile): {regime(v, p)}."

    snap = snapshot(
        f"{p.snapshot_pair}: % of full carry", frames, key, "pct_full_carry", PCT_UNIT, text
    )
    kpis: list[Kpi | None] = [
        kpi(pair.name, frames[f"pair:{pair.name}"]["pct_full_carry"], PCT_UNIT)
        for pair in p.pairs[:5]
        if f"pair:{pair.name}" in frames and not frames[f"pair:{pair.name}"].empty
    ]
    warnings.append(
        "Storage costs per pair are ⚠ placeholders in native units: confirm them with the desk before quoting % of full carry."
    )
    return wb.result(frames, kpis, snap, p.snapshot_pair, warnings)
