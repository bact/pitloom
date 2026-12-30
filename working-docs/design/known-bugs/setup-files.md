---
Created: 2026-12-30
Last-Modified: 2026-12-30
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

- [ ] **A `setup()` call that never runs gives the name and version (S-M).**
  `iter_setup_calls` takes the shallowest call (`ast.walk` order), so one in a
  function nobody calls wins over a real one nested as deep or deeper
  (`9.9.9` for a wheel's `1.0.0`). Fix:
  choose only by a certain rule; in doubt it is several calls, said.
  *Found 2026-12-30, compared with setuptools 84.*
- [ ] **A computed `setup.py` value is replaced by `setup.cfg`'s (S).**
  `install_requires=[a + b]` or `version=f()` is said not to be readable, then
  the `setup.cfg` value, which setuptools does not use, is recorded.
  *Found 2026-12-30, compared with setuptools 84.*
- [ ] **`description = file: d.txt` is written as the description (S, 0.26.1).**
  `setup.cfg` states the text of the file; Pitloom records the directive
  itself, with no line. *Found 2026-12-30, compared with setuptools 84.*
- [ ] **A version file is copied unchecked (S, 0.26.1).** For `version =
  file: VERSION`, `1.2.3 # rel` or a byte-order mark becomes the package
  version; setuptools' build fails on both. *Found 2026-12-30.*
- [ ] **A one-line requirement loses its marker (S, 0.26.1).**
  `install_requires = six; python_version < "3"` is split at `;`: `six` is
  kept with no condition and the marker skipped as a bad entry; setuptools
  fails on it. A `file:` text of one line with no final newline
  is split the same way.
  *Found 2026-12-30, compared with setuptools 84.*
- [ ] **Dynamic fields in `setup.cfg` are dropped unsaid (S-M, 0.26.1).**
  With them in `[project] dynamic`, the description, licence, authors and URLs
  a wheel takes from `setup.cfg` are missing from the SBOM, with no line.
  *Found 2026-12-30, compared with setuptools 84.*
- [ ] **Old key spellings are ignored unsaid (S, 0.26.1).** setuptools 84
  still reads `author-email`, `home-page` and `install-requires`; Pitloom
  reads none. `setup(license_expression=...)` is ignored too.
  *Found 2026-12-30, compared with setuptools 84.*
- [ ] **`tool.hatch.version.path` is read by a line rule (S-M).** Any line that
  holds `__version__` and `=` matches, a comment or docstring too
  (`_read_dynamic_version`), and `tool.hatch.version.pattern` is ignored, silently.
  A pattern is untrusted and can backtrack without end: never run it unbounded
  in-process. *Found 2026-12-30.*
- [ ] **Several `packages.find` `where` folders give no `attr:` version (S-M,
  low).** setuptools places each package by the folder it finds it in, so only
  the search (`include`, `exclude`) tells where the module is; so too for one
  `where` that is not the declared `package-dir`. Pitloom states no version,
  with the usual line. *Found 2026-12-30, compared with setuptools 84.*
- [ ] **A requirement with an over-cap version is dropped from `setup.cfg` and
  `setup.py` with no line that says so (S, 0.26.1).** `install_requires =
  a==1.<700 digits>` leaves `a` out of the SBOM; `[project]` and a wheel keep
  the name, with no version. Both print only `larger than the 640-digit
  version-number cap; not parsed [over-cap]`. *Found 2026-12-29, reading the
  user pages.*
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
  Pitloom does not. *Found 2026-12-30, from the code.*
- [ ] **An imported `attr:` module is read through a folder that a module hides
  (S, low).** On the import path, `pk.py` beside a `pk/` with no `__init__.py`
  makes the build fail for `pk.ver`; Pitloom reads `pk/ver.py`.
  *Found 2026-12-30, review.*

## Fixed

- [x] **A slow pattern in a project's PDM settings hangs the run (S-M,
  0.26.1).** Fixed by #1014: a pattern of the project's own needs
  `--allow-build`.
