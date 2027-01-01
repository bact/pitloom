---
Created: 2026-12-30
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: reading setup.py, setup.cfg and dynamic versions

See also: [known-bugs.md](../known-bugs.md) (index),
[extraction-and-fragments.md](extraction-and-fragments.md),
[setuptools-config-followups.md](../setuptools-config-followups.md) (design
gaps), and the
[field notes](../../implementation/sbom-generator-field-notes/README.md).

## Open

### Found in review rounds, not yet prioritised

- [ ] **Several `packages.find` `where` folders give no `attr:` version (S-M,
  low).** setuptools places each package by the folder it finds it in, so only
  the search (`include`, `exclude`) tells where the module is; so too for one
  `where` that is not the declared `package-dir`. Pitloom states no version,
  with the usual line. *Found 2026-12-30, compared with setuptools 84.*
- [ ] **`py_modules` and `packages` of `setup.py` list no file (S-M).** A
  literal `py_modules=['nodeenv']` (nodeenv 1.12.0) or `packages=["xxhash"]`
  (xxhash 4.1.0) is named in the `passes ... imperatively` line, but only
  `pyproject.toml` and `setup.cfg` choose the files: the SBOM lists none, though
  the published wheels have them. Fix: read the literal ones, as `setup()`'s
  other keywords are. *Found 2026-12-30, sweep of 196 projects.*
- [ ] **An extra's requirement over a cap is dropped, on every source (S).**
  An extra of `[project]`, `setup.cfg` or `setup.py` with `a==1.<700 digits>`
  leaves `a` out of the SBOM; the line says "not parsed", not that it is
  left out. A base dependency keeps its name. *Found 2026-12-30.*
- [ ] **A version written `unknown` beats a real one (S, 0.26.2, low).**
  `UNKNOWN` gives way to `setup.cfg`'s value; lower case `unknown` wins over
  `1.0`, with a conflict record. A build refuses both. *Found 2026-12-30.*
- [ ] **An unread keyword is only on stderr (S-M, 0.26.2).** The SBOM of an
  unreadable `install_requires` differs from that of `install_requires=[]` by
  one missing provenance entry, so the file alone does not say the list is not
  known. *Found 2026-12-30.*
- [ ] **A `pyproject.toml` `package-dir` hides `src` for `setup.cfg`'s `attr:`
  (S, low).** With the version in `setup.cfg`, a `package-dir` of its own in
  `pyproject.toml` and an undeclared `src/`, setuptools reads under `src`;
  Pitloom does not. *Found 2026-12-30, from the code.* With `package-dir =
  {other = "lib"}` the version under `src` is read; no other shape was tried.
  *Rechecked 2027-01-01, run.*
- [ ] **An imported `attr:` module is read through a folder that a module hides
  (S, low).** On the import path, `pk.py` beside a `pk/` with no `__init__.py`
  makes the build fail for `pk.ver`; Pitloom reads `pk/ver.py`.
  *Found 2026-12-30, review.*
- [ ] **`[tool.setuptools.dynamic]` `description`, `readme` and `classifiers`
  files are not read, unsaid (S).** A `{file = ...}` of them is in the wheel and
  missing from the SBOM. *Found 2026-12-30, compared with setuptools 84.*
- [ ] **A keyword Pitloom cannot use gives way to `setup.cfg`'s (S, low).**
  setuptools keeps `url=1` and a blank `description="  "`; Pitloom says so
  and takes `setup.cfg`'s. A `**` unpacking too, whose keys are not known.
  *Found 2026-12-30, compared with setuptools 84.*
- [ ] **A copy inside setuptools counts as an installed package (S).** With
  setuptools 84.2.1 and neither `jaraco.text` nor `zipp` installed, a project
  that depends on them gets the versions 4.0.0 and 3.23.0 of the copies in
  `setuptools/_vendor`, which is on the import path once setuptools is
  imported. Neither is a distribution of the environment. *Found 2026-12-31.*

## Fixed

Fixed for the release in progress, with the PR. Those of a release that is out are
in [roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md).

- [x] **A `setup()` call that never runs gave the name and version (S-M).**
  Fixed by #1028: a function nothing names is left out; where several calls may
  run, a keyword counts only when all give it alike; the first name stands.
- [x] **A computed `setup.py` value was replaced by `setup.cfg`'s (S).** Fixed
  by #1028, said once; the name alone still falls back. Another statement of a
  licence, such as a classifier, stands; a licence file alone concludes none.
- [x] **`description = file: d.txt` was written as the description (S,
  0.26.1).** Fixed by #1028: the first line of the text, as in a wheel.
- [x] **A version file was copied unchecked (S, 0.26.1).** Fixed by #1028, for
  `[tool.setuptools.dynamic]` too, where it ended the run.
- [x] **A one-line requirement lost its marker (S, 0.26.1).** Fixed by #1028.
- [x] **Dynamic fields in `setup.cfg` were dropped unsaid (S-M, 0.26.1).**
  Fixed by #1028, `setup.py`'s too.
- [x] **Old key spellings were ignored unsaid (S, 0.26.1).** Fixed by #1028,
  `license_expression` too.
- [x] **`tool.hatch.version.path` was read by a line rule (S-M).** Fixed by
  #1028: Hatchling's own pattern; one of the project's own is not run.
- [x] **A slow pattern in a project's PDM settings hangs the run (S-M,
  0.26.1).** Fixed by #1014: a pattern of the project's own needs
  `--allow-build`.
- [x] **A requirement with an over-cap version is dropped from `setup.cfg` and
  `setup.py` with no line that says so (S).** `install_requires =
  a==1.<700 digits>` leaves `a` out of the SBOM; `[project]` and a wheel keep
  the name, with no version. Both print only `larger than the 640-digit
  version-number cap; not parsed [over-cap]`.
  Fixed by #1041: the name is kept, as `[project]` does.
  *Found 2026-12-29, reading the
  user pages.*
