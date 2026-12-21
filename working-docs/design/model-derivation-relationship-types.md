---
Created: 2026-12-20
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Proposal: SPDX relationship types that say how a model derives from its base

See also:
[model-derivation-relationship-types/evidence.md](model-derivation-relationship-types/evidence.md)
(the numbers, how they were made, and the licence cases),
[model-derivation-relationship-types/upstream-issue-draft.md](model-derivation-relationship-types/upstream-issue-draft.md)
(the text to file with SPDX),
[sbom-format-gaps-ai-models.md](sbom-format-gaps-ai-models.md) (FG-45, the
ledger entry this answers),
[../../docs/ai-model-formats-fields.md](../../docs/ai-model-formats-fields.md)
(what Pitloom writes for `base_models` today).

Status: draft for the owner, to turn into a proposal to the SPDX AI and Core
teams. Nothing here is built; Pitloom's output is unchanged.

## 1. Problem

SPDX 3.0.1 and the 3.1-dev model have three relationship types for the
lineage of one model from another: `descendantOf` ("The `from` Element is a
descendant of each `to` Element."), its inverse `ancestorOf`, and
`hasVariant` ("Every `to` Element is a variant the `from` Element"). None
says *how* the descendant was made. A producer that knows the model is a
quantised copy, a fine-tune, an adapter or a merge can say so only in a
free-text `comment`, which no consumer is bound to read.

The method decides what a consumer may assume the derived model inherits:

- a **quantised** copy has the base's weights at lower precision: it
  inherits nearly everything (licence terms, training data, behaviour,
  known risks), with some loss of accuracy;
- a **fine-tune** changes behaviour and adds training data of its own; the
  base's licence usually still binds it;
- a **merge** combines the weights of several models, so it can carry
  several licences and several sets of training data at once;
- an **adapter** (a LoRA, for instance) holds only a small set of added
  weights: it cannot run without its base, so the base is also a runtime
  requirement.

A licence or risk check over an AI SBOM therefore needs the method per edge.
G7's AI SBOM element "model post-training technique" asks for the same fact
([g7-honesty-and-non-recordable.md](g7-honesty-and-non-recordable.md)).

## 2. What Hugging Face records

The Hub's model-card documentation
(<https://huggingface.co/docs/hub/model-cards#specifying-a-base-model>, read
2026-12-20) says:

- `base_model` in the card's metadata is "a single model ID, or a list of
  one or more base_models"; a list is how a merge names its parents;
- "The Hub will infer the type of relationship from the current model to the
  base model (`"adapter", "merge", "quantized", "finetune"`) but you can also
  set it explicitly if needed: `base_model_relation: quantized` for
  instance."
- The model release checklist
  (<https://huggingface.co/docs/hub/model-release-checklist>) shows
  `base_model_relation: quantized` for a quantised repository and a "Model
  tree showing quantized versions" on the base model's page.

What the documentation does **not** say, and this draft therefore does not
assert: how the Hub infers a relation the card leaves out (which files or
fields it reads), and the format of the computed tags. Observed, not
documented: the Hub API returns, per model, tags `base_model:<id>` and
`base_model:<relation>:<id>`, and accepts
`filter=base_model:<relation>:<id>` on `/api/models` (the FAQ says tags are
"primarily computed from the model card metadata"). The evidence page
measures how often the relation is inferred and whether adapter
repositories hold `adapter_config.json`, which is consistent with, but does
not prove, inference from repository files.

The Hub's relation is one per model, not per base: a card has one
`base_model_relation`, though the tags carry one relation per named base.
Distillation, pruning and continued pretraining have no value.

## 3. How Pitloom writes it today

- One `descendantOf` per base model, from the model's `ai_AIPackage` to the
  base's package (a stub when the document does not describe it),
  `src/pitloom/assemble/spdx3/_ai_base_model.py`, `_lineage_edges`.
- The relation, when known, as the relationship's `comment`
  `derivation: <word>` (built 2026-12-21, replacing
  `base_model_relation:<relation>`; the map is
  `src/pitloom/assemble/spdx3/model_derivations.py`): a card's
  `base_model_relation` (Hub or local) on the card's bases, `converted` on
  a GGUF file's `general.source.*` base, else a Hub tag
  `base_model:<relation>:<id>` for the base that id names, else a library
  caller's one relation for every base. The claim of
  `base_model_relation` says whether the card stated it (`declared`) or
  only a tag gave it (`inferred`)
  ([user docs](../../docs/ai-model-formats-fields.md)).
- Datasets: `src/pitloom/assemble/spdx3/dataset.py` maps a dataset's
  recorded role to a relationship type. The owner's rulings of 2026-12-20,
  being implemented on other branches:
  - SPDX 3.0.1 output writes `finetunedOn` and `pretrainedOn` as
    `trainedOn`, and `validatedOn` as `testedOn`, each with a comment naming
    the precise role (today they become `other` with a comment);
  - the role of a dataset a card lists follows each base's own relation:
    `finetune` and `adapter` give `finetunedOn`; `quantized` and `merge`
    give `trainedOn`. A role implied this way stays provisional.
- SPDX 3.1-dev has `finetunedOn` ("The `from` Element has been finetuned on
  the `to` Element(s)."), `pretrainedOn`, `validatedOn` and `evaluatedOn`
  beside the general `trainedOn` and `testedOn` (spdx-3-model PR
  [#1081](https://github.com/spdx/spdx-3-model/pull/1081), merged
  2025-10-15). That is the precedent this proposal follows: **specific types
  beside a general one**, for data. The same is missing for models.

## 4. Evidence (summary)

Full tables, queries and caveats:
[evidence.md](model-derivation-relationship-types/evidence.md).

- **GGUF study sample** (176 public GGUF repositories, November and December
  2026): Hub tags name a relation in 159; `quantized` 152, `finetune` 4,
  `adapter` 3. The card states it in only 39 (`quantized` 37, `adapter` 1,
  `finetune` 1); 137 state none. Where a card states one, the tag agrees.
- **Wider Hub sample** (10 base models: Llama, Qwen, Mistral, Gemma, Phi,
  BERT, Whisper, ViT, Stable Diffusion XL; public API, 2026-12-20): at least
  21,361 models name one as base under `finetune`, 15,131 under `adapter`,
  2,694 under `quantized` and 462 under `merge`. In 100 sampled cards the
  relation is stated in 2 and inferred by the Hub in 98; only 26 of 50
  adapters hold `adapter_config.json`; by name, 8 of 50 inferred fine-tunes
  are a quantisation, a re-upload, a packaging or a conversion.
- **Licences**: a GGUF quantisation of `meta-llama/Llama-3.1-8B-Instruct`
  (licence `llama3.1`) declares `mit`; a merge of four Llama 3.1 models, two
  read and both `llama3.1`, declares `apache-2.0`. What a reader must check
  depends on the method.

## 5. Options

### Option A: specific relationship types (recommended)

New `RelationshipType` entries, `from` the derived model `to` its base(s),
each a specialisation of `descendantOf`:

| Proposed | Definition (draft) | Hub relation |
|---|---|---|
| `finetunedFrom` | The `from` Element has been fine-tuned from each `to` Element. | `finetune` |
| `adapterOf` | The `from` Element is an adapter of each `to` Element: it adds parameters to it and cannot be used without it. | `adapter` |
| `quantizedFrom` | The `from` Element has been quantized from each `to` Element. | `quantized` |
| `mergedFrom` | The `from` Element has been merged from the `to` Elements. | `merge` |
| `distilledFrom` | The `from` Element has been distilled from each `to` Element (its teacher). | none |
| `convertedFrom` | The `from` Element has been converted from each `to` Element into another serialisation format. | none (folded into `quantized`) |

Each definition would add: "This is a more specific form of `descendantOf`."

Per edge, so mixed lineage is exact: a merge of A and B is one `mergedFrom`
with two `to`; an adapter trained on a quantised copy Q of B is `adapterOf`
Q, and Q `quantizedFrom` B.

**`convertedFrom`** (owner ruling 2026-12-21). A conversion changes the
serialisation format (safetensors to GGUF, ONNX, Core ML); the weights may
stay at the same precision or be quantised on the way. GGUF states it: the
header names the model it was converted from (`general.source.url`,
`general.source.repo_url`: "the model that was converted from", ggml
`docs/gguf.md`) apart from that model's own parents
(`general.base_model.*`, which the converter copies from the source's
card), so one file names two generations. Example:
`mradermacher/Qwen2.5-72B-Instruct-i1-GGUF` states the source
`Qwen/Qwen2.5-72B-Instruct` and the base `Qwen/Qwen2.5-72B`. In the GGUF
study, 80 of the 83 headers with `general.source.url` named a base the card
lists. A conversion that also quantises is both: a producer writes each
type it knows (two relationships on one pair), or SPDX states that one
implies the other (open question below). The Hub has no value for it and
files a GGUF conversion as `quantized`.

A converted model is another format of the same weights, so it is both a
descendant and a variant of its source (owner ruling 2026-12-21):
`convertedFrom` is a more specific form of `descendantOf`, and also of
`hasVariant` read backwards: `A convertedFrom B` implies `B hasVariant A`
(`hasVariant`: "Every `to` Element is a variant the `from` Element", so the
original is the `from`). In 3.0.1, when a source states the conversion,
Pitloom writes both edges: `original hasVariant converted`, and
`converted descendantOf original` with the comment `derivation: converted`
(ruled, not yet built). Files grouped as variants by folder alone, with no
evidence of direction, get `hasVariant` only. SPDX 3.0.1 cannot say that one
type is a more specific form of another, hence two edges rather than one
(gap FG-45 in
[sbom-format-gaps-ai-models.md](sbom-format-gaps-ai-models.md)).

**Names against SPDX patterns.** The 3.1-dev list
(<https://spdx.github.io/spdx-spec/v3.1-dev/model/Core/Vocabularies/RelationshipType/>,
and its `spdx-model.ttl`) completes "`from` (is) (a) RELATIONSHIP `to`".
Past participle plus preposition is the common form (`trainedOn`,
`copiedTo`, `packagedBy`); `From` has a precedent in `availableFrom`; `Of`
in `descendantOf`, `ancestorOf`. American spelling is the spec's
(`serializedInArtifact`), hence `quantizedFrom`.

- `adapterOf` over `adaptedFrom`: "X is an adapter of Y" names the artefact
  kind the Hub names, and says the base is needed. "Adapted from" also fits
  a fine-tune or any modification, so it would blur the very distinction
  sought.
- `finetunedFrom` beside the dataset type `finetunedOn`: one letter-pair
  apart, but the preposition is the meaning (`On` data, `From` a model), as
  `trainedOn` already reads. Spelling follows `finetunedOn` (no hyphen).

**Is there a specialisation mechanism?** No. In the 3.1-dev `spdx-model.ttl`
each relationship type is an `owl:NamedIndividual` of the class
`RelationshipType`, with a label and a comment; there is no
`skos:broader`, `rdfs:subPropertyOf` or other link between two types. The
only precedent is prose: `hasDataFile`'s definition says that for training
data, test data and others "the more specific relationship types
`configures`, `hasInput`, `hasOutput`, `hasTest`, `testedOn`, and `trainedOn`
shall be used". So a consumer that asks "what does X descend from" must know
that the six new types imply `descendantOf`: from the definitions, or from
a table the spec could publish (an open question below).

**Deferred, with reason:**

- *Pruning*: no Hub value and no case met in either sample; the weights are
  a subset, close to quantisation. Add with evidence.
- *Continued pretraining*: what differs is the data and its scale; the
  dataset types (`pretrainedOn`) say that, and the model edge is a
  `finetunedFrom` in the Hub's terms.

### Option B: `descendantOf` plus a qualifier

A `Relationship` subclass, say `DerivationRelationship`, with a property
`derivationMethod` from an open vocabulary (`finetune`, `adapter`,
`quantization`, `merge`, `distillation`, `other`), as
`LifecycleScopedRelationship` adds `scope`. That class's own description
states the aim: "This parameter lets us avoid a proliferation of
relationships".

It degrades best: a consumer unaware of the subclass still reads
`descendantOf`. Its cost: a new class, a new vocabulary and its shapes; a
consumer must read a second property to answer one question; and it departs
from the choice the AI team made for data in 3.1, where `finetunedOn` and
`pretrainedOn` became types, not a qualifier on `trainedOn`.

### Recommendation

Option A: it follows the 3.1 dataset precedent, keeps each fact on one edge,
and needs no new class. Its degradation is clean when each definition names
`descendantOf` as the general type and a producer writing 3.0.1, or wanting
the widest reach, writes `descendantOf` with the method in a comment, as
Pitloom does now. Option B's better degradation is the strongest argument
against A, and the proposal should say so.

## 6. An adapter is also a runtime requirement

SPDX 3.0.1 definitions:

- `dependsOn`: "The `from` Element depends on each `to` Element, during a
  LifecycleScopeType period."
- `hasPrerequisite`: "The `from` Element has a prerequisite on each `to`
  Element, during a LifecycleScopeType period."

An adapter's base must be loaded with it at inference: that is a run-time
dependency, so `dependsOn` in a `LifecycleScopedRelationship` with `scope`
`runtime` fits best; it is the type SBOM consumers already walk.
`hasPrerequisite` is undefined beyond its name and suits a condition to meet
beforehand (install or configure) better than a thing loaded together.
`adapterOf` states lineage, `dependsOn` states need; a producer can write
both. Ruled by the owner (2026-12-21): Pitloom writes the `dependsOn`
(runtime) from an adapter to its base now, beside its `descendantOf`. Open
for SPDX: whether `adapterOf` should imply the dependency by definition.

## 7. Mapping

| Hub relation | SPDX 3.0.1 today (Pitloom) | Proposed type | Dataset role, 3.0.1 | Dataset role, 3.1 |
|---|---|---|---|---|
| `finetune` | `descendantOf`, comment `derivation: finetune` | `finetunedFrom` | `trainedOn` + comment | `finetunedOn` |
| `adapter` | `descendantOf`, comment `derivation: adapter` | `adapterOf` (+ `dependsOn`, runtime; Pitloom writes the `dependsOn` now) | `trainedOn` + comment | `finetunedOn` |
| `quantized` | `descendantOf`, comment `derivation: quantized` | `quantizedFrom` | `trainedOn` | `trainedOn` |
| `merge` | `descendantOf`, comment `derivation: merge` | `mergedFrom` | `trainedOn` | `trainedOn` |
| none stated | `descendantOf`, no comment | `descendantOf` | as recorded | as recorded |
| (distillation) | `descendantOf` | `distilledFrom` | as recorded | as recorded |
| (conversion; GGUF `general.source.*`) | `descendantOf`, comment `derivation: converted` | `convertedFrom` (+ `quantizedFrom` when quantised) | as recorded | as recorded |

The dataset columns are the 2026-12-20 rulings: a dataset listed on a
quantised or merged model's card is the base's training data as far as the
card says, hence `trainedOn`.

## 8. What Pitloom does meanwhile

Nothing changes until SPDX adopts types. Pitloom keeps the precise relation
(the claim, and the `derivation: <word>` comment) and writes
`descendantOf`. Adoption is one column: the relationship type in
`RELATION_TO_RELATIONSHIP` (`assemble/spdx3/model_derivations.py`, shaped
like the dataset-role map), used by `_lineage_edges` when Pitloom writes SPDX 3.1 (roadmap: SPDX 3.1 output beside
3.0.1, issue #147). Until then the comment's prefix is the stable key a tool
can match.

## 9. Open questions

For the owner:

1. Ruled (2026-12-21): one issue with six types, the four the Hub has,
   `distilledFrom` and `convertedFrom`.
2. Ruled (2026-12-21): yes. A relation the card states
   (`base_model_relation`) is the originator's, `declared`; one only a Hub
   tag `base_model:<relation>:<id>` gives is another party's, `inferred`;
   each recorded as the claim of `base_model_relation` on the model's
   package (98 of 100 sampled relations were inferred, some by name
   wrongly: evidence, section 2.2).
3. Ruled (2026-12-21): yes, `dependsOn` (runtime) for an adapter's base,
   in 3.0.1 now (section 6).

For the SPDX AI team:

1. Types (A) or a qualifier (B)?
2. Inverses (`quantizedTo`, ...) as `ancestorOf` pairs with `descendantOf`,
   or one direction only?
3. Should the spec publish the "more specific form of" links in machine
   form (a `skos:broader` in the ontology), for this and for `hasDataFile`?
   Such a link must also be able to name an inverse: `convertedFrom` is a
   more specific form of `descendantOf` and of the inverse of `hasVariant`
   (`A convertedFrom B` implies `B hasVariant A`), and `hasVariant` has no
   named inverse type.
4. Should a producer write `descendantOf` as well as the specific type, for
   consumers that know only `descendantOf`?
5. Scope: `from` and `to` any `Element`, or `ai_AIPackage` (a dataset can be
   distilled or merged too)?
6. A conversion that also quantises: two relationships (`convertedFrom`,
   `quantizedFrom`) on one pair, or one implying the other?

## 10. Upstream

No issue or pull request in `spdx/spdx-3-model` proposes model derivation
types (searched 2026-12-20 for `descendantOf`, fine-tune, quantized,
quantization, merge, adapter, lineage, base model). Related:
[#1081](https://github.com/spdx/spdx-3-model/pull/1081) (the dataset types,
merged), [#1375](https://github.com/spdx/spdx-3-model/issues/1375) and
[#1299](https://github.com/spdx/spdx-3-model/issues/1299) (worked examples of
training versus fine-tuning; both link a tuned model to its data and to a
fine-tuning `Build`, not to its base by a typed edge),
[#1239](https://github.com/spdx/spdx-3-model/issues/1239) (inputs of an ML
model, "base weights" among them).

The draft issue text:
[upstream-issue-draft.md](model-derivation-relationship-types/upstream-issue-draft.md).
