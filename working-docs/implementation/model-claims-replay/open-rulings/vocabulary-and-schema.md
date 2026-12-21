---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: vocabulary and schema

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

13 points, R-66 to R-78. Quick confirmations of built defaults come first.

### R-66 file-extension for a format told by a suffix

Does a format told by its suffix reuse the technique `file-extension`, against
mapping c3's reading of its definition?

- Built: Yes (decision 5): a model format is a content type in the sense the
  technique means; class and basis are the same.
- Alternative: A new provisional word (`model-file-suffix`).
- Effect on output: The technique word on those claims.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)

Ruling:

### R-67 A marker file as format-signature

Is a marker file (`Manifest.json`, `saved_model.pb`) a `format-signature` with
`Location` the marker?

- Built: Yes (decision 7).
- Alternative: A new technique `marker-file`.
- Effect on output: The technique word of directory formats.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)

Ruling:

### R-68 conventional-file-name technique

Is `conventional-file-name` the final name of the technique for a format told by
the exact name its convention gives the file (Flax, `rust_model.ot`)? It is
still in `PROVISIONAL` (`core/claim/_vocab.py`).

- Built: A new provisional technique (decision 6).
- Alternative: `file-extension` with a `Note` naming the rule (hides that the
  suffix alone would not decide).
- Effect on output: The word on 6 claims in the sweep; its registry row and
  generated term page.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)

Ruling:

### R-69 The outcome word inconclusive

Is `inconclusive` final under its name? The kit writes it; it is in
`PROVISIONAL`.

- Built: Provisional.
- Suggested alternative: Another name or a pair of words.
- Effect on output: The outcome word in the SBOM, the schemas and the user
  tables.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-70 The reason no-weight-signals

Is `no-weight-signals` (outcome `inconclusive`) final? Ruled in use 2026-12-21;
still provisional in the code.

- Built: Provisional.
- Suggested alternative: Another name.
- Effect on output: One reason word.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-71 Provisional reasons with no model writer

Which of `tool-missing` (no writer: a missing kit stops the command),
`reader-not-run`, `outside-project` (no writer on a model) and `access-denied`
(the Hub route) are final, renamed or dropped?

- Built: All four provisional (`_vocab_outcome.py`).
- Suggested alternative: Drop `tool-missing` and `outside-project` until a
  writer exists.
- Effect on output: Registry, schemas and term pages.
- Source: [slice 8
  points](../slice-8-owner-points.md#awaiting-the-owner-and-the-points-ruled)

Ruling:

### R-72 Weights kept outside the model file

Does a weights file kept outside the model file read need a `reference` cause
word, `weights-undecoded` not covering it?

- Built: No word; no reader of the plan needs it yet.
- Alternative: A new `reference` reason.
- Effect on output: A reason word, when a reader needs it.
- Source: [README](../README.md#open-for-the-owner)

Ruling:

### R-73 format-unsupported rows in the user docs

Should the `format-unsupported` rows of `docs/metadata-provenance.md` (at its
size limit) and `metadata-provenance-source-outcomes.md` gain `partial` now, or
with the first writer?

- Built: They say `failed` only; the model page says `partial`.
- Suggested alternative: Add `partial` now (needs a split of the first page).
- Effect on output: User docs only.
- Source: [README](../README.md#open-for-the-owner)

Ruling:

### R-74 Closed lists in a published schema (Q19)

How should the published schemas treat a word or setting added after
publication, against Q5 (an older reader skips it with one INFO)?

- Built: Each vocabulary is an `enum`, and `run/1`'s setting map is closed, so a
  schema published once refuses a later word (measured:
  `identifier-composition`).
- Alternative: A: regenerate and republish the schemas with each word, readers
  use the newest; B: open the lists (a `pattern`), closed lists in the term
  pages only; C: a new word is a new version (reverses Q5, C).
- Effect on output: The schema files and the 0.26.0 release step 9.6.
- Source: [step 9,
  Q19](../../../design/provenance-taxonomy/wiring-step-9/questions-12-to-18.md#q19-closed-lists-in-a-published-schema-against-q5),
  [mapping, ruled on main, not built](../mapping.md#ruled-on-main-not-built)

Ruling:

### R-75 Reason-Class written beside the reason

When is the class (`Reason-Class`, JSON `reason_class`) written beside the
reason? Ruled; not written today: no printer or reader has either key.

- Built: Not written; `reason_class()` is a lookup for tests.
- Suggested alternative: Write it in the claim string and the record.
- Effect on output: A new key on source outcomes.
- Source: [mapping, ruled on main, not
  built](../mapping.md#ruled-on-main-not-built)

Ruling:

### R-76 The class name unable

Rename the class `not-able` to `unable` (Q17, ruled), which belongs to step 9's
pull request?

- Built: The code spells `not-able` (`_reasons.py`).
- Suggested alternative: Rename now.
- Effect on output: A word in the schemas, term pages and user tables.
- Source: [mapping, ruled on main, not
  built](../mapping.md#ruled-on-main-not-built)

Ruling:

### R-77 conflict/2

Write `conflict/2` records? The constant and JSON form exist in `core/claim`;
every conflict Annotation is `conflict/1`.

- Built: `conflict/1`, through `core/field_conflict.py`.
- Suggested alternative: Switch the writer to `conflict/2`.
- Effect on output: Every conflict Annotation's schema string.
- Source: [mapping, ruled on main, not
  built](../mapping.md#ruled-on-main-not-built)

Ruling:

### R-78 A claim on a Relationship

Should a claim sit on a Relationship element (a base model's relation, a
dataset's role) instead of on an element under a field key?

- Built: No: the claim sits on the model's or dataset's package under a field
  key; no Relationship carries a claim in the claim form. Wiring step 5, Q1,
  option B (on the relationship element) was not chosen.
- Alternative: A claim on each relationship: it says which base each source's
  relation is of; a fragment merge cannot amend an edge's claim yet.
- Effect on output: Annotations on Relationship elements; the model's field
  claims.
- Source: [relationships](../relationships.md), [derivation mapping
  5](../derivation-mapping.md#5-a-hub-tag-naming-no-stated-base-question-4)

Ruling:
