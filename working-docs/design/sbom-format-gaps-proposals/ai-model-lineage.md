---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Proposals to SPDX: AI model lineage

See also: [README.md](README.md) (what Pitloom is, how to read a proposal,
the summary table), [ai-model-files.md](ai-model-files.md) (what a model
file states about itself),
[model-derivation-relationship-types.md](../model-derivation-relationship-types.md)
(the derivation proposal in full, with its evidence and the draft upstream
issue).

How a model relates to the models and datasets it came from.

## Model derivation relationship types

- **Fact**: how a model was derived from each base model: fine-tuned,
  an adapter, quantised, merged, distilled or converted to another
  format. The method decides what a consumer may assume the derived model
  inherits (licence terms, training data, behaviour, a runtime need for
  the base).
- **SPDX 3.0.1**: [`descendantOf`][rel-301] ("The `from` Element is a
  descendant of each `to` Element."), its inverse `ancestorOf`, and
  `hasVariant`. None says how the descendant was made.
- **SPDX 3.1-dev**: no change ([RelationshipType.md][rel-31]).
- **Proposed**: six `RelationshipType` values, `from` the derived model
  `to` its base(s), each "a more specific form of `descendantOf`":
  `finetunedFrom`, `adapterOf`, `quantizedFrom`, `mergedFrom`,
  `distilledFrom`, `convertedFrom`. `convertedFrom` also implies
  `hasVariant` read backwards (`A convertedFrom B` implies
  `B hasVariant A`). Precedent: 3.1-dev added `finetunedOn` and
  `pretrainedOn` beside the general `trainedOn` for datasets. The
  alternative, a `Relationship` subclass with a derivation-method
  property, is weighed in the full proposal.
- **Motivation**: the Hugging Face Hub's model card field
  `base_model_relation` takes `adapter`, `merge`, `quantized` or
  `finetune` ([model cards: specifying a base model][hf-base]); a GGUF
  file names the model it was converted from in `general.source.*` apart
  from that model's parents in `general.base_model.*`
  ([GGUF specification][gguf-source]).
- **Pitloom today**: `descendantOf` per base model, the relation in the
  comment `base_model_relation:<relation>`.
- **Ledger**: [FG-45][fg45] ([GitHub][fg45-gh]).

SPDX 3.0.1 (Pitloom today):

```json
{
  "type": "Relationship",
  "spdxId": "https://example.org/spdx/rel-1",
  "from": "https://example.org/spdx/model-finetuned",
  "relationshipType": "descendantOf",
  "to": ["https://example.org/spdx/model-base"],
  "comment": "base_model_relation:finetune"
}
```

Proposed (illustrative; not valid SPDX 3.0.1):

```json
{
  "type": "Relationship",
  "spdxId": "https://example.org/spdx/rel-1-proposed",
  "from": "https://example.org/spdx/model-finetuned",
  "relationshipType": "finetunedFrom",
  "to": ["https://example.org/spdx/model-base"]
}
```

## Dataset roles: fine-tuned, pretrained, validated on

- **Fact**: the stage a dataset served, as a model card or the caller
  states it: fine-tuning, pretraining or validation.
- **SPDX 3.0.1**: [`trainedOn` and `testedOn`][rel-301] only. A reader
  that does not parse the comment takes a fine-tuning set for the training
  set.
- **SPDX 3.1-dev**: has `finetunedOn`, `pretrainedOn`, `validatedOn` and
  `evaluatedOn` ([RelationshipType.md][rel-31]; spdx-3-model pull requests
  [#1081][pr1081] and [#1121][pr1121], merged October 2025).
- **Proposed**: nothing more. Pitloom writes the native types once it
  writes SPDX 3.1.
- **Pitloom today**: the nearest true 3.0.1 type, `trainedOn` for
  fine-tuning and pretraining and `testedOn` for validation, with a
  comment that starts with the precise role and a colon; any other role
  is `other`.
- **Ledger**: [FG-44][fg44] ([GitHub][fg44-gh]).

SPDX 3.0.1 (Pitloom today):

```json
{
  "type": "Relationship",
  "spdxId": "https://example.org/spdx/rel-2",
  "from": "https://example.org/spdx/model",
  "relationshipType": "trainedOn",
  "to": ["https://example.org/spdx/dataset"],
  "comment": "finetunedOn: SPDX 3.0.1 has no such type; trainedOn is the nearest true one"
}
```

SPDX 3.1-dev (not valid SPDX 3.0.1):

```json
{
  "type": "Relationship",
  "spdxId": "https://example.org/spdx/rel-2-31",
  "from": "https://example.org/spdx/model",
  "relationshipType": "finetunedOn",
  "to": ["https://example.org/spdx/dataset"]
}
```

## Shared weights

- **Fact**: the weights of a model match those of another named model,
  by a tool's measure (a weight-fingerprint comparison), with no
  statement of which came from which.
- **SPDX 3.0.1**: [`descendantOf` and `ancestorOf`][rel-301] state a
  direction the comparison does not prove; `hasVariant` says "a variant",
  not "the same weights"; `other` says nothing a consumer can act on.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a symmetric `RelationshipType`, `sharesWeightsWith`: the
  weights of the `from` element match those of each `to` element, by a
  measure that states no direction. How it relates to the derivation
  types above is open: a derivation implies shared weights for some
  methods (`quantizedFrom`, `convertedFrom`), not for others.
- **Pitloom today**: `other` with the comment `weight match:
  sharesWeightsWith` (the proposed type after a prefix a tool can match),
  to a stub package for the matched model; none when the match is the
  declared base model, whose `descendantOf` stands.
- **Ledger**: [FG-40][fg40] ([GitHub][fg40-gh]).

```json
{
  "type": "Relationship",
  "spdxId": "https://example.org/spdx/rel-3",
  "from": "https://example.org/spdx/model",
  "relationshipType": "other",
  "to": ["https://example.org/spdx/matched-model"],
  "comment": "weight match: sharesWeightsWith"
}
```

## Reference set of a detection

- **Fact**: the reference data a detection was made against: here, which
  fingerprint database a weight match was found in (its name and a
  digest). The same model scanned against another database can match
  another model, or none.
- **SPDX 3.0.1**: no property on a `Relationship`, an `ai_AIPackage` or a
  [`Tool`][tool-301]. The nearest precedent is
  [`simplelicensing_licenseListVersion`][llv-301], which names the
  reference list for a licence expression only.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a property naming the reference data of a detection
  (a name, a version or a digest), on the relationship the detection
  produced or on a tool-result element.
- **Pitloom today**: the key `Reference` on the scan's claim in Pitloom's
  provenance comment and annotation; nothing on the relationship.
- **Ledger**: [FG-41][fg41] ([GitHub][fg41-gh]).

[rel-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Vocabularies/RelationshipType/
[rel-31]: https://github.com/spdx/spdx-3-model/blob/develop/model/Core/Vocabularies/RelationshipType.md
[tool-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Classes/Tool/
[llv-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/SimpleLicensing/Properties/licenseListVersion/
[pr1081]: https://github.com/spdx/spdx-3-model/pull/1081
[pr1121]: https://github.com/spdx/spdx-3-model/pull/1121
[hf-base]: https://huggingface.co/docs/hub/model-cards#specifying-a-base-model
[gguf-source]: https://github.com/ggml-org/ggml/blob/master/docs/gguf.md#source-metadata
[fg40]: ../sbom-format-gaps-model-provenance.md#fg-40-no-relationship-says-two-models-share-weights
[fg40-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-model-provenance.md#fg-40-no-relationship-says-two-models-share-weights
[fg41]: ../sbom-format-gaps-model-provenance.md#fg-41-no-property-names-the-reference-set-a-match-was-made-in
[fg41-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-model-provenance.md#fg-41-no-property-names-the-reference-set-a-match-was-made-in
[fg44]: ../sbom-format-gaps-ai-models.md#fg-44-a-datasets-fine-tuning-pretraining-validation-or-evaluation-role-has-no-type
[fg44-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-44-a-datasets-fine-tuning-pretraining-validation-or-evaluation-role-has-no-type
[fg45]: ../sbom-format-gaps-ai-models.md#fg-45-spdx-cannot-say-how-a-model-derives-from-its-base
[fg45-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-45-spdx-cannot-say-how-a-model-derives-from-its-base
