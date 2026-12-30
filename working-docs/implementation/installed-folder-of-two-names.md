---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# An installed folder of two names

See also: [roadmap.md](../design/roadmap.md),
[installed-dist-info-source.md](installed-dist-info-source.md) (the project's own
installed metadata), `src/pitloom/extract/installed_misnamed.py` (the folders),
`src/pitloom/assemble/spdx3/_dep_misnamed.py` (a dependency).

**Status:** built for 0.26.1. `other-1.0.dist-info` whose `METADATA` states
`Name: notother`.

## Rulings (owner, 2026-12-30)

- Choose neither name, and warn. The owner leans to the name in `METADATA`.
- When the folder and `METADATA` give the same version, compared by PEP 440, it is
  good enough to use, still with the warning: a dependency found by either name
  keeps its declared name and has that version.
- When they differ, or one is missing or invalid, no version; a source outcome says
  why. The folder's version alone goes in the message and the note only.
- A copy under the dependency's own name, a pin or a lock wins, as before.
- `loom env` keeps what pipdeptree gives, with the warning.

## Taken, owner to confirm

- Only the version is taken, no licence, author or URL: those are of whichever
  package it really is.
- **A project that names both**, as itself, a dependency or in its lock: neither
  has a version, as the folder can be only one of them. Decided from the names, not
  from which still lacks a version, nor from the markers, so a pin or an installed
  copy of one does not change the other.
- **Several such folders for one dependency**: a version only when all agree. One
  that contradicts itself vetoes; the first on the search path is no better, as the
  path says nothing about the name in `METADATA`.
- **Another string of the dependency pins it, but not for here**: the folder gives
  the package of the other string no version, and the outcome says that the project
  pins it.
- The outcome is `failed`, `source-malformed`: the folder of an installed package
  must be named for it (the packaging specification of installed projects).

## How one arises

Hand-made wheels, tried 2026-12-30 with pip 26.3.1, uv 0.11.32 and PyPA's
`installer`:

| Wheel | pip | uv | `python -m installer` |
| --- | --- | --- | --- |
| file and folder `other-1.0`, `Name: notother` | refused | refused | installed |
| folder of another name than the file | refused | refused | refused |
| names agree, folder 1.0, `Version: 2.0` | installed | refused | installed |

So not from a normal `pip` or `uv` install, but from another installer, or a
folder renamed or edited by hand. Older versions of pip were not tried. The last
row is one name with two versions: `METADATA`'s is recorded, as
`importlib.metadata` gives it, and nothing is said.

## What each tool says

For `other-1.0.dist-info` with `Name: notother`, `Version: 2.0`: `pip install
--dry-run` and uv find `other` 1.0; `pip list` and pipdeptree list `notother` 2.0;
`importlib.metadata` finds `other`, at 2.0. Pip disagrees with itself, so no one
reading can be called the right one.

## Limits

- A package in a ZIP archive on the search path is found by its folder's name only,
  and gives no version.
- A name counts from the lock entries read: not one only in an entry that its reader
  skips, nor in a pin file refused whole.
- A package in an `.egg` directory on the search path is found by its folder's name
  only, and is read as any other.
- A `Name` after the cap on the headers is found by the folder's name only.
- A FIFO as the `METADATA` of a package the project needs still blocks: Python's own
  `importlib.metadata` waits for it (0.26.0 too). One of any other package does not.
- The headers of every installed package are read once per document (11 ms for 164
  packages).
