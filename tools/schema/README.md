# MoBIE schemas

JSON schemas of the [MoBIE specification](https://mobie.github.io/specs/mobie_spec.html),
copied unchanged from
[mobie/mobie.github.io](https://github.com/mobie/mobie.github.io/tree/115af15714dc0b1c6c5071cee13e138b8a8ae4c2/schema)
at commit `115af15`, so `check_project.py` validates offline and
reproducibly. These are the `schema/` files on `master`, which
mobie-utils-python also uses; the older `v030/` copies reject fields that
current MoBIE writes (e.g. `blendingMode`, `uiSelectionGroups`).

To update: download the files from a newer commit, run `pytest` and
`python tools/check_project.py`, and note the commit here.
