import json
from pathlib import Path

import pytest

from quant_market_data_platform.minute_publication import publication_root
from quant_market_data_platform.minute_semantic_quarantine import (
    REGISTRY,
    bound_path,
    reference,
    reject_quarantined_dates,
)
from quant_market_data_platform.minute_storage import PUBLICATION, asset_boundary, logical, physical
from quant_market_data_platform.paths import candidate_asset_paths
from quant_market_data_platform.tushare_minute_operational_daily import _paths


@pytest.fixture
def roots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    owner, disk = tmp_path / "control", tmp_path / "disk"
    owner.mkdir()
    (disk / PUBLICATION).mkdir(parents=True)
    routes = ["staging/tushare_minute_operational_daily", "assets/tushare/a_share/mins"]
    for route in routes:
        (disk / route).mkdir(parents=True)
    cfg = tmp_path / "storage.json"
    cfg.write_text(json.dumps({"owner": str(owner), "disk": str(disk), "routes": routes}))
    monkeypatch.setenv("DATA_PLATFORM_MINUTE_LAYOUT", str(cfg))
    return owner, disk


def test_split_storage_without_link_or_mount(roots: tuple[Path, Path]) -> None:
    owner, disk = roots
    paths = _paths(owner)
    assert paths.alias == disk / PUBLICATION / "minute_1m_tushare"
    assert paths.backfill_root.parent == disk / "staging"
    assert paths.metadata_root.parent == owner / "metadata"
    assert publication_root(paths.alias) == owner
    assert candidate_asset_paths(owner)["minute_1m_tushare"] == paths.alias
    assert asset_boundary(owner, "daily") == owner
    assert not (owner / PUBLICATION).exists()
    source = paths.backfill_root / "fixture"
    source.write_bytes(b"sample")
    linked = paths.alias.parent / "sample"
    linked.hardlink_to(source)
    assert source.samefile(linked)
    assert physical(logical(source)) == source
    assert bound_path(owner, reference(owner, source)) == source


def test_remote_partition_checks_owner_quarantine(roots: tuple[Path, Path]) -> None:
    owner, disk = roots
    registry = owner / REGISTRY
    registry.parent.mkdir(parents=True)
    registry.write_text("{}")
    with pytest.raises(ValueError, match="invalid semantic quarantine registry"):
        reject_quarantined_dates(disk / PUBLICATION / "version", ["20240105"])


def test_escape_and_unconfigured_paths(roots: tuple[Path, Path]) -> None:
    owner, disk = roots
    (disk / PUBLICATION / "outside").symlink_to(owner)
    with pytest.raises(ValueError, match="escapes"):
        physical(owner / PUBLICATION / "outside")
    assert physical(owner / "staging/other") == owner / "staging/other"
    assert physical(owner / "assets/tushare/a_share/mins") == disk / "assets/tushare/a_share/mins"
    assert (
        physical(owner / "assets/tushare/a_share/mins_backup")
        == owner / "assets/tushare/a_share/mins_backup"
    )


def test_legacy_receipt_without_old_directory(roots: tuple[Path, Path]) -> None:
    from quant_market_data_platform.tushare_minute_operational_daily import _base_receipt
    from quant_market_data_platform.tushare_minute_reverse_backfill import _current_min_date

    owner, disk = roots
    paths = _paths(owner)
    name = "minute_1m_tushare_v1_20260105"
    version = disk / PUBLICATION / name
    payload = {
        "schema_version": "a_share.minute_tushare_operational_version.v1",
        "status": "published_operational_version",
        "output_dir": str(owner / PUBLICATION / name),
        "summary": {"date_min": "20260105", "date_max": "20260105"},
    }
    for directory in (version, paths.alias):
        directory.mkdir()
        (directory / "_operational_receipt.json").write_text(json.dumps(payload))
    assert _base_receipt(paths) == (version / "_operational_receipt.json", payload)
    assert _current_min_date(paths.alias) == "20260105"
    assert not (owner / PUBLICATION).exists()
