"""Copy a local MoBIE project's metadata into this repository's data/ folder.

Copies project.json, each dataset's dataset.json, tables/ and misc/, and
nothing else: image data (images/, *.ome.zarr, *.n5, ...) stays where it is
and is referenced by remote address instead. Text files are written with
Unix line endings and without executable bits, as GitHub serves them to
MoBIE on every platform.

Usage:
    python tools/import_project.py /path/to/local/project        # dry run
    python tools/import_project.py /path/to/local/project --write

The source is the folder containing project.json (often called data/).
Without --write, nothing is changed: the script lists what it would copy and
what it skips.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".json", ".tsv", ".csv", ".txt", ".md", ".xml"}
# Per-dataset folders that hold metadata MoBIE reads from GitHub.
METADATA_FOLDERS = ("tables", "misc")
# Never copy these, wherever they appear: they are image data or caches.
SKIP_SUFFIXES = (".zarr", ".n5", ".h5", ".hdf5", ".tif", ".tiff", ".xml", ".mrc")
S3_XML_FORMATS = ("bdv.n5.s3", "bdv.ome.zarr.s3")
SKIP_NAMES = {".DS_Store", "__pycache__", ".ipynb_checkpoints"}


def find_project(source: Path) -> Path:
    """Return the folder holding project.json: `source` itself or `source/data`."""
    for candidate in (source, source / "data"):
        if (candidate / "project.json").is_file():
            return candidate
    raise SystemExit(f"No project.json in {source} or {source / 'data'}.")


def plan(project: Path) -> tuple[list[tuple[Path, Path]], list[Path]]:
    """Files to copy as (source, path relative to data/), and paths skipped."""
    copies: list[tuple[Path, Path]] = [(project / "project.json", Path("project.json"))]
    skipped: list[Path] = []
    datasets = json.loads((project / "project.json").read_text(encoding="utf-8"))[
        "datasets"
    ]
    for name in datasets:
        folder = project / name
        if not (folder / "dataset.json").is_file():
            raise SystemExit(f"Dataset {name!r} has no {folder / 'dataset.json'}.")
        copies.append((folder / "dataset.json", Path(name, "dataset.json")))
        for sub in METADATA_FOLDERS:
            for path in sorted((folder / sub).rglob("*")):
                rel = path.relative_to(project)
                if any(
                    part in SKIP_NAMES or part.lower().endswith(SKIP_SUFFIXES)
                    for part in rel.parts
                ):
                    skipped.append(rel)
                elif path.is_file():
                    copies.append((path, rel))
        # bdv.n5.s3 and bdv.ome.zarr.s3 sources keep their remote address in a
        # small XML file, usually under images/, which MoBIE reads from GitHub.
        xml_paths = set()
        dataset = json.loads((folder / "dataset.json").read_text(encoding="utf-8"))
        for source in dataset.get("sources", {}).values():
            for body in source.values():
                for fmt, entry in body.get("imageData", {}).items():
                    if fmt in S3_XML_FORMATS and "relativePath" in entry:
                        xml_paths.add(folder / entry["relativePath"])
        for xml in sorted(xml_paths):
            if xml.is_file():
                copies.append((xml, xml.relative_to(project)))
        if (folder / "images").exists():
            skipped.append(Path(name, "images"))
    return copies, skipped


def copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix.lower() in TEXT_SUFFIXES:
        text = source.read_text(encoding="utf-8-sig")
        target.write_text(text.replace("\r\n", "\n").replace("\r", "\n"), encoding="utf-8")
    else:
        target.write_bytes(source.read_bytes())
    target.chmod(0o644)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("source", type=Path, help="local MoBIE project folder")
    parser.add_argument("--dest", type=Path, default=ROOT / "data")
    parser.add_argument("--write", action="store_true", help="copy (default: dry run)")
    args = parser.parse_args(argv)

    project = find_project(args.source.expanduser().resolve())
    copies, skipped = plan(project)
    for _, rel in copies:
        print(f"{'copy' if args.write else 'would copy'}  {rel.as_posix()}")
    for rel in skipped:
        print(f"skip  {rel.as_posix()}  (image data: reference it by remote address)")
    if not args.write:
        print(f"\nDry run: {len(copies)} files. Add --write to copy them to {args.dest}.")
        return 0
    for source, rel in copies:
        copy(source, args.dest / rel)
    print(f"\nCopied {len(copies)} files to {args.dest}. Next: python tools/check_project.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
