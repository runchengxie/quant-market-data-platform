"""Offline declared index semantics; file identity never certifies historical truth."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .admission_common import owner_identity, require_unchanged, sha256_file
from .published_assets import PublishedAssetContract

KINDS = frozenset({"price", "gross_total_return", "net_total_return", "constituent_weights"})
_FIELDS = frozenset(
    {
        "schema_version",
        "asset_sha256",
        "series_id",
        "index_code",
        "series_kind",
        "currency",
        "unit",
        "dividend_basis",
        "tax_basis",
        "reinvestment",
        "methodology_version",
        "evidence",
    }
)
_ROLES = frozenset({"methodology", "calendar", "membership", "availability", "revision"})


def _evidence_file(path: Path, roots: tuple[Path, ...], *, limit: int) -> Path:
    try:
        real = path.resolve(strict=True)
    except OSError as exc:
        raise ValueError("Missing evidence file") from exc
    if not any(real.is_relative_to(root) for root in roots):
        raise ValueError("Evidence path escapes allowed root")
    if not real.is_file() or real.stat().st_size > limit:
        raise ValueError("Evidence file exceeds limit or is not a regular file")
    return real


def _hash(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("Invalid evidence hash")
    return value


def _declaration(path: Path, roots: tuple[Path, ...]) -> tuple[Path, dict[str, Any], str]:
    real = _evidence_file(path, roots, limit=1024 * 1024)
    raw = real.read_bytes()
    value = json.loads(raw)
    if not isinstance(value, dict) or set(value) - _FIELDS:
        raise ValueError("Unsupported declaration fields")
    if value.get("schema_version") != "marketdata.index-series-declaration.v1":
        raise ValueError("Unsupported declaration schema")
    for field in ("series_id", "index_code", "currency", "unit"):
        if not isinstance(value.get(field), str) or not value[field].strip():
            raise ValueError(f"Missing declaration field: {field}")
    if value.get("series_kind") not in KINDS:
        raise ValueError("Unsupported series kind")
    return real, value, hashlib.sha256(raw).hexdigest()


def _references(value: object, declaration: Path, roots: tuple[Path, ...]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) - _ROLES:
        raise ValueError("Unsupported evidence roles")
    bound = {}
    for role, reference in value.items():
        if not isinstance(reference, dict) or set(reference) != {"path", "sha256"}:
            raise ValueError("Invalid evidence reference")
        if not isinstance(reference["path"], str) or not reference["path"]:
            raise ValueError("Invalid evidence file path")
        path = _evidence_file(declaration.parent / reference["path"], roots, limit=4 * 1024 * 1024)
        expected = _hash(reference["sha256"])
        actual = sha256_file(path)
        if actual != expected:
            raise ValueError("Evidence hash mismatch")
        bound[role] = {"path": str(path), "sha256": actual}
    return bound


def _classification(value: dict[str, Any], asset_key: str, required_kind: str | None):
    kind = value["series_kind"]
    reasons = []
    conflicts = []
    if asset_key in {"index_weight", "index_weight_daily"} and kind != "constituent_weights":
        conflicts.append("known_weight_asset_kind_conflict")
    if required_kind is not None and required_kind != kind:
        conflicts.append("required_series_kind_conflict")
    for name in ("methodology_version",):
        if not isinstance(value.get(name), str) or not value[name].strip():
            reasons.append(f"missing_{name}")
    if kind in {"gross_total_return", "net_total_return"}:
        for name in ("dividend_basis", "tax_basis", "reinvestment"):
            if not isinstance(value.get(name), str) or not value[name].strip():
                reasons.append(f"missing_{name}")
    for role in ("methodology", "calendar"):
        if role not in value["evidence"]:
            reasons.append(f"missing_{role}_evidence")
    status = "conflict" if conflicts else "unresolved" if reasons else "declared"
    return status, conflicts + reasons


def assess_index_series_semantics(  # noqa: PLR0913
    *,
    current_contract: str | Path,
    asset_key: str,
    declaration_file: str | Path,
    evidence_roots: list[Path],
    required_kind: str | None = None,
    artifacts_root: str | Path | None = None,
) -> dict[str, Any]:
    """Return a declaration/identity receipt; phase one always denies SC021 admission."""
    if required_kind is not None and required_kind not in KINDS:
        raise ValueError("Unsupported required series kind")
    roots = tuple(Path(p).resolve(strict=True) for p in evidence_roots)
    if not roots or any(not p.is_dir() for p in roots):
        raise ValueError("Explicit evidence roots must be directories")
    declaration, value, declaration_sha = _declaration(Path(declaration_file), roots)
    refs = _references(value.get("evidence"), declaration, roots)
    contract = PublishedAssetContract.load(current_contract, artifacts_root=artifacts_root)
    snapshot = contract.capture([asset_key])
    ref = snapshot.assets[0]
    asset = ref.resolve_data_path()
    if not asset.is_file() or asset.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Semantic admission requires a single asset file of at most 64 MiB")
    actual = sha256_file(asset)
    if _hash(value.get("asset_sha256")) != actual:
        raise ValueError("Declared asset hash mismatch")
    if ref.manifest.get("sha256") not in (None, actual):
        raise ValueError("Manifest asset hash mismatch")
    kind_key = ref.manifest.get("dataset", ref.key)
    if kind_key not in {"index_weight", "index_weight_daily"}:
        kind_key = ref.key
    status, reasons = _classification(value, str(kind_key), required_kind)
    bindings = {
        declaration: declaration_sha,
        asset: actual,
        snapshot.contract_path: snapshot.contract_sha256,
    }
    bindings.update({Path(v["path"]): v["sha256"] for v in refs.values()})
    identity = owner_identity()
    snapshot.validate_metadata()
    require_unchanged(bindings)
    return {
        "schema_version": "marketdata.index-series-semantics.v1",
        "semantic_status": status,
        "declared_semantics": value,
        "evidence_status": "hash_verified_not_authenticated",
        "evidence_bindings": refs,
        "coverage_status": "unknown",
        "membership_status": "unknown",
        "availability_status": "unknown",
        "revision_status": "unknown",
        "historical_pit_status": "unknown",
        "sc021_eligible": False,
        "reasons": reasons + ["phase1_identity_and_declaration_only"],
        "bindings": {
            "asset_key": ref.key,
            "asset_sha256": actual,
            "declaration_sha256": declaration_sha,
            "contract_sha256": snapshot.contract_sha256,
            "manifest_sha256": ref.manifest_sha256,
            **identity,
        },
        "limitations": [
            "Evidence hashes identify bytes, not document authenticity or methodology truth.",
            "No calendar coverage, historical availability or total-return arithmetic is verified.",
            "No provider requests, publication, event calculation or financial execution occurs.",
        ],
    }
