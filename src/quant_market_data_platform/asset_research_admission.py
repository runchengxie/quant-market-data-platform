"""Scoped calendar/date coverage receipts; extent alone cannot grant coverage."""

from __future__ import annotations

from dataclasses import dataclass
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
from .asset_admission_inventory import expected_sessions, inspect_partition_dates
from .published_assets import PublishedAssetContract
from .stored_coverage import trade_date_inventory, verified_stored_coverage


@dataclass(frozen=True)
class AssetAdmissionLimits:
    max_examples: int = 10
    max_files: int = 20_000
    max_rows: int = 5_000_000


def assess_asset_research_admission(  # noqa: PLR0913
    *,
    current_contract: str | Path,
    asset_key: str,
    calendar_file: str | Path,
    start_date: str,
    end_date: str,
    artifacts_root: str | Path | None = None,
    out: str | Path | None = None,
    limits: AssetAdmissionLimits = AssetAdmissionLimits(),
) -> dict[str, Any]:
    """Assess session/date coverage only, without accepting caller-asserted empty dates."""
    max_examples, max_files, max_rows = limits.max_examples, limits.max_files, limits.max_rows
    scope = admission_scope(start_date, end_date)
    if not 0 <= max_examples <= 100 or min(max_files, max_rows) < 1:
        raise ValueError("Invalid admission resource budget")
    contract = PublishedAssetContract.load(current_contract, artifacts_root=artifacts_root)
    snapshot = contract.capture([asset_key])
    ref = snapshot.assets[0]
    calendar = Path(calendar_file).resolve()
    calendar_digest = sha256_file(calendar)
    start, end = admission_date(start_date), admission_date(end_date)
    expected = expected_sessions(calendar, start, end)
    data = ref.resolve_data_path("data")
    inspection = inspect_partition_dates(
        data,
        {
            "start": start,
            "end": end,
            "max_files": max_files,
            "max_rows": max_rows,
        },
    )
    stored = ref.manifest.get("stored_coverage")
    extent_payload = {} if stored is None else {"stored_coverage": dict(stored)}
    extent = verified_stored_coverage(extent_payload, ref.manifest_path)
    missing = expected - inspection["observed"]
    unexpected = inspection["observed"] - expected
    invalid = inspection["invalid"] | unexpected
    status = "failed" if invalid else "unknown" if missing else "passed"
    reasons = []
    if missing:
        reasons.append("missing_sessions_without_hash_bound_empty_response_proof")
    if invalid:
        reasons.append("invalid_partition_dates")
    if extent["status"] != "verified":
        reasons.append("stored_extent_not_verified")
    identity = owner_identity()
    if identity["owner_revision"] is None:
        reasons.append("owner_revision_unknown")
    snapshot.validate_metadata()
    current = contract.capture([asset_key])
    if current.provenance_dict() != snapshot.provenance_dict():
        raise ValueError("Publication changed during admission assessment")
    require_unchanged({calendar: calendar_digest})
    if trade_date_inventory(data, max_files=max_files) != inspection["inventory"]:
        raise ValueError("Physical inventory changed during admission assessment")
    payload = {
        "schema_version": "marketdata.asset-research-admission.v1",
        "asset_key": asset_key,
        "scope": scope,
        "eligibility_scope": "partition_date_coverage",
        "bindings": {
            "manifest_sha256": ref.manifest_sha256,
            "contract_sha256": snapshot.contract_sha256,
            "inventory_sha256": inspection["inventory"]["inventory_sha256"],
            "calendar_sha256": calendar_digest,
            **identity,
        },
        "extent_status": extent["status"],
        "coverage_status": status,
        "stored_coverage_status": status,
        "formal_eligible": status == "passed"
        and extent["status"] == "verified"
        and bool(identity["owner_revision"]),
        "counts": {
            "expected_dates": len(expected),
            "observed_dates": len(inspection["observed"]),
            "missing_dates": len(missing),
            "invalid_dates": len(invalid),
            "accepted_empty_dates": 0,
            "rows_scanned": inspection["rows_scanned"],
        },
        "examples": {
            "missing_dates": sorted(missing)[:max_examples],
            "invalid_dates": sorted(invalid)[:max_examples],
        },
        "reasons": reasons,
        "historical_pit_status": "unknown",
        "limits": {"max_files": max_files, "max_rows": max_rows, "max_examples": max_examples},
        "limitations": [
            "Eligibility covers partition-date coverage only, not security rows or historical PIT.",
            "Physical inventory binds paths, sizes and modification times, not content hashes.",
            "No supported owner empty-response proof contract; empty-date assertions stay unknown.",
            "Calendar coverage uses the explicitly supplied SSE core calendar bytes.",
        ],
    }
    write_receipt(payload, out)
    return payload
