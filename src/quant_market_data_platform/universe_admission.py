"""Bounded historical universe admission, separate from structural validation."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from contextlib import nullcontext
from pathlib import Path
from typing import Any

from .admission_common import (
    admission_date,
    admission_scope,
    owner_identity,
    require_unchanged,
    sha256_file,
    write_receipt,
)
from .universe_admission_rules import (
    classify_security,
    historical_aliases,
    instrument_master,
    mapping_identity,
    validate_symbol,
)

_CONFLICTS = frozenset({"post_delist", "expired_historical_alias", "duplicate_selection"})
_UNRESOLVED = frozenset({"unknown_security", "pre_listing_unresolved", "missing_listing_date"})


def _scan_universe(
    path: Path, master: dict[str, Any], aliases: dict[str, Any], options: dict[str, Any]
) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    examples: dict[str, list[dict[str, str]]] = defaultdict(list)
    dates: dict[str, Counter[str]] = defaultdict(Counter)
    selected: set[tuple[str, str]] = set()
    total_rows = scoped_rows = 0
    details = options["details_out"]
    if details is not None:
        Path(details).parent.mkdir(parents=True, exist_ok=True)
    context = Path(details).open("x", newline="", encoding="utf-8") if details else nullcontext()
    with path.open(newline="", encoding="utf-8") as stream, context as detail_stream:
        reader = csv.DictReader(stream)
        if not {"trade_date", "symbol"}.issubset(reader.fieldnames or []):
            raise ValueError("Universe requires trade_date and symbol columns")
        writer = None
        if detail_stream is not None:
            writer = csv.DictWriter(detail_stream, fieldnames=["trade_date", "symbol", "category"])
            writer.writeheader()
        for row in reader:
            total_rows += 1
            if total_rows > options["max_rows"]:
                raise ValueError("Universe exceeds explicit row budget")
            day = admission_date(row["trade_date"])
            symbol = validate_symbol(row["symbol"])
            if not options["start"] <= day <= options["end"]:
                continue
            scoped_rows += 1
            category = classify_security(symbol, day, master, aliases)
            key = (day, symbol)
            if key in selected:
                category = "duplicate_selection"
            selected.add(key)
            counts[category] += 1
            dates[day][category] += 1
            detail = {"trade_date": day, "symbol": symbol, "category": category}
            if len(examples[category]) < options["max_examples"]:
                examples[category].append(detail)
            if writer is not None:
                writer.writerow(detail)
    return {
        "counts": dict(sorted(counts.items())),
        "examples": dict(sorted(examples.items())),
        "by_date": {day: dict(sorted(values.items())) for day, values in sorted(dates.items())},
        "rows_scanned": total_rows,
        "rows_in_scope": scoped_rows,
    }


def assess_universe_admission(  # noqa: PLR0913
    *,
    by_date_file: str | Path,
    instruments_file: str | Path,
    start_date: str,
    end_date: str,
    out: str | Path | None = None,
    details_out: str | Path | None = None,
    max_examples: int = 10,
    max_rows: int = 5_000_000,
) -> dict[str, Any]:
    """Audit explicit local bytes; current-master-only evidence never certifies PIT."""
    scope = admission_scope(start_date, end_date)
    if not 0 <= max_examples <= 100 or max_rows < 1:
        raise ValueError("Invalid admission resource budget")
    universe, instruments = Path(by_date_file).resolve(), Path(instruments_file).resolve()
    inputs = {path: sha256_file(path) for path in (universe, instruments)}
    aliases = historical_aliases()
    result = _scan_universe(
        universe,
        instrument_master(instruments),
        aliases,
        {
            "start": admission_date(start_date),
            "end": admission_date(end_date),
            "details_out": details_out,
            "max_examples": max_examples,
            "max_rows": max_rows,
        },
    )
    require_unchanged(inputs)
    counts = result["counts"]
    conflicts = any(counts.get(key, 0) for key in _CONFLICTS)
    unresolved = any(counts.get(key, 0) for key in _UNRESOLVED) or not result["rows_in_scope"]
    status = "conflict" if conflicts else "unresolved" if unresolved else "verified"
    reasons = ["current_master_does_not_certify_historical_pit"]
    if conflicts:
        reasons.append("security_interval_conflicts")
    if unresolved:
        reasons.append("security_lifecycle_unresolved")
    payload = {
        "schema_version": "marketdata.universe-admission.v1",
        "scope": scope,
        "bindings": {
            "universe_sha256": inputs[universe],
            "instruments_sha256": inputs[instruments],
            "mapping_sha256": mapping_identity(aliases),
            **owner_identity(),
        },
        "admission_status": status,
        "formal_eligible": False,
        "historical_pit_status": "unknown",
        "reasons": reasons,
        **result,
        "limitations": [
            "Current instrument snapshots are not historical point-in-time evidence.",
            "Code aliases do not certify economic listing lifetime or market membership.",
            "Verified admission_status covers these interval checks only, not formal eligibility.",
        ],
    }
    write_receipt(payload, out)
    return payload


def filter_snapshot_conflicts(universe: Any, instruments_file: str | Path) -> tuple[Any, dict]:
    """Opt-in candidate filtering; preserve unresolved rows and their negative qualification."""
    path = Path(instruments_file).resolve()
    digest = sha256_file(path)
    master, aliases = instrument_master(path), historical_aliases()
    categories = [
        classify_security(str(symbol), admission_date(day), master, aliases)
        for day, symbol in zip(universe["trade_date"], universe["symbol"], strict=True)
    ]
    counts = Counter(categories)
    keep = [category not in _CONFLICTS for category in categories]
    require_unchanged({path: digest})
    return universe.loc[keep].copy(), {
        "instruments_sha256": digest,
        "mapping_sha256": mapping_identity(aliases),
        "removed_conflict_rows": sum(counts[key] for key in _CONFLICTS),
        "unresolved_rows": sum(counts[key] for key in _UNRESOLVED),
        "counts": dict(sorted(counts.items())),
        "formal_eligible": False,
        "historical_pit_status": "unknown",
    }
