"""Check that this MoBIE project will work when others open it from GitHub.

MoBIE opens a project from a public GitHub repository: it reads the JSON and
TSV files from raw.githubusercontent.com and streams each source's image data
from its remote OME-Zarr address. This script looks for everything that
would break that for other people, even if the project works on your own
computer.

Usage:
    python tools/check_project.py                  # offline checks
    python tools/check_project.py --remote         # also open every image address
    python tools/check_project.py --remote --github OWNER/REPO
                                                   # and read the repo as MoBIE does

Offline checks: project.json and dataset.json against the MoBIE 0.3 schemas
(vendored in tools/schema/), names, views refer to existing sources, every
source has a remote address, tables exist with the columns MoBIE needs, every
file MoBIE reads is committed with the exact upper/lower case, and nothing is
a git-lfs pointer or symlink.

--remote: every remote OME-Zarr opens anonymously over https (metadata and
the lowest-resolution array), and has physical units.

--github: the repository is public, its default branch is `main` (the branch
the plain "Open MoBIE Project" command reads), and the project files can be
read from raw.githubusercontent.com.

Exit status: 0 no errors (warnings are allowed), 1 errors found, 2 usage error.
"""

from __future__ import annotations

import argparse
import csv
import ipaddress
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = Path(__file__).resolve().parent / "schema"
SPEC_MAJOR_MINOR = "0.3"

# imageData formats MoBIE can read without the files being on the user's disk.
REMOTE_FORMATS = ("ome.zarr.s3", "bdv.ome.zarr.s3", "bdv.n5.s3", "openOrganelle.s3")
S3_XML_FORMATS = ("bdv.ome.zarr.s3", "bdv.n5.s3")
# Characters that break or complicate the raw.githubusercontent.com URLs MoBIE
# builds from names and paths.
UNSAFE_NAME = re.compile(r"[^A-Za-z0-9._\-+]")
# Columns that suggest a table may hold personal data. A prompt to look, not proof.
PERSONAL_COLUMNS = re.compile(
    r"patient|surname|first.?name|forename|birth|\bdob\b|nhs|mrn|hospital.?n|postcode|e-?mail",
    re.IGNORECASE,
)
TIMEOUT = 30
USER_AGENT = "mobie-project-template-check/1.0"


@dataclass
class Report:
    errors: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[tuple[str, str]] = field(default_factory=list)

    def error(self, where: str, message: str) -> None:
        self.errors.append((where, message))

    def warn(self, where: str, message: str) -> None:
        self.warnings.append((where, message))


# ---------------------------------------------------------------- helpers


def load_json(path: Path, report: Report, where: str) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        report.error(where, f"{path.name} is missing")
    except (UnicodeDecodeError, json.JSONDecodeError) as err:
        report.error(where, f"{path.name} is not valid JSON: {err}")
    return None


def schema_validator(name: str):
    """A jsonschema validator for a vendored MoBIE schema, or None if unavailable."""
    try:
        import jsonschema
        from referencing import Registry, Resource
    except ImportError:
        return None
    resources = []
    for path in SCHEMA_DIR.glob("*.schema.json"):
        contents = json.loads(path.read_text(encoding="utf-8"))
        resource = Resource.from_contents(contents)
        # The schemas refer to each other by absolute URL, some over http and
        # some over https: register both so validation never goes online.
        url = contents["$id"]
        for scheme_url in {url, url.replace("http://", "https://"), url.replace("https://", "http://")}:
            resources.append((scheme_url, resource))
    registry = Registry().with_resources(resources)
    schema = json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    cls = jsonschema.validators.validator_for(schema)
    return cls(schema, registry=registry)


def validate(validator, instance: Any, report: Report, where: str) -> None:
    if validator is None:
        return
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path)):
        # A failed oneOf/anyOf says only "not valid under any of the given
        # schemas". The alternative that got furthest into the data (e.g. the
        # imageDisplay, not "segmentationDisplay is required") says what to fix.
        while err.context:
            err = max(err.context, key=lambda e: len(e.absolute_path))
        location = "/".join(str(p) for p in err.absolute_path) or "(top level)"
        report.error(where, f"schema: at {location}: {short(err.message)}")


def short(text: str, limit: int = 300) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def git_files(root: Path) -> dict[str, str] | None:
    """Tracked files as {path: mode}, or None if `root` isn't a git checkout."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "-s", "-z"], cwd=root, capture_output=True, text=True, check=True
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    files = {}
    for entry in out.split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            files[path] = meta.split()[0]
    return files


def lfs_patterns(root: Path) -> list[str]:
    attributes = root / ".gitattributes"
    if not attributes.exists():
        return []
    return [
        line.split()[0]
        for line in attributes.read_text(encoding="utf-8").splitlines()
        if "filter=lfs" in line and line.split()
    ]


def walk_strings(node: Any, keys: set[str]) -> Iterator[str]:
    """Every string found (at any depth) under a key in `keys`."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in keys:
                yield from all_strings(value)
            else:
                yield from walk_strings(value, keys)
    elif isinstance(node, list):
        for item in node:
            yield from walk_strings(item, keys)


def all_strings(node: Any) -> Iterator[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from all_strings(value)
    elif isinstance(node, list):
        for item in node:
            yield from all_strings(item)


def merged_grid_names(views: dict) -> Iterator[str]:
    for view in views.values():
        for transform in view.get("sourceTransforms", []) or []:
            grid = transform.get("mergedGrid") if isinstance(transform, dict) else None
            if grid:
                name = grid.get("mergedGridSourceName", "")
                yield name
                for source in grid.get("sources", []):
                    yield f"{source}_{name}"


# ---------------------------------------------------------------- offline checks


@dataclass
class Context:
    data: Path  # folder holding project.json
    repo: Path  # git root (data's parent, normally)
    tracked: dict[str, str] | None
    lfs: list[str]
    report: Report
    remote_sources: list[tuple[str, str, str, dict]] = field(default_factory=list)


def check_repo_file(ctx: Context, path: Path, where: str, what: str) -> bool:
    """Check a file MoBIE will fetch from GitHub: exists, exact case, committed, plain."""
    report = ctx.report
    if not path.exists():
        report.error(where, f"{what} {display(ctx, path)} does not exist")
        return False
    rel = display(ctx, path)
    if ctx.tracked is not None:
        mode = ctx.tracked.get(rel)
        if mode is None:
            lower = {p.lower(): p for p in ctx.tracked}
            if rel.lower() in lower:
                report.error(
                    where,
                    f"{what} is referenced as {rel} but committed as {lower[rel.lower()]}: "
                    "GitHub paths are case sensitive, so MoBIE won't find it",
                )
            else:
                report.error(where, f"{what} {rel} is not committed to git, so MoBIE can't read it")
            return False
        if mode == "120000":
            report.warn(
                where,
                f"{what} {rel} is a symlink. MoBIE follows it for tables, but other tools "
                "reading the repository won't: prefer a real copy",
            )
        elif mode == "100755":
            report.warn(where, f"{rel} is executable; fix with: git update-index --chmod=-x {rel}")
    if path.is_file():
        with path.open("rb") as handle:
            head = handle.read(200)
        if head.startswith(b"version https://git-lfs"):
            report.error(
                where,
                f"{rel} is a git-lfs pointer: GitHub serves the pointer, not the file, to MoBIE",
            )
    return True


def display(ctx: Context, path: Path) -> str:
    try:
        return path.resolve().relative_to(ctx.repo.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def check_project(ctx: Context) -> list[str]:
    report = ctx.report
    where = "project.json"
    project = load_json(ctx.data / "project.json", report, where)
    if project is None:
        return []
    if ctx.tracked is not None:
        check_repo_file(ctx, ctx.data / "project.json", where, "project.json")
    validate(schema_validator("project"), project, report, where)
    spec = str(project.get("specVersion", ""))
    if spec and not spec.startswith(SPEC_MAJOR_MINOR + "."):
        report.error(
            where,
            f"specVersion is {spec}; these checks and current MoBIE expect {SPEC_MAJOR_MINOR}.x. "
            "Migrate it with mobie-utils-python (mobie.migrate_project)",
        )
    datasets = project.get("datasets", [])
    if not isinstance(datasets, list):
        return []
    if project.get("defaultDataset") not in datasets:
        report.error(where, f"defaultDataset {project.get('defaultDataset')!r} is not in datasets")
    for name in datasets:
        if isinstance(name, str) and UNSAFE_NAME.search(name):
            report.warn(where, f"dataset name {name!r} has characters that need escaping in URLs")
    return [d for d in datasets if isinstance(d, str)]


def check_dataset(ctx: Context, name: str) -> None:
    report = ctx.report
    folder = ctx.data / name
    where = f"{name}/dataset.json"
    if not folder.is_dir():
        report.error(name, f"dataset folder data/{name} is missing")
        return
    dataset = load_json(folder / "dataset.json", report, where)
    if dataset is None:
        return
    check_repo_file(ctx, folder / "dataset.json", where, "dataset.json")
    validate(schema_validator("dataset"), dataset, report, where)
    sources = dataset.get("sources", {}) if isinstance(dataset.get("sources"), dict) else {}
    views = dataset.get("views", {}) if isinstance(dataset.get("views"), dict) else {}
    is_2d = bool(dataset.get("is2D", False))

    for source_name, source in sources.items():
        check_source(ctx, name, folder, source_name, source, is_2d)

    extra_views: dict[str, dict] = {}
    views_folder = folder / "misc" / "views"
    views_validator = schema_validator("views")
    for view_file in sorted(views_folder.glob("*.json")) if views_folder.is_dir() else []:
        file_where = f"{name}/misc/views/{view_file.name}"
        content = load_json(view_file, report, file_where)
        if content is None:
            continue
        check_repo_file(ctx, view_file, file_where, "view file")
        validate(views_validator, content, report, file_where)
        if isinstance(content.get("views"), dict):
            extra_views.update(content["views"])

    all_views = {**views, **extra_views}
    known = set(sources) | set(walk_strings(all_views, {"sourceNamesAfterTransform"}))
    known |= set(merged_grid_names(all_views))
    for view_name, view in all_views.items():
        referenced = set(walk_strings(view, {"sources", "nestedSources", "tableSource"}))
        for missing in sorted(referenced - known):
            report.error(where, f"view {view_name!r} shows source {missing!r}, which is not defined")
    if not views:
        return
    used = set(walk_strings(all_views, {"sources", "nestedSources", "tableSource"}))
    unused = sorted(set(sources) - used)
    if unused:
        report.warn(
            where,
            f"{len(unused)} source(s) appear in no view, so users can't find them in the menus: "
            + ", ".join(unused[:5])
            + (" ..." if len(unused) > 5 else ""),
        )


def check_source(
    ctx: Context, dataset: str, folder: Path, name: str, source: dict, is_2d: bool
) -> None:
    report = ctx.report
    where = f"{dataset}/{name}"
    if UNSAFE_NAME.search(name):
        report.warn(where, "source name has spaces or special characters; prefer letters, digits, _ - .")
    if not isinstance(source, dict) or len(source) != 1:
        return  # the schema check reports it
    kind, body = next(iter(source.items()))
    if not isinstance(body, dict):
        return

    image_data = body.get("imageData")
    if isinstance(image_data, dict):
        remote = [fmt for fmt in REMOTE_FORMATS if fmt in image_data]
        if not remote:
            report.error(
                where,
                f"has only local image data ({', '.join(image_data)}). Others can't open it: "
                "upload it as OME-Zarr to public storage and add its address (ome.zarr.s3)",
            )
        for fmt in remote:
            entry = image_data[fmt]
            if not isinstance(entry, dict):
                continue
            if fmt in ("ome.zarr.s3", "openOrganelle.s3"):
                check_address(report, where, entry)
                if fmt == "ome.zarr.s3" and isinstance(entry.get("s3Address"), str):
                    ctx.remote_sources.append((dataset, name, entry["s3Address"].rstrip("/"), entry))
            else:
                xml = folder / str(entry.get("relativePath", ""))
                if check_repo_file(ctx, xml, where, f"{fmt} metadata"):
                    address = address_from_xml(xml, report, where)
                    if address:
                        ctx.remote_sources.append((dataset, name, address, {"n5": fmt == "bdv.n5.s3"}))

    table = body.get("tableData", {}).get("tsv") if isinstance(body.get("tableData"), dict) else None
    if isinstance(table, dict) and isinstance(table.get("relativePath"), str):
        check_tables(ctx, where, folder / table["relativePath"], kind, is_2d)


def check_address(report: Report, where: str, entry: dict) -> None:
    address = entry.get("s3Address", "")
    if "region" in entry:
        report.error(
            where,
            "has a 'region' key: the MoBIE schema calls it 'signingRegion' "
            "(mobie-utils-python's add_remote_project_metadata writes the wrong name)",
        )
    parsed = urllib.parse.urlparse(str(address))
    if parsed.scheme != "https":
        report.error(
            where,
            f"s3Address {address!r} must be an https:// address of the form "
            "https://<endpoint>/<bucket>/<path>.ome.zarr",
        )
        return
    if parsed.query and re.search(r"(?i)signature|x-amz-|token|expires", parsed.query):
        report.error(where, "s3Address is a signed or tokenised URL: it will expire or leak access")
    elif parsed.query:
        report.warn(where, "s3Address has a query string (?...), which MoBIE will not expect")
    host = parsed.hostname or ""
    if is_private_host(host):
        report.error(
            where,
            f"s3Address host {host!r} is local or on a private network: "
            "people outside your institute can't reach it",
        )


def is_private_host(host: str) -> bool:
    if host in ("localhost",) or host.endswith((".local", ".localhost", ".internal", ".lan")):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "." not in host
    return ip.is_private or ip.is_loopback or ip.is_link_local


def address_from_xml(xml: Path, report: Report, where: str) -> str | None:
    import xml.etree.ElementTree as ET

    try:
        tree = ET.parse(xml)
    except ET.ParseError as err:
        report.error(where, f"{xml.name} is not valid XML: {err}")
        return None
    values = {tag: tree.findtext(f".//{tag}") for tag in ("ServiceEndpoint", "BucketName", "Key")}
    if not all(values.values()):
        report.error(where, f"{xml.name} lacks ServiceEndpoint, BucketName or Key")
        return None
    address = f"{values['ServiceEndpoint'].rstrip('/')}/{values['BucketName']}/{values['Key'].strip('/')}"
    check_address(report, where, {"s3Address": address})
    return address


# Required default.tsv columns, by source kind. Alternative layouts that
# MoBIE also accepts are recognised by their first column.
ID_COLUMN = {"segmentation": "label_id", "spots": "spot_id", "regions": "region_id"}
ALTERNATIVE_LAYOUTS = {"label": "scikit-image", "Label": "MorphoLibJ"}


def required_columns(kind: str, is_2d: bool) -> tuple[list[str], list[str]]:
    """(required, recommended) default.tsv columns for a source kind."""
    axes = ["x", "y"] if is_2d else ["x", "y", "z"]
    if kind == "segmentation":
        return (
            ["label_id"] + [f"anchor_{a}" for a in axes],
            [f"bb_{m}_{a}" for m in ("min", "max") for a in axes],
        )
    if kind == "spots":
        return ["spot_id"] + axes, []
    if kind == "regions":
        return ["region_id"], []
    return [], []


def check_tables(ctx: Context, where: str, table_folder: Path, kind: str, is_2d: bool) -> None:
    report = ctx.report
    if not table_folder.is_dir():
        report.error(where, f"table folder {display(ctx, table_folder)} does not exist")
        return
    default = table_folder / "default.tsv"
    if not default.exists():
        report.error(where, f"{display(ctx, table_folder)} has no default.tsv, which MoBIE requires")
    id_column = ID_COLUMN.get(kind)
    for table in sorted(table_folder.glob("*.tsv")):
        table_where = f"{where} ({table.name})"
        if not check_repo_file(ctx, table, table_where, "table"):
            continue
        header = check_tsv(table, report, table_where)
        if header is None:
            continue
        personal = [c for c in header if PERSONAL_COLUMNS.search(c)]
        if personal:
            report.warn(
                table_where,
                f"column(s) {personal} might hold personal data: check before publishing",
            )
        if header[0] in ALTERNATIVE_LAYOUTS and kind == "segmentation":
            report.warn(
                table_where,
                f"uses the {ALTERNATIVE_LAYOUTS[header[0]]} column layout; MoBIE reads it, but "
                "the MoBIE layout (label_id, anchor_*, bb_*) works with more tools",
            )
            continue
        if table.name == "default.tsv":
            required, recommended = required_columns(kind, is_2d)
            missing = [c for c in required if c not in header]
            if missing:
                report.error(table_where, f"missing required column(s) {missing}")
            missing_rec = [c for c in recommended if c not in header]
            if missing_rec:
                report.warn(
                    table_where,
                    f"missing bounding-box column(s) {missing_rec}: MoBIE can't zoom to objects",
                )
            if kind == "regions" and len(header) < 2:
                report.error(table_where, "regions tables need at least one column besides region_id")
        elif id_column and id_column not in header:
            report.error(table_where, f"has no {id_column} column, so MoBIE can't join it to default.tsv")


def check_tsv(path: Path, report: Report, where: str) -> list[str] | None:
    raw = path.read_bytes()
    if b"\r\n" in raw[:65536]:
        report.error(where, "has Windows (CRLF) line endings; save it with Unix (LF) line endings")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        report.error(where, "is not UTF-8 text")
        return None
    rows = list(csv.reader(text.splitlines(), delimiter="\t"))
    if not rows or not rows[0]:
        report.error(where, "is empty")
        return None
    header = [c.strip() for c in rows[0]]
    if len(header) == 1 and ("," in header[0] or ";" in header[0]):
        report.error(where, "is not tab-separated (looks like CSV); MoBIE tables use tabs")
        return None
    if len(set(header)) != len(header):
        report.error(where, "has duplicate column names")
    bad = [i + 2 for i, row in enumerate(rows[1:]) if row and len(row) != len(header)]
    if bad:
        report.error(where, f"{len(bad)} row(s) have the wrong number of columns, e.g. line {bad[0]}")
    if len(rows) < 2:
        report.warn(where, "has a header but no rows")
    return header


def check_repository(ctx: Context) -> None:
    report = ctx.report
    if ctx.tracked is None:
        report.warn("repository", "not a git checkout: skipped the checks on committed files")
        return
    if any(re.search(r"(data|\.tsv|\.json|\*)", p) for p in ctx.lfs):
        report.error(
            ".gitattributes",
            "uses git-lfs for project files: GitHub serves LFS pointers, not the files, to MoBIE",
        )
    if not (ctx.repo / "LICENSE").exists():
        report.warn("repository", "no LICENSE: others may not legally reuse the project")
    readme = ctx.repo / "README.md"
    if readme.exists():
        text = readme.read_text(encoding="utf-8")
        if "template-about:start" in text or "OWNER/REPO" in text or "# Project name" in text:
            report.warn("README.md", "still has template placeholders (OWNER/REPO, Project name, ...)")
    citation = ctx.repo / "CITATION.cff"
    if citation.exists() and "0000-0000-0000-0000" in citation.read_text(encoding="utf-8"):
        report.warn("CITATION.cff", "still has placeholder authors")


# ---------------------------------------------------------------- online checks


def fetch(url: str) -> tuple[int, bytes]:
    """GET `url` anonymously: (status, body). Status 0 means no connection."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return response.status, response.read(2_000_000)
        except urllib.error.HTTPError as err:
            return err.code, b""
        except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
            if attempt:
                return 0, str(getattr(err, "reason", err)).encode()
    return 0, b""


def check_ome_zarr(address: str) -> tuple[list[str], list[str]]:
    """Open an OME-Zarr anonymously: (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    status, body = fetch(f"{address}/.zattrs")
    version, attrs = "0.4", None
    if status == 200:
        attrs = json.loads(body or b"{}")
    else:
        status3, body3 = fetch(f"{address}/zarr.json")
        if status3 == 200:
            attrs = json.loads(body3 or b"{}").get("attributes", {}).get("ome")
            version = "0.5"
            if attrs is None:
                errors.append("zarr.json has no OME metadata (attributes.ome)")
                return errors, warnings
        elif status in (0,) and status3 in (0,):
            return [f"could not connect ({body.decode(errors='replace')})"], warnings
        else:
            hint = {401: "needs a login", 403: "access denied: the bucket or object is not public",
                    404: "not found: check the address and that the upload finished"}
            code = status if status != 404 else status3
            return [f"no OME-Zarr metadata at this address (HTTP {code}: {hint.get(code, 'error')})"], warnings
    multiscales = (attrs or {}).get("multiscales")
    if not multiscales:
        return ["has no 'multiscales' metadata: it is not an OME-Zarr image"], warnings
    meta = multiscales[0]
    version = str(meta.get("version", (attrs or {}).get("version", version)))
    if version.startswith("0.5"):
        warnings.append(
            "is OME-Zarr 0.5 (Zarr v3): needs a recent MoBIE (MoBIE-latest update site); "
            "OME-Zarr 0.4 opens in every version"
        )
    elif not version.startswith("0.4"):
        warnings.append(f"is OME-Zarr {version}; MoBIE is tested with 0.4 (and 0.5 in recent versions)")
    axes = meta.get("axes", [])
    space = [a for a in axes if isinstance(a, dict) and a.get("type") == "space"]
    if space and not all(a.get("unit") for a in space):
        warnings.append("spatial axes have no unit: MoBIE will show pixels, not physical sizes")
    datasets = meta.get("datasets", [])
    if not datasets:
        errors.append("multiscales lists no resolution levels")
        return errors, warnings
    lowest = datasets[-1].get("path", "")
    array_meta = ".zarray" if version.startswith("0.4") else "zarr.json"
    status, _ = fetch(f"{address}/{lowest}/{array_meta}")
    if status != 200:
        errors.append(f"metadata opens but the array {lowest}/{array_meta} does not (HTTP {status})")
    return errors, warnings


def check_n5(address: str) -> tuple[list[str], list[str]]:
    status, _ = fetch(f"{address}/attributes.json")
    if status != 200:
        return [f"no N5 attributes.json at {address} (HTTP {status})"], []
    return [], []


def check_remote(ctx: Context) -> None:
    unique: dict[str, list[str]] = {}
    n5: set[str] = set()
    for dataset, name, address, entry in ctx.remote_sources:
        unique.setdefault(address, []).append(f"{dataset}/{name}")
        if entry.get("n5"):
            n5.add(address)
    print(f"Opening {len(unique)} remote image address(es)...", file=sys.stderr)

    def run(address: str):
        return address, (check_n5(address) if address in n5 else check_ome_zarr(address))

    with ThreadPoolExecutor(max_workers=8) as pool:
        for address, (errors, warnings) in pool.map(run, unique):
            where = ", ".join(unique[address])
            for message in errors:
                ctx.report.error(where, f"{message} [{address}]")
            for message in warnings:
                ctx.report.warn(where, message)


def check_github(ctx: Context, repo: str, datasets: list[str]) -> None:
    report = ctx.report
    where = f"github.com/{repo}"
    status, body = fetch(f"https://api.github.com/repos/{repo}")
    if status == 404:
        report.error(where, "can't be seen without logging in: the repository is private (or misspelt). "
                     "MoBIE can only open public repositories")
        return
    if status != 200:
        report.warn(where, f"couldn't ask GitHub about the repository (HTTP {status}); skipped")
        branch = "main"
    else:
        info = json.loads(body)
        branch = info.get("default_branch", "main")
        if info.get("private"):
            report.error(where, "is private: MoBIE can only open public repositories")
        if branch != "main":
            report.error(
                where,
                f"default branch is {branch!r}: the plain 'Open MoBIE Project' command reads 'main'. "
                "Rename the branch to main",
            )
    try:
        prefix = ctx.data.resolve().relative_to(ctx.repo.resolve()).as_posix()
    except ValueError:
        prefix = "data"
    prefix = "" if prefix == "." else prefix + "/"
    if prefix not in ("", "data/"):
        report.error(where, f"project.json is in {prefix}: MoBIE only looks at the root or data/")
    files = [f"{prefix}project.json"] + [f"{prefix}{d}/dataset.json" for d in datasets]
    for path in files:
        url = f"https://raw.githubusercontent.com/{repo}/main/{urllib.parse.quote(path)}"
        status, _ = fetch(url)
        if status != 200:
            report.error(where, f"MoBIE can't read {path} from the main branch (HTTP {status}): {url}")


# ---------------------------------------------------------------- main


def run_checks(data: Path, remote: bool = False, github: str | None = None) -> Report:
    data = data.resolve()
    repo = data.parent if data.name == "data" else data
    toplevel = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=data if data.exists() else ROOT,
        capture_output=True, text=True,
    )
    if toplevel.returncode == 0:
        repo = Path(toplevel.stdout.strip())
    ctx = Context(data=data, repo=repo, tracked=git_files(repo), lfs=lfs_patterns(repo), report=Report())
    if not (data / "project.json").exists():
        ctx.report.error(
            "project.json",
            f"no MoBIE project in {data}: add one with the populate-project skill",
        )
        return ctx.report
    datasets = check_project(ctx)
    for name in datasets:
        check_dataset(ctx, name)
    check_repository(ctx)
    if remote:
        check_remote(ctx)
    if github:
        check_github(ctx, github, datasets)
    return ctx.report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--data", type=Path, default=ROOT / "data", help="folder with project.json")
    parser.add_argument("--remote", action="store_true", help="open every remote image address")
    parser.add_argument("--github", metavar="OWNER/REPO", help="check MoBIE can read the repository")
    parser.add_argument("--quiet", action="store_true", help="print only errors")
    args = parser.parse_args(argv)
    if schema_validator("project") is None:
        message = "jsonschema is not installed: python -m pip install -r tools/requirements.txt"
        if os.environ.get("CI"):
            print(f"ERROR    {message}", file=sys.stderr)
            return 2  # never let CI pass without the schema checks
        print(f"{message} (schema checks skipped)", file=sys.stderr)
    if args.github and not re.fullmatch(r"[\w.-]+/[\w.-]+", args.github):
        parser.error("--github takes OWNER/REPO, e.g. mobie/platybrowser-project")

    report = run_checks(args.data, remote=args.remote, github=args.github)
    for where, message in report.errors:
        print(f"ERROR    {where}: {message}")
    if not args.quiet:
        for where, message in report.warnings:
            print(f"warning  {where}: {message}")
    summary = f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)"
    if not args.remote and not report.errors:
        summary += ". Add --remote to check the image data can be opened"
    print(summary, file=sys.stderr)
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
