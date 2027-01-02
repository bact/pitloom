---
Created: 2026-12-28
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: extraction, fragments and merge, fixed

See also: [extraction-and-fragments.md](extraction-and-fragments.md) (the open
entries of this part),
[known-bugs.md](../known-bugs.md) (index, severity scale, rules for adding an
entry).

## Fixed

Fixed for the release in progress, with the PR. Those of a release that is out are
in [roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md).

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
- [x] **`group_dependencies` was quadratic (low).** Fixed in #0000: the strings of
  one package are found by key, in the grouping, in the check of the installed
  versions against the pins and in the look for folders of two names. The last two,
  not the scan the entry named, took most of the time.
  *Found 2026-11-02, cold review of the merges since 0.22.0.*
