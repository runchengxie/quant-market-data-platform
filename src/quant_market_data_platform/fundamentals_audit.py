"""Read-only public fundamentals audit API; financial policies stay with the owner."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from .providers.tushare_a_share_fundamentals_support import (
    FieldValidationError as FieldValidationError,
)
from .providers.tushare_a_share_fundamentals_support import (
    PitProvenanceError as PitProvenanceError,
)
from .providers.tushare_a_share_fundamentals_support import (
    asset_integrity_checks as asset_integrity_checks,
)
from .providers.tushare_a_share_fundamentals_support import (
    manifest_seal_checks as manifest_seal_checks,
)
from .standardize.normalize import normalize_ts_code


def normalize_symbol(value: object) -> str:
    """Normalize a TuShare security identifier without accessing a provider."""
    return normalize_ts_code(value)


def resolve_manifest_control_path(root: str | Path, value: object) -> Path | None:
    """Resolve an optional manifest control path, including retained absolute paths.

    This is path resolution only, not a containment check or permission to mutate.
    """
    from .providers.tushare_a_share_fundamentals_support import _resolved_manifest_path

    return _resolved_manifest_path(Path(root).expanduser().resolve(), value)


def read_verified_raw_bundle(
    asset_dir: str | Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[Any]]:
    """Read a complete immutable raw-v2 bundle and return owner verification evidence.

    Returns metadata, completeness, observation contract and verified frames.
    No output, provider request or alias publication is performed.
    """
    from .providers.tushare_a_share_fundamentals_part02 import _revision_safe_raw_inputs

    root = Path(asset_dir).expanduser().resolve()
    metadata = yaml.safe_load((root / "manifest.yml").read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("Raw bundle manifest must be a mapping")
    completeness, observation, frames = _revision_safe_raw_inputs(root, metadata)
    return metadata, completeness, observation, frames


def select_fundamental_revisions(dataset: str, frame: Any) -> tuple[Any, int, int]:
    """Select owner-ranked revisions without filling missing values or changing input.

    The caller supplies normalized `symbol` and any observation identity columns.
    Company type and retrieval time remain identity dimensions when present.
    Conflicting surviving identities fail; identical duplicates collapse.
    """
    from .providers.tushare_a_share_fundamentals_part01 import DATASET_SPECS
    from .providers.tushare_a_share_fundamentals_part02 import (
        _assert_unambiguous_normalized_rows,
        _select_latest_provider_update,
    )
    from .providers.tushare_a_share_fundamentals_part03 import _normalized_identity_keys

    if dataset not in DATASET_SPECS:
        raise ValueError(f"Unsupported fundamentals dataset: {dataset}")
    candidate = frame.copy(deep=True)
    required = ["symbol", *(key for key in DATASET_SPECS[dataset].primary_keys if key != "ts_code")]
    missing = [key for key in required if key not in candidate]
    if missing:
        raise FieldValidationError(f"Missing fundamentals identity columns: {', '.join(missing)}")
    if candidate[required].isna().any().any() or any(
        candidate[key].astype(str).str.strip().eq("").any() for key in required
    ):
        raise FieldValidationError("Fundamentals identity values must be nonmissing and nonblank")
    keys = _normalized_identity_keys(dataset, DATASET_SPECS[dataset], candidate)
    selected, updates, announcements = _select_latest_provider_update(candidate, keys)
    _assert_unambiguous_normalized_rows(selected, keys)
    return selected.drop_duplicates(keys), updates, announcements


def read_statement_observation(
    entry: Mapping[str, Any], manifest: str | Path, *, available_delay_days: int = 1
) -> Any:
    """Verify a retained statement part and apply the owner's observation clock.

    Availability is max(disclosure, Shanghai retrieval date) plus calendar delay.
    This does not establish historical revision completeness or factor readiness.
    """
    from .statement_versions import _observation

    if type(available_delay_days) is not int or available_delay_days < 1:
        raise ValueError("Visibility delay must be a positive integer number of calendar days")
    return _observation(dict(entry), Path(manifest).expanduser().resolve(), available_delay_days)
