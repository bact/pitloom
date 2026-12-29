---
Created: 2026-12-21
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model derivation mapping and the slice-5 rulings

> Superseded in part: 0.26.0 writes no provenance form of 0.25.2 or
> earlier, and only its credential check reads one (to stop too) (the `pitloom.dev` schemas, `conflict/1`, `fields/1`, the
> `Source: X | Method: Y` strings); what follows about them is history.

See also: [README.md](README.md) (the decision log),
[slice-5.md](slice-5.md) (several base models, the fold),
[slice-5-follow-ups.md](slice-5-follow-ups.md),
[model-derivation-relationship-types.md](../../design/model-derivation-relationship-types.md)
(the proposed SPDX types; its section 9 question 2 is ruled here),
[sbom-format-gaps-ai-models.md](../../design/sbom-format-gaps-ai-models.md)
(FG-45, the format gap this mapping works around).

What was built, each choice with the alternative not taken and what a
user sees change.

## 1. One table maps a derivation to edges

`src/pitloom/assemble/spdx3/model_derivations.py` holds
`DERIVATION_EDGES`, keyed by (relation word, output format version); each
row is a tuple of `EdgeSpec(rel_type, reverse, comment, scope)`. Every
route that relates a model to a base model (the model's own document and
an enrichment fragment, both through `_ai_base_model.py`) reads it.

| Word | SPDX 3.0.1 edges |
| --- | --- |
| `finetune` | `model descendantOf base`, comment `derivation: finetune` |
| `adapter` | `model descendantOf base`, comment `derivation: adapter`; `model dependsOn base` (LifecycleScopedRelationship, scope `runtime`), no comment |
| `quantized` | `model descendantOf base`, comment `derivation: quantized` |
| `merge` | `model descendantOf base`, comment `derivation: merge` |
| `converted` | `model descendantOf base`, comment `derivation: converted`; `base hasVariant model`, no comment |
| none stated | `model descendantOf base`, no comment |
| another word | `model descendantOf base`, comment `derivation: <word>` |

- The comment is written only where the version has no exact type
  (owner ruling): `descendantOf` says "derived", not how. `dependsOn`
  runtime and `hasVariant` are exact, so they carry none.
- Several words for one base are one `descendantOf` whose comment names
  each, in table order (`derivation: quantized, converted`).
- Only the 3.0.1 column is written. A second column, `PROPOSED`
  (`relationship_edges.py`), holds the exact type for each word 3.0.1
  writes with a comment, never written: the types Pitloom proposes
  (`finetunedFrom`, `adapterOf`, `quantizedFrom`, `mergedFrom`,
  `convertedFrom`; `distilledFrom` has no source word yet), one exact
  edge per word, plus the adapter's `dependsOn` and the conversion's
  `hasVariant`; for the dataset roles, SPDX 3.1's `finetunedOn`,
  `pretrainedOn`, `validatedOn`, `evaluatedOn`. A later version's column
  copies it once a type is accepted.
- Alternative not taken: a per-word comment prefix
  `base_model_relation:<word>` (the old form, removed everywhere, no
  alias). `derivation:` names the concept, not Pitloom's field name, and
  stays right once the words grow past the Hub's four.
- Alternative not taken: a column of comments on a flat word -> type
  mapping. A conversion and an adapter need two edges each, so a row is a
  list of edges.

User sees: every base-model edge's comment changes from
`base_model_relation:<word>` to `derivation: <word>`; an adapter gains
a `dependsOn` runtime edge; a conversion gains `base hasVariant model`.

### Conversion: descendantOf plus hasVariant (owner ruling)

A converted model (GGUF from safetensors) is both derived from and a
variant of the original. SPDX 3.0.1 has no type saying "converted from",
and nothing that says `convertedFrom` is a form of `hasVariant`; writing
both edges states both facts. Direction matters: `hasVariant` runs from
the original (`from`) to the converted model (`to`), the opposite of
`descendantOf`. Only `converted` gets it. When another rule already drew
the same `hasVariant` between the same two elements (for a rule that
draws one, #763), the edge is not written twice (`_holds_edge`): edge
identity is (from, type, to), deterministic.

### Adapter: dependsOn runtime

An adapter (LoRA) cannot run without its base. `dependsOn` binds no end
type in the 3.0.1 bindings; both ends are `ai_AIPackage`, which is a
`software_Package`, the type a runtime dependency names elsewhere.

### One table shape for derivations and dataset roles

Owner ruling 2026-12-21 ("relationship consistency"): model-dataset roles
and model-model derivations share one table shape and one comment
builder. `relationship_edges.py` holds `EdgeSpec`, the `EdgeTable` alias
(keyed by (word, output version)), `prefixed_comment()` (prefix plus the
words, comma-separated, in table order then the rest sorted) and
`table_edges()` (merges the specs by type, direction and scope).
`DERIVATION_EDGES` and `DATASET_ROLE_EDGES` are both such tables; the
comments are `derivation: <word>` and `dataset role: <role>[, ...]`. A
weight match takes the same shape (owner ruling 2026-12-21):
`WEIGHT_MATCH_EDGES` in `model_matches.py`, one row, written in 3.0.1 as
`other` with the comment `weight match: sharesWeightsWith`, its proposed
column the symmetric `sharesWeightsWith` (FG-40). Not `descendantOf`:
the kit measures weight similarity, not direction or lineage. The old
comment `shares-weights-with` is gone, no alias. A
comment appears only where the version has no exact type; why the type
written is the nearest true one is in the docs and the format-gap ledger
(FG-44, FG-45), not in the comment. `evaluatedOn` is `testedOn` with its
comment, as `validatedOn` is. A blank dataset role stays `other`,
commented `no role stated` (it names no word to prefix).

`tests/assemble/test_relationship_consistency.py` checks every role,
word and the weight match together: every inexact row has a proposed
exact type in lowerCamelCase, every prefix is plain lowercase words and a
colon; the ends' types per direction (`hasVariant` from the base),
the `dependsOn` runtime scope, the comment rule, one dataset edge set on
the CLI, library, hook, a fragment merge and the `loom` SDK, the same
bytes twice.

## 2. A GGUF's general.source is a declared base

`general.source.repo_url` (else `general.source.url`) is the repository the
model was converted from: a base model with relation `converted`, its own
claim (`Kind: artifact-content`, location the key). It folds with a card's
base of the same model (one stub). `general.base_model.count = 0` with a
source still yields the source.

- Alternative not taken: a `general.source.*` value as a plain
  `extra_data` string. It states lineage; the reader records it as such.

User sees: a GGUF converted from a Hub repository gains a
`descendantOf` + `hasVariant` pair to that repository's stub, on every
surface that reads the file (`loom model`, `loom project`, the library,
the Hatchling hook).

## 3. Card and model file: union, the difference recorded

`loom model --enrich` / `loom enrich` with a README: the model's base
models are the union of the file's and the card's. Where both state a
set and the folded sets differ, a `conflict/1` annotation records each
side and `WARNING: FILE=...: model card and model file differ on <n> base
model(s); all linked, the difference recorded
[model-field-conflict/card-base-models]`.

- Absent on either side is no conflict; a count of 0 is a statement (a
  file saying `general.base_model.count = 0` against a card naming two
  differ on 2).
- The card's relation (`base_model_relation`) applies only to the card's
  bases when the card names any. A base only the file names gets the
  label "named by the model file only: a probable base model of the model
  it was converted from" in the conflict record (a GGUF's
  `general.base_model.*` names the bases of the original, not of the
  conversion), except when the file states the relation `converted`
  itself. A card naming none, only the model itself, or stating
  `base_model: []`: section 3a.
- Alternative not taken (the old rule): the card's bases replace the
  file's, or are dropped with an INFO. Both lose a stated fact.

User sees: the `card-base-models` INFO lines are gone; one WARNING per
model where the sides differ, and every base either side names is
linked.

Credentials (slice-5 question 2, rechecked on a run): a base model URL
holding a credential, in the file's entry, its `general.source.*` or the
card, is still said once per value with the line
`docs/message-codes-url-credentials.md` documents
(`[credentials-unsafe/written]`); where a conflict record holds it, the
line's pointer names the record's candidate (the first place the SBOM
writes it) instead of the GGUF metadata annotation.

## 3a. A card relation with no card base (owner ruling 2026-12-21, option C)

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-08 to R-09
([lineage and datasets](open-rulings/lineage-and-datasets.md)).

Where a local card's `base_model_relation` applies depends on whether the
card names base models:

- The card names some the SBOM draws (`base_model`): the relation is of
  the card's bases only (section 3). A base only the model file names
  gets none.
- The card names none (no `base_model`; or, owner ruling 2026-12-21
  round 3, only the model itself, decided after dropping self and blank
  names, `_draws_any`): the relation is of each base model the model
  file names that the SBOM draws and no source states a relation of (a
  GGUF `converted` source, a library caller's one relation stand). Its
  claim carries the fixed `Note` `relation from the card, which names no
  base model` (`CARD_NO_BASE_RELATION_NOTE`); the `descendantOf` comment
  is `derivation: <word>` as usual. A card naming only the model itself
  still adds that statement, so the assembler's
  `model-field-invalid/own-base` warning fires as on main.
- The card names none and every base the SBOM draws already has a
  relation (round 3): the claim is recorded, on no edge, with the `Note`
  `relation from the card, which names no base model, not applied: each
  base has a relation` (`CARD_UNAPPLIED_RELATION_NOTE`), and an
  enrichment field. The same when the SBOM draws no base model at all
  (`..., not applied: no base model drawn`, `CARD_NO_BASE_DRAWN_NOTE`):
  the ruling named the first case; leaving the second silent would drop
  the claim a card naming only the model itself recorded before.
- `base_model: []` (round 3): the card states there is no base model.
  Its relation is put on no edge, the file's bases included; the claim
  is recorded with the `Note` `the card states no base model`
  (`CARD_STATES_NO_BASE_NOTE`). A list of only blank entries reads as
  absent (`card_base_models` returns `None` for it, the tri-state
  helper's rule), so the bullet above applies.
- The joiner inside a `Note` is `, `: the dataset role's `Note` already
  joins the relation claim's with it, and a `;` is written `\u003b` in a
  provenance comment.
- The dataset role the relation implies
  (`core/dataset_roles.implied_dataset_role`) follows the same rule,
  stays `inferred`, and its `Note` ends with the relation claim's
  (`derivation: finetune (card-stated), relation from the card, which
  names no base model`). For a claim recorded on no edge the role
  still follows what the claim states (owner ruling 2026-12-21, round
  3: `finetune` gives `finetunedOn`, `inferred`, citing the card's
  claim), but only when no drawn base's relation implies one; the
  card's unapplied claim is never cited for a drawn base's relation (a
  library caller's `finetune` beside a card's `merge` keeps a role with
  no claim). The enricher passes the relation as `unapplied`
  (`CardBases.unapplied`): the claim carries no value.
- A fragment (`loom enrich`) adds it to the base document's edge: the run
  reports the statements it related and the word
  (`EnrichmentResult.related_held`), and the fragment restates the edge
  (section 7).

Alternatives not taken:

- A: the relation is of every base model either source names, whatever
  the card names. It puts a card's relation on a base only the GGUF file
  names, the base of the original a conversion came from (section 3).
- B: the relation is of the card's bases only, a card naming none
  stating it of nothing. It drops a fact the card states whenever a card
  carries `base_model_relation` without `base_model`, common on
  hand-written cards.

## 4. Relation provenance (section 9 question 2, ruled 2026-12-21)

- The card's `base_model_relation`: `Asserter: originator`,
  `Basis: declared`, location `#/base_model_relation`.
- A Hub tag only (`base_model:<relation>:<repo>`): `Asserter:
  other-party`, `Basis: inferred` (the Hub may have inferred it).
- The claim sits on the model package field `base_model_relation`: one
  entry per model, its claims one per source that stated a relation,
  read beside the edges of every base model. Alternative not taken: a
  claim on each relationship. It would say which base each source's
  relation is of, but a fragment merge cannot amend an edge's claim yet
  (section 9), and every other base-model claim is on the model's
  fields.
- `hf.base_model` holds the card's whole list, its claim at
  `#/base_model` (was the first entry only, at `#/base_model/0`).

## 5. A Hub tag naming no stated base (question 4)

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-10 ([lineage
and datasets](open-rulings/lineage-and-datasets.md)).

A relation tag whose repository is no base the model states is on no
edge. Coded INFO, once per model:
`INFO: FORMAT=... FILE=...: <n> Hub relation tag(s) name no base model
the model states, the first <repo>; not linked
[model-field-conflict/base-relation-tag]`. A fragment route says nothing
(the model's own document said it).

- Alternative not taken: apply the tag's relation to the only stated
  base. A renamed repository is the likely cause, but a guess is not a
  claim.

Two tags naming one stated base with two relations (in two spellings,
`base_model:quantized:O/B` and `base_model:finetune:o/b`, or one spelling
twice), the card stating no relation (#762 review): the first tag's
relation, in the Hub's tag order, is on the edges (deterministic, as
before), now said. One coded INFO per model:
`INFO: FORMAT=huggingface FILE=...: the Hub's relation tags state two relations
of <n> base model(s), the first <base>; the first tag's kept: '<kept>'
[model-field-conflict/base-relation-tags]`, and one `conflict/1` record
of `base_model_relation` per such base model, each tag's relation with
its tag's claim (`#/tags/<i>`, `other-party`, `inferred`), the kept one
first. Found where the tags are read (`_hub_base_models.py`, the only
source of relation tags); a card relation, a single relation or tags
naming no stated base give none.

- Alternative not taken: drop both relations (no comment). The first
  tag is as good a guess as the Hub gives, and the record keeps the
  other.

## 6. Unknown card relation words

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-11 ([lineage
and datasets](open-rulings/lineage-and-datasets.md)).

Built (#820, R-11): a card `base_model_relation` value outside the four Hub
words (read in any letter case, `hub_relation`; a changed case has `Change:
form` on the claim) is recorded as spelt (section 1, "another word"):
`derivation: distill`, with its claim and no implied dataset role. It is
attacker text: white space collapsed to one line, cut as a model's name is
(`cap_model_name`, said, `Change: cut` on the claim), its `;` and `,` escaped
in the comment. Beside a Hub tag of the same base model it does not hide the
tag's word (nor does a card's `converted`, which only a GGUF source states as
its own: `leaves_no_tag`): both are in the comment, each with its claim, and the tag's gives
the dataset role. A blank word is
absent; a value that is no text is `card-malformed`. A Hub card whose
`base_model` is `none`, `[]`, a placeholder or the model itself has its
relation recorded of none, with the local route's `Note`, and so has one with
no `base_model` when the Hub adds no `base_model:` tag; with one, it is left to
the tags. A placeholder (`unknown`, `n/a`) or `none` states no relation, one
`INFO:` (`model-field-invalid/base-placeholder`): the owner's default for a
placeholder base model, applied to the word. A Hub tag is read as a relation
tag only with one of the four words, since any other
`base_model:<word>:<id>` may be something else.

A stated base model that is a placeholder is read by the same row
(`core/base_model_words.py`, value-strength row `base-model`): `UNKNOWN`,
`NOASSERTION` and `N/A` draw nothing and the next source is asked; `none`
beside no base model is `base_model: []`; `[none, org/x]` keeps `org/x`.
`gguf-py` writes a card's `N/A` as `https://huggingface.co/N/A`, so a Hub URL
is read by the id it names.

## 7. A fragment and a base the base document drew

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-12 ([lineage
and datasets](open-rulings/lineage-and-datasets.md)).

Built (#820, R-12). When the card states a relation of a base model the base
document drew (it names that base, or names none: section 3a) and the file
does not, `loom enrich` / `enrich_model()` restates `descendantOf` with
`derivation: <word>` (an adapter's also `dependsOn`), and the merge folds it
into the base document's edge: [fragment-relationship-amend.md, The enrich
route](../fragment-relationship-amend.md#the-enrich-route-built-000). A base
only the card names is drawn by the fragment with its relation. A card
relation recorded on no edge (section 3a) relates no base: the fragment
carries its claim in the enrichment record and says nothing.

## 8. Format gap

The ledger entry is FG-45 in
[sbom-format-gaps-ai-models.md](../../design/sbom-format-gaps-ai-models.md)
(the brief said FG-19; FG-45 is the model-derivation entry). Its
"Pitloom today" now names the table and the comment form.

## 9. Follow-ups (not in this PR)

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-13 to R-14
([lineage and datasets](open-rulings/lineage-and-datasets.md)).

- q1(d) / #766-10: built (#820, R-13), `core/base_model_caller.py`. A
  model holds the base models as Pitloom read them (`base_models_read`);
  others are a library caller's. The caller's are drawn, each with an
  `sbom-author` claim (one the source also states keeps the source's), and
  a difference by the fold is one `conflict/1` record.
- Online Hub rename lookup: resolve a relation tag's repository through
  the Hub's redirect to match a renamed stated base, instead of the INFO
  of section 5.
- A later SPDX version's column in `DERIVATION_EDGES`, once a proposed
  type is accepted.
