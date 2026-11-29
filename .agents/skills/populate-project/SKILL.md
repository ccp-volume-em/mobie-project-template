---
name: populate-project
description: Add a local MoBIE project to this repository so others can open it from GitHub - check permission to publish, copy only the metadata and tables, point every source at public remote OME-Zarr, fill in the README and citation, run the checks and open a pull request. Use when the user asks to "add", "populate", "upload" or "publish" their MoBIE project here, or to add a new dataset to it.
---

# Add a local MoBIE project to this repository

The user has a MoBIE project on their computer (or institute storage) that
opens in Fiji, and wants others to open it from GitHub. Walk them through it
in a conversation. They may be new to GitHub and JSON: use the words of
`START_HERE.md`, explain each step before doing it, and don't assume answers.

The end state: `data/` holds the project's JSON, tables and views; every
source has a public `https://` OME-Zarr address; `python tools/check_project.py
--remote` passes; README, `CITATION.cff` and `AGENTS.md` describe the
project; and a pull request is open for a person to review.

## Before you start

- Make a virtual environment, check `sys.prefix` points into `.venv`, then
  `python -m pip install -r tools/requirements.txt` and `pre-commit install`.
- Work on a branch, e.g. `add-mobie-project` (or `add-<dataset>` when adding
  a dataset later). Explain in one sentence what a branch is.
- If `data/project.json` already exists, this is an **update**: you'll add
  or replace datasets, not start again. Never delete or rename an existing
  dataset or source without asking; if one is in a release, explain it would
  break views and links others have saved (see *Versions* in `AGENTS.md`).

## 1. Ask

Ask these in plain words, a few at a time.

1. **Where is the project?** The folder containing `project.json` (often
   called `data`). Ask them to confirm it opens correctly in Fiji now
   (`Plugins > MoBIE > Open > Open MoBIE Project...` with the local folder):
   anything broken locally will be broken for everyone.
2. **What is it?** One or two sentences: specimens, modalities,
   segmentations. The paper or preprint (DOI), if any.
3. **Permission to publish.** Do the group leader and collaborators agree?
   Is there an embargo (e.g. until the paper is out)? Is any of it **human or
   patient** data? If so: is it anonymised, and approved for public release
   (ethics approval, data protection office)? If they're unsure about any of
   this, stop here: they can keep working on a **private** repository, but it
   mustn't be made public, and the image data mustn't be uploaded anywhere
   public, until it's resolved. Record the answers (not personal details) in
   *About this project* in `AGENTS.md`.
4. **Where is the image data?** Each source's images must be OME-Zarr at a
   public `https://` address that needs no login. Ask which applies:
   - **Already public**, e.g. deposited in the
     [BioImage Archive](https://www.ebi.ac.uk/bioimage-archive/) (accession
     `S-BIADxxxx`), or in a public S3 bucket. Ask for the list of addresses,
     or where to find it (for the BioImage Archive, the study's file list).
   - **Not yet uploaded.** Explain the options and let them choose; don't
     upload anything yourself:
     - **BioImage Archive** (recommended for published work): free,
       permanent, citable, and it serves OME-Zarr over https. Deposition
       takes time and review; they submit through the archive's website.
     - **Their institute's or a collaborator's S3 storage** (e.g. EMBL's
       `s3.embl.de`, used by the PlatyBrowser): fast and flexible, but it
       must be public, and it lasts only as long as someone maintains it.
       Their research computing team sets up the bucket.
     - Not GitHub, git-lfs, Google Drive, Dropbox, OneDrive or a university
       web page: these don't serve OME-Zarr in a way MoBIE can stream.
     Recommend **OME-Zarr 0.4**: every MoBIE version reads it. 0.5 (Zarr v3)
     needs a recent MoBIE. Data in other formats (bdv.n5, bdv.hdf5, TIFF)
     must be converted first, e.g. with MoBIE's project creator in Fiji
     (under `Plugins > MoBIE > Create`) or mobie-utils-python, which both
     write OME-Zarr.
   If data isn't public yet, carry on with the rest: the project can be
   prepared while the upload happens, and the remote check will say which
   addresses are still missing.
5. **People and citation.** Authors (names, ORCIDs, affiliations) for
   `CITATION.cff`, and who maintains the repository and reviews PRs.
6. **Licence.** The template licenses the project metadata and tables under
   CC BY 4.0, the usual choice for open data. Check it matches the licence
   of the image data where it's stored, and the institution's policy.

## 2. Look before copying

1. Dry-run the import and show the user what will and won't be copied:
   `python tools/import_project.py /path/to/project`. It copies
   `project.json`, each `dataset.json`, `tables/` and `misc/`, and the small
   XML files `bdv.*.s3` sources need. It never copies image data.
2. Check the local project as it stands, before changing anything:
   `python tools/check_project.py --data /path/to/project`. Explain the
   result in plain words. Expect "has only local image data" for every
   source not yet given a remote address: that's what step 4 fixes.
3. Look for anything that shouldn't be public, reading only metadata (never
   send images or whole tables to an AI service): source, dataset and view
   names; table column names and a few rows; `description` fields. Flag
   names, patient or hospital numbers, dates of birth, internal server
   paths, or unpublished results they may want to hold back. Ask; don't
   decide.

## 3. Copy

`python tools/import_project.py /path/to/project --write`, then `git status`
to show what arrived. It writes Unix line endings and removes executable
bits, which MoBIE and GitHub need.

Commit: `feat(data): add the MoBIE project` (or
`feat(data): add the <dataset> dataset`), staging the `data/` files by name
or folder (`git add data/`), never `git add .`.

## 4. Point every source at its remote data

1. Write `remote_addresses.csv` in the repository root with the columns
   `dataset,source,address`, one row per image or segmentation source.
   Match sources to addresses with the user: for the BioImage Archive, the
   file list gives each OME-Zarr's original path, which you match to the
   source's local `relativePath`. Never guess a match; show uncertain ones
   and ask.
2. Dry run, then write: `python tools/add_remote_addresses.py
   remote_addresses.csv`, then the same with `--write`. It adds
   `ome.zarr.s3` → `s3Address` and keeps the local `ome.zarr` entry, so the
   maintainer's local copy still works.
3. If the project was set up with mobie-utils-python's
   `add_remote_project_metadata` and a region, rename `region` to
   `signingRegion` (the checker flags it).

Commit: `feat(data): add remote addresses for the image data`.

## 5. Check

Run `python tools/check_project.py --remote` and go through **every** error
and warning with the user, using the `check-project` skill. Fix what is
technical (paths, line endings, missing columns that can be computed from
other columns only with their agreement). Ask about anything scientific
(names, views, colours, which sources to include). Never weaken a check.

## 6. Describe the project

1. `README.md`: remove the *template-about* note; replace `OWNER/REPO`
   everywhere (`git remote get-url origin`); fill in the title, description,
   *Contents* table (datasets, sources and views, counted from the JSON),
   where the image data is stored (with the accession link), the citation,
   and for human data, the sentence on anonymisation and approval.
2. `CITATION.cff`: title, abstract, authors, `repository-code`, and the paper
   as `preferred-citation` if there is one. Never list an AI as an author.
3. `AGENTS.md` → *About this project*.
4. `START_HERE.md`: keep it for future contributors; delete the
   template-status note.
5. `CHANGELOG.md`: under `## [Unreleased]`, `### Added`: the datasets added.
6. Run `python tools/check_project.py` again: the placeholder warnings
   should be gone.

Commit: `docs: describe the project`.

## 7. Open a pull request

Push the branch and open a PR with the template, filled in: what was added,
the check output, where the data is, the publication answers from step 1
(no personal details), and how AI was used. If the user reviews alone, open
it as a draft. Then stop: a person reviews and merges.

Before they merge, ask them to open the branch in Fiji, which shows exactly
what others will see once it is merged (the repository must be public for
this; if it's still private, they can do this check right after making it
public):
`Plugins > MoBIE > Open > Open MoBIE Project Branch...`, address
`https://github.com/OWNER/REPO`, branch = the branch name. They should click
through the views they care about.

## 8. Going public

Making the repository public is the user's decision, and theirs to click.
Before they do, go through *Before you make it public* in `START_HERE.md`
together, and check the **whole history**, not just the current files:
`git log --all --stat` for files that were added and later removed. Then
give them the steps: **Settings → General → Danger Zone → Change
visibility → Public**.

Afterwards, on `main`, run
`python tools/check_project.py --remote --github OWNER/REPO`. It confirms
GitHub serves the project to anyone, that the default branch is `main`, and
that the images open. Then suggest a first release with the
`prepare-release` skill, so a paper can cite a fixed version.
