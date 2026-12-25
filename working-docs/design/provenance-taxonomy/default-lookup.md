---
Created: 2026-12-09
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Defaults, and how a reader looks a value's provenance up

See also: [README.md](README.md#keys) (the claim model; the key names
of a statement: [README.md](README.md#rules-for-every-vocabulary), rule 3),
[flip-rulings.md](wiring-step-2/flip-rulings.md) (the run record as
ruled: RR-3, RR-8, O-15 to O-18), [flip.md](wiring-step-2/flip.md)
(the table of rulings by id),
[wiring-steps-3-to-6-measured.md](wiring-steps-3-to-6-measured.md#ruled-for-steps-3-to-5-a-value-the-tool-composes)
(a value the tool composes),
[wiring-step-6/questions-9-to-11.md](wiring-step-6/questions-9-to-11.md)
(Q11), the user page
[metadata-provenance.md](../../../docs/metadata-provenance.md#the-run-record)
(the run record as built).

A shared principle for every area. The owner asked for it with Q11
(2026-12-09): "the layers and lookup criteria should be noted
somewhere. it will be shared principle." Each statement is marked
**ruled** (with the ruling and its page), **built** (with the file on
`main`) or **proposed** (not ruled). Paths are under `src/pitloom/`.

## 1. Two layers

- **An element's own entry** for a field: a claim in the `field` map
  of the element's `fields/2` statement, or on its
  `Metadata provenance/2:` comment line. Ruled: [README.md](README.md#keys)
  and the read-side rulings of
  [flip-rulings.md](wiring-step-2/flip-rulings.md#rulings-as-recorded).
  Built for content facts in PR 694 (PR 2.3b).
- **A default in a run record**: one record under `default` in the
  `run/1` statement, an Annotation on the `SpdxDocument`. It is keyed
  by Pitloom's field name (O-15), is a claim record with no source
  (O-2) and names the element types it holds for in `applies_to`
  (O-13, O-16). Ruled: RR-1, RR-8, O-2, O-13, O-15, O-16. Built:
  `assemble/spdx3/_run_record.py` (`hash_default`, `run_statement`).
- Every SBOM Pitloom generates has its run record, at every detail
  level (RR-5, ruled). Built: the four callers of `add_run_record`
  (`assemble/spdx3/document.py`, `_document_model.py`,
  `_document_deployed.py`, `_fragments_envelope.py`) call it with no
  condition, so also in every provenance format. A fragment of
  the `loom` library has no `SpdxDocument` and so no record (built;
  listed in [flip.md](wiring-step-2/flip.md), "Open for the owner").

## 2. The lookup, for one field of one element

As put to the owner with Q11 (2026-12-09), who ruled A and said the
layers and lookup "should be noted somewhere". Each step rests on an
earlier ruling:

1. **The element has its own entry for the field: it answers**, and no
   default is consulted. Ruled: step 1 of "How a field of an element
   is read", stated under the ruling of 2026-12-08 on the measured
   page; for the hash, RR-8: the
   default holds for "a hash that has no entry of its own", "and not
   where another claim for the same hash is recorded".
2. **Else a run-record default for that field answers, only when the
   element holds a value for the field, its type is in the default's
   `applies_to` and it is in that record's `scope`.** Ruled: O-13 and
   O-16 (`applies_to`), RR-4 and O-18 (every record carries its scope).
   That a record without a scope is not read is built (the check), not
   O-18's words. Built, in the merge only
   (`assemble/spdx3/_run_record_merge.py`, `_reach`): the element's
   SPDX 3 class must equal the class a word names (`APPLIES_TO_TYPES`
   in `_run_record.py`; an exact name, so `package` does not reach an
   `ai_AIPackage`), and its id must be listed in `scope.element` or be
   under `scope.namespace` (equal to it, or starting with it and `#`).
   A record that fails its check is not adopted
   (`_run_record_check.py`).
3. **Else the SBOM says nothing about where the value came from.** No
   further fallback: not another record, not another field's default,
   not the document. Ruled: step 3 of the same list ("Neither: the
   SBOM does not say"). "No further fallback" and its three examples
   are this page's wording; the log of Q11 has only "else nothing
   said".

A reader of a plain, unmerged SBOM reads the scope from the record; it
never guesses it from the spelling of an id (RR-4, ruled). Built:
`add_run_record` (`_run_record.py`, `scope_of`) writes
`scope.namespace` (the document's id) only when an element of the hash
default's kinds (a file or a model) lies under it, and lists such
elements outside it by id in `scope.element` (an ID registry's ids);
with neither, the scope is
`{}` and reaches nothing.

## 3. A default belongs to one run record

- A default reaches only the elements of the run that wrote its
  record, not the whole document (O-18, ruled; built,
  `_run_record.py`, `_run_record_merge.py`).
- A merged SBOM may hold several records: the merging run's, and one
  for each fragment record that differs; equal ones, scope aside, fold
  into one (RR-3, O-11, ruled). Built: `_run_record_merge.py`, each
  fragment record under `<document>#Annotation-run-<16 hex>`.
- An element from a fragment with no run record (another tool's, one
  of 0.25.x) is in no scope and gets no default (O-18, ruled; built:
  no record, no reach). A `loom` library fragment is such a case (this
  page's addition, from the built fact in section 1).
- RR-3 (ruled): "a field of a unified element that came from a run
  other than the root's gets its entry written out". Built, not ruled
  ("RR-3, as built", PR 2.3b): a default reaches a field only if its
  value came from the run that wrote the record; an element whose
  hashes a fold changed leaves every scope, and the hashes a default
  stood for get their entry written out, for `verified_using` only
  (`assemble/spdx3/_run_record_write_out.py`).

## 4. What may be a default

- Only a value Pitloom itself produces by a fixed rule: a hash it
  measured, an identifier it composed, a constant it sets. Never a
  value read from a source, a stand-in, or a hash a lock file or the
  index states. Ruled: the measured page, "Ruled for steps 3 to 5: a
  value the tool composes" (2026-12-08), extended to step 6 by Q11.
- **Rule for builders.** An element whose value for a defaulted field
  was read (a dataset's `download_url` stated in a card, step 6) MUST
  carry its own entry; else the default would wrongly cover it. Ruled
  as "an element gets an entry of its own only where its case differs"
  (2026-12-08). Built for the hash: a Git LFS pointer's `oid` is
  stated, and its element carries its own entry, technique
  `pointer-oid` (`core/lfs_pointer.py`, `pointer_entry`;
  `assemble/spdx3/_document_files.py`).
- **Required test** (proposed by this page, not ruled): for each new
  default, one case where the element's value is read, asserting the
  element's own entry at `full`, at `minimal` and in the comment form
  (for step 6: a `download_url` read from a card keeps its entry in
  all three).
- **At `minimal`.** Ruled (owner, 2026-12-09), option A: an entry that
  overrides a run-record default is never dropped at `minimal`; an
  entry is always kept when its field has a default that reaches the
  element. Put to the owner, not chosen: B (no default written for
  such fields at `minimal`); C (the run record states the detail level,
  and a reader must not apply a default to a kind `minimal` drops).
  Not built. This session's reading, not ruled: the same holds for the
  comment form, whose line holds what `minimal` keeps (R-2s), so once
  built it also closes the comment-form half of the problem (Open, 7).

## 5. What absence means

With defaults in play, "no entry" no longer means "unknown": a reader
must do step 2 before concluding the SBOM says nothing. Ruled: "an
entry that is not written is a claim only where the default is stated"
(RR-5, [flip-rulings.md](wiring-step-2/flip-rulings.md#rulings-as-recorded)).
A default describes a value that exists and has no entry; it never
says that a value exists (the measured page).

## 6. Defaults ruled so far

| Field key | `applies_to` | Facets | Ruled | Built |
| --- | --- | --- | --- | --- |
| `verified_using` | `file`, `model` | `sbom-tool`, `derived`, `content-hash`, `measured` | RR-8, O-13, O-16 | yes, PR 694 (`_run_record.py`, `hash_default`) |
| `package_url` (name proposed) | not ruled: step 5 proposes `package`; step 3 has 27 model elements whose package URL is composed | `sbom-tool`, `synthesized`, `identifier-composition` (proposed), `inferred` | measured page, 2026-12-08 | no |
| `primary_purpose` | not ruled (a package's) | `sbom-tool`, `synthesized`, `type-default` (proposed), `inferred` | the same | no |
| `file_kind` (name proposed) | not ruled (a file's) | `sbom-tool`, `synthesized`, `element-kind` (proposed), `inferred` | the same | no |
| `download_url` | `dataset` | `sbom-tool`, `synthesized`, `identifier-composition` (proposed), `inferred` | Q11 A, 2026-12-09 | no (PR 6.2) |
| `extra_data.hf.url` (name proposed) | `model` | `sbom-tool`, `synthesized`, `identifier-composition` (ruled 2026-12-09, "Step 6 Q-a A"), `inferred` | Q11 A and Q-a A, 2026-12-09: one default in the run record, not an entry on each element | no: today's `extra_data` table entry stays until the default replaces it (a follow-up pull request, with the checks P5 to P8) |

Sources: [flip-rulings.md](wiring-step-2/flip-rulings.md) (RR-8, the
O rulings), the measured page, `wiring-step-3/fields-without-entry.md`,
`wiring-step-5/claims.md`, `wiring-step-6/claims.md`.

## 7. Later, not planned

The owner noted that a user may be able to adjust defaults later; no
design exists.

## Worked example

Drawn by hand for step 6 (not built). One run record, scope
`{"namespace": "<N>"}`, with the default `download_url`
(`applies_to` `["dataset"]`). Four elements:

| Element | Own entry for `download_url` | Answer |
| --- | --- | --- |
| dataset `<N>#d1`, named by a bare Hub id | none | step 2: the default (`sbom-tool`, `synthesized`, `identifier-composition`, `inferred`) |
| dataset `<N>#d2`, page URL stated in the card | `Source: README.md \| Kind: card \| Location: #/datasets/1 \| Asserter: originator \| Basis: declared` | step 1: its own entry; the default is not consulted (kept at `minimal` too, by the ruling above) |
| model `<N>#m`, a download location (not composed: read), no entry | none | step 3: `model` is not in `applies_to`; the SBOM does not say |
| dataset `<M>#d3` from another fragment, outside the record's scope, no entry | none | step 3: no default reaches it |

## Open

Not built, or where the code and the rulings part; none is ruled but
item 6.

1. No reader in Pitloom resolves a field through a default: the code
   writes both layers, and only the merge reads a record, to find the
   elements it reaches. The lookup is a rule for consumers and for the
   user page.
2. `_reach` takes the union of a record's `applies_to` words
   (`default_kinds`), not the words of the default in question; with
   one default today the two agree. A second default of other kinds
   needs the check per default, as step 2 states it.
3. `add_run_record` names, by namespace or by id, only elements of the
   hash default's kinds (`HASH_DEFAULT_APPLIES_TO`); a `dataset`
   default needs the kinds of every default. As built, a `dataset`
   default would reach nothing in a document with datasets but no file
   or model (its scope is `{}`).
4. The merge's check knows a default for `verified_using` only
   (`_run_record_check.py`, `DEFAULT_FIELDS`). A default of another field
   is left out of the merged record, the rest of the record kept (ruled,
   owner, 2026-12-25; [wiring-step-9/deferred.md](wiring-step-9/deferred.md),
   P7).
5. The check validates `applies_to` against the closed list, not the
   words ruled for each field (`_run_record_check.py`, `_default_valid`):
   a fragment's hash default naming `package` or `dataset` is adopted,
   against O-13 and section 4.
6. Two records reaching one element with different defaults for one
   field: the records Pitloom writes all carry the same hash default,
   but a fragment record with another valid `verified_using` default
   (other `applies_to` words, item 5) is adopted, and a fold can join
   it to an element another record reaches (`_run_record_merge.py`,
   `RunReach.fold`). So it can happen in a merge today. Ruled (owner,
   2026-12-09;
   [wiring-step-8/questions.md](wiring-step-8/questions.md), Q6): an
   element lies in at most one run-record scope; in two scopes that
   differ it leaves both, and its entries are written out on the
   element, with an `INFO:` line. Built (8.5,
   [as built](wiring-step-8/one-run-record-scope-as-built.md)).
7. The comment form: the run record is only an Annotation, and the
   comment line holds what `minimal` keeps at every level (R-2s), so a
   read value's own entry can be missing from the line at `full` too,
   and a reader of the line alone sees no default. See the ruling at
   `minimal` (section 4) and this session's reading of it.
8. A fold that changes a field other than the hash leaves the element
   in scope (`_run_record_merge.py`, `RunReach.fold` compares hashes
   only); RR-3's write-out covers `verified_using` only.
9. Several values in one field (several hashes): RR-8 speaks per hash;
   whether step 1 is per field or per value for other fields is not
   ruled. Likewise whether a whole-table `extra_data` entry counts as
   an entry of its part `extra_data.hf.url`.
