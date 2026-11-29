---
name: prepare-release
description: Prepare a data release of this MoBIE project - choose the version level, update the changelog and citation in a release pull request, then tag it once merged. Use only when a maintainer asks for a release, e.g. for a paper or after adding data.
---

# Prepare a release

When to release is the maintainer's decision. Do this only when asked.

## 1. Check readiness

- `main` is up to date and the *Check MoBIE project* workflow passes on it,
  including the remote and GitHub checks:
  `python tools/check_project.py --remote --github OWNER/REPO`.
- `CHANGELOG.md` has entries under `[Unreleased]`. If not, there is nothing
  to release.
- The repository is public, and the maintainer has opened the project from
  GitHub in Fiji since the last change.

## 2. Choose the version

Read `[Unreleased]` and the merged PRs since the last tag
(`git log --oneline $(git describe --tags --abbrev=0 2>/dev/null)..HEAD`).
The release takes the **highest** level of any change in it (`AGENTS.md` →
*Versions*):

- **Patch** `x.y.Z`: derived data corrected (a fixed segmentation, new table
  columns, changed display settings).
- **Minor** `x.Y.0`: derived data or views added.
- **Major** `X.0.0`: a new modality or specimen, or anything removed or
  renamed (it breaks saved views and links).
- The first release is `1.0.0` if the project accompanies a paper, otherwise
  `0.1.0`.

Tell the maintainer which level you recommend and **why**, and agree it
before continuing.

## 3. Release pull request

On a branch `release-vX.Y.Z`:

1. `CHANGELOG.md`: rename `## [Unreleased]` to `## [X.Y.Z] - YYYY-MM-DD` and
   add a fresh empty `## [Unreleased]` above it.
2. `CITATION.cff`: set `version: "X.Y.Z"` and `date-released: "YYYY-MM-DD"`.
3. If AI help was substantial, draft a short AI-use statement for the release
   notes (tool, model, what it did, how it was checked) and ask the
   maintainer to confirm it.
4. Commit `chore(release): vX.Y.Z`, push, open a PR, and stop.

## 4. After the PR is merged

Only when the maintainer asks:

```bash
git switch main && git pull
git tag -a vX.Y.Z -m "vX.Y.Z"
git push origin vX.Y.Z
gh release create vX.Y.Z --title "vX.Y.Z" --notes-file <notes>
```

Then tell them how readers open exactly this version: `Plugins > MoBIE >
Open > Open MoBIE Project Branch...`, the repository address, and `vX.Y.Z`
as the branch. Suggest connecting the repository to
[Zenodo](https://help.zenodo.org/docs/github/) for a DOI per release.

Never move or delete a published tag, and never change or remove the remote
image data a release points to: readers of the paper rely on it. Fix
problems in a new release.
