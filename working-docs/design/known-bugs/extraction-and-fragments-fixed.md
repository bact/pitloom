---
Created: 2026-12-28
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: extraction, fragments and merge, fixed

See also: [extraction-and-fragments.md](extraction-and-fragments.md) (the open
entries of this part, and earlier fixed ones),
[known-bugs.md](../known-bugs.md) (index, severity scale, rules for adding an
entry).

## Fixed

Kept for history, with the PR. A fixed entry moves to
[roadmap-completed.md](../../implementation/roadmap-completed.md) once its
release ships.

- [x] **`setup.py` and `setup.cfg` parsing probably crash on a deep chain on
  Python 3.10 (S-M).** #432 fixed the Python 3.10 segfault of `ast.parse` on a
  very long call or attribute chain for the usage scan, by parsing in a thread
  with a larger stack. The other `ast.parse` callers have no such guard:
  `extract/project/setuptools_py.py`,
  `extract/project/_setup_cfg_directives.py` and
  `core/_models_wheel_setuptools.py`. Not run on a 3.10 build; the repro is
  the usage scan's (a chain of about 150,000 links under `ulimit -s 2048`).
  *Done 2026-12-28 (#000): reproduced on 3.10 for `setup.py` and a Flit module;
  both are parsed with `extract/python_parse.py` now. Setuptools' own read of a
  `setup.cfg` `attr:` module still crashed there.*
  *Found 2026-11-03, review of the 0.22.1 release.*
- [x] **Usage scan: a long method-call chain costs about 37 us a link (S).**
  About 40 to 48 s a MiB on Python 3.10, inside the caps, so a hostile script
  is slow, not wrong. A three-line change to the receiver walk near
  `_call_path` (`extract/_usage_paths.py`) was tested by a reviewer at about 4
  times faster with identical output on 15,000 fuzz programs, but it turns
  `_UsageOverCap` into `None` beyond the cap, which changes what the caller reports
  there. Decide that first.
  *Done 2026-12-28 (#000): each expression is read once, its parts first, and
  one over a cap is remembered as such, so callers see what they saw.*
  *Found 2026-11-03, review of the 0.22.1 release.*
- [x] **A merge wrote an agent that is no agent (S-M).** A property naming an
  object of another fragment of the wrong type, which the bindings refuse to
  read back, fails the merge: `reference-type-invalid`.
  *Found 2026-12-24, review of #876.*
