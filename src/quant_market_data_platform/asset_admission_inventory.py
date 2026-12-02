"""Bounded physical/date inspection for sparse trade-date assets."""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .admission_common import admission_date
from .stored_coverage import trade_date_inventory


def _calendar_rows(calendar: Path) -> list[dict[str, Any]]:
    if calendar.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Core calendar exceeds explicit 16 MiB budget")
    required = ["cal_date", "is_open"]
    if calendar.suffix == ".parquet":
        import pyarrow.parquet as pq

        parquet = pq.ParquetFile(calendar)
        if parquet.metadata.num_rows > 100_000:
            raise ValueError("Core calendar exceeds explicit 100000-row budget")
        names = parquet.schema_arrow.names
        if not set(required).issubset(names):
            raise ValueError("Core calendar is missing required columns")
        columns = [*required, "exchange"] if "exchange" in names else required
        return pq.read_table(calendar, columns=columns).to_pylist()
    rows = []
    with calendar.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if not set(required).issubset(reader.fieldnames or []):
            raise ValueError("Core calendar is missing required columns")
        for index, row in enumerate(reader):
            if index >= 100_000:
                raise ValueError("Core calendar exceeds explicit 100000-row budget")
            rows.append({key: row[key] for key in (*required, "exchange") if key in row})
    return rows


def expected_sessions(calendar: Path, start: str, end: str) -> set[str]:
    rows = _calendar_rows(calendar)
    by_date: dict[str, bool] = {}
    for row in rows:
        if row.get("exchange", "SSE") != "SSE":
            continue
        day = admission_date(row.get("cal_date"))
        opened = str(row.get("is_open"))
        if opened not in {"0", "1"} or day in by_date:
            raise ValueError("Invalid or duplicate core calendar date")
        by_date[day] = opened == "1"
    cursor = datetime.strptime(start, "%Y%m%d")
    last = datetime.strptime(end, "%Y%m%d")
    while cursor <= last:
        if cursor.strftime("%Y%m%d") not in by_date:
            raise ValueError("Core calendar does not cover complete requested scope")
        cursor += timedelta(days=1)
    sessions = {day for day, opened in by_date.items() if start <= day <= end and opened}
    if not sessions:
        raise ValueError("Admission scope contains no expected trading sessions")
    return sessions


def inspect_partition_dates(data: Path, options: dict[str, Any]) -> dict[str, Any]:
    import pyarrow.parquet as pq

    inventory = trade_date_inventory(data, max_files=options["max_files"])
    if inventory["files"] > options["max_files"]:
        raise ValueError("Asset exceeds explicit file budget")
    observed: set[str] = set()
    invalid: set[str] = set()
    rows = 0
    for path in sorted(data.glob("trade_date=*/*.parquet")):
        day = admission_date(path.parent.name.removeprefix("trade_date="))
        if not options["start"] <= day <= options["end"]:
            continue
        parquet = pq.ParquetFile(path)
        rows += parquet.metadata.num_rows
        if rows > options["max_rows"]:
            raise ValueError("Asset exceeds explicit row budget")
        if "trade_date" not in parquet.schema_arrow.names or parquet.metadata.num_rows == 0:
            invalid.add(day)
            continue
        valid = True
        for batch in parquet.iter_batches(columns=["trade_date"], batch_size=65536):
            for value in batch.column(0).to_pylist():
                try:
                    matches = admission_date(value) == day
                except (ValueError, TypeError):
                    matches = False
                if not matches:
                    valid = False
        if valid:
            observed.add(day)
        else:
            invalid.add(day)
    return {
        "inventory": inventory,
        "observed": observed - invalid,
        "invalid": invalid,
        "rows_scanned": rows,
    }
