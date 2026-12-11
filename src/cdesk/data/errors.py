"""Typed exceptions for the data layer. The UI catches `CdeskDataError` per page."""

from __future__ import annotations


class CdeskDataError(Exception):
    """Base class for every data-layer failure (caught per page by the UI)."""


class DataSchemaError(CdeskDataError):
    """A CSV (or tickers.json) does not match the observed schema."""


class MissingTickerError(CdeskDataError):
    """A ticker is not in the catalog, or none of its candidate CSVs has data."""


class UnitError(CdeskDataError):
    """Unknown unit string, or incompatible units combined in one calculation."""
