from __future__ import annotations

import hashlib
import json

import pytest

from quant_market_data_platform.index_series_semantics import assess_index_series_semantics


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(tmp_path, kind="gross_total_return", asset_key="index_series"):
    root = tmp_path / "evidence"
    root.mkdir()
    data = tmp_path / "series.bin"
    data.write_bytes(b"synthetic index data, not real returns")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"dataset": asset_key, "status": "completed", "sha256": sha(data)})
    )
    contract = tmp_path / "current.json"
    contract.write_text(
        json.dumps(
            {
                "contract": {
                    "name": "a_share_current",
                    "version": 1,
                    "market": "a_share",
                    "provider": "tushare",
                    "artifacts_root": str(tmp_path),
                },
                "assets": {
                    asset_key: {
                        "alias_path": str(data),
                        "manifest_path": str(manifest),
                        "exists": True,
                    }
                },
            }
        )
    )
    evidence = {}
    for role in ("methodology", "calendar"):
        p = root / (role + ".txt")
        p.write_text("synthetic declaration, no authenticity certification")
        evidence[role] = {"path": p.name, "sha256": sha(p)}
    declaration = root / "declaration.json"
    payload = {
        "schema_version": "marketdata.index-series-declaration.v1",
        "asset_sha256": sha(data),
        "series_id": "synthetic",
        "index_code": "TEST",
        "series_kind": kind,
        "currency": "CNY",
        "unit": "index_points",
        "dividend_basis": "gross",
        "tax_basis": "no_tax",
        "reinvestment": "ex_date",
        "methodology_version": "fixture-v1",
        "evidence": evidence,
    }
    declaration.write_text(json.dumps(payload))
    return (
        {
            "current_contract": contract,
            "asset_key": asset_key,
            "declaration_file": declaration,
            "evidence_roots": [root],
        },
        payload,
        data,
    )


def rewrite(args, payload):
    args["declaration_file"].write_text(json.dumps(payload))


@pytest.mark.parametrize(
    "kind", ["price", "gross_total_return", "net_total_return", "constituent_weights"]
)
def test_valid_declarations_remain_unverified_and_never_sc021(tmp_path, kind):
    args, _, _ = inputs(tmp_path, kind)
    result = assess_index_series_semantics(**args)
    assert result["schema_version"] == "marketdata.index-series-semantics.v1"
    assert result["semantic_status"] == "declared"
    assert result["sc021_eligible"] is False
    for key in ("coverage_status", "membership_status", "availability_status", "revision_status"):
        assert result[key] == "unknown"
    assert result["evidence_status"] == "hash_verified_not_authenticated"
    assert result["bindings"]["asset_sha256"]


def test_known_weights_cannot_be_declared_total_return(tmp_path):
    args, _, _ = inputs(tmp_path, asset_key="index_weight")
    result = assess_index_series_semantics(**args)
    assert result["semantic_status"] == "conflict"
    assert "known_weight_asset_kind_conflict" in result["reasons"]
    assert result["sc021_eligible"] is False


def test_price_is_not_requested_total_return(tmp_path):
    args, _, _ = inputs(tmp_path, "price")
    result = assess_index_series_semantics(**args, required_kind="gross_total_return")
    assert result["semantic_status"] == "conflict"


@pytest.mark.parametrize(
    "field", ["dividend_basis", "tax_basis", "reinvestment", "methodology_version"]
)
def test_incomplete_total_return_semantics_unknown(tmp_path, field):
    args, payload, _ = inputs(tmp_path)
    payload.pop(field)
    rewrite(args, payload)
    result = assess_index_series_semantics(**args)
    assert result["semantic_status"] == "unresolved"
    assert result["sc021_eligible"] is False


@pytest.mark.parametrize("fault", ["missing", "wrong_hash", "escape", "symlink"])
def test_evidence_rejects_missing_wrong_hash_and_realpath_escape(tmp_path, fault):
    args, payload, _ = inputs(tmp_path)
    ref = payload["evidence"]["methodology"]
    if fault == "missing":
        ref["path"] = "absent"
    elif fault == "wrong_hash":
        ref["sha256"] = "0" * 64
    else:
        outside = tmp_path / "outside"
        outside.write_text("outside")
        if fault == "symlink":
            link = args["evidence_roots"][0] / "link"
            link.symlink_to(outside)
            ref["path"] = "link"
        else:
            ref["path"] = "../outside"
        ref["sha256"] = sha(outside)
    rewrite(args, payload)
    with pytest.raises(ValueError, match="evidence|hash|file|root"):
        assess_index_series_semantics(**args)


def test_asset_binding_mismatch_rejected(tmp_path):
    args, payload, _ = inputs(tmp_path)
    payload["asset_sha256"] = "0" * 64
    rewrite(args, payload)
    with pytest.raises(ValueError, match="asset.*hash"):
        assess_index_series_semantics(**args)


def test_no_caller_asserted_coverage_or_pit(tmp_path):
    args, payload, _ = inputs(tmp_path)
    payload["coverage_status"] = "passed"
    payload["historical_pit_status"] = "verified"
    rewrite(args, payload)
    with pytest.raises(ValueError, match="Unsupported"):
        assess_index_series_semantics(**args)


def test_missing_calendar_reference_is_unresolved(tmp_path):
    args, payload, _ = inputs(tmp_path)
    payload["evidence"].pop("calendar")
    rewrite(args, payload)
    assert assess_index_series_semantics(**args)["semantic_status"] == "unresolved"


def test_metadata_mutation_detected(tmp_path, monkeypatch):
    from quant_market_data_platform import index_series_semantics as module

    args, _, _ = inputs(tmp_path)
    original = module.owner_identity

    def mutate():
        args["current_contract"].write_text("{}")
        return original()

    monkeypatch.setattr(module, "owner_identity", mutate)
    with pytest.raises(ValueError, match="changed"):
        module.assess_index_series_semantics(**args)


def test_manifest_weight_dataset_blocks_renamed_asset_key(tmp_path):
    args, _, _ = inputs(tmp_path)
    manifest = tmp_path / "manifest.json"
    payload = json.loads(manifest.read_text())
    payload["dataset"] = "index_weight_daily"
    manifest.write_text(json.dumps(payload))
    assert assess_index_series_semantics(**args)["semantic_status"] == "conflict"


def test_no_input_mutation_on_success(tmp_path):
    args, _, data = inputs(tmp_path)
    paths = [args["current_contract"], args["declaration_file"], data, tmp_path / "manifest.json"]
    before = {p: p.read_bytes() for p in paths}
    assess_index_series_semantics(**args)
    assert {p: p.read_bytes() for p in paths} == before
