---
Created: 2026-12-20
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Draft upstream issue: relationship types for how a model derives from its base

See also: [../model-derivation-relationship-types.md](../model-derivation-relationship-types.md)
(the proposal, options and open questions) and [evidence.md](evidence.md).

To file in `spdx/spdx-3-model`, labels Profile:AI and Core. Neutral wording;
no tool named; only public data. The numbers are from
[evidence.md](evidence.md) (queried 2026-12-20); refresh them before filing.

## Title

AI: relationship types for how a model was derived from its base model

## Body

SPDX 3 records model lineage with `descendantOf` / `ancestorOf`, which do
not say how a model was derived from its base. The method changes what a
consumer may assume is inherited:

- a quantized copy keeps the base's weights at lower precision, and so
  nearly all of its licence terms, training data and behaviour;
- a fine-tune changes behaviour and adds its own training data;
- a merge combines several models, and can carry several licences;
- an adapter (for example LoRA) cannot be used without its base.

Model hubs already record this. The Hugging Face Hub distinguishes
`finetune`, `adapter`, `quantized` and `merge` in its base-model metadata
(<https://huggingface.co/docs/hub/model-cards#specifying-a-base-model>). For
10 popular base models of eight families (2026-12-20), the Hub lists at
least 21,000 fine-tunes, 15,000 adapters, 2,600 quantized copies and 460
merges naming one of them. Today an SPDX producer can keep this only in a
free-text `comment`.

3.1 set a precedent for data: `finetunedOn` and `pretrainedOn` sit beside
`trainedOn` (#1081). We propose the same for models, `from` the derived model
`to` its base(s), each a more specific form of `descendantOf`:

- `finetunedFrom`: the `from` Element has been fine-tuned from each `to`
  Element;
- `adapterOf`: the `from` Element is an adapter of each `to` Element and
  cannot be used without it;
- `quantizedFrom`: the `from` Element has been quantized from each `to`
  Element;
- `mergedFrom`: the `from` Element has been merged from the `to` Elements;
- `distilledFrom`: the `from` Element has been distilled from each `to`
  Element;
- `convertedFrom`: the `from` Element has been converted from each `to`
  Element into another serialisation format (GGUF states this source in
  `general.source.*`, apart from the source's own base models). A
  conversion keeps the weights, so it is also a variant: `A convertedFrom B`
  implies `B hasVariant A`, the inverse direction. Until such types exist a
  producer can only write both `B hasVariant A` and `A descendantOf B`.

Being per edge, a merge of two bases or an adapter on a quantized copy is
exact. An adapter's need for its base at run time would stay a `dependsOn`
with `runtime` scope.

The alternative is one `descendantOf` with a qualifier: a `Relationship`
subclass with a derivation-method property, like
`LifecycleScopedRelationship`'s `scope`. It degrades better for consumers
that know only `descendantOf`, but adds a class and a vocabulary, and differs
from the choice made for the dataset types.

Questions for the group: types or qualifier; whether to add inverses; and
whether the spec should state in machine-readable form that a type is a more
specific form of another, including of another's inverse (`convertedFrom` of
`hasVariant`; today only `hasDataFile`'s prose does this).

Related: #1375, #1299, #1239.
