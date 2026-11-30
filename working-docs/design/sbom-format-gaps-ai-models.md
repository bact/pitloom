---
Created: 2026-11-29
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# SBOM format gaps: AI models and datasets (FG-18 to FG-27)

See also: [sbom-format-gaps.md](sbom-format-gaps.md) (the ledger: rules,
entry template and the index of every entry).

## Entries (continued)

### FG-18 No relationship marks a file as a model's tokenizer

- Format and version: SPDX 3.0.1, AI and Software profiles
- Element or property: `Relationship` (`contains`, `hasAssociatedFile`
  ...) from an `ai_AIPackage` to a `software_File`; `ai_hyperparameter`
  for the facts
- Fact to record: that `tokenizer.json`, `tokenizer_config.json`,
  `vocab.json`, `merges.txt`, `spiece.model`, `special_tokens_map.json` or
  `added_tokens.json` is the tokenizer of the model, with its digest; and
  the tokenizer's class, algorithm (`BPE`, `WordPiece`, `Unigram`),
  pre-tokenizer, maximum length, vocabulary, merge, added-token and
  special-token counts, and special tokens
- Pitloom today: a `contains` relationship from the model package to each
  tokenizer file's `software_File` (a measured SHA-256 and SHA-512), with the
  comment `Tokenizer files of the model`; each fact an `ai_hyperparameter`
  entry under a `tokenizer.` key prefix (`tokenizer.class`,
  `tokenizer.vocab_size`, ...). The precise record keeps more than is written
- Why imprecise: no relationship or property says "tokenizer"; `contains`
  only says the package holds the file, and a hyperparameter is a training
  setting, not a tokenizer property
- Proposal: a tokenizer relationship or a role for an associated file, and
  a typed tokenizer description (class, algorithm, vocabulary size), to SPDX
  3.1 [maintainer to add link and wording]
- Evidence: `tests/assemble/test_ai_tokenizer.py`,
  `tests/extract/test_tokenizer_facts.py`
- Status: noted
- Date: 2026-11-28

### FG-19 A base model's derivation kind has no property

- Format and version: SPDX 3.0.1, Core and AI profiles (also the 3.1
  development model)
- Element or property: `Relationship` `descendantOf` from an `ai_AIPackage`
  to its base model's `ai_AIPackage`; nearest is the relationship's
  `comment`
- Fact to record: how a model was derived from each base model, as a source
  states it (Hugging Face `base_model_relation` or a `base_model:<kind>:`
  tag: `finetune`, `quantized`, `merge`, `adapter`); and the model a GGUF
  file was converted from (`general.source.url`, `.repo_url`), which states
  no derivation at all
- Pitloom today: one `descendantOf` per base model with the comment
  `base_model_relation:<kind>` when a source states the kind, none when it
  does not; the converted-from model is an `altWebPage` external reference
  (`Source model page`, `Source model repository`) on the model package,
  never a relationship. The precise record keeps the kind per base model
- Why imprecise: `descendantOf` says only that the model derives from the
  other; no property or relationship type says fine-tuned, quantised,
  merged, adapted or converted. The 3.1 development model's `finetunedOn`
  ("the from Element has been finetuned on the to Element(s)", the `to` end
  untyped) could link a fine-tune to its base, but covers no other kind
- Proposal: a derivation-kind property on `descendantOf` (or relationship
  types for quantised, merged, adapter and converted-from), to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: `tests/assemble/test_ai_lineage.py`,
  `tests/extract/ai_model/test_gguf_lineage.py`
- Status: noted
- Date: 2026-11-28

### FG-20 A model family has no property

- Format and version: SPDX 3.0.1, AI profile (checked also against the 3.1
  development model, 2026-11-28: its `AIPackage` adds only
  `isoAutomationLevel`)
- Element or property: `ai_AIPackage`; nearest are `ai_hyperparameter` and
  `ai_typeOfModel`
- Fact to record: the model family as its source states it, with that
  source (GGUF `general.basename`, else a Hugging Face `config.json`
  `model_type`)
- Pitloom today: an `ai_hyperparameter` entry `model_family` (a stated
  `model_family` hyperparameter is kept instead); the provenance names the
  key read. `ai_typeOfModel` is not used for it (FG-2: that list already
  holds two meanings)
- Why imprecise: a hyperparameter is a training setting, not a family
- Proposal: a model-family property on `AIPackage`, to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: `tests/assemble/test_ai_lineage.py`
- Status: noted
- Date: 2026-11-28

### FG-21 `finetunedOn`, `pretrainedOn` and `validatedOn` are not in 3.0.1

- Format and version: SPDX 3.0.1, AI and Dataset profiles (the 3.1
  development model adds all three)
- Element or property: `Relationship` from an `ai_AIPackage` to a
  `dataset_DatasetPackage`; 3.0.1 has `trainedOn` and `testedOn` only
- Fact to record: the precise role of a dataset: fine-tuning, pre-training
  or validation data (a dataset a fine-tune's card names is its
  fine-tuning data, derived from the base model's kind `finetune`)
- Pitloom today: `finetunedOn` and `pretrainedOn` are written as
  `trainedOn` (both are training, so a reader keyed on `trainedOn` keeps the
  edge) with the comment `dataset_role:<role>`; `validatedOn` (neither
  training nor testing) as `other` with a comment naming the role. One
  role-to-type table per SPDX version
  (`assemble/spdx3/dataset.py: ROLE_TO_RELATIONSHIP_V3_0_1`), so 3.1 output
  switches the three roles on without touching extraction
- Why imprecise: the 3.0.1 vocabulary is too coarse; `trainedOn` cannot
  tell fine-tuning from pre-training
- Proposal: none needed for 3.1 (the types exist there); Pitloom adds a 3.1
  table when it writes 3.1
- Evidence: `tests/assemble/test_spdx3_dataset_relationships.py`,
  `tests/assemble/test_enrich_readme_lineage.py`
- Status: noted
- Date: 2026-11-28

### FG-22 No relationship type says two models share weights

- Format and version: SPDX 3.0.1, Core and AI profiles (also the 3.1
  development model)
- Element or property: `Relationship` between two `ai_AIPackage` elements;
  nearest are `descendantOf` and `other` with a `comment`
- Fact to record: a Model Provenance Kit finding that a model and another
  share weights (`weights_agree`, `Confirmed Match`), with its scores; the
  kit proves the shared weights, not which model came from which, and an
  `exact` match can be the same model
- Pitloom today: when the other model is a base model the model declares, a
  second `descendantOf` to it under the kit's `CreationInfo` (the declared
  direction, corroborated); otherwise a relationship `other` whose comment
  starts `shares-weights-with`, then the verification, decision, match
  kinds and scores in a fixed order, to a stub package for the other model.
  Never a `descendantOf` the kit did not corroborate. The precise record
  keeps every candidate, confirmed or not (`pitloom.core.provenance_finding`)
- Why imprecise: no relationship type states shared weights (a similarity
  without a direction); `other` with a comment is the nearest true mapping.
  The scores are confidence values, which no property holds either (FG-13)
- Proposal: a relationship type for shared weights (or a weight-similarity
  relationship with a score property), to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: `tests/assemble/test_ai_provenance_kit.py`,
  `tests/fixtures/provenance-kit/`
- Status: noted
- Date: 2026-11-28

### FG-23 A Model Provenance Kit report states no digest of the weights

- Format and version: mapping Model Provenance Kit 1.2.0 report (`compare`
  and `scan --json`) to SPDX 3.0.1; a gap in the report format, not in SPDX
- Element or property: the kit's `model_info.model_path`, `model_a` and
  `model_b`; SPDX `verifiedUsing` on the model package, which Pitloom fills
  from the model file it reads itself
- Fact to record: which bytes a kit finding is about: the digest of each
  weight file the kit examined, so a finding can be bound to the model
  package's own `verifiedUsing`
- Pitloom today: binds a report by its subject only (the model's Hugging
  Face id, or the directory of its file), records the report file's SHA-256
  in the provenance (`Value: sha256:<hex>`) and in the kit's annotation,
  and never writes the subject's path to the SBOM; the user docs say to
  keep the report beside the model it describes
- Why imprecise: the report names its subject by a typed path or id only;
  the same path can hold other weights by the time Pitloom reads it, and
  nothing in the report can show it
- Proposal: a digest of each weight file examined (and the reference
  model's full Hub id and revision) in the kit's JSON output, to the kit's
  maintainers (working-docs/design/model-provenance-kit.md section 7)
- Evidence: `tests/fixtures/provenance-kit/README.md` (the captured
  reports), `tests/enrich/provenance_kit/test_binding.py`
- Status: noted
- Date: 2026-11-28

### FG-24 No relationship marks a file as another serialisation of a model

- Format and version: SPDX 3.0.1, Core, Software and AI profiles (checked
  against the 3.1 development model's relationship types, 2026-11-29: none
  says it either)
- Element or property: `Relationship` `contains` from an `ai_AIPackage` to a
  `software_File`; the file's `comment`. `hasVariant` is used
  between two packages, for a model read twice (FG-26). Nearest unused:
  `software_contentType` (no registered media type for Flax, TensorFlow Lite,
  Core ML, OpenVINO IR or `rust_model.ot`)
- Fact to record: that a file beside the model file (`flax_model.msgpack`,
  `rust_model.ot`, an OpenVINO IR `.xml` and its `.bin`; a `.tflite` or
  `.mlmodel` in a `loom model` SBOM, which lists one model) is the
  same model in another serialisation, not read; its format; whether the
  format was measured (a magic) or declared by its name; and why it is the
  same model (same directory, a `config.json` that is a Hugging Face model
  config, formats met once there). Also its byte size (FG-9). A SavedModel's
  or Orbax step's own files in the read model file's own directory (ruling 2
  of model-sidecar-only-tier.md) are recorded the same way, each named by its
  path from that directory, the directory naming no package of its own
- Pitloom today: one `contains` from the model package to those files with the
  comment `Other serialisations of the model, not read`; each file's own
  `comment` names its format, that it was not read and how the format was
  recognised (`declared by its name` or `measured`); an OpenVINO `.bin` says
  which `.xml` it is the weights of. A `.tflite` or Core ML `.mlmodel`, formats
  Pitloom reads, is such a file only in a `loom model` SBOM (its `comment` says
  it is of a format Pitloom reads, not read there); a scan reads it as its own
  package (FG-26). The precise record keeps the format,
  evidence, basis, pair and grouping reason per file
  (`pitloom.core.model_companion.Serialisation`) and its size
- Why imprecise: `contains` says only that the package holds the file; no
  relationship type or property says "another encoding of the same model",
  names a file's model format, or states how sure that format is (FG-13)
- Proposal: a serialisation (or alternate-encoding) relationship, or a role on
  an associated file, with a model-format property, to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: `tests/extract/model_grouping/test_model_grouping_surfaces.py`,
  `tests/extract/model_grouping/test_model_grouping_rulings.py`
- Status: noted
- Date: 2026-11-29

### FG-25 No element says a directory is the model

- Format and version: SPDX 3.0.1, Core, Software and AI profiles
  (`software_FileKindType` has `directory` for a `software_File`, but nothing
  ties an `ai_AIPackage` to one as its content; the 3.1 development model not
  checked)
- Element or property: the `ai_AIPackage` of a Core ML `.mlpackage` or
  `.mlmodelc`, a TensorFlow SavedModel or an Orbax checkpoint step;
  `Relationship` `contains` to each `software_File` in it; `verifiedUsing`.
  Nearest unused: a `software_File` of kind `directory` (it would carry no
  digest either) and `software_packageVerificationCode` (SPDX 2's digest of a
  file set, kept in 3.0.1 as `PackageVerificationCode`, which would be a
  digest Pitloom would compute, not one any tool states)
- Fact to record: that the directory is the model (its format recognised by
  a marker file in it, measured or declared), each file in it with its
  digests and size, and for a directory that is another serialisation of a
  model beside it, which directory each such file belongs to
- Pitloom today: the package is named after the directory and has no
  `verifiedUsing` (no single file); one `contains` (comment `Files of the
  model directory`) to each file, named by its path from the directory's
  parent (`tiny.mlpackage/Manifest.json`); a file not measured (a dangling
  link) has no digest and its `comment` says why. Under another model, each
  file's `comment` names the directory (`File of tiny.mlpackage, another
  serialisation ...`). The precise record keeps the format, the directory and
  each file's reason (`pitloom.core.model_companion`)
- Why imprecise: `contains` says the package holds the files, not that they
  are the model's one directory; the package has no digest a consumer can
  check the directory against
- Proposal: a directory content identifier for a package (a digest of its
  file set, defined over sorted relative paths and file digests) to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: `tests/extract/model_directory/test_model_directory_surfaces.py`
- Status: noted
- Date: 2026-11-29

### FG-26 A `hasVariant` cannot say why or how sure

- Format and version: SPDX 3.0.1 Core (`Relationship`,
  `RelationshipType.hasVariant`)
- Element or property: `Relationship` `hasVariant` between two
  `ai_AIPackage` elements; its `comment`
- Fact to record: that two read model files are serialisations of one
  model, inferred (not measured, not declared by any source) from one
  directory, a Hugging Face model `config.json` there, formats met once and
  names alike (one stem, or both Hugging Face conventional weight file
  names); the basis and each file's format
- Pitloom today: one `hasVariant` from the primary's package per variant;
  the basis, the two formats and "Inferred, not measured" in the `comment`.
  The precise record is `pitloom.core.model_variant.VariantSet`
- Why imprecise: no property states a relationship's basis or evidence
  level (FG-13), and `hasVariant` does not say "same model, other encoding"
  rather than any variant
- Proposal: an evidence/confidence property on `Relationship`, or a
  serialisation relationship type (with FG-24), to SPDX 3.1 [maintainer to
  add link and wording]
- Evidence: `tests/assemble/test_ai_variants.py`,
  `tests/extract/model_grouping/test_model_variants.py`
- Status: noted
- Date: 2026-11-29

### FG-27 No property records a model's state or training inputs

- Format and version: SPDX 3.0.1, AI profile (`ai_AIPackage`; the 3.1
  development model not checked)
- Element or property: none. Nearest: `ai_informationAboutApplication`
  (free text, read as intended use: FG-3), where Pitloom writes the inputs
  and outputs
- Fact to record: a Core ML model's state features (`ModelDescription.state`,
  `FunctionDescription.state`: a stateful model's KV cache or accumulator,
  each with its name, element type and shape) and the training inputs of an
  updatable model (`ModelDescription.trainingInput`), as the file states them
- Pitloom today: the properties `states` and `training_inputs` (JSON lists of
  features, the shape of an input), each with a `Field:` provenance, carried
  only in the source-metadata annotation; neither is written as an input, an
  output or the application text (`pitloom.extract.ai_model._coreml_fields`)
- Why imprecise: a state is neither an input nor an output of a prediction,
  and the training inputs describe how the model is updated on a device, not
  how it is applied; no property says either, so a consumer sees them only
  in the annotation
- Proposal: typed model I/O in the AI profile, with a role (input, output,
  state, training input), to SPDX 3.1 [maintainer to add link and wording]
- Evidence: `tests/extract/ai_model/test_coreml_weights.py`
- Status: noted
- Date: 2026-11-30
