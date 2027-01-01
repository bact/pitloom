---
Created: 2026-12-24
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: the conflicts of base models, typed, as built

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [questions.md](../steps-8-and-9-remaining/questions.md)
(questions 5, 6 and 11),
[steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md) (slices 3a,
3c), [candidate-holds-claim-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md)
(what a candidate holds), [conflict.md](../conflict.md) ("Candidate
status").

Built 2026-12-24: typed, output-neutral (slice 3a), then written as
`conflict/2` (slice 3c, after 3b). [How to read
one](../../../../docs/ai-model-formats-base-models.md#conflict-records).
`conflict/1` is left to licences, dependencies and an untyped conflict of a
library caller's; `tests/assemble/test_ai_conflicts.py` guards it.

## Statements held, one record derived

A producer holds statements only: text and claim
(`core/base_model_statements.py`), in the order met. It cannot say what
becomes of one: a caller or a card met later changes that.

| Producer | Holds |
| --- | --- |
| Every Hub relation tag read (`extract/remote/_hub_base_models.py`) | its word, claim and place, of the id it names (`base_model_tag_relations`) |
| A card that states a relation, the Hub's or a local one (there, and `enrich/_readme_base_models.py`) | its word with its claim, for each base model |
| The model file, or a caller, against the local card (`enrich/_readme_base_conflict.py`) | both sides' |
| The declared base model against a kit match (`enrich/provenance_kit/_enricher.py`) | the two |
| A library caller against the model source (`core/base_model_caller.py`) | the caller's first, what was held, the source's |
| A library caller's relation (`core/base_model_caller_relations.py`) | its word; the `converted` of the model file it took the place of |

`base_model_conflicts` (`core/base_model_conflict.py`), called by
`assemble/spdx3/_ai_conflicts.py` alone, derives the records from what the
links are drawn by: `model_bases` (the fold) and `base_relations`. There is
one record of `base_model` for a model, and one of `base_model_relation` for
a base model it links to of which two words are held or drawn, whoever
states them. All say the same word: no record, and no `agrees`.

| Statement | In the record |
| --- | --- |
| The first of each base model linked to | `selected` when alone, else `coexisting` |
| Another of the same base model: a repeat, another spelling, a match | an `agrees` entry of the first |
| Of a base model not linked to | `passed-over` |
| The model's own name | `passed-over`, with a `Note` |
| That there is none, beside a linked base model | `passed-over`, with a `Note` |
| That there is none, when none is linked to | `selected` |

The rule is `basis-order` when a detected match gave way to a declared
statement, `strength` when only a "none" or a placeholder did, else
`source-order`;
`no-rule` when nothing gave way, or nothing stands. Example: the file states
`org/a`, the card `org/b`, the weights match `gpt2` (shortened):

```json
{"field": "base_model",
 "candidate": [
  {"value": "org/a", "status": "coexisting", "source": "m.gguf", "...": ""},
  {"value": "org/b", "status": "coexisting", "source": "README.md", "...": ""},
  {"value": "gpt2", "status": "passed-over", "source": "m.safetensors",
   "...": ""}],
 "rule": {"base_model": "basis-order"}}
```

`tests/core/test_base_model_conflict_links.py` holds each record to the
links of its SBOM, over a grid of file, tags, caller, card and weights.

## A field that holds a list

`LIST_FIELDS` (`core/claim/_check_conflict.py`): `base_model` and
`base_model_relation`. `coexisting` is allowed in its one slot, and two
checks follow:

- `coexisting-with-selected`: no candidate is `selected` beside a
  `coexisting` one.
- `coexisting-rule-wrong`: the slot has a rule: `no-rule` when every
  candidate stands, another one when any was `passed-over`.

Every other field but the licence refuses `coexisting`
(`coexisting-wrong-slot`). The schema says the same
(`scripts/claim_schemas/list_field.py`).

## As written

- One writer, `add_base_model_conflicts`, for a project's models, a model's
  own SBOM and a fragment, by 3b's printer and ids: `Annotation-conflict-<n>`,
  one count per document, the metadata's first.
- The claim that stands names the rule in the record and in the package's
  entry; `no-rule` is on neither claim, only in the record's `rule`. Not so:
  a claim with a rule of its own (a Hub file's `default-branch`, no commit
  known) keeps it in both; an entry in one document and the record in a
  fragment (`loom enrich`, then `loom merge`: the merge edits no entry); the
  relation of a base model whose tag has no claim in the entry (it holds the
  first tag's, when the card states no relation; not that of a base model a
  caller names later); a statement of no base model that stands once a caller
  unset the list (the entry went with it).
- The entry credits no tag with a word it does not state: where a caller
  changes `base_model_relations`, or takes the base model out, the tag's
  claim goes, for the caller's or for that of a tag still drawn.
- A caller's own claim in the `base_model_relation` entry is the caller's
  statement, whoever it says asserts it: no second one is made. One whose
  `Value` is another word states another relation, so one is made beside it.
- One rule for a field is not true of every candidate passed over: one that
  gave way for another reason says so, `Note: passed over by strength`
  (`PASSED_NOTE`), but for the model's own name, whose `Note` says why.
- A caller's list that only leaves some out (`["o/c"]` of a card's `o/b`,
  `o/c`): the claim that stands is the card's, so the caller is in its
  `agrees` and the other's `Note` is `left out by the library caller`
  (`LEFT_OUT_NOTE`). The rule is `source-order`: the caller's list is before
  the card's.
- Which base model a relation is of: the `Note` of each candidate, `of the
  base model org/a` (`ref` is an element's id, and names no base model).
- A base model in a `Note` has the credential of its URL masked and is cut as
  a model's name is: the credential check reads none inside a note's words.
  A value, a word of relation and a name in `agrees` are masked by the
  exporter, as in every conflict record. A base model that only a `Note` names
  is written elsewhere as with no record, with its own line.
- At `minimal`, and in the comment at every detail, an entry of
  `AGREED_FIELDS` (`base_model`, `version`) a claim of which has `agrees` is
  kept (`with_agreement`); no other field's is. No code gives a `version`
  claim one yet (a lock file that agrees with a pin will). It does not keep the other entries of the source that
  agrees, as a weight match's does. Only the first row of the next
  table gives an entry that was not kept before.

## What has no record

| Case | What the SBOM says |
| --- | --- |
| One base model left, every statement naming it (rare, below) | `agrees` on the entry's claim |
| One word of relation, of every source | nothing |
| Any relation of a base model that is not linked (the card names the model itself; only a tag names it; a caller took it out) | the `Note` of the `base_model_relation` entry, on each source's claim: `finetune, quantized of the base model acme/model, which is not linked` |
| A record that breaks a rule of `conflict_problems` | nothing; `WARNING:` `[model-field-invalid/base-model-record]` |

The last is reached only by a claim string a library caller writes by hand as
the `base_model` entry, with no `Kind` or no `Asserter`
(`ClaimText("Source: my notes")`): `claims_entry` refuses one, and no reader
makes one. A card's claim is added after such an entry, which stays as it is
(`claims_entry(..., held=...)` checks only what Pitloom adds). A kit match names its file by `AiModelMetadata.source_name`, never
empty. An `agrees` whose source has no name is left out alone.

The first is rare: a statement is held only when its base model differs from
the others', so a value must be left by two linked base models written alike.
A library caller names `A` twice with the versions 1 and 2
(`base_model_details`) and gives its own words as the entry; the file names
`A`, version 1. The two have one claim, the file agrees. No order of a file,
cards and caller's lists without this gives it (6,000 random ones), and no
command line does.

Every other case that had none in slice 3a has one: a caller's relation (its
claim, `caller_claim`, is in the entry too), a model file's `converted`, a
caller's own claim whose `Value` names another base model (the caller's
claim takes its place, that one its `Note`), an unset list, and two
spellings of one base model, which share one record.

A caller's relation is told from a read one by what is held: no statement, no
tag and no relation Pitloom read (`ReadBases.relations`) has it. The last
alone does not do: a card read after the caller marks the model anew.

The caller's and the tag's relation are told apart by the tags held
(`_drawn_tags`). Keeping `base_model_relations` in `ReadBases` too would
replace one comparison there: the claim of each tag is needed all the same,
to put the entry right. Not done.

## Older faults, mended

- The claims, details and relations read beside a list go when a caller unsets
  it: a card's base models read later have the card's claim alone.
- `named by the model file only` is the `Note` of a model file's claim alone.
  Two cards that differ (the Hub's, a local one) are said as such.
- A model whose list a caller unset states none, though its Hub part
  `hf.base_model` names some: `stated_base_models` falls back to the part
  only where Pitloom read no base model (`base_models_read`).
- A relation a caller states before the model has a base model
  (`base_model_relations_at` alone) has the caller's claim once a card names
  one: it was credited to the card.

## Ruled (owner, 2026-12-24)

1. "No base model" beside a linked one is `passed-over` by `strength`
   (`RULE_NONE_GAVE_WAY`).
2. The model's own name is `passed-over` with a `Note`.
3. A relation can be `coexisting`.
4. Any relation to a base model that is not linked, one or several: the
   `Note` of the `base_model_relation` entry says the words and the base
   model. No record,
   no key, no line. The documented text of
   `[model-field-conflict/base-relation-tags]` says so.
5. Base models are never a mix of `conflict/1` and `conflict/2`.

## Ruled as built (owner, 2026-12-24)

1. **The empty list** is the value `[]` with `value_type: empty-list`. The
   ruling says `value_type` says it, and a candidate must have a value.
2. **`no-rule` when nothing stands** (a caller names only the model itself,
   or unsets the list): row 10 of the rules, "the slot is empty".
3. **What agrees keeps no location and no spelling**, as `agrees` has
   neither: a card's `https://huggingface.co/gpt2` beside a file's `Gpt2` is
   `README.md`. The `INFO:` line of a spelling says it, on stderr.
4. **The two checks above.** Reversal: one function in `_check_conflict.py`,
   one rule of the schema.
5. **The `Note` that the file alone names a base model** is dropped where
   another source agrees with it; two statements that differ only by a
   `Note` are one.
6. **Base models written alike are one candidate**: two releases a caller
   names with one text, say. It is `selected`, though two are linked to:
   the claim has nothing that tells them apart, and
   `candidate-repeated` refuses two.
7. **The `Note` of an unlinked base model's relations** is on the claim of
   each source that states one (a card's word is not put on a tag's claim),
   its first tag for tags, added to the entry when a caller's list took it
   out. The location of the other tags is not said. A caller's own relation of
   a base model it took out later, and a model file's `converted` of one a
   caller replaced, are said so too.
8. **A second line of `[model-field-conflict/card-base-models]`** for two
   cards, and the code `model-field-invalid/base-model-record`.
9. **`source-order` for a caller's shortened list**, with the caller in
   `agrees`. `no-rule` would be false (one was passed over) and is refused
   beside a `coexisting` one.
10. **A tag beside a card's Hub word has a record** (`quantized` of the card,
    `finetune` of the tag): the tag is not drawn, and said nowhere before.
    No line. Reversal: hold the tags only where the card's word leaves one.
11. **One word of relation from several sources gives no `agrees`**, though
    5a says so of a value left: nothing differed.
12. **A caller's registry claim is taken as a tag's**, not as the caller's
    own: a tag naming a placeholder is held nowhere, and could not be told
    from it.
13. **A caller who unsets a Hub model's bases removes the links too.** They
    stayed before, through `hf.base_model`.
14. **A relation's `Note` names the base model as first stated**: the display
    name `A` where the card's `org/a` came second.
15. **A caller's relation at an index with no base model yet** is of the base
    model a card adds there, as before: only where the list is as Pitloom read
    it. Of a list the caller gave, it is dropped, as before. Settled relations
    go with a list unset later: a card read after that has none of them (its
    first base model had the old one's).
16. **The `Note` of an unlinked base model does not keep a claim at
    `minimal`.** A tag's claim is always kept; a card's plain one is left out
    there with its `Note`, as before.
17. **A caller's relation to the model itself is not noted**, where the caller
    names the model as its own base model: not said before either.
