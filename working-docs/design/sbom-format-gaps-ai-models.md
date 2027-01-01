---
Created: 2026-12-16
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# SBOM format gaps: AI model files and directories

See also: [sbom-format-gaps.md](sbom-format-gaps.md) (the ledger, its
rules for an entry, and FG-1 to FG-20) and
[sbom-format-gaps-provenance.md](sbom-format-gaps-provenance.md) (FG-21 to
FG-31, FG-46 to FG-50).

The ledger's entries from FG-32 on, about the files and directories of an
AI model, kept here because the ledger's other pages are near their size
limit. The rules of an entry are the ledger's.

### FG-32 No relationship marks a file as another serialisation of a model

- Format and version: SPDX 3.0.1, Core, Software and AI profiles
- Element or property: `Relationship` `contains` from an `ai_AIPackage` to
  a `software_File`; the file's `comment`. Nearest unused:
  `contentType` (Core, on `software_File`; no registered media type for
  Flax, TensorFlow Lite, Core ML, OpenVINO IR or `rust_model.ot`);
  `hasVariant` (says "a variant", not "the same model in another
  encoding")
- Fact to record: that a file beside the model file (`flax_model.msgpack`,
  `64.tflite`, `rust_model.ot`, an OpenVINO IR `.xml` and its `.bin`) is
  the same model in another serialisation, not read; its format; for an
  OpenVINO `.bin`, which `.xml` it is the weights of. Also its byte size
  (FG-9). A SavedModel's or Orbax step's own files in the read model
  file's own directory are recorded the same way, each named by its path
  from that directory
- Pitloom today: one `contains` from the model package to those files with
  the comment `Other serialisations of the model, not read`; each file's
  own `comment` names its format and that it was not read; an OpenVINO
  `.bin` says which `.xml` it is the weights of. The precise record keeps
  the format, the pair and the directory per file
  (`pitloom.core.model_member.Serialisation`) and its size. That the files
  are one model is a judgement, and has a claim in the model's provenance
  (`other_serialization`, technique `same-folder-grouping`)
- Why imprecise: `contains` says only that the package holds the file; no
  relationship type or property says "another encoding of the same model"
  or names a file's model format
- Proposal: a serialisation (or alternate-encoding) relationship, or a
  role on an associated file, with a model-format property, to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: `tests/extract/model_grouping/test_model_grouping_surfaces.py`,
  `tests/extract/model_grouping/test_model_grouping_rulings.py`
- Status: noted
- Date: 2026-12-16

### FG-33 No element says a directory is the model

- Format and version: SPDX 3.0.1, Core, Software and AI profiles
  (`software_FileKindType` has `directory` for a `software_File`, but
  nothing ties an `ai_AIPackage` to one as its content; 3.1-dev the same,
  read 2026-12-21)
- Element or property: the `ai_AIPackage` of a Core ML `.mlpackage` or
  `.mlmodelc`, a TensorFlow SavedModel or an Orbax checkpoint step;
  `Relationship` `contains` to each `software_File` in it;
  `verifiedUsing`. Nearest unused: a `software_File` of kind `directory`
  (it would carry no digest either) and a package verification code (a
  digest Pitloom would compute over the file set, not one any tool states)
- Fact to record: that the directory is the model, each file in it with
  its digests and size, and for a directory that is another serialisation
  of a model beside it, which directory each such file belongs to
- Pitloom today: the package is named after the directory and has no
  `verifiedUsing` (no single file); one `contains` (comment `Files of the
  model directory`) to each file, named by its path from the directory's
  parent (`tiny.mlpackage/Manifest.json`); a file not measured (a dangling
  link) has no digest and its `comment` says why. Under another model,
  each file's `comment` names the directory (`File of tiny.mlpackage,
  another serialisation ...`). The precise record keeps the format, the
  directory and each file's reason (`pitloom.core.model_member`)
- Why imprecise: `contains` says the package holds the files, not that
  they are the model's one directory; the package has no digest a consumer
  can check the directory against
- Proposal: none for the digest (corrected 2026-12-21): SPDX 3.0.1
  `software_contentIdentifier` of type `swhid` covers directories ("trees
  (also known as directories or folders)"), so a directory SWHID
  (`swh:1:dir:...`) on the package is the digest; Pitloom does not write
  one yet
- Evidence: `tests/extract/model_directory/test_model_directory_surfaces.py`
- Status: noted
- Date: 2026-12-16

### FG-34 No relationship marks a configuration or tokenizer file of a model

- Format and version: SPDX 3.0.1, Core, Software and AI profiles. 3.1-dev
  (read 2026-12-21) adds `AI/Classes/InteractionTemplate` (a subclass of
  `Artifact`) for an interaction template; a chat (inference) template is
  linked by a
  `LifecycleScopedRelationship` `configures` (scope `runtime`) from the
  `ai_AIPackage` to the template, the reverse of the direction in the
  definition of `configures`; it has no tokenizer type or property
- Element or property: `Relationship` `contains` from an `ai_AIPackage`
  to the `software_File` of a `config.json`, `generation_config.json`,
  `tokenizer_config.json`, `tokenizer.json` or another tokenizer file
  beside the model; and `hasMetadata` ("Every `to` Element is metadata
  about the `from` Element") to the first two, which only describe the
  model (ruled 2026-12-23). Nearest unused: `dependsOn` (a model does need its
  tokenizer; it does not need a config file whose facts it states itself),
  `configures` ("a configuration applied to each `to` Element", from the
  config file; a candidate for the configuration, added 2026-12-21)
- Fact to record: that the file is the model's configuration, or its
  tokenizer (or a part of it), saved with the model and not part of the
  model file; and four facts those files state that have no property: the
  loader's model type (`model_type`), the tokenizer's class, its stated maximum
  length (`model_max_length`) and the size of its vocabulary
- Pitloom today: one `contains` (comment `Configuration and tokenizer
  files of the model`) to each file, with its digests, and one
  `hasMetadata` (comment `Configuration files that describe the model`) to
  `config.json` and `generation_config.json`, not to
  `tokenizer_config.json`, which describes the tokenizer; the four facts
  are properties of the model under Pitloom's own names (`loader_model_type`,
  `tokenizer_class`, `tokenizer_max_length`,
  `tokenizer_vocabulary_size`), kept in the
  `artifact-metadata` annotation, each with a claim. The precise record
  keeps each file's role (`pitloom.core.model_member`, role `companion`)
  and each fact's file and JSON Pointer
- Why imprecise: `contains` says the package holds the file, where the
  file lies beside the model's file; `hasMetadata` says a file describes
  the model, not that a loader applies it as the configuration. Both go
  by the file's name: a `config.json` of another program beside a lone
  model, a broken one and a Git LFS pointer get `hasMetadata` too, as they
  get `contains`. Nothing marks the tokenizer; a consumer finds the tokenizer's class only
  by reading an annotation in Pitloom's own schema
- Proposal: a relationship type for a model's tokenizer (and for its
  configuration, unless `configures` fits), and tokenizer properties on
  `ai_AIPackage`, to SPDX 3.1 [maintainer to add link and wording]
- Evidence: `tests/extract/model_sidecars/test_model_sidecar_surfaces.py`,
  `tests/assemble/test_ai_member_metadata.py`
- Status: noted
- Date: 2026-12-17

### FG-36 A `hasVariant` does not say "the same model in another format"

- Format and version: SPDX 3.0.1 Core (`Relationship`,
  `RelationshipType.hasVariant`)
- Element or property: `Relationship` `hasVariant` between two
  `ai_AIPackage` elements. Nearest: FG-32's `contains` (for a file that is
  no package of its own)
- Fact to record: that two read model files (`model.safetensors`,
  `model.onnx`) are serialisations of one model, inferred from one
  directory, a Hugging Face model `config.json` there, formats met once
  and names alike; which file is the primary
- Pitloom today: one `hasVariant` from the primary's package to each
  variant's, with no comment (`assemble/spdx3/_ai_variants.py`); the
  judgement is the `variant_of` claim on the variant's package
  (`Technique: same-folder-grouping`, `Basis: inferred`), since a
  Relationship carries no claim. The precise record is
  `pitloom.core.ai_metadata.AiModelMetadata.variant_of`
- Why imprecise: `hasVariant` says "a variant", which a fine-tune or a
  quantisation is too; nothing says "the same weights, another encoding",
  and nothing on the relationship says it is inferred (FG-13). A
  conversion is both a variant and a descendant; SPDX 3.0.1 has no type
  linking them, so Pitloom writes two edges when a source states a
  conversion (`original hasVariant converted`, `converted descendantOf
  original`, comment `derivation: converted`; ruled 2026-12-21, built with
  the lineage reader); see FG-45
- Proposal: a serialisation relationship type (with FG-32), or an
  evidence property on `Relationship`, to SPDX 3.1 [maintainer to add link
  and wording]
- Evidence: `tests/assemble/test_ai_variants.py`,
  `tests/extract/model_grouping/test_model_variants.py`
- Status: noted
- Date: 2026-12-18

### FG-37 A model's runtime requirements have no property

- Format and version: SPDX 3.0.1, AI profile
- Element or property: `ai_AIPackage`; nearest is the artifact-metadata
  annotation (a Pitloom schema, not SPDX)
- Fact to record: what a runtime needs to run a TensorFlow Lite model:
  the built-in operators it uses (`operator_codes`), the custom operators
  a runtime must supply, the least runtime version
  (`min_runtime_version`), and its signatures (several named entry
  points, each with its own inputs and outputs)
- Pitloom today: properties `operator`, `custom_operator`,
  `min_runtime_version`, `signature_def` in the artifact-metadata
  annotation, each with its claim; `ai_informationAboutApplication` holds
  the first subgraph's inputs and outputs only (FG-3)
- Why imprecise: no property says what a model needs from its runtime;
  `ai_autonomyType`, `ai_domain` and `software_additionalPurpose` are other
  meanings, and a `dependsOn` to a runtime package would claim a package
  Pitloom never saw
- Proposal: a runtime-requirement property (operator set and version,
  least runtime version) on `ai_AIPackage`, to SPDX 3.1 [maintainer to add
  link and wording]
- Evidence: `tests/extract/ai_model/test_tflite.py`,
  `src/pitloom/extract/ai_model/_tflite_properties.py`
- Status: noted
- Date: 2026-12-18

### FG-38 A model's state, its on-device training inputs and its functions have no property

- Format and version: SPDX 3.0.1, AI profile
- Element or property: `ai_AIPackage`; nearest is the artifact-metadata
  annotation (a Pitloom schema, not SPDX)
- Fact to record: what a Core ML model declares beyond one input and one
  output list: the state it keeps between predictions (`state`: a
  stateful model's key-value cache), the inputs an updatable model takes
  to train on device (`trainingInput`, `isUpdatable`), and the named
  functions of a multi-function model, each with its own inputs and
  outputs, one of them the default
- Pitloom today: properties `state`, `training_input`, `is_updatable`,
  `function` and `default_function_name` in the artifact-metadata
  annotation, each with its claim; `ai_informationAboutApplication` holds
  the top level's inputs and outputs, else the default function's (FG-3)
- Why imprecise: `ai_informationAboutApplication` is free text with no
  place for state or training inputs; `ai_autonomyType` and
  `ai_limitation` are other meanings; no property names several entry
  points of one model (FG-37 has the same for TensorFlow Lite signatures)
- Proposal: structured input, output and state descriptions, and named
  entry points, on `ai_AIPackage`, to SPDX 3.1 [maintainer to add link and
  wording]
- Evidence: `tests/extract/ai_model/test_coreml.py`,
  `src/pitloom/extract/ai_model/_coreml_properties.py`
- Status: noted
- Date: 2026-12-18

### FG-39 A model file's format and format version have no property

- Format and version: SPDX 3.0.1, AI and Software profiles (read in the
  bindings: `ai_AIPackage` has no format property; `contentType` is on
  `software_Artifact` as a media type, and of the formats Pitloom knows IANA
  has registered one for HDF5 alone, `application/vnd.hdfgroup.hdf5`, checked
  2026-12-24; `standardName` and `ai_standardCompliance` name a
  standard the element complies with, another meaning)
- Element or property: `ai_AIPackage`; nearest is `comment`
- Fact to record: the model file's (or directory's) format, as Pitloom
  names it (`gguf`, `onnx`, `tf_savedmodel`), and the format version the
  file states (GGUF header version, ONNX `ir_version`, `.npy` version, PT2
  `archive_version`, TensorFlow Lite `version`, Core ML
  `specificationVersion`, CRFsuite version, fastText header version, Keras
  HDF5 generation, `.keras` `v3`), each with how Pitloom knows it (its
  bytes, a marker file, its name)
- Pitloom today: two lines of the package `comment`, `Model file format:
  <format>` and `Model file format version: <version>`, with
  `model_format` and `format_version` claims; the format is also the
  artifact-metadata annotation's `format`. The model's own `software_File`,
  where the document has one, also gets the registered `contentType` when its
  bytes were seen to be of that format
- Why imprecise: no property; a comment is free text a consumer must parse.
  `contentType` says what the bytes are, not the model format: a Keras v1-v2
  model is an HDF5 file and gets HDF5's type; nothing says "Keras" there
- Proposal: a model file format and its version on `ai_AIPackage` or a
  software artefact (a vocabulary of formats, or a media type where one is
  registered), to SPDX 3.1 [maintainer to add link and wording]
- Evidence: `tests/test_model_format_surfaces.py`,
  `src/pitloom/core/model_format_entry.py`,
  `src/pitloom/assemble/spdx3/_ai_package_comment.py`,
  `src/pitloom/core/model_media_type.py`,
  `tests/test_model_content_type_surfaces.py`
- Status: noted
- Date: 2026-12-24

### FG-43 A base model's version and organization a converter guessed

- Format and version: SPDX 3.0.1, Software and AI profiles
- Element or property: `software_Package` `software_packageVersion` and
  `Artifact` `originatedBy` of a base-model stub (`ai_AIPackage`)
- Fact to record: that a GGUF entry's `general.base_model.<id>.version`
  and `.organization` were written by a converter from the card's id, not
  stated by the model's author. llama.cpp's `gguf-py` (0.19.0) takes a
  version from a fragment of the name (`microsoft/phi-2` gives `2`,
  `whisper-large-v3` `v3`, `Llama-3.1-8B` none) and title-cases the owner
  as the organization (`mistralai` gives `Mistralai`, `meta-llama`
  `Meta Llama`), while the entry's `repo_url` holds the exact owner
- Pitloom today: the values as the file states them, `Basis: declared`
  with the GGUF file as the source (who states the fact decides
  `declared`); the organization is never rewritten from `repo_url`
- Why imprecise: no property or vocabulary word says a value is a
  converter's guess from another field; a reader takes `2` as phi-2's
  release and `Mistralai` as its maker's name
- Proposal: a basis or a note for a value a tool derived from another
  stated value, to SPDX 3.1 [maintainer to add link and wording]
- Evidence: PR #761 (the GGUF base-model cases written with gguf 0.19.0)
- Status: noted
- Date: 2026-12-19

### FG-44 A dataset's fine-tuning, pretraining, validation or evaluation role has no type

- Format and version: SPDX 3.0.1, Core and AI profiles
- Element or property: `Relationship` `relationshipType` from an
  `ai_AIPackage` to a `dataset_DatasetPackage`
- Fact to record: the stage a dataset served, as its source states it:
  `finetunedOn`, `pretrainedOn`, `validatedOn` or `evaluatedOn` (a
  `DatasetReference.relationship_type`); also a fine-tune's or an
  adapter's card datasets, `finetunedOn` as implied by the relation of a
  base model drawn (`finetune`, `adapter`; ruled 2026-12-20, PR #762)
- Pitloom today: the nearest true type, `trainedOn` for fine-tuning and
  pretraining (both are training), `testedOn` for validation and
  evaluation (both are testing), with the comment `dataset role: <role>`
  (the prefix a tool matches; the same comment builder as a model's
  `derivation: <word>`, `src/pitloom/assemble/spdx3/relationship_edges.py`);
  any other role is `other` with `dataset role: <role>`. Why the type
  written is the nearest true one is said here and in the docs, not in the
  comment. Several roles on one type give one edge naming each, in the
  table's order (`dataset role: finetunedOn, pretrainedOn`). An exact role
  beside an approximate one on the same type (`trainedOn` with
  `finetunedOn`) is not named in the comment: the edge says only that the
  approximate role is there, not that the dataset was also the training set
  proper. A role is not normalised (letter case, spacing): `FinetunedOn` is
  an unknown role, `other`. The reference keeps the precise role; a
  relation-implied role also has a `relationship_type` claim on the
  dataset's package (`Technique: relation-implied`)
- Why imprecise: the vocabulary is too coarse; a reader that does not parse
  the comment sees a fine-tuning set as the training set
- Proposal: none needed: SPDX 3.1 adds `finetunedOn`, `pretrainedOn`,
  `validatedOn` and `evaluatedOn`; a 3.1 output adds its column, one exact
  edge per role, no comment (`DATASET_ROLE_EDGES` in
  `src/pitloom/assemble/spdx3/dataset_roles.py`)
- Evidence: `tests/assemble/test_spdx3_dataset_relationships.py`,
  `tests/core/test_dataset_roles.py`
- Status: accepted (SPDX 3.1-dev, spdx-3-model #1081 and #1121; 3.1 not
  released)

### FG-45 SPDX cannot say how a model derives from its base

Numbered after FG-44, which #767 (dataset roles) takes; FG-35 is unused
(folded into FG-44).

- Format and version: SPDX 3.0.1 and the 3.1-dev model, Core profile
- Element or property: `RelationshipType` `descendantOf` (and `ancestorOf`,
  `hasVariant`) between two `ai_AIPackage`s
- Fact to record: the method a model was derived by from each base model:
  fine-tune, adapter, quantisation or merge (the Hugging Face
  `base_model_relation` values), distillation, or conversion to another
  format (GGUF `general.source.*`)
- Pitloom today: `descendantOf` per base model, the relation in its
  `comment` `derivation: <word>` (`finetune`, `adapter`, `quantized`,
  `merge`, `converted`; several comma-separated, a card's and a GGUF
  source's on one base), and for an adapter also a `dependsOn` of scope
  `runtime` (`assemble/spdx3/model_derivations.py`, the one map from a
  relation to its type and comment word, with a proposed column holding
  the type Pitloom proposes); whether the card stated
  the relation or a Hub tag gave it is the claim of `base_model_relation`
  (`declared` or `inferred`);
  a stated conversion also `original hasVariant converted` (no comment),
  because a conversion is both a variant and a descendant and no 3.0.1
  type says both; a folder-grouped variant with no direction evidence
  gets `hasVariant` only, for a rule that draws one (#763; the
  hasVariant gap, FG-36). The
  comment names the word only, after its prefix (one comment builder with
  FG-44's `dataset role: <role>`,
  `assemble/spdx3/relationship_edges.py`); `descendantOf` is the nearest
  true type because every method makes the model a descendant of its base;
  a card's relation that lands on no edge (each base already has one,
  none is drawn, or the card states `base_model: []`) is only its claim,
  its `Note` saying why, in the provenance comment: no SPDX element holds it
- Why imprecise: relationship type too coarse; the method, which decides
  what a consumer may assume is inherited (licence, training data,
  behaviour, a runtime need for the base), is in free text
- Proposal: relationship types `finetunedFrom`, `adapterOf`,
  `quantizedFrom`, `mergedFrom`, `distilledFrom`, `convertedFrom`, each a
  more specific form
  of `descendantOf`, to SPDX 3.1 or later. See
  [model-derivation-relationship-types.md](model-derivation-relationship-types.md)
- Evidence: [model-derivation-relationship-types/evidence.md](model-derivation-relationship-types/evidence.md)
- Status: to propose
- Date: 2026-12-20
