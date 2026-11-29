"""Tests for tools/import_project.py and tools/add_remote_addresses.py."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

import add_remote_addresses
import import_project


@pytest.fixture
def local_project(tmp_path: Path) -> Path:
    """A local MoBIE project as MoBIE's tools write it, with image data."""
    data = tmp_path / "local" / "data"
    (data / "ds" / "images" / "em.ome.zarr" / "0").mkdir(parents=True)
    (data / "ds" / "images" / "em.ome.zarr" / ".zattrs").write_text("{}")
    (data / "ds" / "tables" / "cells").mkdir(parents=True)
    (data / "ds" / "misc" / "views").mkdir(parents=True)
    (data / "project.json").write_text(json.dumps({"datasets": ["ds"], "defaultDataset": "ds", "specVersion": "0.3.0"}))
    dataset = {
        "is2D": False,
        "sources": {"em": {"image": {"imageData": {"ome.zarr": {"relativePath": "images/em.ome.zarr"}}}}},
        "views": {},
    }
    (data / "ds" / "dataset.json").write_text(json.dumps(dataset))
    table = data / "ds" / "tables" / "cells" / "default.tsv"
    table.write_bytes(b"label_id\tanchor_x\r\n1\t2\r\n")
    os.chmod(table, 0o755)
    (data / "ds" / "misc" / "views" / "extra.json").write_text('{"views": {}}')
    (data / "ds" / "misc" / ".DS_Store").write_text("")
    return data


def test_import_copies_metadata_only(local_project, tmp_path):
    dest = tmp_path / "repo" / "data"
    import_project.main([str(local_project.parent), "--dest", str(dest), "--write"])
    copied = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
    assert copied == [
        "ds/dataset.json",
        "ds/misc/views/extra.json",
        "ds/tables/cells/default.tsv",
        "project.json",
    ]


def test_import_normalises_tables(local_project, tmp_path):
    dest = tmp_path / "repo" / "data"
    import_project.main([str(local_project), "--dest", str(dest), "--write"])
    table = dest / "ds" / "tables" / "cells" / "default.tsv"
    assert table.read_bytes() == b"label_id\tanchor_x\n1\t2\n"
    assert table.stat().st_mode & 0o777 == 0o644


def test_import_dry_run_writes_nothing(local_project, tmp_path):
    dest = tmp_path / "repo" / "data"
    import_project.main([str(local_project), "--dest", str(dest)])
    assert not dest.exists()


def test_add_remote_addresses_keeps_local_entry(local_project, tmp_path):
    csv = tmp_path / "remote.csv"
    csv.write_text("dataset,source,address\nds,em,https://s3.example.org/b/em.ome.zarr/\n")
    add_remote_addresses.main([str(csv), "--data", str(local_project), "--write"])
    image_data = json.loads((local_project / "ds" / "dataset.json").read_text())["sources"]["em"]["image"]["imageData"]
    assert image_data == {
        "ome.zarr": {"relativePath": "images/em.ome.zarr"},
        "ome.zarr.s3": {"s3Address": "https://s3.example.org/b/em.ome.zarr"},
    }


def test_add_remote_addresses_rejects_s3_scheme(local_project, tmp_path):
    csv = tmp_path / "remote.csv"
    csv.write_text("dataset,source,address\nds,em,s3://b/em.ome.zarr\n")
    with pytest.raises(SystemExit, match="https://"):
        add_remote_addresses.main([str(csv), "--data", str(local_project), "--write"])


def test_add_remote_addresses_unknown_source(local_project, tmp_path):
    csv = tmp_path / "remote.csv"
    csv.write_text("dataset,source,address\nds,nope,https://s3.example.org/b/x.ome.zarr\n")
    with pytest.raises(SystemExit, match="no source 'nope'"):
        add_remote_addresses.main([str(csv), "--data", str(local_project)])
