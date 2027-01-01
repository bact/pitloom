---
Created: 2026-12-29
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: messages, catalogue and provenance, fixed

See also: [messages-and-provenance.md](messages-and-provenance.md) (the open
entries of this part), [known-bugs.md](../known-bugs.md) (index, severity
scale, rules for adding an entry).

## Fixed

Fixed for the release in progress, with the PR. Those of a release that is out are
in [roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md).

### Fixed, Found in review rounds, not yet prioritised

- [x] **A project with no name still gets an SBOM (S, 0.26.1).** A Poetry
  project with no name, or a
  `pyproject.toml` with neither table: exit 0 and a package with an empty name.
  0.26.0 says it (`project-name-missing`, a `WARNING:`). Make it the `ERROR:` a
  nameless `[project]` is; decide `package-mode = false`, which needs no name. An
  sdist with no `Name` anywhere is a package named `unknown`, with no line.
  Fixed by #1036: an `ERROR:` for a Poetry project, as Poetry refuses it (not
  with `package-mode = false`), and for neither table with a build backend that
  needs a name (Hatchling, Flit, PDM, Poetry, uv, scikit-build-core). setuptools, no `[build-system]` and a backend that may
  read the name elsewhere build it: still a `WARNING:`. An sdist or a wheel
  with no name gets a `WARNING:`.
  *Found 2026-12-28, message review.*
- [x] **A file given as a project is "no Python project" (S, 0.26.1).**
  `loom project pyproject.toml` says `project-not-found`; it is neither a
  directory nor an sdist: use `input-not-found`, as other files get.
  `tests/test_unreadable_input_surfaces.py` holds the present code.
  Fixed by #1036: `input-not-found`, `project path not found: '<path>' is not a
  directory or an sdist archive`, for every command and library call that reads a
  project, `embed-wheel` and `enrich --project-dir` included.
  *Found 2026-12-28, message review.*
- [x] **One `pyproject.toml` is named two ways in one run (low, 0.26.1).** Two
  `license-conflict` lines say `FILE=./demo/pyproject.toml` and
  `FILE=pyproject.toml`. Use the project-relative form.
  Fixed by #1036: both say `FILE=pyproject.toml`.
  *Found 2026-12-28, message review.*
- [x] **A broken sdist given as a project had neither path nor code (S).**
  `loom project x.zip` said only "File is not a zip file"; a `.tar.gz` only
  its own reader's text, for a cut, encrypted or otherwise damaged archive or
  member.
  Fixed by #1041: `sdist-unreadable`, which names the archive and the member. A
  tar that Python reads as whole is another entry
  ([extraction-and-fragments.md](extraction-and-fragments.md)).
  *Found 2026-12-30, a review.*
- [x] **A model name over the cap, or a CRFsuite label, that is a URL is cut
  inside its password (security, low).** `cap_model_name`
  (`core/model_name_cap.py`) and `_shown` (`extract/ai_model/crfsuite.py`) cut
  a value the SBOM states: the start of the password stays, with no `@host` to
  tell it by. Masking first changes an identity, so it needs a ruling.
  Fixed by #1040: a cut never falls inside a credential.
  *Found 2026-12-28, review of the loose forms.*
- [x] **White space inside a URL's separator hides its credential (S).** An author's
  name reached the SBOM's check with a space there; a model card's dataset or base
  model can state one.
  Fixed by #1051: the detector and the masker drop it
  (`core/url_masking/_spaces.py`); the SBOM states the value as written.
  *Found 2026-12-26, second review of the requirement credentials.*
- [x] **An access token in a name or a description was not told of (S).** Fixed in
  0.26.1 (#1054). *Found 2026-12-31, review.*
- [x] **A unification annotation keeps display controls raw (S).** Fixed in
  0.26.1 (#1051): each id and fragment name in it has the display escape.
  *Found 2026-12-02, review of #609; seen fixed 2027-01-01.*
