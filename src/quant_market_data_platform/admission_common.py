"""Small identity and scope helpers for read-only research admission receipts."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from typing import Any


def admission_date(value: object) -> str:
    text = str(value)
    pattern = "%Y-%m-%d" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) else "%Y%m%d"
    if not re.fullmatch(r"\d{8}|\d{4}-\d{2}-\d{2}", text):
        raise ValueError("Invalid admission date")
    try:
        return datetime.strptime(text, pattern).strftime("%Y%m%d")
    except ValueError as exc:
        raise ValueError("Invalid admission date") from exc


def admission_scope(start_date: str, end_date: str) -> dict[str, str]:
    start, end = admission_date(start_date), admission_date(end_date)
    if start > end:
        raise ValueError("Admission scope start date exceeds end date")
    return {"start_date": iso_date(start), "end_date": iso_date(end)}


def iso_date(value: str) -> str:
    return datetime.strptime(value, "%Y%m%d").strftime("%Y-%m-%d")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def json_digest(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def owner_identity() -> dict[str, Any]:
    """Read installed VCS provenance or a source checkout; never trust a caller assertion."""
    root = Path(__file__).resolve().parents[2]
    if (root / ".git").exists():
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=False
        )
        revision = result.stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=normal"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        if dirty.returncode != 0 or dirty.stdout.strip():
            return {"owner_revision": None, "source_dirty": True}
        if result.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", revision):
            return {"owner_revision": revision, "source_dirty": False}
    release = Path(sys.prefix).parent
    if release.parent.name == "releases" and re.fullmatch(r"[0-9a-f]{40}", release.name):
        return {"owner_revision": release.name, "source_dirty": False}
    try:
        metadata = distribution("quant-market-data-platform").read_text("direct_url.json")
        revision = json.loads(metadata or "{}").get("vcs_info", {}).get("commit_id")
    except (PackageNotFoundError, ValueError, TypeError):
        revision = None
    valid = isinstance(revision, str) and re.fullmatch(r"[0-9a-f]{40}", revision)
    return {"owner_revision": revision if valid else None, "source_dirty": False if valid else None}


def write_receipt(payload: dict[str, Any], out: str | Path | None) -> None:
    if out is not None:
        path = Path(out).expanduser().absolute()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(payload, sort_keys=True, indent=2) + "\n")


def require_unchanged(bindings: dict[Path, str]) -> None:
    if any(sha256_file(path) != digest for path, digest in bindings.items()):
        raise ValueError("Admission input changed during assessment")
