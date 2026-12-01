"""Public audit readers retain owner revision and observation semantics."""

import hashlib

import pandas as pd
import pytest
import yaml

from quant_market_data_platform.fundamentals_audit import (
    FieldValidationError,
    PitProvenanceError,
    asset_integrity_checks,
    manifest_seal_checks,
    normalize_symbol,
    read_statement_observation,
    read_verified_raw_bundle,
    resolve_manifest_control_path,
    select_fundamental_revisions,
)


def test_revision_selection_preserves_latest_missing_and_does_not_mutate():
    frame = pd.DataFrame(
        {
            "symbol": ["000001.SZ"] * 2,
            "end_date": ["20231231"] * 2,
            "ann_date": ["20240301"] * 2,
            "update_flag": ["0", "1"],
            "roa": [2.0, float("nan")],
        }
    )
    before = frame.copy(deep=True)
    selected, updates, announcements = select_fundamental_revisions("fina_indicator", frame)
    assert len(selected) == 1 and selected.roa.isna().all()
    assert updates == 1 and announcements == 0
    pd.testing.assert_frame_equal(frame, before)


def test_conflicting_revision_identity_is_rejected():
    frame = pd.DataFrame(
        {
            "symbol": ["000001.SZ"] * 2,
            "end_date": ["20231231"] * 2,
            "ann_date": ["20240301"] * 2,
            "roa": [1.0, 2.0],
        }
    )
    with pytest.raises(FieldValidationError, match="ambiguous"):
        select_fundamental_revisions("fina_indicator", frame)


def test_unknown_dataset_is_rejected():
    with pytest.raises(ValueError, match="dataset"):
        select_fundamental_revisions("unknown", pd.DataFrame())


@pytest.mark.parametrize("field", ["symbol", "end_date", "report_type"])
@pytest.mark.parametrize("bad", ["absent", None, ""])
def test_incomplete_statement_identity_cannot_collapse_distinct_records(field, bad):
    frame = pd.DataFrame(
        {
            "symbol": ["000001.SZ"],
            "end_date": ["20231231"],
            "report_type": ["1"],
            "f_ann_date": ["20240301"],
        }
    )
    if bad == "absent":
        frame = frame.drop(columns=field)
    else:
        frame[field] = bad
    with pytest.raises(FieldValidationError, match="identity"):
        select_fundamental_revisions("income", frame)


@pytest.mark.parametrize("disclosure", [None, ""])
def test_optional_disclosure_missingness_is_retained_for_downstream_diagnostics(disclosure):
    frame = pd.DataFrame(
        {
            "symbol": ["000001.SZ", "000002.SZ"],
            "end_date": ["20231231"] * 2,
            "report_type": ["1"] * 2,
            "f_ann_date": ["20240301", disclosure],
            "n_income": [1.0, 2.0],
        }
    )
    selected, _, _ = select_fundamental_revisions("income", frame)
    pd.testing.assert_frame_equal(selected, frame)
    selected, _, _ = select_fundamental_revisions("income", frame.drop(columns="f_ann_date"))
    assert len(selected) == 2 and "f_ann_date" not in selected


def test_observation_uses_retrieval_clock_and_rejects_tampering(tmp_path):
    path = tmp_path / "part.parquet"
    pd.DataFrame(
        {
            "ts_code": ["000001.SZ"],
            "end_date": ["20231231"],
            "ann_date": ["20240301"],
            "report_type": ["1"],
        }
    ).to_parquet(path)
    manifest = tmp_path / "manifest.yml"
    manifest.write_text("status: completed\n")
    entry = {
        "endpoint": "income",
        "path": path.name,
        "rows": 1,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "retrieved_at": "2026-11-20T23:00:00+00:00",
    }
    before = path.read_bytes(), manifest.read_bytes()
    result = read_statement_observation(entry, manifest, available_delay_days=1)
    assert result.available_from.tolist() == ["20261122"]
    assert before == (path.read_bytes(), manifest.read_bytes())
    with pytest.raises(ValueError, match="delay"):
        read_statement_observation(entry, manifest, available_delay_days=0)
    path.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        read_statement_observation(entry, manifest)


@pytest.mark.parametrize("invalid_delay", [0, 1.5, True])
def test_invalid_delay_is_rejected_before_reading_input(tmp_path, invalid_delay):
    with pytest.raises(ValueError, match="delay"):
        read_statement_observation({}, tmp_path / "missing", available_delay_days=invalid_delay)


def test_incomplete_bundle_and_unsealed_asset_fail_closed(tmp_path):
    (tmp_path / "manifest.yml").write_text(yaml.safe_dump({"status": "failed", "parts": []}))
    with pytest.raises(PitProvenanceError, match="complete observed raw bundle"):
        read_verified_raw_bundle(tmp_path)
    assert not all(asset_integrity_checks(tmp_path, {}).values())
    assert not all(manifest_seal_checks(tmp_path).values())


def test_public_control_resolution_and_symbol_normalization(tmp_path):
    assert normalize_symbol("000001.SZ") == "000001.SZ"
    assert resolve_manifest_control_path(tmp_path, "state.json") == tmp_path / "state.json"
    assert resolve_manifest_control_path(tmp_path, None) is None


def test_verified_bundle_preserves_owner_receipts_and_detects_content_change(tmp_path):
    from test_tushare_a_share_fundamentals import _write_raw_income

    root = _write_raw_income(tmp_path)
    before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    metadata, completeness, observation, frames = read_verified_raw_bundle(root)
    assert metadata["immutable_snapshot"] is True
    assert completeness["production_eligible"] is True
    assert observation
    assert sum(len(frame) for frame in frames) == 4
    assert before == {path: path.read_bytes() for path in before}
    next(root.rglob("*.parquet")).write_bytes(b"tampered")
    with pytest.raises(PitProvenanceError):
        read_verified_raw_bundle(root)
