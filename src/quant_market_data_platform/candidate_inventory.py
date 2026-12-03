"""Bounded physical source identities for isolated candidate materialization."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

MANIFEST_MAX_BYTES = 1024 * 1024


@dataclass(frozen=True)
class CandidateLimits:
    max_files: int
    max_content_bytes: int
    max_rows: int

    def validate(self) -> None:
        if any(type(value) is not int or value < 1 for value in vars(self).values()):
            raise ValueError("Candidate budgets must be positive integers")


@dataclass(frozen=True)
class SourceIdentity:
    manifest_sha256: str
    content_sha256: str


def physical(path: Path) -> Path:
    path = path.expanduser().absolute()
    if path.resolve() != path:
        raise ValueError("Candidate paths and ancestors must be physical")
    return path


def valid_date(value: str) -> str:
    if len(value) != 8 or not value.isascii() or not value.isdecimal():
        raise ValueError("Invalid trade date")
    if datetime.strptime(value, "%Y%m%d").strftime("%Y%m%d") != value:
        raise ValueError("Invalid trade date")
    return value


def file_hash(path: Path, *, max_bytes: int | None = None) -> str:
    digest = hashlib.sha256()
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    if not stat.S_ISREG(os.fstat(descriptor).st_mode):
        os.close(descriptor)
        raise ValueError("Content must be a regular physical file")
    with os.fdopen(descriptor, "rb") as stream:
        total = 0
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            total += len(chunk)
            if max_bytes is not None and total > max_bytes:
                raise ValueError("Content hash exceeds byte budget")
            digest.update(chunk)
    return digest.hexdigest()


def source_files(root: Path, limits: CandidateLimits) -> list[Path]:
    limits.validate()
    root = physical(root)
    if not root.is_dir():
        raise ValueError("Source must be a physical directory")
    paths = []
    total = 0
    for path in _bounded_entries(root, limits.max_files * 3 + 4):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("Source contains symlink or special file")
        relative = path.relative_to(root)
        _validate_entry(path, relative)
        if path.is_dir():
            continue
        if relative == Path("manifest.yml") and path.stat().st_size > MANIFEST_MAX_BYTES:
            raise ValueError("Source manifest exceeds 1 MiB budget")
        total += path.stat().st_size
        paths.append(path)
        if len(paths) > limits.max_files + 1 or total > limits.max_content_bytes:
            raise ValueError("Source exceeds file or byte budget")
    if root / "manifest.yml" not in paths or len(paths) < 2:
        raise ValueError("Source must contain manifest and nonempty partitions")
    return sorted(paths)


def _validate_entry(path: Path, relative: Path) -> None:
    if path.is_dir():
        if relative.parts != ("data",) and not (
            len(relative.parts) == 2
            and relative.parts[0] == "data"
            and relative.parts[1].startswith("trade_date=")
        ):
            raise ValueError("Unexpected source directory")
        return
    if relative != Path("manifest.yml"):
        if (
            len(relative.parts) != 3
            or relative.parts[0] != "data"
            or not relative.parts[1].startswith("trade_date=")
            or path.suffix != ".parquet"
        ):
            raise ValueError("Unexpected source file")
        valid_date(relative.parts[1].removeprefix("trade_date="))


def source_records(root: Path, limits: CandidateLimits) -> list[tuple[str, int, str]]:
    root = physical(root)
    paths = source_files(root, limits)
    records = [
        (
            path.relative_to(root).as_posix(),
            path.stat().st_size,
            file_hash(path, max_bytes=limits.max_content_bytes),
        )
        for path in paths
    ]
    if source_files(root, limits) != paths:
        raise ValueError("Source inventory changed during inspection")
    return records


def records_identity(records: list[tuple[str, int, str]]) -> SourceIdentity:
    manifests = [digest for name, _, digest in records if name == "manifest.yml"]
    if len(manifests) != 1:
        raise ValueError("Missing source manifest")
    return SourceIdentity(
        manifests[0],
        hashlib.sha256(json.dumps(records, separators=(",", ":")).encode()).hexdigest(),
    )


def inspect_candidate_source(root: Path, limits: CandidateLimits) -> SourceIdentity:
    """Hash a bounded physical source; repeat inspection detects observed drift."""
    return records_identity(source_records(root, limits))


def _bounded_entries(root: Path, maximum: int):
    pending = [root]
    count = 0
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                count += 1
                if count > maximum:
                    raise ValueError("Source exceeds directory entry budget")
                path = Path(entry.path)
                yield path
                if entry.is_dir(follow_symlinks=False):
                    pending.append(path)


def read_manifest(path: Path) -> dict[str, Any]:
    physical(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MANIFEST_MAX_BYTES:
            raise ValueError("Source manifest must be regular and at most 1 MiB")
        raw = stream.read(MANIFEST_MAX_BYTES + 1)
    if len(raw) > MANIFEST_MAX_BYTES:
        raise ValueError("Source manifest exceeds 1 MiB budget")
    try:
        payload = yaml.safe_load(raw)
    except (yaml.YAMLError, UnicodeError):
        raise ValueError("Invalid source manifest YAML") from None
    if not isinstance(payload, dict):
        raise ValueError("Invalid source manifest mapping")
    return payload


def copy_partition(source: Path, destination: Path, remaining_bytes: int) -> int:
    """Copy a physical regular file without following a replaced final symlink."""
    physical(source)
    descriptor = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Partition must be a regular file")
        destination.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        with destination.open("xb") as output:
            while chunk := stream.read(min(1024 * 1024, remaining_bytes + 1)):
                written += len(chunk)
                remaining_bytes -= len(chunk)
                if remaining_bytes < 0:
                    raise ValueError("Copy exceeds byte budget")
                output.write(chunk)
        return written
