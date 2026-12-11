"""CSV loader implemented against the schema observed in Phase 0 (see reports/schema.md).

Observed schema for every catalog CSV:
    date,price,open_interest,sma_15
    date: ISO `%Y-%m-%d`; price: float (may be empty); other columns optional/unused.

`load_series` is pure (no caching); the UI wraps it in `st.cache_data` keyed on (path, mtime).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from cdesk.data.catalog import Catalog, TickerMeta, proxy_root
from cdesk.data.errors import DataSchemaError, MissingTickerError, UnitError
from cdesk.data.overrides import apply_override

logger = logging.getLogger(__name__)

DATE_COLUMN = "date"
VALUE_COLUMN = "price"
DATE_FORMAT = "%Y-%m-%d"
OPTIONAL_COLUMNS = frozenset({"open_interest", "sma_15"})
# Relative tolerance under which two candidate tickers are "the same series" on overlap.
IDENTICAL_RTOL = 1e-6
MIN_OVERLAP_FOR_SPLICE = 20


@dataclass(frozen=True)
class LoadStats:
    """What the loader removed from a raw CSV (surfaced in coverage / data status)."""

    rows_raw: int
    nan_dropped: int
    duplicates_dropped: int
    nonpositive_dropped: int
    nonpositive_examples: tuple[str, ...]


def read_raw_csv(path: Path) -> pd.DataFrame:
    """Read a CSV and check it matches the observed schema. Raises `DataSchemaError`."""
    if not path.exists():
        raise MissingTickerError(f"CSV not found: {path}")
    try:
        df = pd.read_csv(path, dtype={DATE_COLUMN: str})
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        raise DataSchemaError(f"{path.name}: unreadable CSV ({exc})") from exc
    cols = set(df.columns)
    if not {DATE_COLUMN, VALUE_COLUMN} <= cols:
        raise DataSchemaError(
            f"{path.name}: expected columns {DATE_COLUMN!r},{VALUE_COLUMN!r}, "
            f"got {list(df.columns)}"
        )
    extra = cols - {DATE_COLUMN, VALUE_COLUMN} - OPTIONAL_COLUMNS
    if extra:
        raise DataSchemaError(f"{path.name}: unexpected columns {sorted(extra)}")
    return df


def _parse(df: pd.DataFrame, name: str) -> pd.Series:
    """Parse the date and price columns into a float Series with DatetimeIndex."""
    dates = pd.to_datetime(df[DATE_COLUMN], format=DATE_FORMAT, errors="coerce")
    if dates.isna().any():
        bad = df.loc[dates.isna(), DATE_COLUMN].head(3).tolist()
        raise DataSchemaError(f"{name}: unparseable dates (expected {DATE_FORMAT}): {bad}")
    raw_vals = df[VALUE_COLUMN]
    values = pd.to_numeric(raw_vals, errors="coerce")
    junk = values.isna() & raw_vals.notna() & (raw_vals.astype(str).str.strip() != "")
    if junk.any():
        raise DataSchemaError(f"{name}: non-numeric prices {raw_vals[junk].head(3).tolist()}")
    return pd.Series(values.to_numpy(dtype=float), index=pd.DatetimeIndex(dates), name=name)


def clean_series(raw: pd.Series, allows_nonpositive: bool) -> tuple[pd.Series, LoadStats]:
    """Sort, drop NaN, drop duplicate dates (keep last), drop impossible <= 0 values."""
    s = raw.sort_index(kind="stable")
    n_nan = int(s.isna().sum())
    s = s.dropna()
    dup_mask = s.index.duplicated(keep="last")
    s = s[~dup_mask]
    nonpos = pd.Series(dtype=float) if allows_nonpositive else s[s <= 0]
    if len(nonpos):
        s = s[s > 0]
    stats = LoadStats(
        rows_raw=len(raw),
        nan_dropped=n_nan,
        duplicates_dropped=int(dup_mask.sum()),
        nonpositive_dropped=len(nonpos),
        nonpositive_examples=tuple(
            f"{pd.Timestamp(d).date()}={v:g}"
            for d, v in zip(nonpos.index[:5], nonpos.to_numpy()[:5], strict=True)
        ),
    )
    return s, stats


def load_series(ticker: str, catalog: Catalog) -> pd.Series:
    """Load one ticker as a clean float Series, with its data override applied.

    attrs: ticker, unit (Unit), kind, source_file, load_stats (dict), sources (list[str]),
    overrides (list[str]: human-readable notes of corrections from data_overrides.yaml).
    """
    meta = catalog.get(ticker)
    ov = catalog.overrides.get(ticker)
    allow = meta.allows_nonpositive or (ov is not None and ov.allow_nonpositive)
    path = catalog.data_dir / meta.csv_file
    series, stats = clean_series(_parse(read_raw_csv(path), ticker), allow)
    if stats.nonpositive_dropped:
        logger.warning("%s: dropped %d non-positive prices", ticker, stats.nonpositive_dropped)
    series, notes = apply_override(series, ov)
    _set_attrs(series, meta, stats, sources=[ticker], overrides=notes)
    return series


def _set_attrs(
    s: pd.Series, meta: TickerMeta, stats: LoadStats, sources: list[str], overrides: list[str]
) -> None:
    s.attrs.update(
        ticker=meta.ticker,
        unit=meta.unit,
        kind=meta.kind,
        source_file=meta.csv_file,
        load_stats=asdict(stats),
        sources=sources,
        overrides=overrides,
    )


def is_identical_on_overlap(a: pd.Series, b: pd.Series) -> bool:
    """True if `a` and `b` agree (rel. tol IDENTICAL_RTOL) on >= MIN_OVERLAP_FOR_SPLICE dates."""
    joined = pd.concat([a, b], axis=1, join="inner").dropna()
    if len(joined) < MIN_OVERLAP_FOR_SPLICE:
        return False
    x, y = joined.iloc[:, 0], joined.iloc[:, 1]
    scale = x.abs().clip(lower=1.0)
    return bool(((x - y).abs() / scale).max() <= IDENTICAL_RTOL)


def _try_load(ticker: str, catalog: Catalog) -> pd.Series | None:
    try:
        s = load_series(ticker, catalog)
    except MissingTickerError as exc:
        logger.warning("candidate %s unavailable: %s", ticker, exc)
        return None
    return s if len(s) else None


def _identical_twins(
    explicit: list[tuple[str, pd.Series]], names: Sequence[str], catalog: Catalog
) -> list[tuple[str, pd.Series]]:
    """Catalog twins of the explicit candidates that are identical to one of them."""
    out: list[tuple[str, pd.Series]] = []
    for t in dict.fromkeys(tw for c in names for tw in catalog.twins(c)):
        if t in names or (s := _try_load(t, catalog)) is None:
            continue
        if any(is_identical_on_overlap(e, s) for _, e in explicit):
            out.append((t, s))
        else:
            logger.warning("twin %s differs from %s: ignored", t, list(names))
    return out


def _backfill(base: pd.Series, others: list[tuple[str, pd.Series]]) -> tuple[pd.Series, list[str]]:
    """Fill dates missing from `base` using candidates identical to it on overlap."""
    out, used = base, []
    for t, s in others:
        if s.index.difference(out.index).empty or not is_identical_on_overlap(out, s):
            continue
        out = out.combine_first(s)
        used.append(t)
    return out, used


def load_resolved(candidates: Sequence[str], catalog: Catalog) -> pd.Series:
    """Resolve a primary ticker + fallbacks into one series (LATEST-PRINT rule).

    0. Candidates = explicit (primary, fallbacks) + catalog twins identical to one of them
       (e.g. `BO1 Comdty` automatically gains `BO1 COMB Comdty`).
    1. Base = candidate with the latest last print (ties -> earlier in the list).
    2. Dates missing from the base are back-filled only from candidates *identical* to it
       on their overlap; non-identical proxies (e.g. CNH for CNY) are never spliced.
    Raises `MissingTickerError` if no candidate has data, `UnitError` on unit mismatch.
    """
    names = list(candidates)
    for t in names:
        catalog.get(t)  # unknown ticker is a programming error: fail loudly
    loaded = [(t, s) for t in names if (s := _try_load(t, catalog)) is not None]
    if not loaded:
        raise MissingTickerError(f"No data for any of {names}")
    loaded += _identical_twins(loaded, names, catalog)
    units = {proxy_root(s.attrs["unit"]) for _, s in loaded}
    if len(units) > 1:
        raise UnitError(f"Candidates {names} have different units {units}")
    order = [t for t, _ in loaded]
    base_ticker, base = max(loaded, key=lambda ts: (ts[1].index.max(), -order.index(ts[0])))
    out, used = _backfill(base, [(t, s) for t, s in loaded if t != base_ticker])
    out = out.rename(base_ticker)
    out.attrs = dict(base.attrs)
    out.attrs.update(sources=[base_ticker, *used], candidates=order)
    by_ticker = dict(loaded)
    out.attrs["overrides"] = [
        n for t in out.attrs["sources"] for n in by_ticker[t].attrs["overrides"]
    ]
    out.attrs["proxy"] = base.attrs["unit"] != catalog.get(names[0]).unit
    if out.attrs["proxy"]:
        logger.warning("%s resolved to proxy %s (latest print)", names[0], base_ticker)
    return out
