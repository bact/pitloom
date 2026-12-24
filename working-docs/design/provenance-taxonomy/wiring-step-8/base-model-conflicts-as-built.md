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

Built 2026-12-24, output-neutral. An SBOM still has `conflict/1`, byte for
byte; the typed record of each conflict of `base_model` and
`base_model_relation` is made and checked where that is written. Slice 3c
writes it as `conflict/2`.

## Statements held, one record derived

A producer holds statements only: text, claim and `conflict/1` candidate
(`core/base_model_statements.py`), in the order met. It cannot say what
becomes of one: a caller or a card met later changes that.

| Producer | Holds |
| --- | --- |
| Hub tags with two relations of one base model (`extract/remote/_hub_base_models.py`) | the tags, for each base model |
| A card that states a relation, the Hub's or a local one (there, and `enrich/_readme_base_models.py`) | its word with its claim, for each base model; never in `conflict/1` |
| The model file, or a caller, against the local card (`enrich/_readme_base_conflict.py`) | both sides' |
| The declared base model against a kit match (`enrich/provenance_kit/_enricher.py`) | the two |
| A library caller against the model source (`core/base_model_caller.py`) | the caller's first, what was held, the source's |

`base_model_conflicts` (`core/base_model_conflict.py`), called by
`assemble/spdx3/_ai_weight_match.py` alone, derives the records from what the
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

## No record is made

`conflict/1` is written as before. With a `DEBUG` line:

- The entry keeps no claim for each base model: one that is no claim, or one
  whose base models a caller unset before a card was read (the entry then
  keeps the old claims too, a fault of its own: slice 3c mends it).
- A claim that states another value than its base model's text.
- A relation that no card and no tag states of that base model: a library
  caller's, or a model file's `converted`. No other claim is made to say it.
- One candidate is left, the others all agreeing: `conflict/2` needs two.
- The record breaks any other rule of `conflict_problems`. Met once, in a
  test harness: `source-missing`, a kit match of a model with no file name.

With none, silently:

- The relation to a base model that is not linked to: a caller dropped it,
  or it never was (a card that names the model itself, with two tags).
- The tags of a second spelling of one base model: the first has the record.

## Taken, owner to confirm

1. **The empty list** is the value `[]` with `value_type: empty-list`. The
   ruling says `value_type` says it, and a candidate must have a value.
2. **"None" beside a linked base model is `passed-over` by `strength`.**
   Rule 1 is worded for a placeholder that gives way; here a real value
   overrides a "none". The word is one constant, `RULE_NONE_GAVE_WAY`.
3. **The model's own name is `passed-over` with a `Note`**, with no
   eligibility rule. `not-comparable` is the other choice.
4. **A relation can be `coexisting`** (`base_model_relation` in
   `LIST_FIELDS`). A card's word that the Hub does not define stands beside
   the first tag's: measured, one `descendantOf` with the comment
   `derivation: finetune, distill`.
5. **`no-rule` when nothing stands** (a caller names only the model itself,
   or unsets the list): row 10 of the rules, "the slot is empty".
6. **A relation to a base model linked to no more has no record**: nothing in
   the SBOM is of it.
7. **What agrees keeps no location**, as `agrees` has none: two Hub tags of
   one relation are the first, and one `agrees` entry of the same source.
8. **The two checks above.** Reversal: one function in `_check_conflict.py`,
   one rule of the schema.
9. **The `Note` that the file alone names a base model** is dropped where
   another source agrees with it; two statements that differ only by a
   `Note` are one.
10. **Base models written alike are one candidate**: two releases a caller
    names with one text, say. It is `selected`, though two are linked to:
    the claim has nothing that tells them apart, and
    `candidate-repeated` refuses two.

11. **One rule for a slot is not true of every candidate passed over.** A
    record has one rule for the field. A card that names the model itself
    gives `source-order`, though no order of sources decided: the
    candidate's `Note` says why. A kit match beside a caller's choice gives
    `basis-order`, though two declared values gave way by `source-order`:
    nothing says so.

## Open for slice 3c

- **What to write for a conflict with no record** (the list above):
  `conflict/1` has it today.
- **A relation's record does not say which base model it is of**, as
  `conflict/1` does not.
- **The role in `conflict/1`** is `declared` for a Hub tag, whose asserter
  is `other-party`, and for a caller's base model beside a kit match, which
  is `sbomAuthorSupplied` elsewhere. Kept; `conflict/2` has the asserter.
- **Two older faults** that change output when mended:
  [slice 3c](../steps-8-and-9-remaining.md).
