---
Created: 2026-12-21
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings

See also: [README.md](README.md) (the decision log of the model-claims replay) and
[../../design/roadmap.md](../../design/roadmap.md) (the model-provenance item).

One pass for the owner: every model-provenance decision still awaiting a
ruling, collected from the slice pages, the derivation mapping, the
relationship-amend page, the roadmap and the provenance taxonomy. Each point has
an id (R-01 to R-89), the question, what is built today, the main alternative,
its effect on the output, a link to the source section and a blank `Ruling:`
line. Fill the line, then the source section and the code follow. The source
sections carry only a pointer to the id.

Within each group the quick yes/no confirmations of a built default come first.
An alternative is marked *Suggested* where the source states none.

## Groups

| Group | Points | Ids |
| --- | --- | --- |
| [Identity of base models](open-rulings/identity-of-base-models.md) | 7 | R-01 to R-07 |
| [Lineage and datasets](open-rulings/lineage-and-datasets.md) | 14 | R-08 to R-21 |
| [Formats and readers](open-rulings/formats-and-readers.md) | 15 | R-22 to R-36 |
| [Formats and readers: files beside a model](open-rulings/formats-and-readers-companion-files.md) | 18 | R-37 to R-54 |
| [Kit](open-rulings/kit.md) | 16 | R-55 to R-70 |
| [Vocabulary and schema](open-rulings/vocabulary-and-schema.md) | 11 | R-71 to R-81 |
| [Output shape](open-rulings/output-shape.md) | 8 | R-82 to R-89 |
| Total | 89 | |
| [Answer sheet](open-rulings/answer-sheet.md): one pass over the open points | 1 open | (a), (b) and (c) ruled but R-34 |

R-01 to R-07 are ruled (2026-12-21, in the group file), R-71 to R-76 are ruled as
recommended (2026-12-23), R-78 is ruled B, and R-81 is ruled (2026-12-24): in
step 8.

## How to read the recommendations

Each entry of the group files carries a `Recommended:` line above its blank
`Ruling:` line: the option, the reason (the principle of `AGENTS.md`, the
ruling or the code that decides it, as `file:line` below `src/pitloom/`) and a
confidence. It is a reviewer's advice, made from the source section and the
code at `main` (8f66113c); the ruling is the owner's. R-08 to R-89 were
re-checked on 2026-12-22 against `main` at 5b98faa3 (after #792, #795, #796
and #797): a changed line ends with `(re-checked 2026-12-22: ...)`, and each
group file says at its top what was probed.

- **keep**: the built default (for a point not built, R-15 to R-21, what the
  design note proposes or assumes; for a name, final under that name; for
  R-79 to R-81, the default "with step 9").
- **alternative**: the entry's alternative.
- **third**: an option the entry does not state, named in the line.
- Confidence: **high** where a ruling, a principle or the code decides it;
  **medium** where it is the better of two defensible options; **low** where
  the point turns on a number or a design not yet made, or is a close call.
- R-02, R-04 and R-06 are built by #792 as these lines recommend; their
  "Built" line now states that behaviour, so each reads "keep as built" and
  asks only for a confirmation (its "Alternative" is the revert).
- R-51 and R-57 were found settled by a later ruling and the code; their
  entries are corrected and their line asks only for a confirmation.
- R-47 changed on the re-check, from keep (high) to the alternative (medium):
  the owner's ruling of 2026-12-21 that an empty or blank text is absent
  (#795) reaches a blank hyperparameter string. R-76 is sharpened
  (`outside-project` dropped, not left provisional), and the reasons of R-21,
  R-23, R-71 and R-77 no longer rest on closed lists (R-78, ruled B).

## Summary of the recommendations

### Identity of base models

All seven are ruled (2026-12-21); the table keeps the recommendations as made.

| Id | Point | Recommendation | Confidence |
| --- | --- | --- | --- |
| R-01 | None and Meta beside v1 and None | keep | medium |
| R-02 | Organisation case against gguf-py | keep (#792) | high |
| R-03 | A card's local path and its GGUF entry | keep | medium |
| R-04 | One-part display name in another case | keep (#792) | medium |
| R-05 | Two code query values | alternative | medium |
| R-06 | Non-text base model items in a Hub card | keep (#792) | medium |
| R-07 | Hand-written display entries | third | medium |

### Lineage and datasets

| Id | Point | Recommendation | Confidence |
| --- | --- | --- | --- |
| R-08 | Card relation recorded on no edge; ruled, 2026-12-23 | keep | high |
| R-09 | A card stating no base model; ruled, 2026-12-23 | keep | high |
| R-10 | Two Hub relation tags for one base; ruled, 2026-12-23 | keep | high |
| R-11 | Unknown card relation word; ruled, 2026-12-23 | third | medium |
| R-12 | Fragment amends the relation edge; ruled, 2026-12-23 | alternative | high |
| R-13 | A library caller's base model text; ruled, 2026-12-23 | alternative | medium |
| R-14 | Online Hub rename lookup; ruled, 2026-12-24 | keep | medium |
| R-15 | Lineage fetch: name and config; ruled, 2026-12-24 | keep | medium |
| R-16 | Lineage fetch: who downloads; ruled, 2026-12-24 | keep | high |
| R-17 | Lineage fetch: where downloads go; ruled, 2026-12-24 | third | medium |
| R-18 | Lineage fetch: byte cap; ruled, 2026-12-23 | third | low |
| R-19 | Lineage fetch: base models per generation; ruled, 2026-12-23 | third | low |
| R-20 | Lineage fetch: depth and base model cards; ruled, 2026-12-23 | alternative | low |
| R-21 | Lineage fetch: reason for a depth refusal; ruled, 2026-12-24 | keep | medium |

### Formats and readers

| Id | Point | Recommendation | Confidence |
| --- | --- | --- | --- |
| R-22 | TensorFlow Lite weights bound; ruled, 2026-12-23 | keep | high |
| R-23 | TensorFlow Lite malformed files; ruled, 2026-12-23 | keep | high |
| R-24 | .tflite as a read suffix; ruled, 2026-12-23 | keep | high |
| R-25 | A folder of several serialisations; ruled, 2026-12-24 | keep | medium |
| R-26 | .mlmodel as a read suffix; ruled, 2026-12-23 | keep | high |
| R-27 | Core ML has no conventional name; ruled, 2026-12-24 | keep | medium |
| R-28 | Writing tool as format-implied; ruled, 2026-12-24 | keep | medium |
| R-29 | Member series with an ID registry; ruled, 2026-12-24 | alternative | medium |
| R-30 | Format as an AiModelFormat value; ruled, 2026-12-23 | keep | high |
| R-31 | A container seen by a name rule; ruled, 2026-12-23 | keep | high |
| R-32 | Keras v3 and the HDF5 generation; ruled, 2026-12-24 | keep | medium |
| R-33 | No claim for a caller-stated format; ruled, 2026-12-23 | alternative | medium |
| R-34 | Core ML bundles unread | keep | medium |
| R-35 | Type of model for a neural network; ruled, 2026-12-23 | keep | high |
| R-36 | Member file that could not be hashed; ruled, 2026-12-24 | keep | medium |

### Formats and readers: files beside a model

| Id | Point | Recommendation | Confidence |
| --- | --- | --- | --- |
| R-37 | Which tokenizer facts are kept; ruled, 2026-12-23 | third | medium |
| R-38 | A file over a limit is refused; ruled, 2026-12-23 | keep | high |
| R-39 | Which file a folder describes; ruled, 2026-12-24 | keep | medium |
| R-40 | A model whose own read gave nothing; ruled, 2026-12-23 | third | medium |
| R-41 | Container of a model named on its own; ruled, 2026-12-24 | keep | medium |
| R-42 | NaN and Infinity in a config; ruled, 2026-12-24 | keep | medium |
| R-43 | Config files not in UTF-8; ruled, 2026-12-23 | keep | low |
| R-44 | An unexpected exception in a companion read; ruled, 2026-12-23 | keep | high |
| R-45 | loom enrich reads none of the files; ruled, 2026-12-23 | keep | high |
| R-46 | Entries share the model's per-field limits; ruled, 2026-12-24 | keep | medium |
| R-47 | A blank hyperparameter string; ruled, 2026-12-23 | alternative | medium |
| R-48 | Wheel and sdist members; ruled, 2026-12-24 | keep | medium |
| R-49 | A link out of a clone; ruled, 2026-12-24 | keep | medium |
| R-50 | A Git LFS pointer in a file's place; ruled, 2026-12-24 | keep | medium |
| R-51 | A link under a companion file's name; ruled, 2026-12-23 | keep | high |
| R-52 | Vocabulary count without a parse; ruled, 2026-12-24 | keep | medium |
| R-53 | tokenizer.json limits; ruled, 2026-12-24 | keep | medium |
| R-54 | Companion file over the reader limit; ruled, 2026-12-24 | alternative | medium |

### Kit

| Id | Point | Recommendation | Confidence |
| --- | --- | --- | --- |
| R-55 | Kit unsupported code name; ruled, 2026-12-23 | keep | high |
| R-56 | A model the kit is not run on; ruled, 2026-12-24 | keep | medium |
| R-57 | The conflict record's role; ruled, 2026-12-23 | keep | high |
| R-58 | The enrich fragment carries no claims; ruled, 2026-12-24 | keep | medium |
| R-59 | Where the scan has no effect; ruled, 2026-12-23 | keep | high |
| R-60 | provenance-scan-unsafe code; ruled, 2026-12-24 | keep | medium |
| R-61 | A folder path ending in white space; ruled, 2026-12-23 | keep | high |
| R-62 | transformers_weights other than the file; ruled, 2026-12-24 | keep | medium |
| R-63 | A model Pitloom could not read is still scanned; ruled, 2026-12-24 | keep | medium |
| R-64 | configuration_files in config.json; ruled, 2026-12-24 | keep | medium |
| R-65 | adapter_config.json in the folder; ruled, 2026-12-24 | keep | medium |
| R-66 | Skill discovery of the kit; ruled, 2026-12-24 | alternative | medium |
| R-67 | compare is Method matched with no technique; ruled, 2026-12-23 | keep | high |
| R-68 | A Not Matched compare; ruled, 2026-12-24 | keep | medium |
| R-69 | A scan of a folder; ruled, 2026-12-23 | keep | high |
| R-70 | Caps of the report; ruled, 2026-12-23 | third | low |

### Vocabulary and schema

| Id | Point | Recommendation | Confidence |
| --- | --- | --- | --- |
| R-71 | file-extension for a format told by a suffix; ruled as recommended, 2026-12-23 | keep | medium |
| R-72 | A marker file as format-signature; ruled as recommended, 2026-12-23 | keep | medium |
| R-73 | conventional-file-name technique; ruled as recommended, 2026-12-23 | keep | medium |
| R-74 | The outcome word inconclusive; ruled as recommended, 2026-12-23 | keep | high |
| R-75 | The reason no-weight-signals; ruled as recommended, 2026-12-23 | keep | high |
| R-76 | Provisional reasons with no model writer; ruled as recommended, 2026-12-23 | third | medium |
| R-77 | Weights kept outside the model file; ruled, 2026-12-23 | keep | high |
| R-78 | Closed lists in a published schema (Q19); ruled B, 2026-12-21 | alternative | medium |
| R-79 | Reason-Class written beside the reason; ruled, 2026-12-24 | keep | medium |
| R-80 | The class name unable; ruled, 2026-12-23 | keep | high |
| R-81 | conflict/2; ruled, 2026-12-24: in step 8 | keep | medium |

### Output shape

| Id | Point | Recommendation | Confidence |
| --- | --- | --- | --- |
| R-82 | Fold in every builder (#777 a); ruled, 2026-12-23 | keep | high |
| R-83 | Conflicting completeness or time (#777 b); ruled, 2026-12-23 | keep | high |
| R-84 | A restatement under the base's own spdxId (#777 c); ruled, 2026-12-24 | keep | medium |
| R-85 | SPDX home of the format; ruled, 2026-12-24 | keep | medium |
| R-86 | contains for a config file; ruled, 2026-12-23 | keep | low |
| R-87 | Operators and signatures as properties; ruled, 2026-12-23 | keep | high |
| R-88 | Properties visible in an annotation only; ruled, 2026-12-23 | keep | high |
| R-89 | A model's own type against the folder's; ruled, 2026-12-24 | keep | medium |

### Counts

| Group | keep | alternative | third |
| --- | --- | --- | --- |
| Identity of base models | 5 | 1 | 1 |
| Lineage and datasets | 7 | 3 | 4 |
| Formats and readers | 13 | 2 | 0 |
| Formats and readers: files beside a model | 14 | 2 | 2 |
| Kit | 14 | 1 | 1 |
| Vocabulary and schema | 9 | 1 | 1 |
| Output shape | 8 | 0 | 0 |
| Total | 70 | 10 | 9 |

## Recommended against the built default

The points to read first: the line recommends something other than what is
built.

- R-05 (alternative): `code` and `model_key` are no part of a base model's
  identity.
- R-07 (third): keep the locator on both releases and say the sort-order join;
  the name spelt as an id stays.
- R-11 (third): keep an unknown card relation word as stated (`derivation:
  <word>`), or at least say it. Built (#820).
- R-12 (alternative): the fragment restates the edge and the merge amends it;
  the `fragment-relation` variant goes. Built (#820).
- R-13 (alternative): a library caller's base-model text is an `sbom-author`
  claim, with the conflict record. Built (#820).
- R-29 (alternative): look a member file up in the ID registry before minting
  `File-member-N`.
- R-33 (alternative): a caller-stated format gets a `declared` claim, asserter
  `sbom-author` (follows R-13). Built (#820).
- R-37 (third): add the stated maximum length, which the Hub route already
  writes.
- R-40 (third): a gated model and one whose library is missing take the folder's
  facts.
- R-47 (alternative, changed 2026-12-22): a blank hyperparameter string is
  absent, on both routes (#795: an empty or blank text is absent).
- R-54 (alternative): a line of the `reader-model-limit` variant for a file
  beside a model, so code and reason agree.
- R-66 (alternative): make the kit discoverable from the skill's description
  (trim or split).
- R-70 (third): write `pipeline_score` on the claim of the technique its tier
  says.
- R-76 (third): `tool-missing`, `reader-not-run` and `access-denied` final;
  `outside-project` dropped until a writer exists.
- R-78 (alternative): option B: open the lists in the schemas, closed lists in
  the term pages. Ruled B (owner, 2026-12-21).

Not built, so no default to go against, but an option is named: R-17 (downloads
go to the user's Hugging Face cache), R-18 (a byte cap per model, a setting of
its own, counted on bytes received), R-19 (depth 0 and 1 only for now), R-20
(the depth also governs a base model's card, when that is built).

Low confidence: R-18, R-19, R-20, R-43, R-70, R-86.

## Settled since

Points the sources still listed as open and the code or a later ruling has
settled; they are not in the groups.

- Slice 5 follow-up J-M4 (a local card's `base_model_relation` is not read): read
  since #776 (`CARD_BASE_MODEL_RELATION_POINTER` in `core/base_models.py`;
  [derivation-mapping.md](derivation-mapping.md#3a-a-card-relation-with-no-card-base-owner-ruling-2026-12-21-option-c)).
- Slice 5 follow-up `hf.base_model` keeps the first base only: it holds the card's
  whole list at `#/base_model` ([derivation-mapping.md](derivation-mapping.md#4-relation-provenance-section-9-question-2-ruled-2026-12-21)).
- README: where a `relation-implied` role and several base models sit: ruled,
  default kept (questions 4, 5 and 9 of [slice-6.md](slice-6.md#ruled-by-the-owner)).
- README: a word for a format recognised by a file's name: format-fact built
  `conventional-file-name` (`core/model_format_entry.py`); its name was ruled
  final on 2026-12-23 (R-73).
- Slice 3: `no-reader` and `same-folder-grouping` final: ruled 2026-12-17.
- Slice 10, item 2 (one blob, two element counts): ruled 2026-12-21.
- FG-34 to FG-45 renumbering (slice 8 point 15, slice 9 item 6, slice 10 item 7,
  format-fact item 8, the FG-36 and FG-44 notes of `sbom-format-gaps-ai-models.md`):
  numbers are fixed (FG-36 to FG-45 published); the stale lines are removed.
- Claim on a Relationship: ruled not taken ([derivation-mapping.md](derivation-mapping.md#4-relation-provenance-section-9-question-2-ruled-2026-12-21),
  section 4, 2026-12-21; dependency Q1 option A, 2026-12-09).
- The `format-unsupported` rows in the user docs: `metadata-provenance-source-outcomes.md`
  and `metadata-provenance-reasons.md` (line 27, and line 66) already say `partial`.
- The README link to `slice-6.md#awaiting-the-owner` pointed at no heading; it
  now points at `#ruled-by-the-owner`.

## Deferred follow-ups (ruled)

- `--provenance-report` (slice 8 point 7): not built, ruled 2026-12-21; first study the kit's report format spec (`design/roadmap.md`).
- `config_inconsistent` as a conflict record (slice 8 point 9, FG-42): a `WARNING:` for now, ruled 2026-12-21; revisit once Pitloom records its own claim of the same field.

## Not collected

- Points already marked ruled or built in their sources: slice 8 points 2, 4, 7 to
  12, 18, 19, 22 and 25; slice 3 and slice 6 and slice 7 rulings.
- Refactors and housekeeping that need no owner ruling stay in
  [slice-5-follow-ups.md](slice-5-follow-ups.md): the relation stores, typed key
  sets, the dot-segment rule, the rename of `base_model_display.py`, W03, A09, the
  repeated `card-malformed` line, the quadratic fold; and the cap-guard scoping and
  the double `config.json` open of slice 4.
- Slice 6 and 7 "known minor points" (wording of three messages, provenance form of
  a local card's dataset names, claim `Source` in a project).
- The licence points of wiring steps 7 and 8 (their words are final: owner,
  2026-12-23).
- Questions of the SPDX proposal pages (`model-derivation-relationship-types.md`),
  which are for the SPDX community.
- A later SPDX version's column in `DERIVATION_EDGES`: waits for an accepted type.

## Not re-verified against the code

The hand-written display entries (slice 5 follow-ups) and the
companion-file points of slice 4 are listed as the source states them,
with no check of the code at `main`. J-M1 and J-M6 were checked in review.
Checked since against the code, with the recommendations: R-50, R-51 and R-54
of slice 4 (R-51 and R-54 corrected), R-57 and R-76 (corrected).

Re-check of 2026-12-22 (R-08 to R-89, `main` at 5b98faa3): every `file:line`
reference was read at HEAD (two fixed: R-11, R-76). Probed with `loom model`:
R-08, R-09, R-11, R-42, R-43, R-47 and R-54. For the rest the files the entry
names are unchanged since 8f66113c (`git diff --stat`), so the Built line
stands as checked then; R-15 to R-21 are not built. Not verified: anything
on the unmerged masking branch `base-model-rulings-r03-r05-r07`.
