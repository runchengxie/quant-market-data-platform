from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest
import yaml
from test_tushare_a_share_clean import _baseline_row, _write_part, _write_st_history

from quant_market_data_platform.providers.tushare_a_share_clean import build_a_share_daily_clean


def test_build_binds_consumed_st_bytes_before_source_path_changes(tmp_path, monkeypatch):
    from quant_market_data_platform.standardize.tushare import a_share_daily_part02 as builder

    daily_dir = tmp_path / "daily"
    out_dir = tmp_path / "clean"
    _write_part(pd.DataFrame([_baseline_row()]), daily_dir, "20260522")
    history = _write_st_history(
        tmp_path,
        [{"ts_code": "600519.SH", "trade_date": "20260522", "available_from": "20260522"}],
    )
    receipt_path = history.with_name("st_history_reconstructed.receipt.json")
    receipt = json.loads(receipt_path.read_bytes())
    receipt.update(pit_class="reconstructed_pit", revision_safe=False)
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    consumed_history = hashlib.sha256(history.read_bytes()).hexdigest()
    consumed_receipt = hashlib.sha256(receipt_path.read_bytes()).hexdigest()
    builder_source = hashlib.sha256(Path(builder.__file__).read_bytes()).hexdigest()
    loader_source = hashlib.sha256(
        Path(builder._load_st_history.__code__.co_filename).read_bytes()
    ).hexdigest()
    read_part = builder._read_trade_date_part

    def replace_source_after_st_load(*args, **kwargs):
        _write_st_history(tmp_path, [])
        return read_part(*args, **kwargs)

    monkeypatch.setattr(builder, "_read_trade_date_part", replace_source_after_st_load)
    manifest = build_a_share_daily_clean(
        daily_dir=daily_dir, st_history_file=history, out_dir=out_dir
    )
    lineage = manifest["inputs"]["st_history_provenance"]
    assert lineage["history_sha256"] == consumed_history
    assert lineage["receipt_sha256"] == consumed_receipt
    assert lineage["receipt_schema_version"] == "market-data-platform.reconstructed-st-history.v2"
    assert lineage["start_date"] == lineage["end_date"] == "20260522"
    assert lineage["pit_class"] == "reconstructed_pit"
    assert lineage["revision_safe"] is False
    assert lineage["producer_code"] is None
    assert lineage["loader_code_sha256"] == loader_source
    assert manifest["build"]["code_sha256"] == builder_source
    assert hashlib.sha256(history.read_bytes()).hexdigest() != consumed_history
    assert hashlib.sha256(receipt_path.read_bytes()).hexdigest() != consumed_receipt
    output = pd.read_parquet(out_dir / "data" / "600519.SH.parquet")
    assert bool(output.loc[0, "is_st"])
    assert (
        yaml.safe_load((out_dir / "manifest.yml").read_text())["inputs"]["st_history_provenance"]
        == lineage
    )


def test_st_load_detects_in_place_change_during_parquet_read(tmp_path, monkeypatch):
    from quant_market_data_platform.standardize.tushare import a_share_daily_part01 as loader

    history = _write_st_history(tmp_path, [])
    read_parquet = pd.read_parquet

    def mutate_after_read(source, **kwargs):
        frame = read_parquet(source, **kwargs)
        history.write_bytes(history.read_bytes() + b"changed")
        return frame

    monkeypatch.setattr(loader.pd, "read_parquet", mutate_after_read)
    with pytest.raises(ValueError, match="ST history changed while being read"):
        loader._load_st_history(history, ["20260522"])


def test_st_load_without_history_keeps_provenance_unknown():
    from quant_market_data_platform.standardize.tushare.a_share_daily_part01 import _load_st_history

    assert _load_st_history(None, ["20260522"]) == (None, None)


def test_st_load_missing_receipt_never_creates_provenance(tmp_path):
    from quant_market_data_platform.standardize.tushare.a_share_daily_part01 import _load_st_history

    history = _write_st_history(tmp_path, [])
    history.with_name("st_history_reconstructed.receipt.json").unlink()
    with pytest.raises(FileNotFoundError):
        _load_st_history(history, ["20260522"])


def test_st_load_empty_receipt_does_not_certify_input(tmp_path):
    from quant_market_data_platform.standardize.tushare.a_share_daily_part01 import _load_st_history

    history = _write_st_history(tmp_path, [])
    history.with_name("st_history_reconstructed.receipt.json").write_text("")
    with pytest.raises(json.JSONDecodeError):
        _load_st_history(history, ["20260522"])


def test_st_provenance_retains_receipt_producer_without_substitution(tmp_path):
    from quant_market_data_platform.standardize.tushare.a_share_daily_part01 import _load_st_history

    history = _write_st_history(tmp_path, [])
    receipt_path = history.with_name("st_history_reconstructed.receipt.json")
    receipt = json.loads(receipt_path.read_bytes())
    producer = {"code_sha256": "a" * 64, "source_revision": "b" * 40}
    receipt["producer_code"] = producer
    receipt_path.write_text(json.dumps(receipt))
    by_date, lineage = _load_st_history(history, ["20260522"])
    assert by_date == {}
    assert lineage is not None
    assert lineage["producer_code"] == producer
    assert lineage["pit_class"] is None
    assert lineage["revision_safe"] is None


def test_st_load_reads_verified_handle_after_source_path_is_replaced(tmp_path, monkeypatch):
    from quant_market_data_platform.standardize.tushare import a_share_daily_part01 as loader

    history = _write_st_history(
        tmp_path,
        [{"ts_code": "600519.SH", "trade_date": "20260522", "available_from": "20260522"}],
    )
    replacement_dir = tmp_path / "replacement"
    replacement_dir.mkdir()
    replacement = _write_st_history(replacement_dir, [])
    consumed_hash = hashlib.sha256(history.read_bytes()).hexdigest()
    file_digest = hashlib.file_digest

    def replace_path_after_hash(source, algorithm):
        result = file_digest(source, algorithm)
        if replacement.exists():
            replacement.replace(history)
        return result

    monkeypatch.setattr(loader.hashlib, "file_digest", replace_path_after_hash)
    by_date, lineage = loader._load_st_history(history, ["20260522"])
    assert by_date is not None and lineage is not None
    assert by_date["20260522"]["ts_code"].tolist() == ["600519.SH"]
    assert lineage["history_sha256"] == consumed_hash
    assert hashlib.sha256(history.read_bytes()).hexdigest() != consumed_hash
