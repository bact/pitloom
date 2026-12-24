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
| `assemble/spdx3/_fragments_licence_records.py` | a merge: each `ref` follows its licence element, and no `no_conclusion` beside a concluded licence, in Pitloom's own records only (told by the id, else by the Tool) |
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
  several classifiers of one list. `no-statement` is a lone family
  (`BSD License`): none that a licence can be concluded from.
- **One Tool per claim** (`tool-differs`). In the Hatchling hook the reader
  (`hatchling`) is the Tool, so the change LicenseID made is left out there.
- **The written form of a hostile value** goes through the display escapes of
  every `conflict/2`; a credential in it is masked, with its `WARNING:`.

## Known limits

- When the value the order of sources chose names no licence and the licences
  declared are a file's, a licence that gave way to it has no word that says
  why: no claim in the slot can have `source-order` (`setup.py` a custom
  text, `setup.cfg` `BSD`, an MIT and an Apache-2.0 file). About 1 in 700
  random projects.
- A licence text alone that holds a URL credential
  (`see https://user:secret@h/x`) is still written unmasked in its
  `simplelicensing_SimpleLicensingText`, with no conflict; so it was before.

## Taken, owner to confirm

1. **A value that names no licence makes no record** beside a declared
   licence (`Dual`, `see LICENSE`, `Commercial`): `licence_record` returns
   `None` when all that gave way is `not-comparable`. In a record there is for
   another reason it is a candidate, once however often it is written (letter
   case and spaces aside, the first spelling), and so is one of a list. Why: in
   a real environment of 147 packages (`loom env --offline`, 2026-12-24) such
   values made all 3 licence records there were, each of them noise: `Expat
   license` beside MIT (mccabe), `PSFL` beside PSF-2.0 (defusedxml), `Public
   Domain` and `Public domain` beside Unlicense (pyelftools); now there is
   none. The `INFO:` `metadata-no-effect/no-license-named` still names each.
   *The other option*: a record for each, as built first. conflict.md rules
   (2026-12-08) that such a value "is kept only in the conflict record", and
   with no record no part of the SBOM has it. One exception: two such values
   that differ with **no licence declared** (`Commercial` against `Internal`)
   have a record, `relation-unknown`, as before.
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
9. **A library caller's declared licence has no `rule`.** `license_name="Zlib"`
   over a project read as MIT against ISC: Zlib is `coexisting`, kind
   `caller`, and MIT and ISC are `passed-over`. The registry has no rule for
   a value the caller put first (`caller`, say).
10. **A value chosen that is a less exact name** (`setup.py` `MIT/X11`,
   `setup.cfg` the BSD classifier, `LICENSE` MIT): the MIT that stands has
   `source-order` and names `setup.py` in `agrees`; `MIT/X11` is in the record
   as written, `not-comparable`.

## For the owner

- **A credential in a declared licence is masked by a record.**
  `project.license.text = "see https://user:s3cret@h.example/x"` and a
  `LICENSE` of `MIT OR Foo`: both are declared, so there is a record, and the
  existing rule of conflict records masks a credential it holds, in the text of
  the declared licence element too (`WARNING:`
  `credentials-unsafe/conflict-masked`). Without a record (the same text
  alone) that element has the credential as written, and no line. The owner's
  ruling is to warn and never to rewrite prose, so either the rule of the
  records or this element is an exception.
