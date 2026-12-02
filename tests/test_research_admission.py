from __future__ import annotations

import json

import pandas as pd
import pytest
import yaml


def _universe_inputs(tmp_path):
    universe = tmp_path / "universe.csv"
    pd.DataFrame(
        {
            "trade_date": ["20200102"] * 6,
            "symbol": [
                "000001.SZ",
                "000002.SZ",
                "000043.SZ",
                "300114.SZ",
                "920001.BJ",
                "999999.SZ",
            ],
            "selected": [1] * 6,
            "liq_metric": [100] * 6,
        }
    ).to_csv(universe, index=False)
    instruments = tmp_path / "instruments.parquet"
    pd.DataFrame(
        [
            {"ts_code": "000001.SZ", "list_date": "19900101", "delist_date": None},
            {"ts_code": "000002.SZ", "list_date": "19900101", "delist_date": "20200101"},
            {"ts_code": "001914.SZ", "list_date": "19900101", "delist_date": None},
            {"ts_code": "302132.SZ", "list_date": "20090101", "delist_date": None},
            {"ts_code": "920001.BJ", "list_date": "20210101", "delist_date": None},
        ]
    ).to_parquet(instruments)
    return universe, instruments


def test_universe_classifies_lifetime_alias_and_unknown_without_pit_claim(tmp_path):
    from quant_market_data_platform.universe_admission import assess_universe_admission

    universe, instruments = _universe_inputs(tmp_path)
    result = assess_universe_admission(
        by_date_file=universe,
        instruments_file=instruments,
        start_date="20200101",
        end_date="20200103",
        max_examples=1,
    )
    assert result["schema_version"] == "marketdata.universe-admission.v1"
    assert result["admission_status"] == "conflict"
    assert result["historical_pit_status"] == "unknown"
    assert result["formal_eligible"] is False
    assert result["counts"] == {
        "within_snapshot_interval": 1,
        "post_delist": 1,
        "expired_historical_alias": 1,
        "valid_historical_alias": 1,
        "pre_listing_unresolved": 1,
        "unknown_security": 1,
    }
    assert all(len(rows) <= 1 for rows in result["examples"].values())
    assert len(result["bindings"]["universe_sha256"]) == 64
    assert result["scope"] == {"start_date": "2020-01-01", "end_date": "2020-01-03"}


@pytest.mark.parametrize("start,end", [("20200230", "20200301"), ("20200103", "20200101")])
def test_universe_rejects_invalid_scope(tmp_path, start, end):
    from quant_market_data_platform.universe_admission import assess_universe_admission

    universe, instruments = _universe_inputs(tmp_path)
    with pytest.raises(ValueError, match="date|scope"):
        assess_universe_admission(
            by_date_file=universe, instruments_file=instruments, start_date=start, end_date=end
        )


def test_universe_rejects_duplicate_master_and_does_not_overwrite_inputs(tmp_path):
    from quant_market_data_platform.universe_admission import assess_universe_admission

    universe, instruments = _universe_inputs(tmp_path)
    frame = pd.read_parquet(instruments)
    pd.concat([frame, frame.iloc[:1]]).to_parquet(instruments)
    with pytest.raises(ValueError, match="duplicate"):
        assess_universe_admission(
            by_date_file=universe,
            instruments_file=instruments,
            start_date="20200101",
            end_date="20200103",
        )


def _asset_inputs(tmp_path, days):
    from quant_market_data_platform.stored_coverage import trade_date_inventory

    asset = tmp_path / "asset"
    for day in days:
        directory = asset / "data" / f"trade_date={day}"
        directory.mkdir(parents=True)
        pd.DataFrame({"trade_date": [day], "ts_code": ["000001.SZ"]}).to_parquet(
            directory / "part.parquet"
        )
    manifest = asset / "manifest.yml"
    manifest.write_text(
        yaml.safe_dump(
            {
                "dataset": "moneyflow",
                "status": "completed",
                "query": {"start_date": "20240103", "end_date": "20240103"},
                "stored_coverage": trade_date_inventory(asset / "data"),
            }
        )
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
                    "moneyflow": {
                        "alias_path": str(asset),
                        "manifest_path": str(manifest),
                        "exists": True,
                    }
                },
            }
        )
    )
    calendar = tmp_path / "calendar.csv"
    pd.DataFrame({"cal_date": ["20240102", "20240103"], "is_open": [1, 1]}).to_csv(
        calendar, index=False
    )
    return contract, calendar, manifest


def test_exact_extent_does_not_establish_calendar_coverage(tmp_path):
    from quant_market_data_platform.asset_research_admission import assess_asset_research_admission

    contract, calendar, _ = _asset_inputs(tmp_path, ["20240103"])
    result = assess_asset_research_admission(
        current_contract=contract,
        asset_key="moneyflow",
        calendar_file=calendar,
        start_date="20240102",
        end_date="20240103",
    )
    assert result["schema_version"] == "marketdata.asset-research-admission.v1"
    assert result["extent_status"] == "verified"
    assert result["coverage_status"] == "unknown"
    assert result["formal_eligible"] is False
    assert result["counts"]["missing_dates"] == 1
    assert result["counts"]["accepted_empty_dates"] == 0
    assert result["examples"]["missing_dates"] == ["20240102"]


def test_asset_verifies_explicit_session_scope_and_preserves_query(tmp_path, monkeypatch):
    from quant_market_data_platform.asset_research_admission import assess_asset_research_admission

    contract, calendar, manifest = _asset_inputs(tmp_path, ["20240102", "20240103"])
    monkeypatch.setattr(
        "quant_market_data_platform.asset_research_admission.owner_identity",
        lambda: {"owner_revision": "a" * 40, "source_dirty": False},
    )
    before = manifest.read_bytes()
    result = assess_asset_research_admission(
        current_contract=contract,
        asset_key="moneyflow",
        calendar_file=calendar,
        start_date="20240102",
        end_date="20240103",
    )
    assert result["coverage_status"] == "passed"
    assert result["formal_eligible"] is True
    assert result["bindings"]["manifest_sha256"]
    assert result["bindings"]["calendar_sha256"]
    assert manifest.read_bytes() == before


def test_asserted_empty_dates_do_not_resolve_missing_sessions(tmp_path):
    from quant_market_data_platform.asset_research_admission import assess_asset_research_admission

    contract, calendar, manifest = _asset_inputs(tmp_path, ["20240103"])
    payload = yaml.safe_load(manifest.read_text())
    payload["empty_dates"] = ["20240102"]
    manifest.write_text(yaml.safe_dump(payload))
    result = assess_asset_research_admission(
        current_contract=contract,
        asset_key="moneyflow",
        calendar_file=calendar,
        start_date="20240102",
        end_date="20240103",
    )
    assert result["formal_eligible"] is False
    assert result["counts"]["accepted_empty_dates"] == 0


def test_universe_detects_input_mutation(tmp_path, monkeypatch):
    from quant_market_data_platform import universe_admission

    universe, instruments = _universe_inputs(tmp_path)
    original = universe_admission.instrument_master

    def changing_master(path):
        result = original(path)
        universe.write_text(universe.read_text() + "20200102,000001.SZ,1,10\n")
        return result

    monkeypatch.setattr(universe_admission, "instrument_master", changing_master)
    with pytest.raises(ValueError, match="changed"):
        universe_admission.assess_universe_admission(
            by_date_file=universe,
            instruments_file=instruments,
            start_date="20200101",
            end_date="20200103",
        )


def test_universe_mapping_rejects_ambiguous_intervals(tmp_path, monkeypatch):
    from quant_market_data_platform import universe_admission_rules as rules
    from quant_market_data_platform.universe_admission import assess_universe_admission

    universe, instruments = _universe_inputs(tmp_path)
    aliases = rules.HISTORICAL_CODE_TRANSITIONS
    monkeypatch.setattr(rules, "HISTORICAL_CODE_TRANSITIONS", (*aliases, aliases[0]))
    with pytest.raises(ValueError, match="mapping"):
        assess_universe_admission(
            by_date_file=universe,
            instruments_file=instruments,
            start_date="20200101",
            end_date="20200103",
        )


def test_universe_scope_counts_only_requested_rows_and_refuses_output_reuse(tmp_path):
    from quant_market_data_platform.universe_admission import assess_universe_admission

    universe, instruments = _universe_inputs(tmp_path)
    result = assess_universe_admission(
        by_date_file=universe,
        instruments_file=instruments,
        start_date="20200103",
        end_date="20200103",
    )
    assert result["rows_in_scope"] == 0
    assert result["admission_status"] == "unresolved"
    before = universe.read_bytes()
    with pytest.raises(FileExistsError):
        assess_universe_admission(
            by_date_file=universe,
            instruments_file=instruments,
            start_date="20200101",
            end_date="20200103",
            out=universe,
        )
    assert universe.read_bytes() == before


def test_partition_content_date_mismatch_is_failed(tmp_path):
    from quant_market_data_platform.asset_research_admission import assess_asset_research_admission

    contract, calendar, _ = _asset_inputs(tmp_path, ["20240102", "20240103"])
    path = tmp_path / "asset/data/trade_date=20240102/part.parquet"
    pd.DataFrame({"trade_date": ["20240103"]}).to_parquet(path)
    result = assess_asset_research_admission(
        current_contract=contract,
        asset_key="moneyflow",
        calendar_file=calendar,
        start_date="20240102",
        end_date="20240103",
    )
    assert result["stored_coverage_status"] == "failed"
    assert result["counts"]["invalid_dates"] == 1
    assert result["formal_eligible"] is False


def test_asset_refuses_narrow_calendar(tmp_path):
    from quant_market_data_platform.asset_research_admission import assess_asset_research_admission

    contract, calendar, _ = _asset_inputs(tmp_path, ["20240103"])
    with pytest.raises(ValueError, match="calendar"):
        assess_asset_research_admission(
            current_contract=contract,
            asset_key="moneyflow",
            calendar_file=calendar,
            start_date="20240101",
            end_date="20240103",
        )


def test_admission_cli_returns_receipt_and_nonzero_for_unqualified_universe(tmp_path, capsys):
    from quant_market_data_platform.cli import main

    universe, instruments = _universe_inputs(tmp_path)
    status = main(
        [
            "tushare",
            "assess-universe-admission",
            "--by-date-file",
            str(universe),
            "--instruments-file",
            str(instruments),
            "--start-date",
            "20200101",
            "--end-date",
            "20200103",
        ]
    )
    assert status == 1
    assert json.loads(capsys.readouterr().out)["formal_eligible"] is False


def test_asset_cli_emits_distinct_coverage_status(tmp_path, capsys):
    from quant_market_data_platform.cli import main

    contract, calendar, _ = _asset_inputs(tmp_path, ["20240103"])
    status = main(
        [
            "contract",
            "assess-research-admission",
            "--current-contract",
            str(contract),
            "--asset",
            "moneyflow",
            "--calendar-file",
            str(calendar),
            "--start-date",
            "20240102",
            "--end-date",
            "20240103",
        ]
    )
    assert status == 1
    assert json.loads(capsys.readouterr().out)["stored_coverage_status"] == "unknown"


def test_asset_rejects_inventory_drift_during_scan(tmp_path, monkeypatch):
    from quant_market_data_platform import asset_research_admission as admission

    contract, calendar, _ = _asset_inputs(tmp_path, ["20240102", "20240103"])
    original = admission.inspect_partition_dates

    def changing_inventory(data, options):
        result = original(data, options)
        (data / "trade_date=20240102/part.parquet").touch()
        return result

    monkeypatch.setattr(admission, "inspect_partition_dates", changing_inventory)
    with pytest.raises(ValueError, match="inventory changed"):
        admission.assess_asset_research_admission(
            current_contract=contract,
            asset_key="moneyflow",
            calendar_file=calendar,
            start_date="20240102",
            end_date="20240103",
        )


def test_asset_inventory_stops_at_file_budget(tmp_path):
    from quant_market_data_platform.stored_coverage import trade_date_inventory

    _asset_inputs(tmp_path, ["20240102", "20240103"])
    with pytest.raises(ValueError, match="file budget"):
        trade_date_inventory(tmp_path / "asset/data", max_files=1)


def test_universe_audit_enforces_row_budget_and_unique_selection(tmp_path):
    from quant_market_data_platform.universe_admission import assess_universe_admission

    universe, instruments = _universe_inputs(tmp_path)
    with pytest.raises(ValueError, match="row budget"):
        assess_universe_admission(
            by_date_file=universe,
            instruments_file=instruments,
            start_date="20200101",
            end_date="20200103",
            max_rows=1,
        )
    universe.write_text(universe.read_text() + "20200102,000001.SZ,1,100\n")
    result = assess_universe_admission(
        by_date_file=universe,
        instruments_file=instruments,
        start_date="20200101",
        end_date="20200103",
    )
    assert result["counts"]["duplicate_selection"] == 1
    assert result["admission_status"] == "conflict"


def test_asset_rejects_alias_change_even_when_old_target_remains_intact(tmp_path, monkeypatch):
    import shutil

    from quant_market_data_platform import asset_research_admission as admission

    contract, calendar, _ = _asset_inputs(tmp_path, ["20240102", "20240103"])
    old = tmp_path / "asset"
    new = tmp_path / "next"
    shutil.copytree(old, new)
    alias = tmp_path / "current-asset"
    alias.symlink_to(old, target_is_directory=True)
    payload = json.loads(contract.read_text())
    payload["assets"]["moneyflow"]["alias_path"] = str(alias)
    payload["assets"]["moneyflow"]["manifest_path"] = str(alias / "manifest.yml")
    contract.write_text(json.dumps(payload))
    original = admission.inspect_partition_dates

    def changing_alias(data, options):
        result = original(data, options)
        alias.unlink()
        alias.symlink_to(new, target_is_directory=True)
        return result

    monkeypatch.setattr(admission, "inspect_partition_dates", changing_alias)
    with pytest.raises(ValueError, match="Publication changed"):
        admission.assess_asset_research_admission(
            current_contract=contract,
            asset_key="moneyflow",
            calendar_file=calendar,
            start_date="20240102",
            end_date="20240103",
        )


@pytest.mark.parametrize("kind", ["parquet", "csv"])
def test_calendar_rejects_excess_rows_before_content_conversion(tmp_path, monkeypatch, kind):
    from types import SimpleNamespace

    import pyarrow.parquet as pq

    from quant_market_data_platform.asset_admission_inventory import expected_sessions

    path = tmp_path / f"calendar.{kind}"
    if kind == "parquet":
        path.write_bytes(b"synthetic metadata fixture")
        monkeypatch.setattr(
            pq,
            "ParquetFile",
            lambda _: SimpleNamespace(
                metadata=SimpleNamespace(num_rows=100_001),
                schema_arrow=SimpleNamespace(names=["cal_date", "is_open"]),
            ),
        )

        def forbidden_read(*_args, **_kwargs):
            pytest.fail("Oversized calendar reached the content reader")

        monkeypatch.setattr(pq, "read_table", forbidden_read)
    else:
        path.write_text("cal_date,is_open\n" + "20240102,1\n" * 100_001)
    with pytest.raises(ValueError, match="100000-row budget"):
        expected_sessions(path, "20240102", "20240102")


@pytest.mark.parametrize("kind", ["calendar", "instruments"])
def test_admission_parquet_reads_project_only_required_columns(tmp_path, monkeypatch, kind):
    import pyarrow.parquet as pq

    from quant_market_data_platform.asset_admission_inventory import expected_sessions
    from quant_market_data_platform.universe_admission_rules import instrument_master

    path = tmp_path / f"{kind}.parquet"
    columns = (
        ["cal_date", "is_open", "exchange"]
        if kind == "calendar"
        else ["ts_code", "list_date", "delist_date"]
    )
    values = ["20240102", 1, "SSE"] if kind == "calendar" else ["000001.SZ", "19900101", None]
    pd.DataFrame(
        {
            **dict(zip(columns, ([value] for value in values), strict=True)),
            "unrelated_blob": [b"wide unrelated data"],
        }
    ).to_parquet(path)
    original = pq.read_table

    def projected_read(source, **kwargs):
        assert kwargs.get("columns") == columns
        return original(source, **kwargs)

    monkeypatch.setattr(pq, "read_table", projected_read)
    if kind == "calendar":
        assert expected_sessions(path, "20240102", "20240102") == {"20240102"}
    else:
        assert set(instrument_master(path)) == {"000001.SZ"}


def test_master_retains_prefixed_identifier_without_relaxing_universe_codes(tmp_path):
    from quant_market_data_platform.universe_admission_rules import (
        instrument_master,
        validate_symbol,
    )

    _, instruments = _universe_inputs(tmp_path)
    original = pd.read_parquet(instruments)
    historical = {"ts_code": "T600018.SH", "list_date": "20000719", "delist_date": "20061020"}
    pd.concat([original, pd.DataFrame([historical])]).to_parquet(instruments)
    assert instrument_master(instruments)["T600018.SH"] == historical
    with pytest.raises(ValueError, match="symbol"):
        validate_symbol("T600018.SH")
    historical["ts_code"] = "T600018.SZ"
    pd.DataFrame([historical]).to_parquet(instruments)
    with pytest.raises(ValueError, match="symbol"):
        instrument_master(instruments)
