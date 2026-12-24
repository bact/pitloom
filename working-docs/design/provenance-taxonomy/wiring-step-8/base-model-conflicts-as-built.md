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

Built 2026-12-24, output-neutral: each conflict of `base_model` and
`base_model_relation` is held as a `ConflictRecord`; an SBOM still has
`conflict/1`, byte for byte. Slice 3c writes `conflict/2` from what is held.

## The producers

Each held `conflict/1` candidates only (`UntypedConflict`) before.

| Producer | Statuses | Rule |
| --- | --- | --- |
| Two Hub tags with two relations of one base model (`extract/remote/_hub_base_models.py`), one record for each base model | the first tag `selected`, each other `passed-over` | `source-order` |
| The model file, or a caller, against the local card (`enrich/_readme_base_conflict.py`) | every statement `coexisting` | `no-rule` |
| The declared base model against a kit match (`enrich/provenance_kit/_enricher.py`) | the declared one `selected`, the match `passed-over` | `basis-order` |
| A library caller against the model source (`core/base_model_caller.py`); on no page before | the caller's `selected`, `coexisting` when several; what the caller does not state `passed-over` | `source-order`; `no-rule` when nothing gave way |

`assemble/spdx3/_ai_weight_match.py` only prints what is held. A
`Not Matched` compare makes no record (question 6).

The records are built in `core/base_model_conflict.py` (`union_conflict`,
`match_conflict`, `caller_conflict`) and `_relation_conflict` of the Hub's
module; `held_conflict` (`core/field_conflict.py`) checks each. The union,
as `conflict/2` will write it (shortened):

```json
{"field": "base_model",
 "candidate": [
  {"value": "org/a", "status": "coexisting", "slot": "base_model",
   "source": "m.gguf", "kind": "artifact-content", "...": ""},
  {"value": "org/b", "status": "coexisting", "slot": "base_model",
   "source": "README.md", "kind": "card", "...": ""}],
 "rule": {"base_model": "no-rule"}}
```

## A field that holds a list

`LIST_FIELDS` (`core/claim/_check_conflict.py`) names it: `base_model`
alone. `coexisting` is allowed in its one slot, and two checks follow:

- `coexisting-with-selected`: no candidate is `selected` beside a
  `coexisting` one.
- `coexisting-rule-wrong`: the slot has a rule: `no-rule` when every
  candidate stands, another one when any was `passed-over`.

Every other field but the licence still refuses `coexisting`
(`coexisting-wrong-slot`). The schema says the same
(`scripts/claim_schemas/list_field.py`); a test puts every two and three
statuses with four rules to both.

## Held untyped still

- The `base_model` entry keeps no claim for each base model (an entry that
  is no claim; met only by a model built by hand).
- A claim that states another value than its base model's text.
- A caller's conflict joined with one held untyped.
- A record that `conflict_problems` refuses, with its `DEBUG` line. None
  was met in the comparison of the two trees.

## Taken, owner to confirm

1. **The empty list** is the value `[]` with `value_type: empty-list`. The
   ruling says `value_type` says it, and a candidate must have a value.
2. **A statement that there is no base model is `coexisting` in the union**
   too, beside the base models it denies: the ruling makes no exception.
3. **A Hub tag that repeats a relation** is a `passed-over` candidate of its
   own, also when it repeats the first's. Reason: it has its own location,
   which an `agrees` entry has no place for, and `conflict/1` lists it.
4. **The caller's statuses and rule**, which no ruling names. Nearest:
   question 13 (what stands `coexisting`, what gave way `passed-over`, by
   `source-order`). A base model the source spells in another way is
   `passed-over`.
5. **A kit match beside a base model whose claim is not `declared`** has
   `source-order`: `basis-order` tells `declared` from `detected` only.
6. **The two checks above.** Reversal: one function in `_check_conflict.py`,
   two lines of the schema.
7. **`base_model_relation` is no list**: a record is of the relation of one
   base model, which takes one value.
8. **The caller's record takes in every conflict held before it**, so the
   caller's base model is always the first candidate. Before, a typed one
   would have been written first; none was typed.
9. **The `Note` of a base model only the file states** stays in its claim;
   two statements that differ only by it are one.

## Open for slice 3c

- **Two records of one field.** A union and a kit match, or a caller's
  record and then a card's, are two held records: their rules differ. One
  base model is then `coexisting` in one and `selected` in the other.
  `conflict/1` joins both in one list. Recommended, as question 13: one
  record, the values that stand `coexisting`, the match `passed-over` by
  `basis-order`.
- **A relation's record does not say which base model it is of**, as
  `conflict/1` does not.
- **The role in `conflict/1`** is `declared` for a Hub tag, whose asserter
  is `other-party`, and for a caller's base model beside a kit match, which
  is `sbomAuthorSupplied` elsewhere. Kept as it was; `conflict/2` has the
  asserter and no role.
