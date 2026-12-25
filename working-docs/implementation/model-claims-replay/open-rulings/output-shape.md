---
Created: 2026-12-21
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: output shape

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

8 points, R-82 to R-89. Quick confirmations of built defaults come first.

Re-checked 2026-12-22 against `main` at 5b98faa3: `finish_built_document`
is still called by the project, model, fragment and deployed builders
(`assemble/spdx3/document.py:443`, `_document_model.py:310` and `:486`,
`_document_deployed.py:420`); no file of this group changed since 8f66113c.
No recommendation changes.

### R-82 Fold in every builder (#777 a)

Does the relationship fold run in every builder (`finish_built_document`:
project, model, deployed, enrichment fragment), not only at a merge?

- Built: Yes.
- Suggested alternative: Fold at a merge only.
- Effect on output: A document with a restated edge: one edge or two.
- Source:
  [fragment-relationship-amend](../../fragment-relationship-amend.md#awaiting-the-owner)
- Recommended: keep as built -- two routes that built one document disagreed
  before (the directory build folded, the library `build_doc()` did not); one
  shared finishing step is the identity rule every route shares. Confidence:
  high.

Ruling: keep as built, with care for the type `other`: two of them between the
same elements can be different others, so other metadata may have to be looked
at too (owner, 2026-12-23). Stricter (owner, 2026-12-25): two `other`
relationships "can't be say the same. because 'other' tells nothing": one only
when text, comment and everything are the same; two when a text or an
annotation differs, or neither says anything. Annotations that differ only in
where the fact came from do not count. What is compared:
[fragment-relationship-amend.md](../../fragment-relationship-amend.md).

### R-83 Conflicting completeness or time (#777 b)

Does a conflicting `completeness` or time keep both edges, with a coded INFO?

- Built: Yes.
- Suggested alternative: Fold them, one value winning.
- Effect on output: Two edges and an INFO against one edge.
- Source:
  [fragment-relationship-amend](../../fragment-relationship-amend.md#awaiting-the-owner)
- Recommended: keep as built -- `complete` against `incomplete` and two times
  are two statements; folding them drops one, and neither is the stronger. The
  `INFO:` says what was kept. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-84 A restatement under the base's own spdxId (#777 c)

Does a restatement under the base's own `spdxId` not amend completeness or times
(one element; a conflict is a `fragment-conflict` WARNING)?

- Built: Yes.
- Suggested alternative: Amend, as for a different id.
- Effect on output: Completeness and times of that element.
- Source:
  [fragment-relationship-amend](../../fragment-relationship-amend.md#awaiting-the-owner)
- Recommended: keep as built -- one `spdxId` is one element and cannot hold two
  values; the `WARNING:` says the conflict, and the docs and the skill tell a
  fragment to use an id of its own. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-85 SPDX home of the format

Are the format and its version two lines of `ai_AIPackage.comment` (FG-39)?

- Built: Yes (decision 1): SPDX 3.0.1 has no format property on `ai_AIPackage`.
- Alternative: A `property.*` entry in the artifact-metadata annotation (not an
  SPDX field); `software_contentType` (file only, a media type); `standardName`
  (another meaning).
- Effect on output: Package comment text and where a consumer finds the format.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)
- Recommended: keep as built -- the nearest true SPDX field plus the ledger
  (FG-39); the annotation's `format` already holds the value for a Pitloom
  reader, and the other fields mean something else. Confidence: medium.

Ruling: keep the comment lines, and write `contentType` on the model's file too when
the format has a registered media type (owner, 2026-12-24). On that day IANA
listed one of our formats: HDF5, `application/vnd.hdfgroup.hdf5`.

### R-86 contains for a config file

Is a config file related by `contains` like the other eight companion files
(FG-34), though SPDX 3.0.1 `hasMetadata` fits `config.json`?

- Built: Yes: one relationship type for all nine.
- Alternative: `hasMetadata` for the config.
- Effect on output: One relationship type.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- `contains` is true of all nine files and FG-34
  records the gap; `hasMetadata` for one of them needs a rule for which file is
  metadata (`generation_config.json`, `tokenizer_config.json`), and a second
  source adds a relationship, never retypes one. Confidence: low.

Ruling: both: `contains` for every file, and a `hasMetadata` relationship beside
it where a rule says that the file only describes the model. The rule names
`config.json` and `generation_config.json`; `tokenizer_config.json` describes the
tokenizer and has none (owner, 2026-12-23). Built (#809).

### R-87 Operators and signatures as properties

Are a TensorFlow Lite model's operators and signatures written as properties
(FG-37)?

- Built: Yes (decision 9).
- Alternative: Leave them out until SPDX has a property.
- Effect on output: Properties of `ai_AIPackage`.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)
- Recommended: keep as built -- a fact not recorded is lost even after formats
  improve; FG-37 records the gap. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-88 Properties visible in an annotation only

Should the properties read from companion files (`model_family`,
`tokenizer_class`, vocabulary size) be visible in an annotation only? Stated
config hyperparameters already reach `ai_hyperparameter`.

- Built: Yes.
- Alternative: `ai_hyperparameter` keys, as the old stack, visible on the
  element and to a G7 reader.
- Effect on output: Package fields.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- a model family, a tokenizer class and a
  vocabulary size are no hyperparameters; writing them as `ai_hyperparameter`
  maps untruly. Stated hyperparameters already reach the element. Confidence:
  high.

Ruling: keep as built; the hyperparameter slot is for real hyperparameters only
(owner, 2026-12-23).

### R-89 A model's own type against the folder's

When the model file and the folder both state a type, is `ai_typeOfModel` the
file's and `model_family` still the folder's, nothing recording the
disagreement?

- Built: Yes: each with its claim.
- Alternative: A conflict record on the model, or no `model_family` when the
  file states a type.
- Effect on output: A conflict Annotation, or one property fewer.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- the two are different fields from different
  vocabularies (a GGUF architecture word against a config's `model_type`), each
  with its claim, so nothing is lost; a record comparing them would manufacture
  conflicts. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24). A list of model families is studied in
[model-family-list.md](../../../design/model-family-list.md). The property
`model_family` is renamed to `loader_model_type` (owner, 2026-12-24).
