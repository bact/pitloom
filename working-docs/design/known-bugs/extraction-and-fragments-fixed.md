---
Created: 2026-12-28
Last-Modified: 2026-12-31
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
  *Done 2026-12-28 (#974): reproduced on 3.10 for `setup.py` and a Flit module;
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
  *Done 2026-12-28 (#974): each expression is read once, its parts first, and
  one over a cap is remembered as such, so callers see what they saw.*
  *Found 2026-11-03, review of the 0.22.1 release.*
- [x] **A host thread started during the usage scan's thread start may get the
  8 MiB floor (low, decided: kept).** From Python 3.12 an audit hook (the
  host's, or the one `core/_models_wheel_unlistable.py` installs for good)
  runs between the stack-size set and the thread start, and other threads run
  with it. Documented in `_start_with_stack`; harmless.
  *Found 2026-11-03, review of the 0.22.1 release.*
- [x] **A hash-conflict line named `<other-digest>` by set order (low).**
  Fixed: the smallest digest of the elements of that name.
  *Found 2026-11-23, review of catalogue PR 15.*
- [x] **A merge wrote an agent that is no agent (S-M).** A property naming an
  object of another fragment of the wrong type, which the bindings refuse to
  read back, fails the merge: `reference-type-invalid`.
  *Found 2026-12-24, review of #876.*
- [x] **Usage scan: a latin-1 coding cookie skips the file, and
  `open(b"model.pkl")` is not matched (S).** Fixed by #602: a script is
  decoded as Python reads it (`tokenize.detect_encoding`: its cookie or
  byte-order mark, else UTF-8; a cookie that names no usable codec is
  ignored and the file read as UTF-8; text that is not of the encoding the
  cookie names says `[file-unreadable/not-declared-encoding]`), and a bytes
  literal is a path where Python takes one: by itself or through a
  single-assignment constant, in bytes `+` bytes and in an all-bytes
  `os.path.join`; not in an f-string, `%`, `.format()`, `Path(...)` or a mix
  with `str`, nor as an `open` mode. It is decoded as UTF-8
  (`surrogateescape`), which reaches a non-ASCII directory only: a script is
  parsed only when its text holds the model's file name, and a non-ASCII
  name in a bytes literal is written as escapes (`b"mod\xc3\xa8le.pkl"`).
- [x] **A fragment value loses to a generated one (S-M, fixed).** Probe: a
  Hatchling project holding a CRFsuite model, with a fragment giving the model
  another `description`; the merged SBOM kept the generated one. See the P0
  entry "A fragment value may lose to an extracted one".
  *Found 2026-10-23.*
- [x] **`_merge_dictionary_entries` dropped a differing value without a warning
  (S, found outside the set).** Fixed in #357: two fragments giving one
  `ai_hyperparameter` or `ai_metric` key different values keep the first and
  say so (`Merge: conflicting 'ai_hyperparameter' key 'k' on ...: keeping X,
  dropping Y.`); equal and same-JSON values stay quiet.
  *Found 2026-10-27, combined review of #352 to #357.*
- [x] **The PyPI prefetch resolves versions a second time (S).** Fixed by #418.
  `_document_locked_deps` calls `_resolve_version(..., warn=False)` apart from
  `_dep_groups.group_dependencies`, so the version it fetches can drift from
  the one the grouped rule states.
  *Found 2026-10-30, from #407 (registry package key).*
- [x] **A control character in a dependency version is written as stated
  (S).** It passes PEP 508 and reached
  `software_packageVersion` and the registry key unescaped; ids stayed stable
  across runs. Decide whether a version gets the display escape.
  Fixed by #1051: the version, its PURL, its registry key and a unification
  Annotation have the display escape (`text-unsafe`).
  *Found 2026-11-02, cold review of the merges since 0.22.0 (noticed, not
  examined further).*
- [x] **A FIFO as the `METADATA` or a list of the files of an installed package
  blocked the run (low).** Fixed in #1055: neither is opened; it is said as one
  that could not be. *Found 2026-12-30, review of the installed folders of two names.*
- [x] **A damaged tar sdist could give a short file list, silently (S).** Fixed in
  #1055: a tar that does not end in a block of zeros is said
  (`sdist-unreadable/no-end`). *Found 2026-12-30, a review.*
