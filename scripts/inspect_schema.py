"""Phase 0 schema discovery: header + first/last 5 rows of every CSV -> reports/schema.md.

Infers the date column, date format and value column per file; files in
`standardized_data/` that are not referenced by tickers.json are listed as orphans.

Usage: uv run python scripts/inspect_schema.py
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from cdesk.data.catalog import PROJECT_ROOT, Catalog, load_catalog

logger = logging.getLogger("inspect_schema")
REPORT = PROJECT_ROOT / "reports" / "schema.md"
DATE_FORMATS = ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y", "%m/%d/%Y", "%Y%m%d")
N_PREVIEW = 5


@dataclass(frozen=True)
class FileSchema:
    """Inferred schema of one CSV."""

    name: str
    ticker: str | None
    header: tuple[str, ...]
    rows: int
    date_col: str | None
    date_format: str | None
    value_col: str | None
    extra_non_null: dict[str, int]
    head: str
    tail: str


def infer_date(df: pd.DataFrame) -> tuple[str | None, str | None]:
    """First column whose values all parse under one known format."""
    for col in df.columns:
        vals = df[col].dropna().astype(str)
        if vals.empty:
            continue
        for fmt in DATE_FORMATS:
            if pd.to_datetime(vals, format=fmt, errors="coerce").notna().all():
                return str(col), fmt
    return None, None


def infer_value(df: pd.DataFrame, date_col: str | None) -> str | None:
    """Left-most non-date column that is >= 90 % numeric."""
    for col in df.columns:
        if col == date_col:
            continue
        num = pd.to_numeric(df[col], errors="coerce")
        if len(df) and num.notna().sum() >= 0.9 * df[col].notna().sum() > 0:
            return str(col)
    return None


def inspect_file(path: Path, ticker: str | None) -> FileSchema:
    """Read one CSV and infer its schema."""
    df = pd.read_csv(path, dtype=str)
    date_col, fmt = infer_date(df)
    value_col = infer_value(df, date_col)
    extras = {c: int(df[c].notna().sum()) for c in df.columns if c not in (date_col, value_col)}
    return FileSchema(
        name=path.name,
        ticker=ticker,
        header=tuple(df.columns),
        rows=len(df),
        date_col=date_col,
        date_format=fmt,
        value_col=value_col,
        extra_non_null=extras,
        head=df.head(N_PREVIEW).to_csv(index=False),
        tail=df.tail(N_PREVIEW).to_csv(index=False, header=False),
    )


def collect(catalog: Catalog) -> list[FileSchema]:
    """Inspect catalog CSVs, then orphan CSVs found in the data directory."""
    by_file = {m.csv_file: t for t, m in catalog.entries.items()}
    paths = sorted(catalog.data_dir.glob("*.csv"))
    return [inspect_file(p, by_file.get(p.name)) for p in paths]


def _summary(schemas: list[FileSchema], catalog: Catalog) -> list[str]:
    cat = [s for s in schemas if s.ticker]
    sigs = Counter((s.header, s.date_col, s.date_format, s.value_col) for s in cat)
    lines = ["## Summary", "", f"- CSV files found: **{len(schemas)}**; in catalog: **{len(cat)}**"]
    missing = [m.csv_file for m in catalog.entries.values()]
    missing = [f for f in missing if not (catalog.data_dir / f).exists()]
    lines.append(f"- Catalog CSVs missing on disk: **{len(missing)}** {missing or ''}")
    lines += [
        "",
        "### Schema signatures (catalog files)",
        "",
        "| header | date col | date format | value col | files |",
        "|---|---|---|---|---|",
    ]
    for (hdr, dc, fmt, vc), n in sigs.most_common():
        lines.append(f"| `{','.join(hdr)}` | `{dc}` | `{fmt}` | `{vc}` | {n} |")
    rowdiff = [s for s in cat if s.ticker and catalog.get(s.ticker).num_rows != s.rows]
    lines += [
        "",
        f"- Files whose row count differs from tickers.json `num_rows`: **{len(rowdiff)}**",
    ]
    lines += [
        f"  - {s.name}: csv={s.rows} json={catalog.get(s.ticker).num_rows}"
        for s in rowdiff
        if s.ticker
    ]
    return lines


def _orphans(schemas: list[FileSchema]) -> list[str]:
    orph = [s for s in schemas if s.ticker is None]
    lines = ["", "## Orphan CSVs (not referenced by tickers.json; never loaded)", ""]
    if not orph:
        return [*lines, "None."]
    lines += [
        "| file | header | rows | date format | first row | last row |",
        "|---|---|---|---|---|---|",
    ]
    for s in orph:
        first = s.head.splitlines()[1] if s.rows else ""
        last = s.tail.splitlines()[-1] if s.rows else ""
        lines.append(
            f"| {s.name} | `{','.join(s.header)}` | {s.rows} | `{s.date_format}` "
            f"| `{first}` | `{last}` |"
        )
    return lines


def _per_file(schemas: list[FileSchema]) -> list[str]:
    lines = ["", "## Per-file detail", ""]
    for s in schemas:
        lines += [
            f"### {s.name}",
            "",
            f"- ticker: `{s.ticker}`" if s.ticker else "- ticker: **ORPHAN**",
            f"- rows: {s.rows}; date: `{s.date_col}` (`{s.date_format}`); value: `{s.value_col}`",
            f"- other columns non-null counts: {s.extra_non_null}",
            "",
            "```",
            s.head.rstrip(),
            "...",
            s.tail.rstrip(),
            "```",
            "",
        ]
    return lines


def render(schemas: list[FileSchema], catalog: Catalog) -> str:
    """Assemble the markdown report."""
    lines = [
        "# CSV schema report (Phase 0)",
        "",
        "Generated by `scripts/inspect_schema.py`. The loader (`cdesk.data.loader`) is "
        "implemented against the dominant signature below and raises `DataSchemaError` "
        "on any deviation.",
        "",
    ]
    lines += _summary(schemas, catalog) + _orphans(schemas) + _per_file(schemas)
    return "\n".join(lines) + "\n"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    catalog = load_catalog()
    schemas = collect(catalog)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(render(schemas, catalog), encoding="utf-8")
    logger.info("wrote %s (%d files)", REPORT, len(schemas))


if __name__ == "__main__":
    main()
