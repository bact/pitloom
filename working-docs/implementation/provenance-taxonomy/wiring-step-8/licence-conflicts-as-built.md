---
Created: 2026-12-24
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Slice 10: one `conflict/2` record for a licence, as built

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [licence-conflicts-plan.md](../../../design/provenance-taxonomy/wiring-step-8/licence-conflicts-plan.md) (the cases,
each a test, and the design),
[conflict.md](../../../design/provenance-taxonomy/conflict.md) (the record),
[metadata-conflicts-as-built.md](metadata-conflicts-as-built.md) (the other
fields; its items 6, 8 and 9 are settled here).

In an SBOM that Pitloom generates, a package, the project or a dependency, has
at most one conflict record of its licence, `conflict/2`, on every route; a
merge of SBOMs may have more ([below](#a-merge-keeps-the-record-of-each-build)).
Its candidates in a slot are exactly
the licences the relationship of that slot goes to. No licence is in a
`conflict/1` Pitloom writes; one in a fragment is read and kept as before.
The declared and the concluded licences did not change.

## Where

| Part | What it does |
| --- | --- |
| `extract/_license_root.py` | which licences are declared and concluded; then hands on what it read (`Statements`), and holds the record (`RootLicences.record`) |
| `extract/_license_root_statements.py` | adds what every source of the metadata states, each classifier read alone (`with_metadata`), and which of it gave way in a conflict the reader found |
| `extract/_license_root_record.py`, `_license_root_sides.py` | the one place that makes a record of them (`licence_record`); one licence of it, and whether another statement says no more |
| `assemble/spdx3/_license_record.py` | adds the `ref`s, checks the record and writes it, for the main package and a dependency; `without_conclusion`, for a merge |
| `assemble/spdx3/_document_conflicts.py` | skips the field `license` |
| `assemble/spdx3/_fragments_concluded.py` | a fragment's conclusion takes the concluded candidate, its rule and its place in the grades out; a record left with one candidate goes |
| `assemble/spdx3/_fragments_licence_records.py` | a merge: each `ref` follows its licence element, and no `no_conclusion` beside a concluded licence, in Pitloom's own records only (told by the id) |
| `core/claim/_defaults.py` | `licence_slots`: kind `caller` may fill the declared slot too |
| `messages/_license_record_invalid.py` | `license-record-invalid`: a record that breaks a rule is said and not written |

Gone: `extract/_license_claims_conflict.py`, the `conflict/1` emitter of
licences, `RootLicences.conflict` and `metadata_conflict`,
`field_conflict.none_selected`, the slot's role in `entry_role`.

## The record only reports

The order of sources and the comparison of two statements are the reader's
(pull request 867). `read_root_licences` settles the declared and the
concluded licence first; the record is made of its result, and nothing reads
the record back. So:

- The value kept is the one of the source the reader chose. Every other
  statement of the metadata (`ProjectMetadata.stated_licences`) agrees with a
  licence that stands (`agrees`), says no more than it (a family beside its
  member), or is `passed-over`.
- A statement of the same file or record as the one kept is passed over only
  when the reader left it out, or when it is no term of the licence kept.
- A list of classifiers that the reader left out for another source's licence,
  each with its `INFO:` (`license-ambiguous`, `left out beside ...`), gave way:
  the record has each licence of it that no declared one holds, in the same
  file as the value kept or not (`say_passed_lists` gives the record its lists).
- The reader says one conflict, of the first two statements that differ, in
  one `WARNING:`. The record has all of them.
- `no_conclusion: differs` needs a conflict of the reader, or two licences
  that stand and differ.

**Where the reader finds no conflict and another licence gave way**, the
licence is still concluded, with no `WARNING:`; the record has the other one as
`passed-over` beside it. Seen so far: one of the two is a choice that holds
the other (`setup.py` `MIT OR ISC`, `PKG-INFO` `License: MIT`: concluded is
`ISC OR MIT`; and the reverse), and a family beside an id not on the SPDX list
(`BSD License`, `LicenseRef-Foo`). Whether these are conflicts is for the
comparison of every source: see the next section.

## For the branch `licence-source-comparison`

What the reader makes of two sources is not changed here. Two examples of what
the comparison of every source with every other has to settle:

- `setup.py` `MIT OR ISC`, `PKG-INFO` `License: MIT`: `ISC OR MIT` is
  concluded, with no `WARNING:`; the record has MIT as `passed-over`.
- `setup.py` `ISC AND MIT`, the MIT and the ISC classifier in `setup.cfg`: said
  to be a conflict (`metadata-conflict`, nothing concluded, `differs`), though
  the two agree.

So is a `WARNING:` that names every side.

## Rules worth knowing

- **No record when no licence is declared**, or when every source agrees.
- **`no_conclusion`** is `differs` when two that can be compared differ or
  one gave way; `relation-unknown` when a declared text names no licence that
  can be compared; else the reason of the conclusion, and `not-combined` for
  several classifiers of one list. `no-statement` is a lone family
  (`BSD License`): none that a licence can be concluded from.
- **One Tool per claim** (`tool-differs`). In the Hatchling hook the Tool of a
  value LicenseID changed is LicenseID, that of any other `hatchling`.
- **What Pitloom detects in a text is not another source than the text.** Part
  of a licence text alone in the metadata has no record, though Pitloom finds
  MIT in it; in a record there is for another reason only the text is a
  candidate. A licence file that differs is another source.
- **A caller's claim is one that no reader made.** What a reader gives keeps
  the claim of its field, a licence matched from its text included. The
  `source` of a caller's is the calling script, as for every other field
  ([source.md](../../../design/provenance-taxonomy/source.md)); on a route with no library caller there is none.
- **The concluded candidate is the licence concluded**, after `license-variant`;
  the declared one stays the bare id. A dependency's files that
  `read-dependency-license-files` reads are sources like any other.
- **A licence file in words of its own** (pull request 910) is a candidate where
  its text is declared beside another licence, which only the text of a
  `license.file` table or a `License` header is; nothing is concluded then
  (`relation-unknown`). As the one licence declared it makes no record.
- **One value stated twice is one candidate**, whatever it names (`BSD` in
  `setup.py` and `LICENSE`); the other source is in `agrees`.
- **The LGPLv2 classifier beside a licence of LGPL-2.1** has the `value`
  LGPL-2.1, the id it was read as beside it, and a `resolution` that names
  LGPL-2.0, the id of the classifier.
- **The written form of a hostile value** goes through the display escapes of
  every `conflict/2`; a credential in it is masked, with its `WARNING:`
  ([below](#a-credential-in-a-licence-text)).

## Known limits

- **Accepted: `passed-over` with no reason.** `setup.py` `Internal`,
  `setup.cfg` MIT, `LICENSE` Apache-2.0: the order of sources chose
  `Internal`, which names no licence and so stands in no slot; what stands is
  the file's Apache-2.0, which that order did not choose. So no claim can have
  `source-order`, and MIT is `passed-over` with nothing that says why. The
  record has the three values and their sources, and no new word is made for
  it. 9 in 700 random projects.
- A licence text alone that holds a URL credential
  (`see https://user:secret@h/x`) is still written unmasked in its
  `simplelicensing_SimpleLicensingText`, with no conflict; so it was before.
- The reader can say `metadata-conflict`, and conclude nothing, where there is
  no record: what gave way names no licence (ruled below), is the licence
  declared in another form (a whole licence text and its id), or is declared
  by another source of the same package. 8 in 700 random projects.

## A merge keeps the record of each build

A record tells of the build it came from. Two SBOMs of one package made from
the same inputs have equal records, which become one in the merge. Made from
different inputs, each keeps its record, as `conflict/1` did; two then have one
package as their subject. When the two builds gave one licence id to different
licences, the merge keeps the first element, with its `fragment-conflict`
line, and a `ref` of the second record then names a licence of another value
than its candidate; the `value` is what that build read. The merge can also drop
the second build's concluded licence there, which its record still lists.

## Ruled by the owner, 2026-12-25

- **A value that names no licence makes no record** beside a declared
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
- **The declared text stays as written; only the record's copy is masked**
  ([below](#a-credential-in-a-licence-text)).

## Taken, owner to confirm

1. **Two builds of different inputs keep a record each** in a merge
   ([above](#a-merge-keeps-the-record-of-each-build)). *The other option*: one
   record of all, which no build read.
2. **A licence that Pitloom detects in the declared text itself** makes no
   record and is no candidate (see "Rules worth knowing").
3. **A file that names a licence without declaring it has one too**: a part
   of a notice, a near miss, several texts. Its candidates are Pitloom's
   detection, `passed-over`, with a `reason`.
4. **The entry's `Rule` is the record's.** `setup.py` MIT, `setup.cfg` and
   `LICENSE` GPL-2.0-only: the entry has no `source-order` any more, as ruling
   1 has none in the record. An SPDX license expression over a classifier has
   it now.
5. **A caller's words are the `note`** of a claim of kind `caller`, whatever
   they say (`Source: my review`).
6. **A lone surrogate in a licence value is U+FFFD in the record**, as in the
   licence element, and no longer its escape: a candidate that stands has the
   value declared.
7. **Sources of one file are not in `agrees`**: a classifier beside the field
   it repeats, in one `pyproject.toml`.
8. **The message code** is `license-record-invalid`, beside
   `license-relationship-invalid`, not a variant of `metadata-invalid`.
9. **`grade` in the schema**: a list of one word is a `const` there, which
   keeps the file below 500 lines and says the same.
10. **A library caller's declared licence has no `rule`.** `license_name="Zlib"`
    over a project read as MIT against ISC: Zlib is `coexisting`, kind
    `caller`, and MIT and ISC are `passed-over`. The registry has no rule for
    a value the caller put first (`caller`, say).
11. **A value chosen that is a less exact name** (`setup.py` `MIT/X11`,
    `setup.cfg` the BSD classifier, `LICENSE` MIT): the MIT that stands has
    `source-order` and names `setup.py` in `agrees`; `MIT/X11` is in the record
    as written, `not-comparable`.
12. **A credential of a form the masking does not know can be in the record
    only.** `license = {text = "password=Zx9Qv7Lm2Kp4Rt8W"}` with the BSD
    classifier and a `LICENSE` of Apache-2.0: the text is `passed-over`, and no
    other part of the SBOM has it. So for `api_key=...`, a `?session=` value
    and the second word of a pass phrase; known token shapes (`ghp_...`,
    `glpat-...`) are masked. The user docs say so. *The other option*: mask
    `key=value` pairs with a name of a credential in the record's own copy.

## A credential in a licence text

The record changes no licence for it. The owner ruled that a credential a
conflict record holds is masked wherever the SBOM states it (2026-12-24); that
holds for the disagreements the readers found before this slice, and for no
other:

- **Masked everywhere** (`RootLicences.disputed`, made by `disputed_texts`):
  both sides of a conflict between two sources of the metadata, and the
  licences declared or concluded when they are several and disagree
  (`see https://user:s3cret@h.example/x` beside a `LICENSE` of
  `MIT OR Foo`). It is so whether or not there is a record.
- **Masked in the record alone** (`Limits.own`): the text in any other licence
  record, such as the same text beside a part of the MIT text. The declared
  element keeps it as written, as it does with no record; the candidate's
  `value` is masked and its `ref` points at that element. The two then differ,
  and no rule of the record compares them.

The line is `credentials-unsafe/conflict-masked` in both; where the SBOM still
states the credential it says `the record states it masked, another field of
the SBOM as written`, since `the SBOM states it masked` would be untrue. The
`refuse` mode refuses nothing for the record's own copy. The code is
`export/_spdx3_credentials/_conflicts.py` (`_mask_own`).
