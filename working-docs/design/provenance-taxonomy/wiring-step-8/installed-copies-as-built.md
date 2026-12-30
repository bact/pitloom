---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
Created: 2026-12-30
Last-Modified: 2026-12-30
---

# Conflict record of several in-tree metadata folders, as built

See also: [conflict.md](../conflict.md#sites-of-rules-9-and-10) (the site and
the ruling).

`installed-metadata-ambiguous`: `extract/project/_installed_copies.py`, called by
the project reader after the folder used is folded in. Every value written stays.
Taken, owner to confirm:

- `tie-break` when the version kept is the used folder's, `source-order` when
  the project's own files state it: then their order, not the pick of a folder,
  settled it. The candidates join a record the two already have.
- The version only. The one record of `license` decides what is concluded, so a
  left-out folder's licence in it could change the licence written, against
  "the value stays". The other fields have no record against installed metadata.
- With no version that stands (the folder used states none), no record: a
  candidate must be `selected`, and the version left out is not taken instead.
- No cap: 3,000 folders took 3.8 s (1.4 s before), linear, each a folder on disk.

`loom env` does not run this code (its several copies are
`installed-metadata-ambiguous/package`): same bytes, 3.0 s before and 3.1 s after.
