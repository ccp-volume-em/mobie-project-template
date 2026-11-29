"""Write remote image addresses from a CSV file into each dataset.json.

MoBIE opens a project from GitHub by streaming each source's image data from
its remote OME-Zarr address (`imageData` → `ome.zarr.s3` → `s3Address`).
This script adds or updates that entry for every row of a CSV with the
columns `dataset,source,address` (or `s3Address`), leaving the local `ome.zarr` entry (for the
maintainer's own copy) as it is.

Usage:
    python tools/add_remote_addresses.py remote_addresses.csv          # dry run
    python tools/add_remote_addresses.py remote_addresses.csv --write

Addresses must be https:// URLs of the OME-Zarr folder (the one that holds
`.zattrs` or `zarr.json`), e.g. a BioImage Archive address
`https://.../S-BIADxxxx/<uuid>/<uuid>.ome.zarr`. Check them afterwards with
`python tools/check_project.py --remote`.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_KINDS = ("image", "segmentation")


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        # Accept the s3Address column name used by MoBIE and existing projects.
        if "address" not in row and "s3Address" in row:
            row["address"] = row.pop("s3Address")
    missing = {"dataset", "source", "address"} - set(rows[0] if rows else {})
    if missing:
        raise SystemExit(f"{path} needs the columns dataset,source,address (missing {missing}).")
    for row in rows:
        address = row["address"].strip().rstrip("/")
        if not address.startswith("https://"):
            raise SystemExit(
                f"{row['dataset']}/{row['source']}: address must start with https://, "
                f"got {address!r}. s3:// addresses need the bucket's public https endpoint."
            )
        row["address"] = address
    return rows


def apply(rows: list[dict[str, str]], data: Path) -> dict[Path, dict]:
    """Return the updated dataset.json contents, keyed by path; report each change."""
    updated: dict[Path, dict] = {}
    errors = []
    for row in rows:
        path = data / row["dataset"] / "dataset.json"
        if path not in updated:
            if not path.is_file():
                errors.append(f"no {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")
                continue
            updated[path] = json.loads(path.read_text(encoding="utf-8"))
        sources = updated[path]["sources"]
        source = sources.get(row["source"])
        if source is None:
            errors.append(f"{row['dataset']}: no source {row['source']!r} in dataset.json")
            continue
        kind = next((k for k in SOURCE_KINDS if k in source), None)
        if kind is None:
            errors.append(f"{row['dataset']}/{row['source']}: not an image or segmentation")
            continue
        image_data = source[kind].setdefault("imageData", {})
        old = image_data.get("ome.zarr.s3", {}).get("s3Address")
        if old != row["address"]:
            image_data["ome.zarr.s3"] = {"s3Address": row["address"]}
            print(f"{row['dataset']}/{row['source']}: {old or '(none)'} -> {row['address']}")
    if errors:
        raise SystemExit("\n".join(errors))
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("csv", type=Path, help="CSV with dataset,source,address")
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--write", action="store_true", help="save (default: dry run)")
    args = parser.parse_args(argv)

    updated = apply(read_rows(args.csv), args.data)
    if not args.write:
        print("\nDry run: nothing saved. Add --write to update dataset.json.")
        return 0
    for path, content in updated.items():
        path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")
    print(f"\nUpdated {len(updated)} dataset.json file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
