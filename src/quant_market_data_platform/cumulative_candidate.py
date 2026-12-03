"""Owner-produced cumulative candidates; never changes current publication."""

from __future__ import annotations

import copy
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
import yaml

from .admission_common import owner_identity
from .candidate_inventory import (
    CandidateLimits,
    SourceIdentity,
    copy_partition,
    file_hash,
    inspect_candidate_source,
    physical,
    read_manifest,
    records_identity,
    source_files,
    source_records,
    valid_date,
)
from .providers.tushare_a_share_manifests import _stored_partition_totals
from .providers.tushare_a_share_options_part01 import (
    DEFAULT_LIMIT_CPT_LIST_FIELDS,
    DEFAULT_LIMIT_STEP_FIELDS,
)
from .stored_coverage import trade_date_inventory

_FIELDS = {"limit_step": DEFAULT_LIMIT_STEP_FIELDS, "limit_cpt_list": DEFAULT_LIMIT_CPT_LIST_FIELDS}


@dataclass(frozen=True)
class CandidateRequest:
    dataset: str
    base_dir: Path
    stage_dir: Path
    candidate_dir: Path
    expected_dates: tuple[str, ...]
    base_identity: SourceIdentity
    stage_identity: SourceIdentity
    limits: CandidateLimits


def _validate_source(path: Path, options: CandidateRequest, *, staged: bool) -> dict[str, Any]:
    files = source_files(path, options.limits)
    payload = read_manifest(path / "manifest.yml")
    expected = {
        "dataset": options.dataset,
        "schema_version": f"tushare.{options.dataset}.v1",
        "provider": "tushare",
        "market": "a_share",
        "status": "completed",
    }
    if any(payload.get(key) != value for key, value in expected.items()):
        raise ValueError("Source identity/schema mismatch")
    query = payload.get("query")
    if (
        not isinstance(query, dict)
        or query.get("api") != options.dataset
        or query.get("partition_by") != "trade_date"
    ):
        raise ValueError("Invalid source query")
    if payload.get("complete") is False or payload.get("truncated") is True:
        raise ValueError("Incomplete or truncated source")
    dates = set()
    rows = 0
    for file in files:
        if file.suffix != ".parquet":
            continue
        day = file.parent.name.removeprefix("trade_date=")
        dates.add(day)
        rows += _partition_rows(file, day, options, remaining_rows=options.limits.max_rows - rows)
    if staged:
        _validate_stage(payload, query, dates, rows, options)
    return payload


def _partition_rows(file: Path, day: str, options: CandidateRequest, *, remaining_rows: int) -> int:
    with pq.ParquetFile(file) as parquet:
        if (
            not set(_FIELDS[options.dataset]).issubset(parquet.schema_arrow.names)
            or parquet.metadata.num_rows < 1
        ):
            raise ValueError("Missing required fields or empty partition")
        if parquet.metadata.num_rows > remaining_rows:
            raise ValueError("Source exceeds row budget")
        for batch in parquet.iter_batches(batch_size=65536, columns=["trade_date"]):
            if any(str(value) != day for value in batch.column(0).to_pylist()):
                raise ValueError("Partition row dates mismatch")
        return parquet.metadata.num_rows


def _validate_stage(
    payload: dict[str, Any],
    query: dict[str, Any],
    dates: set[str],
    rows: int,
    options: CandidateRequest,
) -> None:
    expected_dates = options.expected_dates
    if (
        dates != set(expected_dates)
        or payload.get("written_trade_dates") != list(expected_dates)
        or payload.get("empty_trade_dates")
        or payload.get("skipped_trade_dates")
    ):
        raise ValueError("Stage must contain exact nonempty requested dates")
    if query.get("start_date") != expected_dates[0] or query.get("end_date") != expected_dates[-1]:
        raise ValueError("Stage query dates mismatch")
    totals = payload.get("run_totals", payload.get("totals"))
    if (
        not isinstance(totals, dict)
        or totals.get("rows") != rows
        or totals.get("trade_dates_requested") != len(expected_dates)
    ):
        raise ValueError("Stage counters mismatch")


def _copy_union(
    options: CandidateRequest, base: Path, stage: Path, target: Path, pinned: dict[Path, str]
) -> None:
    selected = {
        file.relative_to(base): file
        for file in source_files(base, options.limits)
        if file.suffix == ".parquet"
        and file.parent.name.removeprefix("trade_date=") not in options.expected_dates
    }
    selected.update(
        {
            file.relative_to(stage): file
            for file in source_files(stage, options.limits)
            if file.suffix == ".parquet"
        }
    )
    if len(selected) > options.limits.max_files:
        raise ValueError("Cumulative candidate exceeds file budget")
    remaining = options.limits.max_content_bytes
    for relative, source in sorted(selected.items()):
        remaining -= copy_partition(source, target / relative, remaining)
        if (
            file_hash(target / relative, max_bytes=options.limits.max_content_bytes)
            != pinned[source]
        ):
            raise ValueError("Candidate copied partition differs from pinned source")


def _candidate_manifest(
    options: CandidateRequest, target: Path, staged: dict[str, Any]
) -> dict[str, Any]:
    manifest = copy.deepcopy(staged)
    manifest["output_dir"] = str(target)
    run_totals = staged["run_totals"] if "run_totals" in staged else staged["totals"]
    manifest["run_totals"] = copy.deepcopy(run_totals)
    manifest["totals"] = _stored_partition_totals(
        target / "data", max_files=options.limits.max_files, max_rows=options.limits.max_rows
    )
    manifest["stored_coverage"] = trade_date_inventory(
        target / "data", max_files=options.limits.max_files
    )
    manifest["candidate_provenance"] = {
        "schema_version": "quant.cumulative_candidate.v1",
        "owner": "quant-market-data-platform",
        **owner_identity(),
        "base": asdict(options.base_identity),
        "stage": asdict(options.stage_identity),
        "accepted_dates": list(options.expected_dates),
        "qualification": "physical_partition_extent_only",
        "historical_pit": "unknown",
        "current_publication": "unchanged",
    }
    (target / "manifest.yml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    return manifest


def materialize_trade_date_candidate(options: CandidateRequest) -> dict[str, Any]:
    """Copy a pinned union into an absent destination, checking source drift."""
    options.limits.validate()
    if (
        options.dataset not in _FIELDS
        or not options.expected_dates
        or tuple(sorted(set(options.expected_dates))) != options.expected_dates
    ):
        raise ValueError("Unsupported dataset or invalid exact dates")
    for day in options.expected_dates:
        valid_date(day)
    base, stage, target = map(
        physical,
        (options.base_dir, options.stage_dir, options.candidate_dir),
    )
    paths = (base, stage, target)
    if any(
        a.is_relative_to(b) or b.is_relative_to(a)
        for index, a in enumerate(paths)
        for b in paths[index + 1 :]
    ):
        raise ValueError("Candidate/source paths overlap")
    if target.exists() or not target.parent.is_dir():
        raise ValueError("Candidate must be absent with an existing physical parent")

    def check_sources() -> None:
        if (
            inspect_candidate_source(base, options.limits) != options.base_identity
            or inspect_candidate_source(stage, options.limits) != options.stage_identity
        ):
            raise ValueError("Pinned source identity changed")

    check_sources()
    base_records = source_records(base, options.limits)
    stage_records = source_records(stage, options.limits)
    if (
        records_identity(base_records) != options.base_identity
        or records_identity(stage_records) != options.stage_identity
    ):
        raise ValueError("Pinned source identity changed")
    pinned = {base / name: digest for name, _, digest in base_records}
    pinned.update({stage / name: digest for name, _, digest in stage_records})
    _validate_source(base, options, staged=False)
    staged = _validate_source(stage, options, staged=True)
    target.mkdir()
    try:
        _copy_union(options, base, stage, target, pinned)
        manifest = _candidate_manifest(options, target, staged)
        _validate_source(target, options, staged=False)
        identity = inspect_candidate_source(target, options.limits)
        check_sources()
        return {
            **manifest["candidate_provenance"],
            "candidate_dir": str(target),
            "identity": asdict(identity),
        }
    except BaseException:
        shutil.rmtree(target)
        raise
