"""Cumulative candidate regression and fail-closed boundaries."""

from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest
import yaml


def source(path: Path, dates: tuple[str, ...]) -> None:
    for day in dates:
        partition = path / "data" / f"trade_date={day}"
        partition.mkdir(parents=True)
        pd.DataFrame(
            {"ts_code": ["000001.SZ"], "name": ["A"], "trade_date": [day], "nums": [1]}
        ).to_parquet(partition / "part.parquet", index=False)
    (path / "manifest.yml").write_text(
        yaml.safe_dump(
            {
                "schema_version": "tushare.limit_step.v1",
                "dataset": "limit_step",
                "market": "a_share",
                "provider": "tushare",
                "status": "completed",
                "query": {
                    "api": "limit_step",
                    "start_date": dates[0],
                    "end_date": dates[-1],
                    "partition_by": "trade_date",
                    "fields": ["ts_code", "name", "trade_date", "nums"],
                },
                "written_trade_dates": list(dates),
                "empty_trade_dates": [],
                "skipped_trade_dates": [],
                "totals": {
                    "rows": len(dates),
                    "files": len(dates),
                    "trade_dates_requested": len(dates),
                },
            }
        )
    )


def request(tmp_path):
    from quant_market_data_platform.cumulative_candidate import (
        CandidateLimits,
        CandidateRequest,
        inspect_candidate_source,
    )

    base, stage = tmp_path / "base", tmp_path / "stage"
    source(base, ("20260101", "20260102", "20260103"))
    source(stage, ("20260103",))
    limits = CandidateLimits(max_files=10, max_content_bytes=1000000, max_rows=100)
    return CandidateRequest(
        "limit_step",
        base,
        stage,
        tmp_path / "candidate",
        ("20260103",),
        inspect_candidate_source(base, limits),
        inspect_candidate_source(stage, limits),
        limits,
    )


def test_cumulative_union_preserves_inputs(tmp_path):
    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    result = api.materialize_trade_date_candidate(options)
    manifest = yaml.safe_load((options.candidate_dir / "manifest.yml").read_text())
    assert manifest["totals"]["files"] == manifest["totals"]["rows"] == 3
    assert manifest["stored_coverage"]["partition_count"] == 3
    assert manifest["run_totals"]["rows"] == 1
    assert manifest["query"]["start_date"] == "20260103"
    assert result["current_publication"] == "unchanged"
    assert result["historical_pit"] == "unknown"
    assert api.inspect_candidate_source(options.base_dir, options.limits) == options.base_identity
    assert not (tmp_path / "metadata").exists()


@pytest.mark.parametrize(
    "failure", ["existing", "empty", "schema", "date", "budget", "symlink", "overlap", "drift"]
)
def test_rejects_invalid_candidate_without_mutating_base(tmp_path, failure):
    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    if failure == "existing":
        options.candidate_dir.mkdir()
    elif failure == "empty":
        options = replace(options, expected_dates=())
    elif failure == "budget":
        options = replace(options, limits=replace(options.limits, max_rows=1))
    elif failure == "overlap":
        options = replace(options, candidate_dir=options.base_dir / "candidate")
    elif failure == "symlink":
        (options.stage_dir / "unexpected").symlink_to(options.base_dir)
    elif failure in {"schema", "date"}:
        part = next((options.stage_dir / "data").rglob("*.parquet"))
        frame = pd.read_parquet(part)
        if failure == "schema":
            frame = frame.drop(columns="nums")
        else:
            frame["trade_date"] = "20260102"
        frame.to_parquet(part, index=False)
        options = replace(
            options, stage_identity=api.inspect_candidate_source(options.stage_dir, options.limits)
        )
    else:
        (options.stage_dir / "manifest.yml").write_text("changed")
    with pytest.raises(ValueError):
        api.materialize_trade_date_candidate(options)
    assert api.inspect_candidate_source(options.base_dir, options.limits) == options.base_identity
    if failure != "existing":
        assert not options.candidate_dir.exists()


def test_cli_materializes_pinned_candidate(tmp_path, capsys):
    from quant_market_data_platform.cli import main

    options = request(tmp_path)
    args = [
        "contract",
        "materialize-trade-date-candidate",
        "--dataset",
        options.dataset,
        "--base-dir",
        str(options.base_dir),
        "--stage-dir",
        str(options.stage_dir),
        "--candidate-dir",
        str(options.candidate_dir),
        "--expected-dates",
        "20260103",
        "--base-manifest-sha256",
        options.base_identity.manifest_sha256,
        "--base-content-sha256",
        options.base_identity.content_sha256,
        "--stage-manifest-sha256",
        options.stage_identity.manifest_sha256,
        "--stage-content-sha256",
        options.stage_identity.content_sha256,
        "--max-files",
        "10",
        "--max-content-bytes",
        "1000000",
        "--max-rows",
        "100",
    ]
    assert main(args) == 0
    assert "physical_partition_extent_only" in capsys.readouterr().out


def test_drift_during_copy_discards_candidate(tmp_path, monkeypatch):
    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    original = api._stored_partition_totals

    def mutate(*args, **kwargs):
        (options.stage_dir / "manifest.yml").write_text("changed")
        return original(*args, **kwargs)

    monkeypatch.setattr(api, "_stored_partition_totals", mutate)
    with pytest.raises(ValueError, match="identity changed"):
        api.materialize_trade_date_candidate(options)
    assert not options.candidate_dir.exists()


@pytest.mark.parametrize(
    "mutation", ["truncated", "empty_claim", "extra_file", "symlink_parent", "zero_budget"]
)
def test_rejects_unproven_and_unsafe_sources(tmp_path, mutation):
    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    if mutation in {"truncated", "empty_claim"}:
        manifest_path = options.stage_dir / "manifest.yml"
        manifest = yaml.safe_load(manifest_path.read_text())
        manifest["truncated" if mutation == "truncated" else "empty_trade_dates"] = (
            True if mutation == "truncated" else ["20260103"]
        )
        manifest_path.write_text(yaml.safe_dump(manifest))
        options = replace(
            options, stage_identity=api.inspect_candidate_source(options.stage_dir, options.limits)
        )
    elif mutation == "extra_file":
        (options.stage_dir / "other.txt").write_text("unexpected")
    elif mutation == "symlink_parent":
        link = tmp_path / "link"
        link.symlink_to(options.stage_dir, target_is_directory=True)
        options = replace(options, stage_dir=link)
    else:
        options = replace(options, limits=replace(options.limits, max_files=0))
    with pytest.raises(ValueError):
        api.materialize_trade_date_candidate(options)
    assert not options.candidate_dir.exists()


def test_limit_cpt_list_candidate_and_unchanged_refresh(tmp_path):
    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    for root in (options.base_dir, options.stage_dir):
        manifest_path = root / "manifest.yml"
        manifest = yaml.safe_load(manifest_path.read_text())
        manifest.update(dataset="limit_cpt_list", schema_version="tushare.limit_cpt_list.v1")
        manifest["query"]["api"] = "limit_cpt_list"
        for path in (root / "data").rglob("*.parquet"):
            frame = pd.read_parquet(path).drop(columns="nums")
            for column in ("days", "cons_nums", "up_nums", "pct_chg", "rank"):
                frame[column] = 1
            frame["up_stat"] = "1/1"
            frame.to_parquet(path, index=False)
        manifest_path.write_text(yaml.safe_dump(manifest))
    options = replace(
        options,
        dataset="limit_cpt_list",
        base_identity=api.inspect_candidate_source(options.base_dir, options.limits),
        stage_identity=api.inspect_candidate_source(options.stage_dir, options.limits),
    )
    api.materialize_trade_date_candidate(options)
    assert len(list((options.candidate_dir / "data").rglob("*.parquet"))) == 3
    second = replace(options, candidate_dir=tmp_path / "second")
    api.materialize_trade_date_candidate(second)
    first_files = sorted((options.candidate_dir / "data").rglob("*.parquet"))
    second_files = sorted((second.candidate_dir / "data").rglob("*.parquet"))
    assert [path.read_bytes() for path in first_files] == [
        path.read_bytes() for path in second_files
    ]


def test_aba_source_change_during_copy_is_rejected(tmp_path, monkeypatch):
    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    original = api.copy_partition

    def altered_copy(source, destination, remaining):
        saved = source.read_bytes()
        frame = pd.read_parquet(source)
        frame["name"] = "changed during copy"
        frame.to_parquet(source, index=False)
        try:
            return original(source, destination, remaining)
        finally:
            source.write_bytes(saved)

    monkeypatch.setattr(api, "copy_partition", altered_copy)
    with pytest.raises(ValueError, match="copied partition"):
        api.materialize_trade_date_candidate(options)
    assert not options.candidate_dir.exists()


def test_manifest_size_and_traversal_are_bounded(tmp_path):
    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    (options.stage_dir / "manifest.yml").write_bytes(b"x" * (1024 * 1024 + 1))
    with pytest.raises(ValueError, match="manifest"):
        api.inspect_candidate_source(
            options.stage_dir, replace(options.limits, max_content_bytes=2000000)
        )
    source(options.stage_dir / "unused", ("20260104",))
    with pytest.raises(ValueError):
        api.inspect_candidate_source(options.stage_dir, options.limits)


def test_empty_partition_directories_cannot_evade_entry_budget(tmp_path):
    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    for index in range(40):
        (options.stage_dir / "data" / f"trade_date={20300000 + index}").mkdir()
    with pytest.raises(ValueError, match="entry budget"):
        api.inspect_candidate_source(options.stage_dir, options.limits)


def test_yaml_errors_are_sanitized(tmp_path):
    from quant_market_data_platform.candidate_inventory import read_manifest

    manifest = tmp_path / "manifest.yml"
    manifest.write_text("private-value: [\n")
    with pytest.raises(ValueError, match="^Invalid source manifest YAML$"):
        read_manifest(manifest)


def test_special_file_descriptors_are_rejected_without_waiting(tmp_path):
    import os

    from quant_market_data_platform.candidate_inventory import (
        copy_partition,
        file_hash,
        read_manifest,
    )

    fifo = tmp_path / "fifo"
    os.mkfifo(fifo)
    for function in (file_hash, read_manifest):
        with pytest.raises(ValueError):
            function(fifo)
    with pytest.raises(ValueError):
        copy_partition(fifo, tmp_path / "output", 100)


@pytest.mark.parametrize("oversized_first_partition", [True, False])
def test_row_budget_rejects_before_decoding_over_budget_partition(
    tmp_path, monkeypatch, oversized_first_partition
):
    import pyarrow.parquet as pq

    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    if oversized_first_partition:
        first = sorted((options.base_dir / "data").rglob("*.parquet"))[0]
        frame = pd.read_parquet(first)
        pd.concat([frame, frame], ignore_index=True).to_parquet(first, index=False)
        options = replace(
            options, base_identity=api.inspect_candidate_source(options.base_dir, options.limits)
        )
    options = replace(options, limits=replace(options.limits, max_rows=1))
    iterations = []
    original = pq.ParquetFile.iter_batches

    def tracked_iteration(parquet, *args, **kwargs):
        iterations.append(parquet.metadata.num_rows)
        return original(parquet, *args, **kwargs)

    monkeypatch.setattr(pq.ParquetFile, "iter_batches", tracked_iteration)
    with pytest.raises(ValueError, match="Source exceeds row budget"):
        api.materialize_trade_date_candidate(options)
    assert iterations == ([] if oversized_first_partition else [1])
    assert not options.candidate_dir.exists()


def test_run_totals_only_stage_materializes(tmp_path):
    from quant_market_data_platform import cumulative_candidate as api

    options = request(tmp_path)
    path = options.stage_dir / "manifest.yml"
    staged = yaml.safe_load(path.read_text())
    staged["run_totals"] = staged.pop("totals")
    path.write_text(yaml.safe_dump(staged))
    options = replace(
        options, stage_identity=api.inspect_candidate_source(options.stage_dir, options.limits)
    )
    api.materialize_trade_date_candidate(options)
    manifest = yaml.safe_load((options.candidate_dir / "manifest.yml").read_text())
    assert manifest["run_totals"] == staged["run_totals"]
    assert manifest["totals"]["rows"] == manifest["totals"]["files"] == 3
    assert api.inspect_candidate_source(options.stage_dir, options.limits) == options.stage_identity
