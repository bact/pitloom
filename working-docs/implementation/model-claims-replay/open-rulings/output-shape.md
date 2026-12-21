---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: output shape

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

8 points, R-82 to R-89. Quick confirmations of built defaults come first.

### R-82 Fold in every builder (#777 a)

Does the relationship fold run in every builder (`finish_built_document`:
project, model, deployed, enrichment fragment), not only at a merge?

- Built: Yes.
- Suggested alternative: Fold at a merge only.
- Effect on output: A document with a restated edge: one edge or two.
- Source:
  [fragment-relationship-amend](../../fragment-relationship-amend.md#awaiting-the-owner)

Ruling:

### R-83 Conflicting completeness or time (#777 b)

Does a conflicting `completeness` or time keep both edges, with a coded INFO?

- Built: Yes.
- Suggested alternative: Fold them, one value winning.
- Effect on output: Two edges and an INFO against one edge.
- Source:
  [fragment-relationship-amend](../../fragment-relationship-amend.md#awaiting-the-owner)

Ruling:

### R-84 A restatement under the base's own spdxId (#777 c)

Does a restatement under the base's own `spdxId` not amend completeness or times
(one element; a conflict is a `fragment-conflict` WARNING)?

- Built: Yes.
- Suggested alternative: Amend, as for a different id.
- Effect on output: Completeness and times of that element.
- Source:
  [fragment-relationship-amend](../../fragment-relationship-amend.md#awaiting-the-owner)

Ruling:

### R-85 SPDX home of the format

Are the format and its version two lines of `ai_AIPackage.comment` (FG-39)?

- Built: Yes (decision 1): SPDX 3.0.1 has no format property on `ai_AIPackage`.
- Alternative: A `property.*` entry in the artifact-metadata annotation (not an
  SPDX field); `software_contentType` (file only, a media type); `standardName`
  (another meaning).
- Effect on output: Package comment text and where a consumer finds the format.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)

Ruling:

### R-86 contains for a config file

Is a config file related by `contains` like the other eight companion files
(FG-34), though SPDX 3.0.1 `hasMetadata` fits `config.json`?

- Built: Yes: one relationship type for all nine.
- Alternative: `hasMetadata` for the config.
- Effect on output: One relationship type.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-87 Operators and signatures as properties

Are a TensorFlow Lite model's operators and signatures written as properties
(FG-37)?

- Built: Yes (decision 9).
- Alternative: Leave them out until SPDX has a property.
- Effect on output: Properties of `ai_AIPackage`.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)

Ruling:

### R-88 Properties visible in an annotation only

Should the properties read from companion files (`model_family`,
`tokenizer_class`, vocabulary size) be visible in an annotation only? Stated
config hyperparameters already reach `ai_hyperparameter`.

- Built: Yes.
- Alternative: `ai_hyperparameter` keys, as the old stack, visible on the
  element and to a G7 reader.
- Effect on output: Package fields.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-89 A model's own type against the folder's

When the model file and the folder both state a type, is `ai_typeOfModel` the
file's and `model_family` still the folder's, nothing recording the
disagreement?

- Built: Yes: each with its claim.
- Alternative: A conflict record on the model, or no `model_family` when the
  file states a type.
- Effect on output: A conflict Annotation, or one property fewer.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:
