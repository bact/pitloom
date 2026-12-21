---
Created: 2026-12-21
Last-Modified: 2026-12-21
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
  `conventional-file-name` (`core/model_format_entry.py`); its name stays open as
  a point of the vocabulary group.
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
- Licence-only provisional words (`license-name`, `split`, `not-comparable`, the
  no-claim reasons) and the licence points of wiring steps 7 and 8.
- Questions of the SPDX proposal pages (`model-derivation-relationship-types.md`),
  which are for the SPDX community.
- A later SPDX version's column in `DERIVATION_EDGES`: waits for an accepted type.

## Not re-verified against the code

J-M1, J-M6 and the hand-written display entries (slice 5 follow-ups), the
companion-file points of slice 4, and the user-docs rows of `format-unsupported`:
each is listed as the source states it, with no check of the code at `main`.
