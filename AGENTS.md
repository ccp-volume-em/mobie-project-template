# Instructions for AI assistants

This file tells any AI coding assistant how to work in this repository. Most
assistants read `AGENTS.md` automatically (Claude Code reads it through
`CLAUDE.md`). If yours doesn't, point it at this file at the start of a
session.

## About this project

<!-- Filled in by the populate-project skill. Keep it short. -->

- **Project:** one or two sentences: what the data shows, from which
  specimens and modalities.
- **Paper / preprint:** DOI, or "not yet published".
- **Image data:** where the OME-Zarr data is stored (e.g. BioImage Archive
  accession `S-BIADxxxx`, or an S3 bucket) and who controls it.
- **Approvals:** who approved public release, and on what basis (e.g.
  anonymised, ethics reference). Never record personal data here.
- **Maintainers:** who reviews and merges pull requests.

## What this repository is

A [MoBIE](https://mobie.github.io) project, published from GitHub. MoBIE
opens it from the repository address and reads `data/project.json`,
`data/<dataset>/dataset.json`, the tables and the extra views straight from
GitHub, then streams the image data from the **remote OME-Zarr** addresses in
`dataset.json`. So:

- The repository holds **only metadata**: JSON, TSV tables and small files.
  Never image data (the safety checks block it).
- Every source must have a **remote, public, anonymous** address that MoBIE
  can open (`ome.zarr.s3` with an `https://` `s3Address`). A source that is
  only on someone's disk works for them and fails for everyone else.
- The repository must be **public** for MoBIE to read it.
- File paths are **case sensitive** on GitHub, even when they work on a Mac.

The layout follows the
[MoBIE specification](https://mobie.github.io/specs/mobie_spec.html):

| Path | What it is |
| --- | --- |
| `data/project.json` | The datasets in the project, the default one, and `specVersion` |
| `data/<dataset>/dataset.json` | Sources (images, segmentations, spots, regions) and views |
| `data/<dataset>/tables/<source>/default.tsv` | Measurements for a segmentation; more tables may sit beside it |
| `data/<dataset>/misc/views/*.json` | Extra views (bookmarks), if any |
| `data/<dataset>/images/` | Local image data, git-ignored. Only for the maintainer's own copy |
| `tools/` | The checks and helper scripts. Not MoBIE data |
| `remote_addresses.csv` | `dataset,source,address`: where each source's image data lives |

## Who you're working with

The person you're helping may be a biologist who is new to GitHub, JSON and
the command line. Unless they tell you otherwise, assume they are, and teach
as you go. [START_HERE.md](START_HERE.md) is what they've been told; use its
words.

- Explain what you're about to do and why, in plain language, before doing
  it. Define jargon the first time you use it.
- Run git, GitHub and Python commands for them. When they must do something
  themselves (in Fiji, on the GitHub website, or in an archive's upload
  form), give click-by-click steps.
- Stop and ask before anything hard to undo: deleting files, rewriting
  history, changing repository settings, **making the repository public**,
  uploading data anywhere, or publishing a release.
- The content is science: which sources to include, their names, colours,
  contrast limits and views are the researcher's choice. Don't rename,
  drop or restyle anything without asking. Fix only what is broken, and
  explain the fix.
- A question ("could we…?", "is it possible…?") gets an answer with trade-offs
  and a recommendation. Change files only once they agree.
- When a check fails, say what failed and why, and show the output. Never
  weaken or skip a check to make it pass.

## Data protection and publication

These are the decisions that can't be taken back. Ask; never assume.

- **Permission:** before any data is made public, confirm the people
  responsible (group leader, collaborators, data owner) agree, and that any
  embargo (e.g. until the paper is published) has ended.
- **Human data:** for human or patient material, confirm it is anonymised and
  approved for public release (ethics approval, data protection office). File
  names, table columns, views and image metadata (e.g. OME-XML, `.zattrs`)
  must not contain names, hospital numbers, dates of birth or similar.
- **Don't send research data to an AI service.** Read only the project's
  metadata (JSON, table headers, a few rows) to do the work. Don't upload
  images or full tables to a prompt unless the project's approvals allow it.
- **Never make the repository public, upload data, or create a bucket or
  archive submission** yourself. Prepare everything, then tell the user what
  to click, and why.

## Checks

Run the checks after every change, and before every pull request:

```bash
python tools/check_project.py            # structure, schema, tables, git
python tools/check_project.py --remote   # also: is every image publicly readable?
python tools/check_project.py --remote --github OWNER/REPO   # and can MoBIE read the repo?
```

The check exits with an error if anything would stop the project working for
others. Warnings are things to look at, not blockers. On GitHub, the
*Check MoBIE project* workflow runs the same checks on every pull request and
weekly (to catch image addresses that stop working). The *Safety checks*
workflow blocks image data, large files and secrets.

If a safety check fails because a data file was committed, don't just delete
it in a new commit: it stays in the history. Stop, explain this to the user,
and make a fresh branch without that commit. A secret must be treated as
exposed: tell the user to revoke and replace it.

## How work flows

Every change goes through a pull request that **a person reviews and
merges**. Never merge a PR yourself.

1. Start from the latest `main`, on a new branch named
   `<issue-number>-<short-slug>` or a short slug (e.g. `add-em04629`). Never
   commit to `main`.
2. Commit small and often, staging files by name (not `git add .`). Use
   [Conventional Commits](https://www.conventionalcommits.org/):
   `feat(data): add the EM04629 dataset`, `fix(data): correct the s3 address
   for nuclei`, `docs: describe the views`. Description lower case, no full
   stop.
3. Acknowledge AI help with a trailer: `Assisted-by: <tool> (<model>)`. AI is
   never listed as an author, in commits, `CITATION.cff` or anywhere else.
4. Update `CHANGELOG.md` under `## [Unreleased]`.
5. Push and open a PR using the template, then stop. If the user reviews
   alone, open it as a draft and tell them to look at it after a break, and
   to open the project in Fiji from the branch first (see the
   `check-project` skill).
6. GitHub closes an issue when a merged PR says *fixes*, *closes* or
   *resolves* before `#N`. Only write that for an issue the PR completely
   resolves; otherwise write "part of #N".

Never force-push, rewrite pushed history, push to `main`, skip pre-commit
checks, or change the user's `git config`.

## Versions

Like the [PlatyBrowser](https://github.com/mobie/platybrowser-project), data
releases are tagged `vMAJOR.MINOR.PATCH`, and a paper cites the release it
used:

- **Patch:** derived data corrected, e.g. a fixed segmentation, new columns
  in a table, a changed contrast or colour.
- **Minor:** derived data or views added, e.g. a new segmentation, table or
  view.
- **Major:** a new modality or specimen (dataset) added, or anything
  removed or renamed, which breaks views and links others have saved.

Never change or delete what a released version points to: a tag is what
readers of a paper open, and the remote image data at those addresses must
stay. Add new data at new addresses. Use the **prepare-release** skill when a
maintainer asks for a release.

## Skills

Step-by-step procedures live in `.agents/skills/<name>/SKILL.md`. If your
assistant doesn't load skills automatically, read the file and follow it.

| Skill | Use it to… |
| --- | --- |
| `populate-project` | add a local MoBIE project to this repository (first time, or a new dataset) |
| `check-project` | run the checks, explain the results and fix what's broken, before a PR or going public |
| `prepare-release` | tag a data release, e.g. for a paper |

## Commands

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -r tools/requirements.txt
pre-commit install                                  # once per copy
python tools/import_project.py /path/to/local/project      # copy metadata into data/
python tools/add_remote_addresses.py remote_addresses.csv  # write remote addresses into dataset.json
python tools/check_project.py --remote                     # check everything
pytest                                                     # test the tools themselves
```

Before installing anything, check that the virtual environment is active
(`python -c "import sys; print(sys.prefix)"` should point into `.venv`).

## Project-specific notes

<!-- Rules, decisions and exceptions specific to this project. -->
