---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Slice 10: one `conflict/2` record for a licence, as built

See also: [licence-conflicts-plan.md](licence-conflicts-plan.md) (the cases,
each a test, and the design), [conflict.md](../conflict.md) (the record),
[metadata-conflicts-as-built.md](metadata-conflicts-as-built.md) (the other
fields; its items 6, 8 and 9 are settled here).

A package, the project or a dependency, has at most one conflict record of its
licence, `conflict/2`, on every route. Its candidates in a slot are exactly
the licences the relationship of that slot goes to. No licence is in a
`conflict/1` Pitloom writes; one in a fragment is read and kept as before.
The declared and the concluded licences did not change.

## Where

| Part | What it does |
| --- | --- |
| `extract/_license_root.py` | which statements stand and which gave way; hands them on (`Statements`), and holds the record (`RootLicences.record`) |
| `extract/_license_root_record.py` | the one place that makes a record of them (`licence_record`) |
| `assemble/spdx3/_license_record.py` | adds the `ref`s, checks the record and writes it, for the main package and a dependency; `without_conclusion`, for a merge |
| `assemble/spdx3/_document_conflicts.py` | skips the field `license` |
| `assemble/spdx3/_fragments_concluded.py` | a fragment's conclusion takes the concluded candidate, its rule and its place in the grades out; a record left with one candidate goes |
| `core/claim/_defaults.py` | `licence_slots`: kind `caller` may fill the declared slot too |
| `messages/_license_record_invalid.py` | `license-record-invalid`: a record that breaks a rule is said and not written |

Gone: `extract/_license_claims_conflict.py`, the `conflict/1` emitter of
licences, `RootLicences.conflict` and `metadata_conflicts`,
`field_conflict.none_selected`, the slot's role in `entry_role`.

## Rules worth knowing

- **No record when no licence is declared**, or when every source agrees.
- **`no_conclusion`** is `differs` when two that can be compared differ or
  one gave way; `relation-unknown` when a declared text names no licence that
  can be compared; else the reason of the conclusion, and `not-combined` for
  several classifiers of one list.
- **One Tool per claim** (`tool-differs`). In the Hatchling hook the reader
  (`hatchling`) is the Tool, so the change LicenseID made is left out there.
- **The written form of a hostile value** goes through the display escapes of
  every `conflict/2`; a credential in it is masked, with its `WARNING:`.

## Known limits

- A merge that folds two licence elements into one leaves the old `ref` in the
  record of the second package, while its relationship moves. A `conflict/1`
  had the same.
- A licence text alone that holds a URL credential
  (`see https://user:secret@h/x`) is still written unmasked in its
  `simplelicensing_SimpleLicensingText`, with no conflict; so it was before.

## Taken, owner to confirm

1. **A value that names no licence has a record** beside a declared licence
   (`Dual`, `see LICENSE`, `Commercial`), also where a licence is concluded.
   conflict.md rules this very case (2026-12-08): the value "is kept only in
   the conflict record"; that it "neither agrees nor conflicts" is about the
   selection. No other part of the SBOM has the value, the `license` entry
   neither. In a random sweep it is the only reason for 59 records of 597
   projects read from a directory. To reverse: `licence_record` returns `None`
   when nothing but `not-comparable` candidates is passed over. Not `BSD`,
   `LGPL` or `MIT/X11` beside the licence it is a less exact name of.
2. **A file that names a licence without declaring it has one too**: a part
   of a notice, a near miss, several texts. Its candidates are Pitloom's
   detection, `passed-over`, with a `reason`.
3. **The entry's `Rule` is the record's.** `setup.py` MIT, `setup.cfg` and
   `LICENSE` GPL-2.0-only: the entry has no `source-order` any more, as ruling
   1 has none in the record. An SPDX license expression over a classifier has
   it now.
4. **A caller's words are the `note`** of a claim of kind `caller`, whatever
   they say (`Source: my review`).
5. **A lone surrogate in a licence value is U+FFFD in the record**, as in the
   licence element, and no longer its escape: a candidate that stands has the
   value declared.
6. **Sources of one file are not in `agrees`**: a classifier beside the field
   it repeats, in one `pyproject.toml`.
7. **The message code** is `license-record-invalid`, beside
   `license-relationship-invalid`, not a variant of `metadata-invalid`.
8. **`grade` in the schema**: a list of one word is a `const` there, which
   keeps the file below 500 lines and says the same.
