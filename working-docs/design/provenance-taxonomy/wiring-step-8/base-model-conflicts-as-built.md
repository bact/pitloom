---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: the conflicts of base models, typed, as built

See also: [questions.md](../steps-8-and-9-remaining/questions.md)
(questions 5, 6 and 11),
[steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md) (slices 3a,
3c), [candidate-holds-claim-as-built.md](candidate-holds-claim-as-built.md)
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
| Hub tags with two relations of one base model (`extract/remote/_hub_base_models.py`) | the tags, for each base model |
| A card that states a relation, the Hub's or a local one (there, and `enrich/_readme_base_models.py`) | its word with its claim, for each base model |
| The model file, or a caller, against the local card (`enrich/_readme_base_conflict.py`) | both sides' |
| The declared base model against a kit match (`enrich/provenance_kit/_enricher.py`) | the two |
| A library caller against the model source (`core/base_model_caller.py`) | the caller's first, what was held, the source's; its relation of a base model |

`base_model_conflicts` (`core/base_model_conflict.py`), called by
`assemble/spdx3/_ai_conflicts.py` alone, derives the records from what the
links are drawn by: `model_bases` (the fold) and `base_relations`. There is
one record of `base_model` for a model, and one of `base_model_relation` for
a base model it links to.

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
  entry; `no-rule` is on neither claim, only in the record's `rule`.
- One rule for a field is not true of every candidate passed over: one that
  gave way for another reason says so, `Note: passed over by strength`
  (`PASSED_NOTE`), but for the model's own name, whose `Note` says why.
- Which base model a relation is of: the `Note` of each candidate, `of the
  base model org/a` (`ref` is an element's id, and names no base model).
- A base model in a `Note` has the credential of its URL masked and is cut as
  a model's name is: the credential check reads none inside a note's words.

## What has no record

| Case | What the SBOM says |
| --- | --- |
| One value left, every statement naming it | `agrees` on the entry's claim |
| The relations tags state of a base model that is not linked (the card names the model itself; a caller took it out) | the `Note` of the `base_model_relation` entry: `finetune, quantized of the base model acme/model, which is not linked` |
| A record that breaks a rule of `conflict_problems` (a kit match of a model with no file name: `source-missing`) | nothing; `WARNING:` `[model-field-invalid/base-model-record]` |

Every other case that had none in slice 3a has one: a caller's relation (its
claim, `caller_claim`, is in the entry too), a model file's `converted`, a
caller's own claim whose `Value` names another base model (the caller's
claim takes its place, that one its `Note`), an unset list, and two
spellings of one base model, which share one record.

A caller's relation is told from a read one by what is held: no statement, no
tag and no relation Pitloom read (`ReadBases.relations`) has it. The last
alone does not do: a card read after the caller marks the model anew.

## Two older faults, mended

- The claims, details and relations read beside a list go when a caller unsets
  it: a card's base models read later have the card's claim alone.
- `named by the model file only` is the `Note` of a model file's claim alone.
  Two cards that differ (the Hub's, a local one) are said as such.

## Ruled (owner, 2026-12-24)

1. "No base model" beside a linked one is `passed-over` by `strength`
   (`RULE_NONE_GAVE_WAY`).
2. The model's own name is `passed-over` with a `Note`.
3. A relation can be `coexisting`.
4. The relations to a base model that is not linked: the `Note` of the
   `base_model_relation` entry says the words and the base model. No record,
   no key, no line. The documented text of
   `[model-field-conflict/base-relation-tags]` says so.
5. Base models are never a mix of `conflict/1` and `conflict/2`.

## Taken, owner to confirm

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
7. **The `Note` of an unlinked base model's relations** is on the claim of the
   first tag, added to the entry when a caller's list took it out. The
   location of the other tags is not said.
8. **A second line of `[model-field-conflict/card-base-models]`** for two
   cards, and the code `model-field-invalid/base-model-record`.
