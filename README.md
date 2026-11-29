<!-- template-about:start -->
> [!NOTE]
> **This is a template** for publishing a [MoBIE](https://mobie.github.io)
> project from GitHub, like the
> [PlatyBrowser](https://github.com/mobie/platybrowser-project). Click
> **Use this template**, then read [START_HERE.md](START_HERE.md). The rest
> of this page is the README your project will get: the `populate-project`
> skill fills it in and removes this note.
<!-- template-about:end -->

[![Check MoBIE project](https://github.com/OWNER/REPO/actions/workflows/check-project.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/check-project.yml)

# Project name

This repository contains the [MoBIE](https://mobie.github.io) project for
*Project name*: one or two sentences on what the data shows (specimens,
modalities, segmentations). For details, see *Paper title* (DOI link).

## Opening the project

1. Install [Fiji](https://fiji.sc) and enable the **MoBIE** update site
   (`Help > Update... > Manage Update Sites`, tick *MoBIE*, apply, restart).
2. Run `Plugins > MoBIE > Open > Open MoBIE Project...` and enter

   ```
   https://github.com/OWNER/REPO
   ```

MoBIE reads the project files from this repository and streams the image
data from the public OME-Zarr stores listed below.

To open a specific release, e.g. the one used in the paper, run
`Plugins > MoBIE > Open > Open MoBIE Project Branch...` with the same
address and the release tag (e.g. `vX.Y.Z`) as the branch. Enter only the
repository address: MoBIE doesn't understand addresses ending in
`/tree/...` or `.git`.

## Contents

| Dataset | Description | Sources | Views |
| --- | --- | --- | --- |
| `dataset-name` | One line | 0 | 0 |

## Data storage

The project follows the
[MoBIE project specification](https://mobie.github.io/specs/mobie_spec.html):

- `data/project.json`: the datasets and the default dataset.
- `data/<dataset>/dataset.json`: the sources (images, segmentations, tables)
  and views of one dataset.
- `data/<dataset>/tables/`: tab-separated tables of measurements for each
  segmentation.
- `data/<dataset>/misc/views/`: additional views, if any.

The image data is not in this repository. It is stored as OME-Zarr in
*where (e.g. the BioImage Archive, accession S-BIADxxxx, with link)*, and
each source's address is in its `dataset.json` (`ome.zarr.s3`) and in
[`remote_addresses.csv`](remote_addresses.csv).

## Versions

Releases are tagged `vMAJOR.MINOR.PATCH`, as in the
[PlatyBrowser](https://github.com/mobie/platybrowser-project): patch for
corrected derived data (e.g. a fixed segmentation), minor for added derived
data or views, major for a new modality or specimen. See
[CHANGELOG.md](CHANGELOG.md).

## Citation

If you use this resource, please cite:

*Authors. Title. Journal (year). DOI.*

## Contributing

To report a problem or contribute data, please open an issue.

## Licence

The contents of this repository (project metadata and tables) are licensed
under the [Creative Commons Attribution 4.0 International Licence
(CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/); see
[LICENSE](LICENSE). The image data is licensed as stated where it is stored.

*For human data: a sentence saying the data is anonymised and approved for
public release.*

The scripts in `tools/` come from the MoBIE project template and are
available under the BSD-3-Clause licence (see `tools/LICENSE`).
