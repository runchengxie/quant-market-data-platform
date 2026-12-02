"""Date-aware security-code evidence; no claim of economic lifecycle or PIT."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .admission_common import admission_date, json_digest
from .providers._a_share_mins_constants import HISTORICAL_CODE_TRANSITIONS
from .providers._bse_code_mapping import BSE_HISTORICAL_BY_920


def historical_aliases() -> dict[str, dict[str, str]]:
    aliases: dict[str, dict[str, str]] = {}
    seen: set[str] = set()
    for entry in HISTORICAL_CODE_TRANSITIONS:
        historical, successor = entry["historical"], entry["successor"]
        if historical in seen or successor in seen or historical == successor:
            raise ValueError("Ambiguous historical code mapping")
        for symbol in (historical, successor):
            validate_symbol(symbol)
        last = admission_date(entry["historical_last_trade_date"])
        first = admission_date(entry["successor_first_trade_date"])
        if last >= first:
            raise ValueError("Overlapping historical code mapping dates")
        aliases[historical] = dict(entry)
        seen.update((historical, successor))
    return aliases


def mapping_identity(aliases: dict[str, dict[str, str]]) -> str:
    return json_digest({"historical_aliases": aliases, "bse_aliases": BSE_HISTORICAL_BY_920})


def validate_symbol(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{6}\.(SZ|SH|BJ)", value):
        raise ValueError("Invalid universe security symbol")
    return value


def instrument_master(path: Path) -> dict[str, dict[str, Any]]:
    import pyarrow.parquet as pq

    parquet = pq.ParquetFile(path)
    columns = ["ts_code", "list_date", "delist_date"]
    if not set(columns).issubset(parquet.schema_arrow.names):
        raise ValueError("Instrument master is missing lifecycle columns")
    if parquet.metadata.num_rows > 100_000:
        raise ValueError("Instrument master exceeds explicit 100000-row budget")
    table = pq.read_table(path, columns=columns)
    result = {}
    for row in table.to_pylist():
        symbol = row["ts_code"]
        # Stock-basic archives retain T-prefixed Shanghai identifiers; universe inputs stay strict.
        if not isinstance(symbol, str) or not re.fullmatch(r"T[0-9]{6}\.SH", symbol):
            symbol = validate_symbol(symbol)
        if symbol in result:
            raise ValueError("Instrument master contains duplicate securities")
        for key in ("list_date", "delist_date"):
            row[key] = admission_date(row[key]) if row[key] else None
        if row["list_date"] and row["delist_date"] and row["list_date"] > row["delist_date"]:
            raise ValueError("Instrument master has reversed lifecycle dates")
        result[symbol] = row
    if not result:
        raise ValueError("Empty instrument master")
    return result


def classify_security(
    symbol: str, day: str, master: dict[str, dict[str, Any]], aliases: dict[str, dict[str, str]]
) -> str:
    transition = aliases.get(symbol)
    if transition and day > transition["historical_last_trade_date"]:
        return "expired_historical_alias"
    instrument = master.get(transition["successor"] if transition else symbol)
    if instrument is None:
        return "unknown_security"
    # Current successor listing dates cannot certify the historical alias lifetime.
    if transition:
        return "valid_historical_alias"
    if instrument["delist_date"] and day > instrument["delist_date"]:
        return "post_delist"
    if instrument["list_date"]:
        return (
            "pre_listing_unresolved"
            if day < instrument["list_date"]
            else "within_snapshot_interval"
        )
    return "missing_listing_date"
