---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# A dependency its lock holds at several versions

See also: [roadmap.md](../design/roadmap.md),
[installed-folder-of-two-names.md](installed-folder-of-two-names.md),
`src/pitloom/assemble/spdx3/_dep_installed_version.py`,
`src/pitloom/core/locked_conflict.py` (the lock's own record).

**Status:** built for 0.26.1. flask 3.1.3's `uv.lock` holds `click` 8.1.8 and
8.3.1, by marker; Pitloom evaluates no marker of a lock, so the lock gives no
version, and the SBOM had the installed one, 8.5.1.

## Ruling (owner, 2026-12-30)

"Use installed version only if it's one of the locked ones."

## Taken, owner to confirm

- The installed version is used also when it is locked for a marker that is false
  here: the ruling asks for a locked one, and a lock's marker is not evaluated.
- Every version the lock holds of the package counts, also one only a development
  group has or one from Git or a URL, which is no pin of the project's: the ruling
  says a locked one. The lock's record on the main package keeps to the pins.
- Nothing else is read from an installed copy whose version is refused (licence,
  author, URLs): it is another release. PyPI's record of the name is still asked
  when online, as for any dependency with no version, and is of the latest
  release. To leave that out here only would treat a package that is not
  installed otherwise.
- The reason is a conflict record of the dependency's `version`, each version
  `passed-over` under `no-rule`, as the lock's own record on the main package,
  which does not name the installed one. No source outcome has a fitting reason:
  the copy was read, and nothing in it is wrong.
- An exact pin of another string of the package that applies here comes first, as
  it does over a range: the string joins the pin's package, with no line.
- The installed version is also used when a string of the package pins that very
  release, for any marker or extra: the project names it itself.
- PEP 440 as it is: `2.1.0+cu118` installed is not `2.1.0` locked.

## What it reaches

- The project's declared dependencies, extras included, with `pylock.toml`,
  `uv.lock`, `poetry.lock`, `pdm.lock` or `Pipfile.lock`.
- Not a transitive package at several versions: it was in no list before either.
- Not `requirements.txt` with one package at two versions: none of its pins is
  read, so it is no lock, and the installed version is taken as with none.
- A lone placeholder pin (`===UNKNOWN`) too: its package has no version anyway, and
  nothing else of an installed copy that is not locked.
- A package that no pin of the project is of, though its lock holds it at several
  versions (all in another group, or from Git): its versions count too, and the
  main package has no record of them, the project being pinned to none. In
  `uv.lock` one from Git is in that record when the project's references reach
  several versions.
- A pin for elsewhere of the installed release does not make a folder of two names
  give its version ([installed-folder-of-two-names.md](installed-folder-of-two-names.md)).
- The `develop` section of `Pipfile.lock` is not looked at.
- An entry with no version (a directory, some from Git) is no locked version: with
  two others stated, the installed version must be one of those. Nor is a version
  the reader skips as malformed. Of the several that a project's references reach in
  `uv.lock` none is skipped: its record and its line list each as it is written.
- Not `loom env`, a wheel or the build hook: none reads a lock.
