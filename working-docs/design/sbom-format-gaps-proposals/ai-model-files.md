---
Created: 2026-12-21
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Proposals to SPDX: what an AI model file states

See also: [README.md](README.md) (what Pitloom is, how to read a proposal,
the summary table), [ai-model-lineage.md](ai-model-lineage.md) (how a
model relates to other models and datasets).

Facts a model file, its directory or the files beside it state about the
model, which `ai_AIPackage` has no property for.

## Model size

- **Fact**: a model's parameter count, and what was counted (the elements
  of the tensors stored in the file, or a total a model hub reports).
- **SPDX 3.0.1**: nearest is [`ai_hyperparameter`][hyper-301], a list of
  `DictionaryEntry` items. A parameter count is not a hyperparameter: the
  3.0.1 text of that property says hyperparameters "differ from model
  parameters, which are learned from the data during training".
- **SPDX 3.1-dev**: no property. The open upstream proposal on sizes
  other than bytes ([spdx-3-model #1258][is1258], pull request
  [#1259][pr1259]) adds `itemCount`, `tokenCount`
  (`xsd:nonNegativeInteger`) and `contentDuration` (`xsd:duration`) on
  `SoftwareArtifact`, motivated by datasets. None is a model's parameter
  count; it may be the place to raise this.
- **Proposed**: a property on `ai_AIPackage`, *parameterCount*
  (`xsd:nonNegativeInteger`, 0..1), with a way to say what was counted
  (stored tensor elements, or a stated total), from a small vocabulary.
- **Motivation**: GGUF states a size class in `general.size_label`
  ([GGUF specification][gguf-general]); the Hugging Face Hub reads
  Safetensors headers to show a model's parameter count per data type
  ([Safetensors metadata parsing][hf-st-meta]).
- **Pitloom today**: an `ai_hyperparameter` entry `parameters`, and a
  package comment saying that it holds the count of stored tensor elements
  because SPDX 3.0.1 has no model-size property.
- **Ledger**: [FG-1][fg1] ([GitHub][fg1-gh]).

```json
{
  "type": "ai_AIPackage",
  "spdxId": "https://example.org/spdx/model",
  "ai_hyperparameter": [
    {"type": "DictionaryEntry", "key": "parameters", "value": "124439808"}
  ],
  "comment": "Parameter count: ai_hyperparameter \"parameters\" holds the number of elements in the model's stored tensors, as its parameter count, because SPDX 3.0.1 has no model-size property (it is not a hyperparameter)."
}
```

## Model architecture

- **Fact**: the model's architecture (`llama`, `BertForMaskedLM`), apart
  from its type of learning (supervised, unsupervised, reinforcement).
- **SPDX 3.0.1**: [`ai_typeOfModel`][type-301] is free text (0..*) "for
  instance, if it is a supervised model, unsupervised model, reinforcement
  learning model". With no architecture property, an architecture goes in
  the same list, and a reader cannot tell the two meanings apart.
- **SPDX 3.1-dev**: no change. The draft mapping table in the open
  upstream issue [#1262][is1262] (model version pinning) lists "model
  architecture" under `typeOfModel`, the reading this proposal would
  separate.
- **Proposed**: an *architecture* property on `ai_AIPackage` (`xsd:string`,
  0..*), or a clarified definition of `ai_typeOfModel` that says which
  of the two it holds.
- **Motivation**: GGUF requires `general.architecture`
  ([GGUF specification][gguf-required]); a Hugging Face `config.json`
  states `model_type` and `architectures`
  ([Transformers configuration][hf-config]).
- **Pitloom today**: the architecture appended to `ai_typeOfModel` after
  the type.
- **Ledger**: [FG-2][fg2] ([GitHub][fg2-gh]).

## Intended use and input and output, apart

- **Fact**: a model's input and output signature (names, types, shapes),
  which is not an intended-use statement.
- **SPDX 3.0.1**: [`ai_informationAboutApplication`][info-301], one free
  text, is the only place for intended use, application and the
  signature; mappings such as the G7 AI SBOM elements read it as each.
- **SPDX 3.1-dev**: partly covered. Core [`intendedUse`][use-31] is added
  to [`Artifact`][artifact-31], so an `ai_AIPackage` can state its intended
  use apart; [`inputModality`][modality-31] and `outputModality` (a
  `Modality` vocabulary) are on `AIAgent` only, and name a modality, not
  a signature.
- **Proposed**: input and output description properties on `ai_AIPackage`
  (*inputDescription*, *outputDescription*, `xsd:string`), and
  `inputModality`/`outputModality` allowed on `ai_AIPackage` too.
- **Pitloom today**: `ai_informationAboutApplication` holds a JSON object
  with keys `input`, `output`, `intended_use` and `unintended_use`, as the
  source states them.
- **Ledger**: [FG-3][fg3] ([GitHub][fg3-gh]).

## Model file format and framework

- **Fact**: the model file's format and its version (GGUF header version,
  ONNX `ir_version`, PT2 archive version, Keras HDF5 generation), the
  framework that wrote it and that framework's version (Keras
  `keras_version`, PT2 `torch_version`).
- **SPDX 3.0.1**: no property. [`contentType`][ctype-301] takes a media
  type, and most model formats have none registered; `framework` is only
  a [`SoftwarePurpose`][purpose-301] value, for an element that *is* a
  framework.
- **SPDX 3.1-dev**: no change.
- **Proposed**: on `ai_AIPackage` or a software artefact, *modelFormat*
  and *modelFormatVersion*, and *framework* and *frameworkVersion*
  (`xsd:string`, 0..1 each). A list of format names could be a
  vocabulary SPDX maintains.
- **Motivation**: the [ONNX IR specification][onnx-ir] (`ir_version`);
  the [GGUF specification][gguf-structure] (header `version`).
- **Pitloom today**: the format and its version in two comment lines
  (FG-39, below); the framework and its version are written nowhere.
- **Ledger**: [FG-30][fg30] ([GitHub][fg30-gh]).

## Tool that wrote a model file

- **Fact**: the exporter or converter that wrote the model file, and its
  version, as the file names them (ONNX `producer_name` and
  `producer_version`: `pytorch`, `tf2onnx`, `skl2onnx`). It is neither the
  model's producer nor, for a converter, its framework.
- **SPDX 3.0.1**: a [`Tool`][tool-301] with `generates` would claim the
  tool made the model, not only the file; [`createdUsing`][cu-301] names
  the tools that made the SPDX data, not the artefact.
- **SPDX 3.1-dev**: partly: [`Tool`][tool-31] gains a `version`, so the
  tool itself can be described; nothing links an artefact to the tool
  that serialised it.
- **Proposed**: a relationship type or property from a software artefact
  to the `Tool` that serialised it, *serializedBy* (American spelling as
  in `serializedInArtifact`).
- **Motivation**: the [ONNX IR specification][onnx-ir] (model metadata
  `producer_name`, `producer_version`).
- **Pitloom today**: a package comment line
  `Model file written by: <tool> <version>`.
- **Ledger**: [FG-16][fg16] ([GitHub][fg16-gh]).

## Another serialisation of a model

- **Fact**: a file beside the model file is the same model in another
  serialisation (`flax_model.msgpack`, `model.tflite`, an OpenVINO IR
  `.xml` and its `.bin`), and which format it is.
- **SPDX 3.0.1**: `contains` says only that the package holds the file.
  The nearest type, [`hasVariant`][rel-301] ("Every `to` Element is a
  variant [sic] the `from` Element"), says "a variant", not "the same
  model in another encoding". A [`contentType`][ctype-301] needs a
  registered media type.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a relationship type for another encoding of the same
  model, *alternateSerializationOf*, or a definition of `hasVariant` that
  covers it, with the model-format property above.
- **Motivation**: a Hugging Face model repository often holds PyTorch,
  Safetensors, TensorFlow, Flax and ONNX copies of one model; an
  [OpenVINO IR][openvino-ir] model is an `.xml` topology with a `.bin` of
  weights.
- **Pitloom today**: one `contains` from the model package to those files,
  comment `Other serialisations of the model, not read`; each file's
  comment names its format.
- **Ledger**: [FG-32][fg32] ([GitHub][fg32-gh]).

## The same model in another format

- **Fact**: that two model files read side by side (`model.safetensors`,
  `model.onnx`) are serialisations of one model, inferred from one
  directory, a model `config.json` there, formats met once and names
  alike; and which file is the primary.
- **SPDX 3.0.1**: [`hasVariant`][rel-301] says "a variant", which a
  fine-tune or a quantisation is too; no type says "the same weights,
  another encoding", and nothing on a `Relationship` says it was inferred.
  A conversion is both a variant and a descendant, and no type links the
  two, so Pitloom writes two edges when a source states one (see
  [model derivation relationship types](ai-model-lineage.md#model-derivation-relationship-types)).
- **SPDX 3.1-dev**: no change.
- **Proposed**: the serialisation relationship type of the section above
  (*alternateSerializationOf*), between two `ai_AIPackage` elements, or an
  evidence property on `Relationship` that says a relationship was
  inferred; the `from` element is the primary.
- **Pitloom today**: one `hasVariant` from the primary's package to each
  variant's, with no comment; the judgement (same folder, inferred) is a
  claim in Pitloom's provenance statement on the variant's package.
- **Ledger**: [FG-36][fg36] ([GitHub][fg36-gh]).

```json
{
  "type": "Relationship",
  "spdxId": "https://example.org/spdx/rel-1",
  "from": "https://example.org/spdx/model-safetensors",
  "relationshipType": "hasVariant",
  "to": ["https://example.org/spdx/model-onnx"]
}
```

## Runtime requirements of a model

- **Fact**: what a runtime needs to run a TensorFlow Lite model: the
  built-in operators it uses, the custom operators the runtime must
  supply, the least runtime version, and its signatures (several named
  entry points, each with its own inputs and outputs).
- **SPDX 3.0.1**: no property on `ai_AIPackage`. `ai_autonomyType`,
  `ai_domain` and `software_additionalPurpose` mean other things, and a
  `dependsOn` to a runtime package would claim a package the tool never
  saw.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a runtime-requirement property on `ai_AIPackage`
  (operator set and version, least runtime version), and named entry
  points (see the next section).
- **Pitloom today**: the properties `operators`, `custom_operators`,
  `min_runtime_version` and `signature_defs` in the artifact-metadata
  annotation, each with its claim; `ai_informationAboutApplication` holds
  the first subgraph's inputs and outputs only.
- **Ledger**: [FG-37][fg37] ([GitHub][fg37-gh]).

## State, on-device training inputs and functions of a model

- **Fact**: what a Core ML model declares beyond one input and one output
  list: the state it keeps between predictions (a stateful model's
  key-value cache), the inputs an updatable model takes to train on the
  device, and the named functions of a multi-function model, each with
  its own inputs and outputs, one of them the default.
- **SPDX 3.0.1**: [`ai_informationAboutApplication`][info-301] is free
  text with no place for state or training inputs; `ai_autonomyType` and
  `ai_limitation` mean other things; no property names several entry
  points of one model.
- **SPDX 3.1-dev**: no change.
- **Proposed**: structured input, output and state descriptions,
  on-device training inputs and an updatable flag, and
  named entry points (a name, its inputs and outputs, a default), on
  `ai_AIPackage`; it would serve FG-37's signatures too.
- **Pitloom today**: the properties `states`, `training_inputs`,
  `is_updatable`, `functions` and `default_function_name` in the
  artifact-metadata annotation, each with its claim;
  `ai_informationAboutApplication` holds the top level's inputs and
  outputs, else the default function's.
- **Ledger**: [FG-38][fg38] ([GitHub][fg38-gh]).

## Format and version of a model file, as properties

- **Fact**: the model file's (or directory's) format as Pitloom names it
  (`gguf`, `onnx`, `tf_savedmodel`) and the format version the file
  states (GGUF header version, ONNX `ir_version`, `.npy` version, PT2
  `archive_version`, TensorFlow Lite `version`, Core ML
  `specificationVersion`, CRFsuite version, fastText header version,
  Keras HDF5 generation, `.keras` `v3`), each with how Pitloom knows it (its bytes, a marker file,
  its name).
- **SPDX 3.0.1**: `ai_AIPackage` has no format property; `contentType` is
  a media type and none is registered for most model formats;
  `standardName` and `ai_standardCompliance` name a standard the element
  complies with, another meaning. The nearest is `comment`.
- **SPDX 3.1-dev**: no change.
- **Proposed**: the *modelFormat* and *modelFormatVersion* of the
  "Model file format and framework" section above, on `ai_AIPackage` or a
  software artefact, with a vocabulary of formats or a media type where
  one is registered. This entry is the format and version half of that
  proposal, as Pitloom writes it now.
- **Pitloom today**: two lines of the package `comment`, `Model file
  format: <format>` and `Model file format version: <version>`, each with
  a claim; the format is also the artifact-metadata annotation's `format`.
- **Ledger**: [FG-39][fg39] ([GitHub][fg39-gh]).

## Configuration and tokenizer of a model

- **Fact**: a file beside the model is its configuration
  (`config.json`, `generation_config.json`) or its tokenizer
  (`tokenizer.json`, `tokenizer_config.json`); those files state the
  loader's model type, the tokenizer's class and maximum length, and the
  vocabulary size.
- **SPDX 3.0.1**: [`configures`][rel-301] ("The `from` Element is a
  configuration applied to each `to` Element, during a LifecycleScopeType
  period") fits a configuration file; whether it fits a configuration
  the model's own loader reads is for the SPDX team to say. No type fits
  a tokenizer: `dependsOn` states a need, not a role.
  [`hasMetadata`][rel-301] ("Every `to` Element is metadata about the
  `from` Element") fits a file that only describes the model, without
  saying that it is its configuration. No property holds a tokenizer's
  class, maximum length or vocabulary size.
- **SPDX 3.1-dev**: partly. [`InteractionTemplate`][itpl-31], a
  subclass of `Artifact`, records an interaction template (inference,
  training, pretraining or fine-tuning); for a chat (inference) template
  its definition links it by a `LifecycleScopedRelationship` `configures` (scope `runtime`)
  from the `ai_AIPackage` to the template, the reverse of the direction
  in the definition of `configures` (and of the example below). No
  tokenizer type or property. `configures` must be a
  `LifecycleScopedRelationship` there.
- **Proposed**: a tokenizer relationship type, *hasTokenizer*, from an
  `ai_AIPackage` to the tokenizer's files; tokenizer properties on
  `ai_AIPackage` (*tokenizerClass*, *tokenizerMaxLength*,
  *vocabularySize*); and an example in
  the spec of `configures` for a model configuration file.
- **Motivation**: [Transformers configuration][hf-config] and
  [tokenizer][hf-tokenizer] files; GGUF's `tokenizer.ggml.*` keys
  ([GGUF specification][gguf-tokenizer]).
- **Pitloom today**: one `contains` to each file, comment `Configuration and
  tokenizer files of the model`, and one `hasMetadata` to `config.json` and
  `generation_config.json`, comment `Configuration files that describe the
  model`; the four facts in Pitloom's metadata annotation under its own
  names.
- **Ledger**: [FG-34][fg34] ([GitHub][fg34-gh]).

A candidate in SPDX 3.0.1 already:

```json
{
  "type": "LifecycleScopedRelationship",
  "spdxId": "https://example.org/spdx/rel-4",
  "from": "https://example.org/spdx/file-config-json",
  "relationshipType": "configures",
  "to": ["https://example.org/spdx/model"],
  "scope": "runtime"
}
```

## Model directory digest

- **Fact**: some models are a directory, not a file (a Core ML
  `.mlpackage`, a TensorFlow SavedModel, an Orbax checkpoint step); a
  consumer needs one digest to check the whole directory against.
- **SPDX 3.0.1**: largely covered:
  [`software_contentIdentifier`][cid-301] on any software artefact, with
  [`ContentIdentifierType`][cidtype-301] `swhid`, whose definition covers
  "trees (also known as directories or folders)". A SWHID of a directory
  (`swh:1:dir:...`, [SWHID specification][swhid]) is a standard digest
  of a file tree. [`PackageVerificationCode`][pvc-301] is a digest over
  a package's files too, kept for SPDX 2 compatibility; its 3.0.1 text
  says "Use of this verification code method is discouraged except for
  scenarios where the `contentIdentifier` property on `Artifact` can not
  be used".
- **SPDX 3.1-dev**: no change.
- **Proposed**: none for the digest. An example in the spec of a
  directory SWHID on a package would help adoption.
- **Motivation**: Core ML Tools describes the `.mlpackage` as a
  "container format that separates the model into components"
  ([Core ML Tools: ML programs][coreml]); Pitloom finds it as a
  directory of files.
- **Pitloom today**: the package named after the directory, no
  `verifiedUsing`, and `contains` to each file with its digests. Writing
  a directory SWHID is Pitloom's work to do.
- **Ledger**: [FG-33][fg33] ([GitHub][fg33-gh]).

A candidate in SPDX 3.0.1 already (the value is illustrative):

```json
{
  "type": "ai_AIPackage",
  "spdxId": "https://example.org/spdx/model-dir",
  "name": "tiny.mlpackage",
  "software_contentIdentifier": [
    {
      "type": "software_ContentIdentifier",
      "software_contentIdentifierType": "swhid",
      "software_contentIdentifierValue": "swh:1:dir:0123456789abcdef0123456789abcdef01234567"
    }
  ]
}
```

[hyper-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/AI/Properties/hyperparameter/
[type-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/AI/Properties/typeOfModel/
[info-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/AI/Properties/informationAboutApplication/
[use-31]: https://github.com/spdx/spdx-3-model/blob/develop/model/Core/Properties/intendedUse.md
[artifact-31]: https://github.com/spdx/spdx-3-model/blob/develop/model/Core/Classes/Artifact.md
[modality-31]: https://github.com/spdx/spdx-3-model/blob/develop/model/Software/Properties/inputModality.md
[ctype-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Properties/contentType/
[purpose-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Software/Vocabularies/SoftwarePurpose/
[tool-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Classes/Tool/
[tool-31]: https://github.com/spdx/spdx-3-model/blob/develop/model/Core/Classes/Tool.md
[itpl-31]: https://github.com/spdx/spdx-3-model/blob/develop/model/AI/Classes/InteractionTemplate.md
[cu-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Properties/createdUsing/
[rel-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Vocabularies/RelationshipType/
[cid-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Software/Classes/ContentIdentifier/
[cidtype-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Software/Vocabularies/ContentIdentifierType/
[pvc-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Classes/PackageVerificationCode/
[is1258]: https://github.com/spdx/spdx-3-model/issues/1258
[pr1259]: https://github.com/spdx/spdx-3-model/pull/1259
[is1262]: https://github.com/spdx/spdx-3-model/issues/1262
[swhid]: https://www.swhid.org/swhid-specification/v1.2/
[gguf-general]: https://github.com/ggml-org/ggml/blob/master/docs/gguf.md#general-metadata
[gguf-required]: https://github.com/ggml-org/ggml/blob/master/docs/gguf.md#required
[gguf-structure]: https://github.com/ggml-org/ggml/blob/master/docs/gguf.md#file-structure
[gguf-tokenizer]: https://github.com/ggml-org/ggml/blob/master/docs/gguf.md#tokenizer
[hf-config]: https://huggingface.co/docs/transformers/main_classes/configuration
[hf-tokenizer]: https://huggingface.co/docs/transformers/main_classes/tokenizer
[hf-st-meta]: https://huggingface.co/docs/safetensors/metadata_parsing
[onnx-ir]: https://onnx.ai/onnx/repo-docs/IR.html
[openvino-ir]: https://docs.openvino.ai/2024/documentation/openvino-ir-format.html
[coreml]: https://apple.github.io/coremltools/docs-guides/source/convert-to-ml-program.html
[fg1]: ../sbom-format-gaps.md#fg-1-a-parameter-count-has-no-property
[fg1-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-1-a-parameter-count-has-no-property
[fg2]: ../sbom-format-gaps.md#fg-2-model-type-and-architecture-share-one-list
[fg2-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-2-model-type-and-architecture-share-one-list
[fg3]: ../sbom-format-gaps.md#fg-3-ai_informationaboutapplication-is-read-as-intended-use-preprocessing-and-io
[fg3-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-3-ai_informationaboutapplication-is-read-as-intended-use-preprocessing-and-io
[fg16]: ../sbom-format-gaps.md#fg-16-the-tool-that-wrote-a-model-file-has-no-property
[fg16-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-16-the-tool-that-wrote-a-model-file-has-no-property
[fg30]: ../sbom-format-gaps-provenance.md#fg-30-a-model-files-framework-has-no-property
[fg30-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-provenance.md#fg-30-a-model-files-framework-has-no-property
[fg32]: ../sbom-format-gaps-ai-models.md#fg-32-no-relationship-marks-a-file-as-another-serialisation-of-a-model
[fg32-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-32-no-relationship-marks-a-file-as-another-serialisation-of-a-model
[fg33]: ../sbom-format-gaps-ai-models.md#fg-33-no-element-says-a-directory-is-the-model
[fg33-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-33-no-element-says-a-directory-is-the-model
[fg34]: ../sbom-format-gaps-ai-models.md#fg-34-no-relationship-marks-a-configuration-or-tokenizer-file-of-a-model
[fg34-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-34-no-relationship-marks-a-configuration-or-tokenizer-file-of-a-model
[fg36]: ../sbom-format-gaps-ai-models.md#fg-36-a-hasvariant-does-not-say-the-same-model-in-another-format
[fg36-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-36-a-hasvariant-does-not-say-the-same-model-in-another-format
[fg37]: ../sbom-format-gaps-ai-models.md#fg-37-a-models-runtime-requirements-have-no-property
[fg37-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-37-a-models-runtime-requirements-have-no-property
[fg38]: ../sbom-format-gaps-ai-models.md#fg-38-a-models-state-its-on-device-training-inputs-and-its-functions-have-no-property
[fg38-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-38-a-models-state-its-on-device-training-inputs-and-its-functions-have-no-property
[fg39]: ../sbom-format-gaps-ai-models.md#fg-39-a-model-files-format-and-format-version-have-no-property
[fg39-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-39-a-model-files-format-and-format-version-have-no-property
