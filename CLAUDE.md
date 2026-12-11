# CLAUDE.md — Physical Commodity Desk Analytics (Streamlit)

## 0. Mission
Multi-page Streamlit app of physical-trading analyses. It is used to produce outreach material for heads of trading.
Maintainability is the #1 requirement. New pages will be plugged in later, so they must drop in with zero edits to the app shell.

Run: `uv run streamlit run app/main.py`. Gate: `uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest`.

## 1. Non-negotiables
- **Data source of truth is `config/tickers.json`.** Never reference a ticker not in it. Never fabricate data. Missing inputs are *parameters* (flagged ASSUMPTION in the UI), never invented series OR AT LEAST FLAG IT AND MAYBE I CAN FETCH THEM ON A BLOOMBERG TERMINAL. Keep `docs/bloomberg_repull.md` up to date with everything that should be fetched.
- **Data corrections are explicit.** The only way to correct data is `config/data_overrides.yaml` (per ticker, with a mandatory `reason`). Every applied override is shown on each page that uses the ticker. Nothing is fixed silently.
- **Compute is pure.** `compute()` functions take pandas objects and a params model and return a `ProjectResult`. There are no Streamlit imports in `core/`, `data/`, or `projects/*/compute.py`.
- **Units are explicit.** Every series carries its unit. Every conversion goes through `core/units.py` (or `core/fx.py` for currencies) and has a docstring formula and a unit test. There are no magic numbers in project code; constants live in `core/units.py` or in params.
- **One plugin contract.** Every project is a subpackage exposing `SPEC: ProjectSpec` and is auto-discovered. The app shell never imports a project by name.
- **Fail loudly.** An unexpected CSV schema, a missing required ticker, or a unit mismatch raises a typed exception. The UI catches it per page and shows an error card; the app never crashes globally.
- **Honest outputs.** Always display the effective data window (intersection of required series), stale-series warnings, and the list of assumptions used. Do not claim statistical significance beyond what is computed.
- **Tooling:**
  - Python 3.11+, `uv`.
  - `ruff` (lint + format; never on `*.md`), `mypy --strict` on `core/` and `data/`, `pytest`, `pre-commit`.
  - Libraries: streamlit ≥ 1.40 (use `st.navigation`/`st.Page`, no `pages/` folder), pandas ≥ 2.2, plotly, pydantic v2, pyyaml.
- **Gating:** each phase (§10) ends with ruff, mypy, and pytest green. Do not start the next phase otherwise.
- **Timestamp and data matching** different time series have different last print date and maybe sometimes different frequencies. There are also for some tickers some duplicates ALWAYS TAKE THE ONE WITH THE LASTEST PRINT. BE SURE TO MATCH CORRECTLY TIME SERIES WITH DIFF LAST PRINT DATE (take the lastest time where data is avaialble for all involved time series in a given calculation)
  - Implemented by `data/loader.load_resolved` (latest-print resolution, §4) and `projects/toolkit.Workbench` (each calculation is aligned on its own inputs and ends on the last date all of them have a print; a calculation ending > 10 business days before the freshest input is flagged).

## 2. Repo layout
```
COMMODITY-DESK/
├── CLAUDE.md
├── pyproject.toml
├── config/
│   ├── tickers.json                 # catalog (144 tickers); edited only on user request
│   ├── data_overrides.yaml          # per-ticker corrections with a reason (§4)
│   ├── app.yaml                     # global settings (asia_lag_days)
│   ├── params/<project_id>.yaml     # default params per project (validated by pydantic)
│   ├── worldscale_flat_rates.yaml   # USER INPUT: {year: {TC2: usd_t, TC14: usd_t}}; currently empty
│   └── contract_calendars.yaml      # listed months + approx expiry rule per commodity
├── data/                            # raw Bloomberg Excel pulls from the user
├── standardized_data/               # CSVs named per tickers.json `csv_file`
├── reports/                         # generated: coverage.md, schema.md
├── docs/bloomberg_repull.md         # what to fetch next time on the terminal
├── src/cdesk/
│   ├── data/
│   │   ├── catalog.py      # TickerMeta, Unit enum, SeriesKind, twins, proxy units, overrides
│   │   ├── loader.py       # load_series, load_resolved (latest-print rule)
│   │   ├── overrides.py    # parse/apply config/data_overrides.yaml
│   │   ├── align.py        # align(...) -> AlignResult(frame, fill_counts)
│   │   ├── coverage.py     # per-ticker & per-project coverage + quality detectors
│   │   └── errors.py       # CdeskDataError > DataSchemaError, MissingTickerError, UnitError
│   ├── core/
│   │   ├── units.py        # constants + pure conversion fns
│   │   ├── fx.py           # to_usd / from_usd driven by the FX series' quote unit
│   │   ├── rates.py        # usd_3m_rate(): LIBOR→Term SOFR splice
│   │   ├── freight.py      # worldscale_to_usd_t, vlcc_tce
│   │   ├── curves.py       # contract calendars, tenor_months, roll_dates, full_carry
│   │   └── stats.py        # pct_rank, rolling_z, regime_runs, sustained, ccf_with_bands
│   ├── projects/
│   │   ├── base.py         # SeriesReq, ProjectSpec, ProjectResult, Kpi, Snapshot
│   │   ├── registry.py     # auto-discovery via pkgutil; unique ids; import errors captured
│   │   ├── inputs.py       # resolve a spec's series; Asian-close lag
│   │   ├── params_io.py    # param() field helper, YAML defaults, assumptions table rows
│   │   ├── toolkit.py      # Workbench (per-calc alignment), kpi(), snapshot()
│   │   ├── carry_monitor/      {__init__.py, spec.py, compute.py, params.py, page.py, charts.py}
│   │   ├── crude_flows/        …
│   │   ├── oilseed_crush/      …
│   │   ├── vegoil_energy/      …
│   │   ├── products_arb/       …
│   │   ├── gas_power/          …
│   │   ├── softs_processing/   …
│   │   └── dry_bulk_iron/      …
│   └── ui/
│       ├── components.py   # snapshot_card, kpi_row, ts_chart, regime_shading, data_status, assumptions_table
│       ├── params_form.py  # auto sidebar form from pydantic model (Field metadata)
│       ├── data_access.py  # the only Streamlit-cached access to data (keys include file mtimes)
│       ├── page_template.py# render_project_page(spec) — standard layout (§7)
│       ├── mechanism.py    # ChartInsight, mechanism-chart builders (waterfall, bars, lines) + insight helpers
│       ├── builtin_pages.py# Home (card grid) + Data Coverage
│       └── theme.py        # single plotly template + validated palette
├── app/
│   └── main.py             # st.navigation built from the registry
├── scripts/
│   ├── inspect_schema.py   # -> reports/schema.md
│   ├── coverage_report.py  # -> reports/coverage.md (reads the registry)
│   └── new_project.py      # scaffold a project (§9)
└── tests/
    ├── test_catalog.py, test_loader.py, test_overrides.py, test_align.py, test_coverage.py
    ├── test_units.py, test_core_misc.py, test_rates.py, test_curves.py
    ├── test_registry.py    # discovery + every SeriesReq ticker exists + params/assumption metadata
    ├── test_toolkit.py
    ├── test_explanations.py# every chart drawn via chart_block; insights computed; rendered pages fully explained
    ├── projects/test_<project_id>.py   # synthetic constant inputs → hand-computed outputs
    ├── test_data_smoke.py  # @pytest.mark.data: real CSVs load, every project computes
    └── test_app_pages.py   # @pytest.mark.data: every page renders (Streamlit AppTest)
```

## 3. Plugin contract (`projects/base.py`)
```python
@dataclass(frozen=True)
class SeriesReq:
    alias: str                      # name used inside compute()
    ticker: str                     # exact key in tickers.json
    required: bool = True
    fallbacks: tuple[str, ...] = () # extra candidates for the latest-print rule (§4)

@dataclass(frozen=True)
class Kpi:
    label: str; value: float; unit: str
    pct_rank: float | None          # vs the calculation's full window, 0–100
    z: float | None; as_of: pd.Timestamp

@dataclass(frozen=True)
class Snapshot:                     # the "outreach" card
    headline: str                   # e.g. "WTI→Europe arb"
    value: float; unit: str; pct_rank: float | None
    implication: str                # deterministic template text, no LLM
    frame_key: str                  # key in ProjectResult.frames to chart
    column: str | None = None       # column of that frame
    as_of: pd.Timestamp | None = None

@dataclass
class ProjectResult:
    frames: dict[str, pd.DataFrame] # named analysis outputs, DatetimeIndex
    kpis: list[Kpi]
    snapshot: Snapshot
    warnings: list[str]             # data caveats computed at runtime
    window: tuple[pd.Timestamp, pd.Timestamp]          # window of the snapshot calculation
    calc_windows: dict[str, tuple[pd.Timestamp, pd.Timestamp]] = {}  # one per calculation
    fill_counts: dict[str, int] = {}                   # forward-filled rows per alias

@dataclass(frozen=True)
class ProjectSpec:
    id: str; title: str; group: str; order: int; icon: str
    thesis: str                     # one line
    series: tuple[SeriesReq, ...]
    params_model: type[BaseModel]
    compute: Callable[[dict[str, pd.Series], BaseModel], ProjectResult]
    render: Callable[[ProjectResult, BaseModel], None]  # tabs; every chart explained (§7)
```
- Registry: scan `cdesk.projects` subpackages and import `SPEC`. Validate id uniqueness; a plugin that fails to import is reported on Home, not fatal. `test_registry.py` checks that every ticker exists in the catalog.
- `app/main.py`: build `st.Page` per spec, grouped by `spec.group`, sorted by `order`. It also includes `Home` (card grid: title, thesis, latest snapshot) and `Data Coverage`.
- **Required vs optional inputs:** mark `required=True` only for the inputs of the page's core calculation. Everything else is optional so that one short or dead series only shortens the calculations that use it.
- **Compute pattern:** build a `Workbench(series)`; call `wb.frame(name, *aliases)` per calculation (records its window, fill counts and a lag warning); `wb.attach` / `wb.with_fallback` for an input joined onto an existing index (the fallback parameter is used only where the series has no print, and the number of such days becomes a warning); `wb.panel` for outer-joined display panels; finish with `wb.result(frames, kpis, snapshot, snapshot_calc, warnings)`.
- Params:
  - Use `params_io.param(default, unit=..., description=..., assumption=bool, source=str, fallback_for=ticker|None, ge/le)`, which fills `json_schema_extra={"unit", "assumption", "source", "fallback_for"}`.
  - Defaults are loaded from `config/params/<id>.yaml`.
  - `params_form.py` renders the sidebar generically (bool, number, Literal/Enum, list-of-models via a data editor, dicts read-only).
  - ASSUMPTION fields get a ⚠ badge and appear in the assumptions table; `fallback_for` fields say "only where `<ticker>` has no print".
  - Every snapshot is selectable through a `snapshot_metric` (or `snapshot_pair`) parameter.

## 4. Data layer
- **Schema (observed in Phase 0, see `reports/schema.md`):** every catalog CSV is `date,price,open_interest,sma_15`, ISO dates, one ticker per file. The loader raises `DataSchemaError` on any deviation. CSVs in `standardized_data/` not referenced by the catalog are listed as orphans and never loaded.
- **Loader:**
  - Parse dates, sort, drop NaN, drop duplicate dates (keep last, count them), and cast to float.
  - Drop non-positive values only for `SeriesKind.PRICE`. Rates (`%`), freight (FFA / Worldscale / USD/day) and spreads can legitimately be ≤0. Spread-type tickers whose unit looks like a price are listed in `catalog._KIND_OVERRIDES`.
  - Apply the ticker's entry in `config/data_overrides.yaml` (`valid_from`, `valid_to`, `exclude_dates`, `allow_nonpositive`, `reason`) and record a human-readable note in `attrs["overrides"]`.
  - Attach `attrs`: `ticker`, `unit`, `kind`, `load_stats`, `sources`, `overrides`.
  - Cache with `st.cache_data` keyed on file mtimes, in `ui/data_access.py` only. Core functions stay uncached and pure.
- **Latest-print resolution (`load_resolved`):**
  - Candidates = the spec's primary + fallbacks + catalog **twins** (same ticker ignoring `COMB`/`BGN`/`REGN`, same unit) that are identical to one of them on their overlap.
  - Base = the candidate with the latest last print (ties → spec order). Dates missing from the base are back-filled only from candidates identical to it on their overlap.
  - A non-identical fallback is used only as a **proxy** (allowed pairs in `catalog.PROXY_UNITS`, e.g. CNH for CNY) and is flagged; it is never spliced.
- **Unit normalization:** strip trailing dots and whitespace (`"USD/bbl."` → `USD/bbl`), map aliases (`USd` = US cents, `USD/metric tonne` = `USD/MT`) onto the `Unit` enum. An unknown unit raises `UnitError`.
- **Alignment:**
  - Business-day union index; weekend prints are carried to the next business day then weekend rows dropped.
  - Each series is forward-filled up to `ffill_limit` (default 3) **only inside its own first/last print range** (never extended past its last print), then inner join.
  - Returns per-series fill counts, surfaced in the data status.
  - Asian closes (catalog description contains DCE, Dalian or Bursa) are same-date by default; `config/app.yaml: asia_lag_days` shifts them before compute.
- **Coverage (`coverage.py`):**
  - Per ticker: first/last date, rows, median gap in days, % dropped, stale flag (last date > 10 business days behind the dataset max).
  - Per project: effective window = intersection of required series, plus the binding series (latest start / earliest end). Per calculation: `ProjectResult.calc_windows`.
  - Quality detectors: long gaps (> 15 days), magnitude breaks (> 10× day-on-day), largest level shifts.
- **Known data risks and their status:**
  1. Dates are measured, not taken from the JSON. Done in `reports/coverage.md`.
  2. `GX Very Low Sulphur Fuel Oil…` is daily from 2009, a back-filled proxy before VLSFO existed (jump on 2019-10-04). **Not used**: projects use `Singapore VLSFO Index` (from 2019-10-04).
  3. Generic series (`…1`, `…2`) have roll discontinuities. Never compute returns or CCFs on generic flat prices without roll handling. Same-day spreads are OK but jump at rolls; roll dates come from `contract_calendars.yaml`.
  4. Single contracts (`SGX … Sep26` / `Aug26`, `Chicago Ethanol S Sep26 Comdty`) are not used.
  5. Duplicate Baltic indices (BDI/BDIY, BDTI/BIDY, BCTI/BITY) are unused.
  6. `US0003M Index` ends 2024-09-30; rates are spliced at 2023-06-30 (§5).
  7. Handled by `config/data_overrides.yaml`: CL1 −37.63 on 2020-04-20 kept (real); P8 USD/day prints before 2021-11-18 and the 2022-04-30 zero dropped; TD22 M1 bad prints on 2025-01-02/03 dropped; MO1 before 2008-04-01 (EUA Phase I) dropped; USDBRL before 1994-07-01 (pre-Real) dropped.
  8. `TD3C FFA WS M0/M1` (Worldscale) is inconsistent with `TD3C … USD/MT M0` in 2026 (~19× vs ~2× rise): WS not used.
  9. `US Gulf Coast Jet Fuel 54 Grade Swap M1` mixes USD/gal and USc/gal; `US Gulf Coast Jet Fuel 54 Prompt Spot` ended 2024-01-31. Both unused (jet uses `USGC Jet vs NYMEX WTI Crck M1 Index`).
  10. `NL TTF Nat Gas Month 1 Index` ≈ `TZT1 Comdty` (same series); `SCO1 Comdty` differs from `SGX IODEX (61%) Iron Ore Futures` on overlap (not spliced).
  11. Stale inputs accepted as-is (calculations end on 2026-08-07/08 and are flagged): TD3C USD/MT M0, C5 FFA M0, SA1, TTFG1MON. DL1 ended 2025-04-03. See `docs/bloomberg_repull.md`.
- **Deliverables:** `scripts/inspect_schema.py` → `reports/schema.md`; `scripts/coverage_report.py` → `reports/coverage.md` (per-ticker coverage, twin resolution, per-project and per-calculation windows from each project's own compute, quality checks).

## 5. Core library
**`units.py` constants** (named, documented, tested):

| Constant | Value |
|---|---|
| LB_PER_MT | 2204.62262 |
| ST_PER_MT (short tons) | 1.10231131 |
| BU_PER_MT_SOY | 36.7437 |
| BU_PER_MT_WHEAT | 36.7437 |
| BU_PER_MT_CORN | 39.3679 |
| GAL_PER_BBL | 42 |
| MMBTU_PER_MWH | 3.41214 |
| MMBTU_PER_THERM | 0.1 |
| API2_MWH_TH_PER_T (6,000 kcal/kg NAR) | 6.978 |
| EF_COAL (tCO₂/MWh_th) | 0.3406 |
| EF_GAS (tCO₂/MWh_th) | 0.2020 |
| LIBOR_3M_FALLBACK_SPREAD | 0.26161 % |
| BOARD_CRUSH_MEAL_ST_PER_BU / _OIL_LB_PER_BU | 0.022 / 11 |
| AVG_DAYS_PER_MONTH, MONTHS_PER_YEAR, LITRES_PER_M3, CENTS_PER_DOLLAR, PENCE_PER_POUND, PCT | 30.4, 12, 1000, 100, 100, 100 |

Density (bbl/t) defaults are params, not constants: WTI 7.6, Brent 7.5, Dubai 7.3, gasoil/ULSD 7.45, gasoline 8.45, fuel oil 6.35.

Conversion functions:
- `cents_lb_to_usd_t(x) = x/100*LB_PER_MT` and its inverse `usd_t_to_cents_lb`
- `cents_bu_to_usd_t(x, crop)`
- `usd_st_to_usd_t(x) = x*ST_PER_MT`
- `cents_gal_to_usd_bbl(x) = x*0.42` and its inverse `usd_bbl_to_cents_gal`
- `usd_t_to_usd_bbl(x, bbl_per_t)`
- `eur_mwh_to_usd_mmbtu(x, eurusd) = x*eurusd/MMBTU_PER_MWH`
- `gbp_pence_therm_to_usd_mmbtu(x, gbpusd) = x/100*gbpusd/MMBTU_PER_THERM`
- `board_crush_usd_bu(meal, oil, soy) = meal*0.022 + oil*11/100 − soy/100`
- `ethanol_brl_m3_to_sugar_c_lb(eth, usdbrl, litres_per_t_sugar)`

FX conventions, exposed through `fx.to_usd(local, fx, fx_unit, ccy)` / `fx.from_usd`:
- `XXX/USD` quotes (USDxxx tickers) → divide local by FX.
- `USD/XXX` quotes (EURUSD, GBPUSD) → multiply.
- The FX series' unit decides; a currency mismatch raises `UnitError`.

**`rates.py`:** `usd_3m_rate(libor, tsfr)` returns US0003M until 2023-06-30, then TSFR3M + 0.26161, in % p.a. with a `source` column; no filling across the splice.

**`freight.py`:**
- `worldscale_to_usd_t(ws, route, flat_rates)` computes WS/100 × flat_rate[year][route]. A missing year gives NaN and a warning; flat rates are never extrapolated.
- `vlcc_tce(freight_usd_t, cargo_t, bunker_price, bunker_t_per_day, voyage_days, port_costs)` returns (freight×cargo − bunker×t/day×days − port)/days.

**`curves.py`:**
- `config/contract_calendars.yaml`: listed months and approximate last trading day (`month_offset`, `day`) for corn, SRW/HRW wheat (HKNUZ), soybeans (FHKNQUX), sugar #11 (HKNV), white sugar #5 (HKQVZ), cotton (HKNVZ), arabica (HKNUZ), robusta (FHKNUX), and the monthly palm, Brent, WTI, heating oil, RBOB, gasoil, Henry Hub and TTF.
- The generic N-th contract on a date is the N-th listed contract whose approximate expiry is on or after that date. `tenor_months(dates, cal, n1, n2)` and `roll_dates(cal, start, end)`. Monthly granularity is sufficient.
- `full_carry(price, storage_per_month, rate_pct, months) = storage*months + price*rate/100*months/12`.

**`stats.py`:**
- `pct_rank`: full window plus a trailing-N-years variant.
- `rolling_z` (252 observations).
- `regime_runs`: length of the current run above/below a threshold, plus % of time in that regime. `sustained(cond, n)`: condition held for ≥ n consecutive observations.
- `ccf_with_bands`: ±1.96/√n bands, computed on differenced, roll-safe series only.

## 6. Parameters that are NOT in the data (always ASSUMPTION ⚠)
- Worldscale flat rates (`config/worldscale_flat_rates.yaml`, empty until supplied)
- NYH→USGC ULSD diff
- LNG shipping, regas, tolling
- Sugar refining cost; sugar fobbing cost; CEPEA ethanol tax share; CONSECANA ATR factors
- DDGS credit; ethanol yield; natural gas use per bushel
- Storage rates (carry monitor: CBOT grains 5 c/bu/month from the original spec; all other pairs are placeholders)
- VLCC voyage parameters
- Plant efficiencies (crush yields, CCGT/coal efficiencies)
- Financing spreads (crude floating storage, carry monitor)
- China soybean tariff (MFN, Brazil origin) and processing cost; quality adjustment WTI vs Dubai; cargo insurance

Now in the data, with the parameter kept only as a fallback where the series has no print (`fallback_for`):
- Cushing→Houston diff → `WTI Houston vs Cushing Index`
- FOB soy premium → `Soy FOB Basis Paranagua M1 Index`
- MYR financing rate → `KLIB3M`; EUR financing rate → `ESTRON Index` (from 2019-10)
- Santos→China freight → `Pmax Santos to N China Index` (fallback toggle, off by default)

Defaults live in YAML with a `source` note. The UI shows them in the assumptions table on every page that uses them.

## 7. Standard page layout (`ui/page_template.py`)
1. Title + thesis (one line).
2. **Data status bar:** effective window, binding series, fill counts, stale/short-history warnings, missing optional inputs, `ProjectResult.warnings`, data notes (twin back-fills, proxies, overrides), and the table of per-calculation windows.
3. **Snapshot card:** headline value + unit, percentile, as-of date, implication sentence. **Download** buttons: PNG via kaleido if installed (graceful fallback to HTML) plus a `.md` blurb (headline, value, percentile, implication, as-of date, data window).
4. KPI row (value, percentile, 1y z-score).
5. Project tabs (`spec.render`).
6. Expander: Assumptions table. (There is no separate methodology section: every chart is
   explained where it is drawn.)

**Explained charts** (no chart without its reasoning):
- Every chart in a project tab is drawn with `ui.chart_block(key, fig, title=, context=,
  explanation=, formulas=, insight=)`, which renders **Context → Explanation → formulas → Chart →
  Insight**. `**Context.**` = who trades it and what decision it informs; `**Explanation.**` = why
  the calculation is built this way, from first principles (units and conversions, sign
  convention, no-arbitrage or cash-and-carry logic, why a tenor/source was chosen, data caveats);
  formulas in backticks must match `compute.py`. `tests/test_explanations.py` fails if a
  `page.py` calls `ui.show` or `st.plotly_chart` directly.
- **Insights are computed, never asserted**: use `ui.mechanism` helpers (`level`, `sign_history`,
  `change`, `share`) or compare numbers in code before choosing "more/less", "open/shut".
  `fig=None` shows the insight as the reason a chart has no data.
- **Mechanism charts** live in `projects/<id>/charts.py` (pure plotly, return `ChartInsight`) and
  sit in the tab right after the time series they decompose: waterfall build-ups of the latest
  value, difference bridges, sensitivities (SRMC vs EUA, ethanol parity vs USDBRL), attribution
  of a 1-year move, breakeven inversions (TC14 breakeven flat rate), contract-gap steps.
- The snapshot card and the KPI row carry their own first-principles explanation (value = last
  observation on the calculation's common window; percentile = empirical rank over that window;
  z = sliding 252-observation z-score; z-vs-percentile reading per KPI).

Chart conventions (`ui/theme.py`, validated reference palette):
- Use one plotly template; categorical colours in fixed order, never cycled.
- One y-axis per chart; different units go on separate charts, never a dual axis.
- Draw a zero line on all spread/margin charts.
- Shade regimes (open/closed, rich/cheap) with `regime_shading`, using status colours plus a labelled legend entry.
- Put units in axis titles.
- Heatmaps use the diverging blue↔red scale with a gray midpoint.

## 8. Project specs (v1.1)
Ticker strings below are exact `tickers.json` keys. `A→B` means fallback; catalog twins (COMB/BGN/REGN) are added automatically (§4). "(opt)" = optional input. Every metric is computed on its own window.

### P0 `carry_monitor` — % of full carry across curves (group: Cross-commodity, order 5)
**Pairs** are config-driven (`config/params/carry_monitor.yaml`); `SPEC.series` is built from them at import, so a new pair is YAML only (restart the app). 26 default pairs:
- **Grains** (storage 5 c/bu/month): C1/C2, C2/C3, S1/S2, S2/S3, W1/W2, W2/W3, KW1/KW2, KW2/KW3. M1/M2 use COMB with COMB; the 3rd month exists only as a plain generic (`C 3 Comdty`, `W 3 Comdty`, `KW3 Comdty`).
- **Softs:** SB1/SB2, SB2/SB3, CT1/CT2, KC1/KC2, KC2/KC3, DF1/DF2, DF2/DF3, KO1/KO2, KO2/KO3 (palm financed at KLIBOR).
- **Energy:** CO1/CO6, CO6/CO12, CL1/CL3, CL5/CL12, HO1/HO2, XB1/XB2, QS1/QS2, NG1/NG2, TZT1/TZT2 (TTF financed at €STR).

**Per pair:** `near`, `far`, `calendar`, `n_near`, `n_far`, `unit`, `storage_per_month` ⚠ (native units), `financing` ∈ {usd_3m, myr_klibor, eur_estr}.
**Rates:** `US0003M Index` + `TSFR3M Index` (spliced), `KLIB3M` (fallback 3.0 % ⚠), `ESTRON Index` (fallback 2.0 % ⚠), + `financing_spread_pct` (0 ⚠).

**Calcs:**
- `months = tenor_months(date, calendar, n_near, n_far)`
- `spread = far − near`
- `fc = full_carry(near, storage, rate, months)`
- `pct_full_carry = spread/fc*100`
- `implied_annual_yield = (far/near − 1)*12/months*100`

**UI:** a pair × month heatmap of % of full carry (last 36 months), a table (current value, percentile, regime: ≥80 % "pays to store", ≤0 "inverted / sell prompt", else "partial carry"), and a click-through time series per pair. Snapshot: `snapshot_pair` (default Brent CO1/CO6).

### P1 `crude_flows` — Crude arbs & floating storage (group: Oil, order 10)
**Series:**
- Required: `wti` CL1 Comdty → CL1 COMB Comdty; `brent` CO1 Comdty; `brent6` CO6 Comdty; `dubai` Middle East Dubai Crude FOB Fateh Cargo Spot.
- Optional:
  - `houston_diff` WTI Houston vs Cushing Index; `oman` OQA1 Comdty
  - `td25` TD25 FFA USD/MT M1 Index; `td22` TD22 FFA USD/MT M1 Index; `td3c` TD3C FFA 270kt Middle East Gulf to China USD/MT M0; `td20` TD20 FFA M1 Index; `td7` TD7 FFA 80kt North Sea to Continent USD/MT M1
  - `vlsfo` Singapore VLSFO Index; `tsfr3m` TSFR3M Index; `libor3m` US0003M Index
  - Curve: `brent5` CO5, `brent12` CO12, `wti3` CL3, `wti4` CL4, `wti5` CL5, `wti12` CL12 (all `… Comdty`)

**Params:** `cushing_houston_diff` 1.0 ⚠ (fallback for the Houston index); bbl/t WTI 7.6, Dubai 7.3, Brent 7.5; `quality_adj_wti_vs_dubai` 0 ⚠; `cargo_t` 270000; `cargo_bbl` 2,000,000; `voyage_days` 45 ⚠; `bunker_t_per_day` 55 ⚠; `port_costs` 300,000 ⚠; `financing_spread_pct` 2.0 ⚠; `insurance_usd_bbl_month` 0.05 ⚠; `snapshot_metric`.

**Calcs:**
- `wti_europe_arb = brent − (wti + houston_diff + td25/7.6)`; >0 means the arb is open.
- `wti_china_vs_dubai = (dubai + td3c/7.3 + quality_adj) − (wti + houston_diff + td22/7.6)`; >0 means US crude is competitive in China.
- `efs_proxy = brent − dubai`; `oman_dubai = oman − dubai`.
- `tce = vlcc_tce(td3c, cargo_t, vlsfo, …)` in USD/day.
- `storage_cost = tce*30.4/cargo_bbl + brent*(usd_3m_rate+spread)/100/12 + insurance` in USD/bbl/month.
- `contango = (brent6 − brent)/months(CO1→CO6)` and `floating_storage_margin = contango − storage_cost`.
- Curve spreads: CO1−CO6, CO6−CO12, CL1−CL12, CO1−CL1, CO12−CL12.

**Tabs:** Arbs (TD22/TD25 start 2024-10-25, stated on the page; EFS full-length), Freight (USD/t), Floating storage (contango vs cost stack), TCE, Curves (latest forward curves + structure).

**Snapshot:** default `floating_storage_margin`, selectable among the arbs and EFS.

**Warnings:** CL1 is Cushing; Dubai spot vs CO1 month-timing mismatch; TCE is an approximation; TD22/TD25 are M1 while TD3C is M0. TD3C-based metrics end 2026-08-08.

### P2 `oilseed_crush` — China soybean import crush vs US board crush (group: Ags, order 20)
The China margin prices **Brazilian** beans: CBOT + Paranaguá FOB basis + Santos→North China freight.

**Series:**
- Required: `soy` S 1 Comdty → S 1 COMB Comdty; `meal` SM1 Comdty; `oil` BO1 Comdty; `cn_meal` AE1 Comdty → AE1 COMB Comdty; `cn_oil` SH1 Comdty → SH1 COMB Comdty; `usdcny` USD-CNY X-RATE Curncy → USDCNY Curncy → USDCNH BGN Curncy.
- Optional: `cn_soy1` AK1 COMB Comdty; `pmax` Pmax Santos to N China Index; `p8` P8 FFA 66kt Santos to Qingdao M0 (comparison only); `fob_basis` Soy FOB Basis Paranagua M1 Index; `usdbrl` USDBRL Curncy; `usdars` USDARS BGN Curncy.

**Params:** `premium_source` (paranagua_basis | parameter); `fob_premium_usd_t` 0 ⚠ (used only with `parameter`; label "ex-premium" when 0); `freight_source` (pmax_santos_n_china | p8_ffa); `use_freight_fallback` False; `freight_fallback_usd_t` 45 ⚠; yields `meal_yield_cn` 0.785 ⚠, `oil_yield_cn` 0.185 ⚠; `tariff_pct` 3.0 ⚠ (MFN, Brazil origin); `vat_pct` 9.0; `processing_cost_cny_t` 150 ⚠; `buy_window_threshold_usd_t` 0; `buy_window_min_days` 10; `snapshot_metric`.

**Calcs:**
- `us_board_crush_usd_bu = meal*0.022 + oil*0.11 − soy/100`.
- `soy_usd_t = soy/100*36.7437`; `premium_usd_t = paranagua_basis/100*36.7437`.
- `landed_cny_t = (soy_usd_t + premium + freight)*usdcny*(1+tariff)*(1+vat)`.
- `cn_crush_cny_t = y_m*cn_meal + y_o*cn_oil − landed − processing`, and `cn_crush_usd_t = /usdcny`. Also an ex-premium variant on the longer history.
- `nongmo_premium_cny_t = cn_soy1 − landed`.
- Farmer lens: `soy_brl_t`, `fob_paranagua_brl_t = (soy_usd_t + premium)*usdbrl`, `soy_ars_t`.
- `buy_window`: `cn_crush_usd_t > threshold` for at least `min_days` consecutive days.

**Tabs:** US vs China margin, China margin decomposition, origin FX lens, non-GMO premium, freight & premium (Pmax vs P8, Paranaguá basis).

**Warnings:** Brazil origin (US beans face different tariffs); Pmax is a proxy for Santos→Qingdao; DCE closes before CBOT; the Paranaguá basis references a specific CBOT month.

### P3 `vegoil_energy` — Veg-oil ↔ energy nexus (group: Ags, order 30)
**Series:**
- Required: `palm` KO1 Comdty; `usdmyr` USDMYR REGN Curncy; `gasoil` QS1 Comdty.
- Optional: `cn_olein` PAL1 COMB Comdty; `bo` BO1 Comdty; `cn_soyoil` SH1 Comdty; `rapeseed` IJ1 Comdty; `canola` RS1 Comdty; `usdcad` USDCAD BGN Curncy; `eurusd` EURUSD Curncy → EURUSD BGN Curncy; `ho` HO1 Comdty; `ethanol` DL1 COMB Comdty; `corn` C 1 Comdty; `ng` NG1 Comdty.

**Params:** `soyoil_lb_per_gal` 7.5; `ethanol_gal_per_bu` 2.8 ⚠; `ddgs_credit_usd_bu` 0 ⚠; `ng_mmbtu_per_bu` 0.07 ⚠; `snapshot_metric`.

**Calcs:**
- `palm_usd_t = palm/usdmyr`.
- `pogo = palm_usd_t − gasoil` (USD/t); <0 means discretionary palm blending pays.
- `boho_usd_gal = (bo*7.5 − ho)/100`.
- `soy_palm_usd_t = cents_lb_to_usd_t(bo) − palm_usd_t`.
- `cn_soy_olein_cny_t = cn_soyoil − cn_olein`.
- `rapeseed_canola_usd_t = rapeseed*eurusd − canola/usdcad`.
- `ethanol_crush_usd_bu = 2.8*ethanol + ddgs − corn/100 − 0.07*ng`.

**Tabs:** POGO, BOHO, oil spreads, ethanol crush.

**Warnings:** spreads mix locations; BOHO excludes RIN/LCFS/45Z; DL1 ended 2025-04-03, so the ethanol crush ends there.

### P4 `products_arb` — Transatlantic products arb & cracks (group: Oil, order 40)
**Series:**
- Required: `gasoil` QS1 Comdty; `ho` HO1 Comdty → HO1 COMB Comdty; `rbob` XB1 Comdty → XB1 COMB Comdty; `brent` CO1 Comdty; `wti` CL1 Comdty → CL1 COMB Comdty.
- Optional: `gasoil2` QS2 Comdty; `ho2` HO2 Comdty; `rbob2` XB2 Comdty; `tc14` TC14 FFA 38kt US Gulf to Cont Worldscale M1; `tc2` TC2 FFA 37kt Continent to USAC Worldscale M1; `vlsfo` Singapore VLSFO Index; `jet_crack` USGC Jet vs NYMEX WTI Crck M1 Index.

**Params:** bbl/t gasoil 7.45, gasoline 8.45, fuel oil 6.35; `nyh_usgc_ulsd_diff_c_gal` 5.0 ⚠; `worldscale_flat_rates` ⚠ (from `config/worldscale_flat_rates.yaml`, user input, currently empty); `snapshot_metric` (default gasoil crack).

**Calcs:**
- Diesel arb:
  - `tc14_usd_t = worldscale_to_usd_t(tc14, "TC14")`.
  - `diesel_usgc_ara_arb_usd_bbl = gasoil/7.45 − (ho − diff)*0.42 − tc14_usd_t/7.45`; >0 means US diesel flows to Europe.
- Gasoline breakeven: `eurobob_max_usd_bbl = rbob*0.42 − tc2_usd_t/8.45` (breakeven only; Eurobob is not in the data).
- Cracks:
  - `gasoil_crack = gasoil/7.45 − brent`
  - `crack_321 = (2*rbob + ho)*0.42/3 − wti`
  - `vlsfo_crack = vlsfo/6.35 − brent` (cross-region, labelled)
- Jet: `ulsd_crack_vs_wti = ho*0.42 − wti`; `jet_regrade_usd_bbl = jet_crack − ulsd_crack_vs_wti`.
- Prompt structure (USD/bbl): `(gasoil − gasoil2)/7.45`, `(ho − ho2)*0.42`, `(rbob − rbob2)*0.42`.

**Tabs:** diesel arb, gasoline breakeven, cracks, jet, prompt structure.

**Warnings:** without flat rates, TC2/TC14 are shown in WS points only and the arb lines are hidden (never guess flat rates); TC2/TC14 cover ~3.5y; the NYH–USGC diff is an assumption.

### P5 `gas_power` — US LNG netback & EU fuel switching (group: Gas & Power, order 50)
**Series:**
- Required: `ttf` TZT1 Comdty; `hh` NG1 Comdty → NG1 COMB Comdty; `eurusd` EURUSD Curncy → EURUSD BGN Curncy; `coal` XA1 Comdty; `eua` MO1 Comdty.
- Optional: `ttf2` TZT2 Comdty; `hh2` NG2 Comdty; `ttf_phys` TTFG1MON SONA Index; `nbp` SA1 Comdty; `gbpusd` GBP-USD X-RATE Curncy.

**Params:** `hh_multiplier` 1.15; `tolling_usd_mmbtu` 2.75 ⚠ (sunk); `shipping_usd_mmbtu` 1.2 ⚠; `regas_usd_mmbtu` 0.4 ⚠; `coal_eff` 0.38 ⚠; `gas_eff` 0.55 ⚠; `api2_mwh_per_t` 6.978; `snapshot_metric`.

**Calcs:**
- `ttf_usd = eur_mwh_to_usd_mmbtu(ttf, eurusd)`.
- `variable_netback = ttf_usd − 1.15*hh − shipping − regas`; <0 means the cargo cancellation zone. `full_margin = variable_netback − tolling`.
- `coal_fuel = coal/eurusd/6.978/coal_eff` and `gas_fuel = ttf/gas_eff` (EUR/MWh_e).
- `int_coal = EF_COAL/coal_eff` and `int_gas = EF_GAS/gas_eff`; `srmc_x = fuel_x + eua*int_x`.
- `switch_eua = (gas_fuel − coal_fuel)/(int_coal − int_gas)` and `eua_gap = eua − switch_eua`; >0 means gas is ahead of coal in the merit order.
- `nbp_ttf = gbp_pence_therm_to_usd_mmbtu(nbp, gbpusd) − ttf_usd`.
- Prompt spreads `ttf − ttf2`, `hh − hh2`; `ttf_phys_basis = ttf_phys − ttf`.

**Tabs:** LNG netback, clean spark vs dark SRMC, switching EUA vs MO1, NBP−TTF & prompt spreads.

**Warnings:** front-month delivery periods differ across TTF, API2 and EUA; SA1 is a seasonal NBP contract (tenor mismatch vs TTF month-ahead). NBP and physical-basis metrics end 2026-08-07.

### P6 `softs_processing` — Sugar refining, ethanol parity, coffee & cocoa arbs, origin FX (group: Softs, order 60)
**Series:**
- Required: `sb1` SB1 Comdty; `qw` QW1 Comdty.
- Optional:
  - `sb2`, `sb3` (SB2/SB3 Comdty); `kc1`, `kc2`, `kc3` (KC1/2/3 Comdty); `df1`, `df2`, `df3` (DF1/2/3 Comdty); `ct1`, `ct2`, `ct3` (CT1/2/3 Comdty)
  - `usdbrl` USDBRL Curncy; `cc1` CC1 Comdty; `qc1` QC1 Comdty; `gbpusd` GBP-USD X-RATE Curncy
  - `ethanol_br` CEPEA ESALQ Ethanol Hydrous Fuel Delivered Paulinia(SP) Daily BVM&F BRL

**Params:** `refining_cost_usd_t` 110 ⚠; `atr_kg_per_t_sugar` 1049.5 ⚠ and `atr_kg_per_m3_hydrous` 1691.3 ⚠ (CONSECANA-SP); `ethanol_tax_share_pct` 0 ⚠; `sugar_fobbing_usd_t` 0 ⚠; `snapshot_metric`.

**Calcs:**
- `sb_usd_t = cents_lb_to_usd_t(sb1)`; `white_premium = qw − sb_usd_t`; `refining_margin = white_premium − refining_cost`.
- Ethanol parity:
  - `litres_per_t = atr_kg_per_t_sugar/atr_kg_per_m3_hydrous*1000`.
  - `ethanol_parity_c_lb = ethanol_brl_m3_to_sugar_c_lb(ethanol*(1 − tax), usdbrl, litres_per_t)`.
  - `sugar_ethanol_premium_c_lb = sb1 − fobbing(c/lb) − parity`; >0 means mills maximise sugar.
- `arabica_robusta_usd_t = cents_lb_to_usd_t(kc1) − df1` and `ratio = kc_usd_t/df1`.
- `cocoa_london_ny_usd_t = qc1*gbpusd − cc1`.
- `sb_brl_t`, `kc_brl_t` (producer hedge-selling lens).
- Structure as % of the far leg: `(near − far)/far*100` for SB1/2, SB2/3, KC1/2, KC2/3, DF1/2, DF2/3, CT1/2, CT2/3. Inversions are flagged.

**Tabs:** white premium (SB/QW roll dates marked), sugar vs ethanol, coffee arb, cocoa London−NY, curve structure, BRL lens.

**Warnings:** QW1 and SB1 reference different delivery months; ethanol parity is gross (delivered Paulínia vs FOB Santos); London and NY cocoa differ in months and deliverable origins.

### P7 `dry_bulk_iron` — Iron ore freight: Brazil vs Australia (group: Metals & Freight, order 70)
**Series:** required `ore` SCO1 Comdty and `c3` CPC3BOM SSYF Index; optional `c5` C5 FFA USD/MT M0 Index and `cape_5tc` C5TCM1 GFII Index.

**Params:** `snapshot_metric` only (no assumptions).

**Calcs:**
- `c3_c5_spread = c3 − c5` and `c3_c5_ratio = c3/c5`.
- `freight_share_c3 = c3/ore*100` and `freight_share_c5 = c5/ore*100`.
- `fob_brazil_equiv = ore − c3` and `fob_aus_equiv = ore − c5`.

**Tabs:** C3 vs C5, freight share & netbacks, Capesize 5TC.

**Warnings:** no continuous 65 % Fe series, so grade premia are ignored; SCO1 is not the same series as `SGX IODEX (61%)`; the 62 → 61 % index basis change; C5 ends 2026-08-07.

## 9. Adding a new project (checklist; must require no shell edits)
Run `uv run python scripts/new_project.py <id> --title "..." --group "..." --order N` to scaffold all of the files below. Then:
1. `src/cdesk/projects/<id>/`:
   - `spec.py` defines `SERIES` and `SPEC` (exact tickers.json keys; required only for the core calculation).
   - `params.py` defines the pydantic model with `param(...)` fields.
   - `compute.py` is pure and uses a `Workbench`.
   - `charts.py` holds the mechanism-chart builders (`ChartInsight`).
   - `page.py` defines `render`; every chart goes through `ui.chart_block` with its explanation (§7).
2. Add `config/params/<id>.yaml`.
3. Add `tests/projects/test_<id>.py` with synthetic inputs and hand-computed expected values (`tests/projects/helpers.const`).
4. Run `uv run pytest && uv run ruff check && uv run mypy`. The page appears automatically; `test_registry.py` and `test_app_pages.py` pick it up.

## 10. Build order & acceptance
- **Phase 0 (done):**
  - Repo and tooling scaffolded.
  - Catalog, loader, `inspect_schema.py` and `coverage_report.py` implemented.
  - Reports reviewed with the user; anomalies decided in `config/data_overrides.yaml`.
- **Phase 1 (done):** core (`units`, `fx`, `rates`, `freight`, `curves`, `stats`), 100 % test coverage on conversion functions.
- **Phase 2 (done):** base contract, registry, UI components, page template, Home, Data Coverage page, and `new_project.py`.
- **Phase 3 (done):** P1, P2, P5.
- **Phase 4 (done):** P3, P4, P6, P0, and P7 (added with the 2026-09-29 Bloomberg data).
- **Acceptance per project:**
  - Tests are green.
  - The page renders with the real data (`tests/test_app_pages.py`).
  - The snapshot is downloadable.
  - The window and assumptions are displayed.
  - Every chart is explained from first principles and its formulas match `compute.py` (`tests/test_explanations.py`).
- **Data refresh workflow:** the user drops Bloomberg Excel pulls in `data/` (one ticker per sheet). They are converted to `standardized_data/` CSVs and logged in `config/tickers.json` on request, then `scripts/inspect_schema.py` and `scripts/coverage_report.py` are re-run.

## 11. Backlog (not v1; reasons documented)
- **Pending data** (see `docs/bloomberg_repull.md`):
  - TD3C USD/t refresh and the WS/USD inconsistency; TC2/TC14 in USD/t or Worldscale flat rates (not publicly available).
  - C5, SA1 (ideally month-ahead NBP) and TTFG1MON refreshes; a continuous ethanol series.
  - Eurobob, USGC ULSD, VLCC TC rates, LNG freight, JKM, German power, RINs/LCFS, DDGS, QW2, 65 % Fe.
- **Iron ore Vale vs Australia netback (grade premium):** needs a continuous 65 % Fe series. The freight part is live in P7.
- **Done from the previous backlog:**
  - NBP–TTF (P5) and London–NY cocoa (P6) now use `GBP-USD X-RATE Curncy` (no Yahoo Finance needed).
  - The Soy FOB premium is now in the data (P2).

## 12. Style
- Type hints everywhere.
- Functions are ≤ 40 lines where possible.
- Docstrings state the formula and units.
- No notebooks in `src/`.
- No global mutable state.
- Logging via `logging`, not `print`.
- Long prose strings in `projects/` and `ui/` may exceed 100 columns (E501 relaxed there only); code is still formatted by ruff.
