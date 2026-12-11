"""Phase 0 coverage report -> reports/coverage.md.

Per ticker: first/last date, rows, inferred frequency, % dropped, stale flag.
Per project (CLAUDE.md §8): resolved inputs (latest-print rule), effective window,
binding series, per-calculation windows. Plus the data-risk checks of CLAUDE.md §4.

Usage: uv run python scripts/coverage_report.py
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping

import pandas as pd

from cdesk.data.catalog import PROJECT_ROOT, Catalog, SeriesKind, load_catalog
from cdesk.data.coverage import (
    LONG_GAP_DAYS,
    STALE_BDAYS,
    TickerCoverage,
    bdays_between,
    largest_level_shifts,
    long_gaps,
    magnitude_breaks,
    project_coverage,
    ticker_coverage,
)
from cdesk.data.errors import CdeskDataError
from cdesk.data.loader import load_resolved, load_series
from cdesk.projects.base import ProjectSpec, SeriesReq
from cdesk.projects.inputs import resolve_inputs
from cdesk.projects.params_io import load_params
from cdesk.projects.registry import Registry, discover

VLSFO = "GX Very Low Sulphur Fuel Oil Bunker Singapore (SGSIN) Singapore 1800 Prompt"

logger = logging.getLogger("coverage_report")
REPORT = PROJECT_ROOT / "reports" / "coverage.md"
Series = dict[str, pd.Series]


def d(ts: pd.Timestamp | None) -> str:
    """Date as ISO string ('—' if None)."""
    return "—" if ts is None else str(pd.Timestamp(ts).date())


def load_all(catalog: Catalog) -> tuple[Series, dict[str, str]]:
    """Load every catalog ticker. Failures/empties are returned, not raised (report)."""
    out: Series = {}
    failed: dict[str, str] = {}
    for t in catalog.tickers():
        try:
            s = load_series(t, catalog)
        except CdeskDataError as exc:
            failed[t] = f"{type(exc).__name__}: {exc}"
            continue
        if s.empty:
            st = s.attrs["load_stats"]
            failed[t] = (
                f"EMPTY after cleaning ({st['rows_raw']} rows: {st['nan_dropped']} NaN, "
                f"{st['nonpositive_dropped']} ≤0)"
            )
        else:
            out[t] = s
    return out, failed


# ---------------------------------------------------------------- per ticker
def ticker_section(
    catalog: Catalog, data: Series, failed: Mapping[str, str], dmax: pd.Timestamp
) -> list[str]:
    lines = [
        "## 1. Per-ticker coverage",
        "",
        f"Dataset max date: **{d(dmax)}**. Stale = last print > {STALE_BDAYS} business "
        "days behind it. `dropped` = NaN + duplicate dates + impossible ≤0 prices.",
        "",
        "| ticker | unit | kind | first | last | rows | med gap (d) | dropped % | "
        "dup | ≤0 dropped | bdays behind | stale |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for t, s in data.items():
        st = s.attrs["load_stats"]
        cov: TickerCoverage = ticker_coverage(s, dmax, st["rows_raw"])
        nonpos = f"{st['nonpositive_dropped']} {', '.join(st['nonpositive_examples'])}"
        lines.append(
            f"| {t} | {catalog.get(t).unit.value} | {catalog.get(t).kind.value} | {d(cov.first)} "
            f"| {d(cov.last)} | {cov.rows} | {cov.median_gap_days:g} | {cov.pct_nan:.1f} "
            f"| {st['duplicates_dropped']} | {nonpos if st['nonpositive_dropped'] else 0} "
            f"| {cov.bdays_behind} | {'⚠ STALE' if cov.stale else ''} |"
        )
    lines += ["", "**Unloadable / empty catalog tickers:**", ""]
    lines += [f"- `{t}`: {why}" for t, why in failed.items()] or ["- none"]
    return lines


# ---------------------------------------------------------------- resolution
def resolve(req: SeriesReq, catalog: Catalog) -> pd.Series | None:
    try:
        return load_resolved(req.candidates, catalog)
    except CdeskDataError as exc:
        logger.error("%s: %s", req.alias, exc)
        return None


def resolution_section(
    reqs: Mapping[str, tuple[SeriesReq, ...]], data: Series, catalog: Catalog
) -> list[str]:
    lines = [
        "",
        "## 2. Duplicate / fallback resolution (LATEST-PRINT rule)",
        "",
        "Candidates = spec primary + fallbacks + catalog twins (COMB/BGN/REGN) that are "
        "identical on overlap. Base = latest last print; missing dates back-filled only "
        "from identical candidates. Only inputs with >1 candidate are listed.",
        "",
        "| spec candidates | all candidates: last print | chosen base | spliced sources |",
        "|---|---|---|---|",
    ]
    seen: set[tuple[str, ...]] = set()
    for req in (r for rs in reqs.values() for r in rs):
        if req.candidates in seen:
            continue
        seen.add(req.candidates)
        res = resolve(req, catalog)
        if res is None or len(res.attrs["candidates"]) < 2:
            continue
        lasts = ", ".join(f"{c}: {d(data[c].index.max())}" for c in res.attrs["candidates"])
        lines.append(
            f"| {' → '.join(req.candidates)} | {lasts} | **{res.attrs['ticker']}**"
            f"{' ⚠ PROXY (not identical)' if res.attrs['proxy'] else ''} "
            f"| {' + '.join(res.attrs['sources'])} |"
        )
    return lines


# ---------------------------------------------------------------- projects
def project_block(spec: ProjectSpec, catalog: Catalog) -> list[str]:
    """Inputs, required window and per-calculation windows (from compute with defaults)."""
    resolved: dict[str, pd.Series | None] = {r.alias: resolve(r, catalog) for r in spec.series}
    cov = project_coverage(resolved, spec.required_aliases)
    lines = [
        "",
        f"### {spec.id} — {spec.title}",
        "",
        f"- Effective window (required inputs): **{d(cov.start)} → {d(cov.end)}** "
        f"({cov.years:.1f}y); binding start: `{cov.binding_start}`, binding end: "
        f"`{cov.binding_end}`",
    ]
    if cov.missing_required:
        lines.append(f"- ⚠ missing required: {cov.missing_required}")
    lines += [
        "",
        "| alias | req | resolved ticker | sources | first | last |",
        "|---|---|---|---|---|---|",
    ]
    for r in spec.series:
        s = resolved[r.alias]
        if s is None:
            lines.append(f"| {r.alias} | {'yes' if r.required else 'opt'} | **MISSING** | | | |")
            continue
        lines.append(
            f"| {r.alias} | {'yes' if r.required else 'opt'} | {s.attrs['ticker']} "
            f"| {' + '.join(s.attrs['sources'])} | {d(s.index.min())} | {d(s.index.max())} |"
        )
    return lines + calc_lines(spec, catalog)


def calc_lines(spec: ProjectSpec, catalog: Catalog) -> list[str]:
    """Per-calculation windows from the project's own compute() (default parameters)."""
    try:
        inputs = resolve_inputs(spec.series, catalog)
        res = spec.compute(dict(inputs.series), load_params(spec.id, spec.params_model))
    except CdeskDataError as exc:
        return ["", f"- compute failed: `{exc}`"]
    lines = ["", "| calculation | start | end | years |", "|---|---|---|---|"]
    for name, (a, b) in res.calc_windows.items():
        lines.append(f"| {name} | {d(a)} | {d(b)} | {(b - a).days / 365.25:.1f} |")
    return lines + [f"- ⚠ {w}" for w in res.warnings if "ends" in w or "not computed" in w]


def project_section(reg: Registry, catalog: Catalog) -> list[str]:
    lines = [
        "",
        "## 3. Per-project effective windows",
        "",
        "Window = intersection of required inputs after resolution; it **ends at the latest "
        "date on which all inputs have a print**. Each calculation is aligned on its own inputs "
        "(ffill ≤ 3 business days inside each series' range), so its window is listed "
        "separately.",
    ]
    for spec in reg.specs:
        lines += project_block(spec, catalog)
    for pid, err in reg.errors.items():
        lines += ["", f"### {pid}", "", f"- ⚠ failed to load: `{err}`"]
    return lines


# ---------------------------------------------------------------- data risks
def vlsfo_section(s: pd.Series, brent: pd.Series) -> list[str]:
    ratio = (s / brent).dropna()
    yearly = s.groupby(s.index.year).agg(["count", "mean", "min", "max"])
    yearly["ratio"] = ratio.groupby(ratio.index.year).mean()
    lines = [
        "",
        "### 4.1 VLSFO anomaly check (risk #2)",
        "",
        f"- rows {len(s)}, {d(s.index.min())} → {d(s.index.max())}, median gap "
        f"{s.index.to_series().diff().dt.days.median():g} d ⇒ **daily**, "
        f"~{len(s) / 252:.1f} trading years. Not monthly, no duplicate dates.",
        "- VLSFO (0.5 %S) only became a traded bunker grade in late 2019 (IMO 2020), so a "
        "daily history back to 2009 must be a back-filled / proxy series.",
        "- `USD/t ÷ Brent USD/bbl` is a grade fingerprint (HSFO ≈ 5.5–6.5, 0.5 % "
        "VLSFO ≈ 7–8, gasoil ≈ 8.5–9.5). A flat ratio across 2019 means the proxy is "
        "low-sulphur-like; a step means a series switch.",
        "",
        "| year | rows | mean | min | max | mean VLSFO/Brent |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {y} | {int(r['count'])} | {r['mean']:.1f} | {r['min']:.1f} | {r['max']:.1f} "
        f"| {r['ratio']:.2f} |"
        for y, r in yearly.iterrows()
    ]
    lines += [
        "",
        "Largest day-on-day moves overall, and inside the IMO-2020 transition (2019-07 → 2020-01):",
        "",
        "| date | prev → value | abs % move |",
        "|---|---|---|",
    ]
    trans = s[(s.index >= "2019-07-01") & (s.index <= "2020-01-31")]
    for dt, pct in pd.concat([largest_level_shifts(s, 5), largest_level_shifts(trans, 3)]).items():
        i = s.index.get_loc(dt)
        lines.append(f"| {d(dt)} | {s.iloc[i - 1]:g} → {s.iloc[i]:g} | {pct:.1f} |")
    return lines


def p8_section(s: pd.Series) -> list[str]:
    big = s[s > 1000]
    zero = s[s <= 0]
    lines = ["", "### 4.2 P8 Santos→Qingdao FFA", ""]
    if len(big):
        lines.append(
            f"- **Unit break:** {len(big)} prints between {d(big.index.min())} and "
            f"{d(big.index.max())} range {big.min():,.0f}–{big.max():,.0f}: that is "
            "USD/day (time-charter), not USD/MT. USD/MT prints start "
            f"{d(s[(s < 1000) & (s > 0)].index.min())}."
        )
    if len(zero):
        lines.append(f"- **Zero prints** (kept, FFA kind): {', '.join(d(x) for x in zero.index)}")
    for when, days in long_gaps(s):
        lines.append(f"- **Hole:** {days} days ending {d(when)}")
    return lines


def breaks_section(data: Series) -> list[str]:
    lines = [
        "",
        "### 4.3 Magnitude breaks (|day-on-day ratio| > 10×: unit/scale change suspects)",
        "",
        "| ticker | n breaks | first examples |",
        "|---|---|---|",
    ]
    for t, s in data.items():
        if s.attrs["kind"] is SeriesKind.RATE:
            continue  # near-zero rates produce meaningless ratios
        br = magnitude_breaks(s)
        if len(br):
            ex = ", ".join(f"{d(i)} ({s.loc[:i].iloc[-2]:g}→{s.loc[i]:g})" for i in br.index[:4])
            lines.append(f"| {t} | {len(br)} | {ex} |")
    return lines


def gaps_section(data: Series, used: Iterable[str]) -> list[str]:
    lines = [
        "",
        f"### 4.4 History holes > {LONG_GAP_DAYS} calendar days (tickers used by projects)",
        "",
        "| ticker | gaps (resume date: days) |",
        "|---|---|",
    ]
    for t in sorted(set(used) & set(data)):
        g = long_gaps(data[t])
        if g:
            lines.append(f"| {t} | {', '.join(f'{d(x)}: {n}' for x, n in g[:6])} |")
    return lines


def misc_section(data: Series, dmax: pd.Timestamp) -> list[str]:
    lib = data.get("US0003M Index")
    lines = ["", "### 4.5 Other known risks", ""]
    if lib is not None:
        lines.append(
            f"- **US0003M** last print {d(lib.index.max())} "
            "(splice to TSFR3M+0.26161 at 2023-06-30 per §5)."
        )
    lines += [
        "- **Generic roll discontinuities** (risk #3): all `…1/…2` series; no returns/CCF on "
        "flat prices without roll handling. Roll dates will come from contract_calendars.yaml.",
        "- **Single contracts** (risk #4, unused v1): "
        + ", ".join(t for t in data if "Sep26" in t or "Aug26" in t),
        "- **Duplicate indices** (risk #5, unused v1): BDI/BDIY, BDTI/BIDY, BCTI/BITY.",
    ]
    stale = [t for t, s in data.items() if bdays_between(s.index.max(), dmax) > STALE_BDAYS]
    lines.append(f"- **Stale tickers** ({len(stale)}): " + ", ".join(stale))
    return lines


def render(catalog: Catalog) -> str:
    data, failed = load_all(catalog)
    dmax = max(s.index.max() for s in data.values())
    reg = discover()
    reqs = {spec.id: spec.series for spec in reg.specs}
    used = {c for rs in reqs.values() for r in rs for c in r.candidates}
    lines = [
        "# Coverage report (Phase 0)",
        "",
        "Generated by `scripts/coverage_report.py` from `config/tickers.json` + "
        "`standardized_data/`. Nothing here is silently fixed: anomalies are reported "
        "for a decision.",
        "",
    ]
    lines += ticker_section(catalog, data, failed, dmax)
    lines += resolution_section(reqs, data, catalog)
    lines += project_section(reg, catalog)
    lines += ["", "## 4. Data-quality checks"]
    lines += vlsfo_section(data[VLSFO], data["CO1 Comdty"])
    lines += p8_section(data["P8 FFA 66kt Santos to Qingdao M0"])
    lines += breaks_section(data) + gaps_section(data, used)
    lines += misc_section(data, dmax)
    return "\n".join(lines) + "\n"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(render(load_catalog()), encoding="utf-8")
    logger.info("wrote %s", REPORT)


if __name__ == "__main__":
    main()
