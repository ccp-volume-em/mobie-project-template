# Start here

<!-- template-status:start -->
> [!WARNING]
> **This template is a work in progress and is being tested.** If something
> is confusing or doesn't work, please tell the maintainers by opening an
> issue in the template's repository.
<!-- template-status:end -->

**For researchers who want to share a MoBIE project.** You don't need to know
how to program. An AI assistant does the technical steps. You decide what to
share, check the results, and stay in charge of the science.

## What is this?

[MoBIE](https://mobie.github.io) is a Fiji plugin for browsing large,
multi-modal image data: EM volumes, light microscopy, segmentations and their
measurement tables, all aligned in one view. A MoBIE *project* is a folder of
small text files (JSON and tables) that say which images exist, where they
are stored, and how to show them.

This repository is a ready-made home for one MoBIE project, like the
[PlatyBrowser](https://github.com/mobie/platybrowser-project). Once it's
filled in and public, anyone can open your project in Fiji by pasting this
repository's address. No download, no login.

It works because the project is split in two:

| Part | Where it lives | Why |
| --- | --- | --- |
| The project files: `project.json`, `dataset.json`, tables, views | This GitHub repository, in `data/` | Small text files, versioned, reviewed, citable |
| The image data (OME-Zarr) | A public object store, e.g. the [BioImage Archive](https://www.ebi.ac.uk/bioimage-archive/) or an S3 bucket | Too big for git; streamed by MoBIE on demand |

## What you need

- A MoBIE project on your computer that opens correctly in Fiji
  (`Plugins > MoBIE > Open > Open MoBIE Project...` with the local folder).
- Your image data uploaded somewhere **public**, as OME-Zarr, or a plan to
  do so. The assistant can help you choose where.
- Permission to publish the data: from your group leader, collaborators,
  and, for human or patient material, your ethics approval and data
  protection office. The data must be anonymised.
- A GitHub account, and an AI coding assistant that can work with files
  (e.g. Claude Code, GitHub Copilot, Cursor or Codex).

## Your first session

1. On GitHub, click **Use this template** and create a new repository. Leave
   it **private** for now: you'll make it public at the end, once everything
   has been checked.
2. Open the new repository in your AI assistant and say:

   > Read `AGENTS.md`, then follow the `populate-project` skill to add my
   > MoBIE project from `/path/to/my/project`.

3. The assistant will ask you some questions (what the project is, who the
   authors are, where the images are stored, whether you have permission to
   share them), copy the project files into `data/`, and run the checks.
4. It explains every problem it finds, fixes what it can, and tells you what
   only you can do (for example, uploading image data or making the
   repository public).
5. It opens a **pull request**: a proposed change that you (or a colleague)
   look over before it becomes part of the project.

## The checks

`tools/check_project.py` looks for everything that would stop the project
working for other people, including:

- the project files are valid MoBIE files and refer only to things that exist;
- every image is stored somewhere **public**, and the address really works
  without logging in;
- no image data is stored in the repository itself;
- the tables have the columns MoBIE needs;
- file names match exactly, including upper and lower case (a Mac doesn't
  care, but GitHub does);
- the repository is public, so MoBIE can read it.

The checks also run on GitHub for every pull request, and once a week, so
you'll hear if an image address stops working.

## Before you make it public

Making a repository public can't really be undone: others may already have
copied it. Before you do, check with your assistant (it will go through this
with you):

- [ ] Everyone involved agrees to publish, and any embargo has ended.
- [ ] Human or patient data is anonymised and approved for public release.
- [ ] Nothing private is in the files or their history: no unpublished
      results you want to keep back, no personal data, no passwords.
- [ ] The README says what the project is, how to open it, how to cite it,
      and its licence.
- [ ] `python tools/check_project.py --remote` passes.

## Words you'll meet

- **Repository (repo):** this project's folder on GitHub, with its history.
- **Branch:** a separate line of work, so changes can be checked before they
  join the main version.
- **Pull request (PR):** a proposal to bring a branch into the main version.
- **OME-Zarr:** an open file format for big images, split into small chunks
  so they can be streamed over the internet.
- **Source:** one image, segmentation or set of annotations in MoBIE.
- **View:** a saved way of showing sources (which ones, colours, position).
- **Release / version:** a named snapshot of the project, e.g. `v1.0.0`, so a
  paper can cite exactly what readers saw.
