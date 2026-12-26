"""Resolve trusted minute routes independently of provider payloads and contracts."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PUBLICATION = Path("assets/derived/a_share")
MINUTE_KEYS = {"minute_1m_tushare", "minute_1m_tushare_sh_sz_historical"}


@dataclass(frozen=True)
class Layout:
    owner: Path
    disk: Path
    routes: tuple[Path, ...]
    device: int

    def translate(self, path: Path, *, reverse: bool = False) -> Path:
        source, target = (self.disk, self.owner) if reverse else (self.owner, self.disk)
        if not path.is_relative_to(source):
            return path
        relative = path.relative_to(source)
        for route in self.routes:
            if relative.is_relative_to(route):
                if (self.disk / route).stat().st_dev != self.device:
                    raise ValueError("Minute storage device changed")
                dest = target / relative
                check = path if reverse else dest
                if ".." in relative.parts or not check.resolve().is_relative_to(self.disk / route):
                    raise ValueError("Minute path escapes configured route")
                return dest
        return path


def _directory(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute() or path.resolve(strict=True) != path or not path.is_dir():
        raise ValueError("Expected an absolute physical storage directory")
    return path


@lru_cache(maxsize=4)
def _load(raw: str) -> Layout:
    data = json.loads(raw)
    owner = _directory(data["owner"])
    disk = _directory(data["disk"])
    if disk.is_relative_to(owner) or owner.is_relative_to(disk):
        raise ValueError("Storage roots must be disjoint")
    if "drive_uuid" in data:
        device = Path("/dev/disk/by-uuid") / data["drive_uuid"]
        if (
            device.parent != Path("/dev/disk/by-uuid")
            or device.stat().st_rdev != disk.stat().st_dev
        ):
            raise ValueError("Configured minute drive is not mounted")
    routes = [PUBLICATION]
    for value in data["routes"]:
        path = Path(value)
        if (
            path.parent not in (Path("staging"), Path("assets/tushare/a_share"))
            or ".." in path.parts
        ):
            raise ValueError("Invalid minute route")
        routes.append(path)
    for route in routes:
        if _directory(str(disk / route)).stat().st_dev != disk.stat().st_dev:
            raise ValueError("Minute route crosses filesystems")
    return Layout(owner, disk, tuple(routes), disk.stat().st_dev)


def layout() -> Layout | None:
    name = os.environ.get("DATA_PLATFORM_MINUTE_LAYOUT")
    if name is None:
        return None
    path = Path(name)
    if not path.is_absolute():
        raise ValueError("Expected absolute minute layout path")
    return _load(path.read_text(encoding="utf-8"))


def physical(path: Path) -> Path:
    config = layout()
    return config.translate(path) if config else path


def logical(path: Path) -> Path:
    config = layout()
    return config.translate(path, reverse=True) if config else path


def asset_boundary(root: Path, key: str) -> Path:
    if key in MINUTE_KEYS:
        target = physical(root / PUBLICATION)
        if target != root / PUBLICATION:
            return target
    return root
