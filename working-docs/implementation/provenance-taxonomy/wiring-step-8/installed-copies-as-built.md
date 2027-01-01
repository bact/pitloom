---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
Created: 2026-12-30
Last-Modified: 2027-01-01
---

# Conflict record of several in-tree metadata folders, as built

See also: [conflict.md](../../../design/provenance-taxonomy/conflict.md#sites-of-rules-9-and-10) (the site and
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
- At most 1,000 versions left out are listed, up to 1,048,576 characters
  (`core/passed_over_room.py`), the rest counted in a `note` and said by one
  `WARNING:`. Measured with no cap: 1,000 folders with a version of 20 KB took
  20 s and 20 MB (0.8 s before).

`loom env` does not run this code: same bytes, 3.0 s before and 3.1 s after. Its
several copies are `installed-metadata-ambiguous/package`, which the ruling does
not name and the owner was not asked about: no record there.

Known gap: a claim, a candidate and the `WARNING:` name a folder by its last name
only (`candidate_dir.name` in `extract/project/installed.py`), as before. So
`p.egg-info` and `src/p.egg-info` read alike in one record, and two such folders
of one version are one candidate. The path from the project would tell them
apart, but it changes the text of claims written today.
