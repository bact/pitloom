---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Slice 10: one `conflict/2` record for a licence, the plan

See also: [steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md)
(slice 10, question 13), [conflict.md](../conflict.md) (the record),
[metadata-conflicts-as-built.md](metadata-conflicts-as-built.md) (items 6, 8
and 9, settled here), [agreement-conflict.md](../wiring-step-7/agreement-conflict.md)
(sites 1 to 6).

Not built. The wanted records are strict `xfail` cases in
`tests/assemble/test_licence_conflict_records.py` and, for those that rest on
pull request 867, `test_licence_conflict_records_lists.py`; a case is named
below by its id there. "Today" was run on this branch (from slice 3c), "867"
on `licence-list-declared` with `licence-file-conflict-warning` on top.

## Who writes, or withholds, a licence conflict today

| # | Where | What it writes | With 867 |
| --- | --- | --- | --- |
| W1 | `_license_conclusion.attach_package_licenses`, by `emit_licence_conflict`: the main package on every route, and a dependency | `conflict/1`, id `Annotation-<n>`: the licences that stand | same form; `Proprietary` now stands; a `WARNING:` (`license-conflict/license-file`) for a file |
| W2 | `_document_conflicts.attach_metadata_field_conflicts`: main package, two statements of its metadata | `conflict/2`, id `Annotation-conflict-<n>`; `conflict/1` under that id when a side has no typed claim (a whole licence text) | a PEP 639 string beside classifiers gives none on any route |
| W3 | `deps_license.apply_dependency_license`, by `attach_field_conflicts`: a dependency's field against its classifier | a second `conflict/1` | same |
| W4 | `extract/_license_claims_conflict.conclusion_claims` | builds a typed record; `_concluded_licence` drops it, no other caller in `src/` | same |
| W5 | `_license_root`: a value that names no licence, a file of several texts | none, an `INFO:` | same |
| W6 | `ai.py`, `dataset.py`: a model's or data set's licence | none: the first source wins and the second is never compared (model file `Apache-2.0`, `README.md` card `mit`: `Apache-2.0`, no line) | same |
| W7 | `core/dataset_merge.py`: two references of one data set | a `WARNING:` only (slice 7b) | same |
| W8 | `_fragments_concluded.py`: a fragment's conclusion replaces Pitloom's | none, and leaves the records alone | same |

Hook, sdist, wheel and `embed-wheel` reach W1 and W2; library, hook and
environment SBOMs reach W1 and W3 for a dependency. No other writer was found
(searched: each caller of the two emitters, each `field_conflicts` writer).

## The cases

Notation: `=` selected, `~` coexisting, `x` passed over; D and C the declared
and the concluded slot; `<so>` the rule `source-order` on the claim and on
the slot; `[f]` in `agrees`. NC is `no_conclusion`. Every candidate that
stands has the `ref` of its licence element, and a passed-over one has neither
`ref` nor slot. Grades: only pairs that stand (question 2); `c` compatible, `i` incompatible.

The declared and the concluded relationships are the same before and after
slice 10 in every row: only the record changes.

| Test id | Declared / concluded | Record today | Wanted |
| --- | --- | --- | --- |
| `a-file-differs-*` (4 routes), `a-file-text-differs`, `two-files-alone` | MIT, Apache-2.0 / none | one `conflict/1` | `~`D MIT, `~`D Apache-2.0; `c`; NC `differs` |
| `a-family-and-another` | BSD License, MIT / none | `conflict/1` | `~`D both; `c`; `differs` |
| `two-variants-spelt-out` | GPL-3.0-only, -or-later / none | `conflict/1` | `~`D both; `i`; `differs` |
| `no-licence-and-a-licence` | NONE, MIT / none | `conflict/1` | `~`D both; `i`; `differs` (`conclusion_claims` says `relation-unknown`) |
| `one-file-agrees` | MIT, Apache-2.0 / none | `conflict/1`, silent on `LICENSE` | `~`D MIT [LICENSE], `~`D Apache-2.0; `c`; `differs` |
| `a-value-that-names-none` (`Dual`, file MIT) | MIT / MIT | none | `=`C MIT `sole-statement`, `~`D MIT, `x` Dual `not-comparable` |
| `a-broken-expression`, `a-word-of-several-licences` (`GPL`) | both / none | `conflict/1` | `~`D both; no grade; `relation-unknown` |
| `a-file-of-several-texts` | MIT / none | none | `~`D MIT, `x` Apache-2.0 and `x` LGPL-3.0-only (`sbom-tool`, reason `several-texts`); NC `several-texts` |
| `a-field-and-a-classifier`, `two-manifests` | MIT / none | `conflict/2`, no `ref`, no NC | `=`D MIT `<so>`, `x` the other; `differs` |
| `a-header-text-and-a-classifier` (item 6) | MIT / none | `conflict/1` under the new id | as the row above, MIT `matched` |
| `a-licence-text-in-setup-py` | Apache-2.0 / none | the whole text is the value | `=`D Apache-2.0 `<so>`, `matched`; `x` MIT; `differs` |
| `two-manifests-and-a-file`, `an-sdists-manifest-and-a-file` (question 13) | MIT, Apache-2.0 / none | **two records**; MIT `selected` in one | `~`D MIT `<so>`, `~`D Apache-2.0, `x` GPL-2.0-only; `c` for the first two; `differs` |
| `a-file-agrees-with-the-one-kept` | MIT / none | no word of the file | `=`D MIT `<so>` [LICENSE], `x` GPL-2.0-only; `differs` |
| `a-file-agrees-with-the-one-passed-over` | MIT, GPL-2.0-only / none | GPL-2.0-only `passed-over`, yet declared | `~`D MIT, `~`D GPL-2.0-only [setup.cfg]; `c`; `differs` (question 1) |
| `every-statement-of-the-metadata` | MIT / none | the classifier is missing | `=`D MIT `<so>`, `x` the three others; `differs` |
| `a-caller-concludes`, `-in-words` | Apache-2.0 / MIT | `conflict/1`; in words, role `detected` | `=`C MIT (`sbom-author`, `caller`), `~`D Apache-2.0 |
| `a-caller-gives-both` | Apache-2.0 / MIT | `conflict/1` | the same, both by `sbom-author` (question 3) |
| `a-dependencys-headers-*` (3 routes) | MIT / none | `conflict/1` | `=`D MIT `<so>`, `x` Apache classifier; `differs` |
| `a-dependencys-file`, `-header-text-and-file` | both / none | `conflict/1` | `~`D both; `c`; `differs` |
| `a-dependencys-headers-and-file` | BSD License, MIT / none | **two** `conflict/1` | `~`D BSD License `<so>`, `~`D MIT, `x` Apache classifier; `c`; `differs` |

Resting on 867 (the relationships are 867's; all were seen there):

| Test id | Declared / concluded | Record on 867 | Wanted |
| --- | --- | --- | --- |
| `proprietary-and-a-file` | Proprietary, MIT / none | `conflict/1` | `~`D both; `c`; `differs` |
| `an-expression-and-a-classifier-*` (4 routes, a dependency) | MIT / MIT | none; the `Note` names the classifier | `=`C MIT `sole-statement`, `=`D MIT `<so>`, `x` Apache classifier; no NC |
| `an-expression-a-classifier-and-a-file` | MIT, BSD-3-Clause / none | `conflict/1` of the two | `~`D MIT `<so>`, `~`D BSD-3-Clause, `x` Apache classifier; `c`; `differs` |
| `a-list-and-a-file` | ISC, MIT, Apache-2.0 / none | `conflict/1` | `~`D each; three `c`; `differs` |
| `a-field-and-a-list` | Zlib / none | the list is one joined value | `=`D Zlib `<so>`, `x` MIT, `x` ISC; `differs` |
| `proprietary-and-internal-and-a-file` (item 8) | Proprietary, BSD-3-Clause / none | `conflict/1`, no `Internal` | `~`D both, `x` Internal `not-comparable`; `c`; `differs` |
| `a-choice-a-classifier-and-an-installed-copy` (item 8) | BSD-3-Clause OR MIT / none | the installed MIT is missing | `=`D the choice `<so>`, `x` Apache classifier, `x` MIT; `differs` |
| `proprietary-over-the-licence-of-the-file` (item 9) | Proprietary, Apache-2.0 / none | Apache-2.0 `passed-over`, yet declared | `~`D Proprietary, `~`D Apache-2.0 [setup.cfg]; `c`; `differs` (question 1) |
| `a-value-that-names-none-over-a-licence` | Apache-2.0 / Apache-2.0 | none | `=`C Apache-2.0 `statements-agree`, `~`D Apache-2.0 [LICENSE], `x` Dual |

No record, as today: one licence said twice, a family beside its member, a
bare `GPL-3.0` beside a stated variant; and with 867 a list of classifiers
alone, or with a file that agrees with one of them.

## Which status goes with which relationship

- In the declared slot: exactly the targets of `hasDeclaredLicense`. In the
  concluded slot: exactly that of `hasConcludedLicense`. The tests compare
  the two sets, so no status can contradict a relationship.
- `selected` in the declared slot only when one licence stands there and a
  metadata statement that names a licence gave way to it. Two that stand, or
  one beside nothing but values that name none: `coexisting`.
- `source-order` is on the claim that the order chose, and on no other: not
  on a licence file's. `_conflict_written._named` puts the slot's rule on
  every candidate of the slot today, so it has to change.
- A concluded candidate and `no_conclusion` never stand together.

## The design

1. `read_root_licences` serves the main package and a dependency on every
   route, and holds every statement (`RootRead`) before it drops them. It
   stays the one place that compares; it hands on the statements instead of
   the flag `conflict` and `metadata_conflict`.
2. A new small module (`extract/_license_root_record.py`) makes at most one
   `ConflictRecord` of them: those that stand, those that gave way, the
   files, the conclusion. No other code derives one.
3. `conclusion_claims` stays for the claims; the part that builds its record
   moves into (2), corrected in four points: agreeing files become `agrees`,
   not a second candidate; `source-order`; what is declared as text
   (`GPL`, a broken expression) stands; `NONE` against a licence `differs`.
4. `attach_package_licenses` knows the licence elements really written. It
   fills `ref` and the caller's conclusion, and writes the record, for a main
   package and a dependency.
5. `attach_metadata_field_conflicts` skips `license`;
   `emit_licence_conflict` and the dependency's `attach_field_conflicts` go.
   `field_conflicts["license"]` stays only as what the metadata readers hand
   to (1); `with_conflict_rules` takes the entry's rule from the record.
6. The entry of `license` keeps `rule: source-order` and the conclusion's
   entry its `Note` ("classifiers left out: ..."), as they are.
7. The value of a candidate is that of its element's claim: the resolved
   licence, with the change steps of 7.3 when built. A value that names no
   licence is as written.
8. A fragment's conclusion that replaces Pitloom's (W8) also takes the
   concluded candidate and its rule out of the record; a record left with one
   candidate goes.

Merged into one record: W1 with W2 (question 13), W1 with W3, and W4's, which
nobody wrote.

## Order of work, in small commits

1. Hold: `RootLicences` keeps its statements; the output is byte-identical.
2. Derive: the new module and its unit tests, no writer; output identical.
3. The main package and the dependency write it, and the old writers go, in one
   commit, else a licence has two records in between. The `xfail` marks go;
   `test_metadata_conflict_licences.py`, `test_root_licences.py` and
   `test_dependency_licences.py` change where they assert the old forms.
4. A caller's licences (after question 3).
5. A fragment's conclusion and the record (design, 8), with a merge test.
6. `docs/metadata-provenance-licences.md`, `CHANGELOG.md`, the skills'
   quotes; a sweep of the corpus: one record per package, no `conflict/1`.

## What waits

- **867**, for commits 1 to 3: it moves the comparison (`_license_compare.py`,
  `_license_root_list.py`), splits a list, drops some rivals before they are
  held (`every-statement-of-the-metadata`: GPL-2.0-only and ISC are lost
  there) and changes what is declared in the second table. The warning
  branch, on top of it, says each file conflict (conflict.md, item 6); no new
  message is needed here.
- **7.3**, for the change steps of a candidate, and `agrees` on the entries:
  the record's `agrees` does not need the entry's.
- **7.2d**, for a model file against its card (W6): until both are read there
  is nothing to record. **7.2e** changes how a licence file is read, not the
  record.
- **7a** (`conflict-record-2-dependencies`): it writes a dependency's
  other fields and leaves the licence to this slice. Its
  `attach_dependency_conflicts` is no writer for a licence, which needs `ref`.

## Taken, to confirm in review

- Files that differ from each other only (`two-files-alone`) get the record
  and no `WARNING:`, as on the warning branch; conflict.md, item 6, says a
  conflict also warns.
- A caller's own provenance text ("Source: my review") goes in `note` of the
  candidate, and the claim is the caller's: role `detected` today is wrong.
- A family that does not differ from the licence kept is no candidate: the
  entry's `Narrowed-From` says it.

## Questions for the owner

1. **A metadata statement that gave way, equal to what `LICENSE` declares.**
   `setup.py` MIT, `setup.cfg` GPL-2.0-only, `LICENSE` GPL-2.0-only.
   A (recommended; the default in the tests): both are `coexisting`,
   `setup.cfg` is in `agrees` of the GPL-2.0-only candidate, no `source-order`.
   B: GPL-2.0-only is in the record twice, `coexisting` from `LICENSE` and
   `passed-over` from `setup.cfg`, and MIT has `source-order`. A says each
   licence once; B keeps that an order was applied (the entry says it too).
2. **A grade for a pair with a passed-over side.** `License: MIT`, Apache
   classifier. conflict.md says "a pair of candidates in one slot" (none
   here), but its example of `incompatible` is `License-Expression` against a
   classifier. A (recommended; the default): only pairs that stand. B: every
   pair Pitloom can grade. Adding grades later changes no other key.
3. **A caller's declared licence.** `ProjectMetadata(license_name="Apache-2.0")`
   with no source is a claim of `sbom-author`, and is declared; but the check
   `licence-slot-wrong` lets that asserter fill the concluded slot only.
   A (recommended; the default): kind `caller` may fill the declared slot
   too. B: record it as the originator's, which Pitloom does not know.
   C: write no record there. A changes one function (`licence_slot`).
