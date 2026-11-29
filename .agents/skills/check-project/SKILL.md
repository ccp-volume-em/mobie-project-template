---
name: check-project
description: Run this repository's MoBIE checks, explain each error and warning in plain words, and fix what is safe to fix. Use before opening a pull request, before making the repository public, when the weekly check fails, or when someone reports that the project doesn't open.
---

# Check the MoBIE project

Run, from the repository root with the virtual environment active:

```bash
python tools/check_project.py --remote
```

On `main` of a public repository, add `--github OWNER/REPO`. Show the user
the output, then go through it item by item: what it means, why it matters
for people opening the project, and what you propose. Errors block
deployment; warnings are worth a look. Fix technical problems; ask about
anything scientific (names, which sources or views to keep, colours,
contrast). Never weaken a check, edit a test to pass, or add to
`.github/allowed-files.txt` without the user's agreement. Re-run after each
fix.

## What the messages mean

| Message contains | Why it matters | What to do |
| --- | --- | --- |
| `no MoBIE project` | Nothing in `data/` yet | Use the `populate-project` skill |
| `schema: at …` | MoBIE may refuse the file or skip that part | Read the path: it points at the field. Usually a typo or a missing field (`isExclusive`, `uiSelectionGroup`, `contrastLimits`). Compare with a view MoBIE saved itself |
| `specVersion is …` | Older projects use field names MoBIE no longer reads | Migrate with mobie-utils-python (`mobie.migrate_project`), on a branch |
| `has only local image data` | Works on the maintainer's computer, fails for everyone else | Add a remote address (`populate-project`, step 4). If the data isn't public yet, say so: it can't be fixed in this repository |
| `must be an https:// address` | MoBIE needs `https://<endpoint>/<bucket>/<path>` | Ask the storage provider for the public https endpoint; `s3://` and `http://` won't do |
| `private network` | Only people inside the institute can reach it | The data must move to public storage |
| `signed or tokenised` | The link expires, or gives away access | Use the plain public address |
| `'region' key` | Written by an old mobie-utils-python helper; schema-invalid | Rename it to `signingRegion` |
| `could not connect` / `HTTP 403` / `HTTP 401` | Storage is down, or not public | Re-run later; if it persists, ask the storage owner to allow anonymous read |
| `HTTP 404` | Wrong address, or the upload is incomplete | Check against the archive's file list |
| `OME-Zarr 0.5` | Older MoBIE versions can't read it | Fine if users have a recent MoBIE (say so in the README); otherwise convert to 0.4 |
| `no unit` | MoBIE shows pixels, not µm/nm; sources may not line up | Fix the OME-Zarr metadata where it is stored |
| `shows source …, which is not defined` | The view fails to open | Fix the name, or add the missing source |
| `appear in no view` | Users can't find those sources in the menus | Ask whether to add views for them |
| `has no default.tsv` / `missing required column` | MoBIE can't show the segmentation's table | Regenerate the table with the MoBIE tools, or add the columns with the user's agreement |
| `missing bounding-box column` | Clicking an object can't zoom to it | Optional; regenerate the table if they want it |
| `CRLF` / `not tab-separated` / `wrong number of columns` | MoBIE misreads the table | Re-save as tab-separated with Unix line endings |
| `case sensitive` / `not committed` / `does not exist` | GitHub can't serve the file MoBIE asks for | Make the reference and the committed name match exactly (`git mv` for case changes); commit the file |
| `git-lfs pointer` | GitHub serves the pointer, not the table | Store the file in git directly (tables up to 50 MB) |
| `symlink` | Only MoBIE follows these | Replace with a real copy |
| `executable` | Harmless but untidy | `git update-index --chmod=-x <file>` |
| `might hold personal data` | Publishing personal data may be unlawful | Ask the user to check the column; don't open it in a prompt |
| `placeholders` | Template text left in README or citation | `populate-project`, step 6 |
| `private` / `default branch is …` | MoBIE can't read the repository | Public visibility and a `main` branch are the user's to set: give click-by-click steps |
| `jsonschema is not installed` | Schema checks were skipped | `python -m pip install -r tools/requirements.txt` |

## Things no script can check

Remind the user, briefly, before a PR or going public:

- Open the project in Fiji from GitHub (for a branch: `Plugins > MoBIE >
  Open > Open MoBIE Project Branch...`) and click through the main views:
  do sources line up, are colours and contrast right?
- Permission to publish, embargo, and for human data, anonymisation and
  approval (see `AGENTS.md` → *Data protection and publication*).
- The image data's own metadata (e.g. OME-XML or `.zattrs`) contains no
  personal details.
