"""Tests for tools/check_project.py on small hand-made MoBIE projects.

Each test starts from a minimal valid project (one dataset, one image and one
segmentation with a table) and breaks one thing that the MoBIE specification
or GitHub hosting forbids. The expected outcome comes from the spec, not from
running the checker.
"""

from __future__ import annotations

import functools
import http.server
import json
import subprocess
import threading
from pathlib import Path

import pytest

import check_project as cp

ADDRESS = "https://s3.example.org/bucket/em.ome.zarr"
SEG_ADDRESS = "https://s3.example.org/bucket/cells.ome.zarr"
TABLE_3D = (
    "label_id\tanchor_x\tanchor_y\tanchor_z\tbb_min_x\tbb_min_y\tbb_min_z\tbb_max_x\tbb_max_y\tbb_max_z\n"
    "1\t1.0\t1.0\t1.0\t0\t0\t0\t2\t2\t2\n"
)


def write_json(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


def image_display(source: str) -> dict:
    return {
        "imageDisplay": {
            "name": source,
            "sources": [source],
            "color": "white",
            "contrastLimits": [0, 255],
            "opacity": 1.0,
        }
    }


def minimal_dataset() -> dict:
    return {
        "is2D": False,
        "sources": {
            "em": {"image": {"imageData": {"ome.zarr.s3": {"s3Address": ADDRESS}}}},
            "cells": {
                "segmentation": {
                    "imageData": {"ome.zarr.s3": {"s3Address": SEG_ADDRESS}},
                    "tableData": {"tsv": {"relativePath": "tables/cells"}},
                }
            },
        },
        "views": {
            "default": {
                "uiSelectionGroup": "bookmark",
                "isExclusive": True,
                "sourceDisplays": [
                    image_display("em"),
                    {
                        "segmentationDisplay": {
                            "name": "cells",
                            "sources": ["cells"],
                            "lut": "glasbey",
                            "opacity": 0.5,
                        }
                    },
                ],
            }
        },
    }


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def commit_all(repo: Path) -> None:
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-qm", "x", "--allow-empty")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A valid, committed project; returns its data/ folder."""
    repo = tmp_path / "repo"
    data = repo / "data"
    write_json(data / "project.json", {"datasets": ["ds"], "defaultDataset": "ds", "specVersion": "0.3.0"})
    write_json(data / "ds" / "dataset.json", minimal_dataset())
    table = data / "ds" / "tables" / "cells" / "default.tsv"
    table.parent.mkdir(parents=True)
    table.write_text(TABLE_3D, encoding="utf-8")
    (repo / "LICENSE").write_text("CC-BY-4.0\n")
    git(repo, "init", "-q")
    commit_all(repo)
    return data


def edit_dataset(data: Path, change) -> None:
    path = data / "ds" / "dataset.json"
    dataset = json.loads(path.read_text())
    change(dataset)
    write_json(path, dataset)
    commit_all(data.parent)


def messages(report: cp.Report) -> str:
    return "\n".join(message for _, message in report.errors)


def test_valid_project_has_no_errors_or_warnings(project):
    report = cp.run_checks(project)
    assert report.errors == []
    assert report.warnings == []


def test_missing_project_json(tmp_path):
    report = cp.run_checks(tmp_path / "data")
    assert "no MoBIE project" in messages(report)


def test_default_dataset_must_be_listed(project):
    write_json(project / "project.json", {"datasets": ["ds"], "defaultDataset": "other", "specVersion": "0.3.0"})
    commit_all(project.parent)
    assert "defaultDataset 'other' is not in datasets" in messages(cp.run_checks(project))


def test_old_spec_version_is_an_error(project):
    write_json(project / "project.json", {"datasets": ["ds"], "defaultDataset": "ds", "specVersion": "0.2.1"})
    commit_all(project.parent)
    assert "specVersion is 0.2.1" in messages(cp.run_checks(project))


def test_schema_error_names_the_offending_field(project):
    # imageDisplay requires contrastLimits (view.schema.json).
    edit_dataset(project, lambda d: d["views"]["default"]["sourceDisplays"][0]["imageDisplay"].pop("contrastLimits"))
    assert "'contrastLimits' is a required property" in messages(cp.run_checks(project))


def test_local_only_source_is_an_error(project):
    def local_only(d):
        d["sources"]["em"]["image"]["imageData"] = {"ome.zarr": {"relativePath": "images/em.ome.zarr"}}

    edit_dataset(project, local_only)
    assert "only local image data" in messages(cp.run_checks(project))


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("s3://bucket/em.ome.zarr", "must be an https:// address"),
        ("http://s3.example.org/bucket/em.ome.zarr", "must be an https:// address"),
        ("https://10.1.2.3/bucket/em.ome.zarr", "private network"),
        ("https://storage.internal/bucket/em.ome.zarr", "private network"),
        ("https://s3.example.org/b/em.ome.zarr?X-Amz-Signature=abc", "signed or tokenised"),
    ],
)
def test_unusable_addresses(project, address, expected):
    edit_dataset(project, lambda d: d["sources"]["em"]["image"]["imageData"]["ome.zarr.s3"].update(s3Address=address))
    assert expected in messages(cp.run_checks(project))


def test_region_key_is_an_error(project):
    edit_dataset(project, lambda d: d["sources"]["em"]["image"]["imageData"]["ome.zarr.s3"].update(region="us-west-2"))
    assert "'region' key" in messages(cp.run_checks(project))


def test_view_of_undefined_source(project):
    edit_dataset(project, lambda d: d["views"]["default"]["sourceDisplays"].append(image_display("ghost")))
    assert "shows source 'ghost', which is not defined" in messages(cp.run_checks(project))


def test_source_in_no_view_is_a_warning(project):
    def add_source(d):
        d["sources"]["unused"] = {"image": {"imageData": {"ome.zarr.s3": {"s3Address": ADDRESS}}}}

    edit_dataset(project, add_source)
    report = cp.run_checks(project)
    assert report.errors == []
    assert any("appear in no view" in m for _, m in report.warnings)


def test_missing_default_table(project):
    table = project / "ds" / "tables" / "cells" / "default.tsv"
    table.rename(table.with_name("extra.tsv"))
    commit_all(project.parent)
    assert "has no default.tsv" in messages(cp.run_checks(project))


def test_missing_anchor_column_in_3d(project):
    table = project / "ds" / "tables" / "cells" / "default.tsv"
    table.write_text("label_id\tanchor_x\tanchor_y\n1\t1\t1\n")
    commit_all(project.parent)
    assert "missing required column(s) ['anchor_z']" in messages(cp.run_checks(project))


def test_2d_tables_need_no_z_columns(project):
    edit_dataset(project, lambda d: d.update(is2D=True))
    table = project / "ds" / "tables" / "cells" / "default.tsv"
    table.write_text(
        "label_id\tanchor_x\tanchor_y\tbb_min_x\tbb_min_y\tbb_max_x\tbb_max_y\n1\t1\t1\t0\t0\t2\t2\n"
    )
    commit_all(project.parent)
    assert cp.run_checks(project).errors == []


def test_crlf_table_is_an_error(project):
    table = project / "ds" / "tables" / "cells" / "default.tsv"
    table.write_bytes(TABLE_3D.replace("\n", "\r\n").encode())
    commit_all(project.parent)
    assert "CRLF" in messages(cp.run_checks(project))


def test_comma_separated_table_is_an_error(project):
    table = project / "ds" / "tables" / "cells" / "default.tsv"
    table.write_text("label_id,anchor_x,anchor_y,anchor_z\n1,1,1,1\n")
    commit_all(project.parent)
    assert "not tab-separated" in messages(cp.run_checks(project))


def test_ragged_table_is_an_error(project):
    table = project / "ds" / "tables" / "cells" / "default.tsv"
    table.write_text(TABLE_3D + "2\t1\n")
    commit_all(project.parent)
    assert "wrong number of columns, e.g. line 3" in messages(cp.run_checks(project))


def test_uncommitted_table_is_an_error(project):
    extra = project / "ds" / "tables" / "cells" / "extra.tsv"
    extra.write_text("label_id\tarea\n1\t4\n")
    assert "not committed to git" in messages(cp.run_checks(project))


def test_case_mismatch_is_an_error(project):
    # Referenced as tables/Cells but committed as tables/cells: works on a
    # case-insensitive Mac, fails on GitHub.
    edit_dataset(
        project,
        lambda d: d["sources"]["cells"]["segmentation"]["tableData"]["tsv"].update(relativePath="tables/Cells"),
    )
    errors = messages(cp.run_checks(project))
    assert "case sensitive" in errors or "does not exist" in errors


def test_git_lfs_pointer_is_an_error(project):
    table = project / "ds" / "tables" / "cells" / "default.tsv"
    table.write_text("version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 12\n")
    commit_all(project.parent)
    assert "git-lfs pointer" in messages(cp.run_checks(project))


def test_personal_data_column_is_a_warning(project):
    table = project / "ds" / "tables" / "cells" / "extra.tsv"
    table.write_text("label_id\tpatient_id\n1\tP1\n")
    commit_all(project.parent)
    report = cp.run_checks(project)
    assert any("personal data" in m for _, m in report.warnings)


def test_readme_placeholders_are_a_warning(project):
    (project.parent / "README.md").write_text("# Project name\nhttps://github.com/OWNER/REPO\n")
    commit_all(project.parent)
    assert any("placeholders" in m for _, m in cp.run_checks(project).warnings)


# ---------------------------------------------------------------- remote checks


def zarr_v04(root: Path, units: bool = True) -> None:
    axes = [{"name": a, "type": "space", **({"unit": "nanometer"} if units else {})} for a in "zyx"]
    write_json(root / ".zattrs", {"multiscales": [{"version": "0.4", "axes": axes,
                                                   "datasets": [{"path": "s0"}, {"path": "s1"}]}]})
    write_json(root / "s1" / ".zarray", {"zarr_format": 2})


def zarr_v05(root: Path) -> None:
    axes = [{"name": a, "type": "space", "unit": "nanometer"} for a in "zyx"]
    write_json(root / "zarr.json", {"zarr_format": 3, "node_type": "group", "attributes": {
        "ome": {"version": "0.5", "multiscales": [{"axes": axes, "datasets": [{"path": "0"}]}]}}})
    write_json(root / "0" / "zarr.json", {"zarr_format": 3, "node_type": "array"})


@pytest.fixture
def server(tmp_path):
    """A local HTTP server for fake remote stores; yields (base URL, folder)."""
    root = tmp_path / "store"
    root.mkdir()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    handler.log_message = lambda *args: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", root
    httpd.shutdown()


def test_ome_zarr_04_opens(server):
    base, root = server
    zarr_v04(root / "em.ome.zarr")
    assert cp.check_ome_zarr(f"{base}/em.ome.zarr") == ([], [])


def test_ome_zarr_05_opens_with_a_warning(server):
    base, root = server
    zarr_v05(root / "em.ome.zarr")
    errors, warnings = cp.check_ome_zarr(f"{base}/em.ome.zarr")
    assert errors == []
    assert any("OME-Zarr 0.5" in w for w in warnings)


def test_missing_store_is_an_error(server):
    base, _ = server
    errors, _ = cp.check_ome_zarr(f"{base}/missing.ome.zarr")
    assert errors and "HTTP 404" in errors[0]


def test_missing_lowest_resolution_is_an_error(server):
    base, root = server
    zarr_v04(root / "em.ome.zarr")
    (root / "em.ome.zarr" / "s1" / ".zarray").unlink()
    errors, _ = cp.check_ome_zarr(f"{base}/em.ome.zarr")
    assert errors and "s1/.zarray" in errors[0]


def test_missing_units_is_a_warning(server):
    base, root = server
    zarr_v04(root / "em.ome.zarr", units=False)
    errors, warnings = cp.check_ome_zarr(f"{base}/em.ome.zarr")
    assert errors == []
    assert any("no unit" in w for w in warnings)


def test_not_an_image_is_an_error(server):
    base, root = server
    write_json(root / "x.ome.zarr" / ".zattrs", {"something": "else"})
    errors, _ = cp.check_ome_zarr(f"{base}/x.ome.zarr")
    assert errors and "multiscales" in errors[0]
