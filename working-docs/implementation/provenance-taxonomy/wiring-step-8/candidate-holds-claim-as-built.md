---
Created: 2026-12-23
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: Q13 b and Q17 as built, a candidate holds its claim

See also: [questions-7-to-12.md](../../../design/provenance-taxonomy/wiring-step-8/questions-7-to-12.md) (Q13),
[questions-17-to-18.md](../../../design/provenance-taxonomy/wiring-step-8/questions-17-to-18.md) (Q17, Q18),
[rulings-14-18-as-built.md](rulings-14-18-as-built.md) (slice 1, which
this completes), [conflict.md](../../../design/provenance-taxonomy/conflict.md) ("Candidate status"),
[steps-8-and-9-remaining.md](../../../design/provenance-taxonomy/steps-8-and-9-remaining.md) (slice 2).

Built 2026-12-23, output-neutral: the records are held as ruled and no
SBOM changes. `conflict/1` is written as before; slices 3b, 7a and 10 write
`conflict/2` from what is held.

The slot words here are those of 2026-12-24 (`license_declared`); when this
was built they were `declared_license` and `concluded_license`.

## Q13 (b, then A): what a candidate holds

`Candidate` (`core/claim/_records.py`) is `claim`, the whole `Claim`, and
its own `status`, `slot`, `ref`, `value_type`, `fragment` and
`eligibility_rule`. The record stays flat: the claim's keys beside those.

- **One field list.** The printer calls `claim_record` on the claim and
  adds the candidate's own keys, which it reads from the class; the parser
  hands every other key to the claim record's own reader. No list of claim
  keys is copied, so a key added to a claim is in a candidate. A test
  prints a claim with every optional part both ways, and fails when a new
  key is not set in it.
- **The checks** (`core/claim/_check_conflict.py`) run `claim_problems` on
  the claim of a candidate, so R11 to R13, `written`, `change` and
  `agrees` are checked too, and that it has a value. One finding is left
  out, `reason-not-allowed`: a source that only names a licence gives a
  value and a reason (`near-miss`).
- **`rule` and `reason` are the claim's own.** The rule that shut a
  candidate out is `eligibility_rule` (`not-comparable`). It stands on a
  `passed-over` candidate only, and never with a `reason` (question 5, A).
  The claim's `rule` may stand on any status and beside either.
- **Schema.** The candidate of `conflict/2` has every property of a claim
  as the claim has it, but `reason`, whose list is the shorter one.

The example of the ruling is accepted as it was put to the owner (with an
asserter and a basis): `"rule": "variant-default"` with
`"eligibility_rule": "not-comparable"`.

## Q17 (B): a package its lock pins at several releases

Held for `cfgv` at `3.4.0` and `3.5.0`, one candidate of two:

```json
{"value": "cfgv==3.4.0", "status": "passed-over",
 "source": "pylock.toml", "kind": "lock-file",
 "asserter": "originator", "basis": "declared"}
```

After:

```json
{"value": "3.4.0", "value_type": "version", "package": "cfgv",
 "status": "passed-over",
 "source": "pylock.toml", "kind": "lock-file",
 "asserter": "originator", "basis": "declared"}
```

## Q18 (B), completed: the lock is a source that agrees

`dependencies = ["idna==3.6", "idna[x]>=4"]`, the lock's `idna` at `3.6`.
The `selected` candidate, the pin's claim, now names the lock:

```json
{"value": "3.6", "status": "selected", "slot": "version",
 "source": "pyproject.toml", "kind": "manifest",
 "asserter": "originator", "basis": "declared",
 "agrees": [{"source": "pylock.toml", "kind": "lock-file",
             "asserter": "originator", "basis": "declared"}]}
```

It is added after the strings of a package are held together
(`agreed_by`, until slice 7a: see [dependency-conflicts-as-built.md](dependency-conflicts-as-built.md)), once however many ranges the lock
broke. The element's entry is not changed.

## What is held typed now, and what is not

A claim with a `package`, a change, a `rule` or an `agrees` of its own was
held untyped, with a `DEBUG` line; it is typed now. Still untyped: a value
that is no text; an entry that does not keep one claim; a claim that states
another value than the one the site compares; a record that
`conflict_problems` reports.

## Taken, owner to confirm

1. **`not-comparable` left the list of selection rules** for one of its
   own, `ELIGIBILITY_RULES`, so it is refused as the `rule` of a claim or
   of a slot. Reason: conflict.md says it is not a selection rule, and the
   word would have two keys. Reversal: one line in `_vocab.py`.
2. **Two check codes follow**: `rule-not-eligibility` (was
   `rule-not-selection`) and `eligibility-rule-and-reason` (was
   `rule-and-reason`). They are internal; no message shows them.
3. **The claim of a candidate names no element**, and its `field` is the
   record's. Reason: the record names both once; neither is a key of a
   claim record.
4. **A candidate has a value.** A `lower-bound` or `not-measured` claim
   (no value) is refused as one: there is nothing to compare.
5. **A claim with another value than the side's stays untyped**, rather
   than being made to say the side's. Not met.
6. **The lock does not agree in a record that passes it over.** For
   `["idna===3.6.0", "idna[x]>=4"]` and a lock at `3.6`, the lock's `3.6`
   is a `passed-over` candidate already.
7. **`===` is dropped with the package in Q17**: the value of a
   `===1.0` pin is `1.0`. "The version alone", as ruled.
8. **The `package` of Q17 is the name the lock reader notes for the
   package**, so two spellings of one name (`A`, `a`) are one there.
9. **A generated schema file is wrapped at 130 columns** (was 100), as
   `conflict-2.schema.json` was 570 lines with the claim's keys and rules,
   over the 500 a file may have. Not chosen: cutting the file, since each
   schema is one document. Reversal: one constant, `WIDTH` in
   `scripts/claim_schemas/layout.py`.
10. **A known word under the wrong key of the two is refused by the
    schema**: `not-comparable` as a `rule`, of a claim or of a slot, and a
    rule of a claim as an `eligibility_rule`. A word registered later is
    accepted in both (step 9 Q19), as elsewhere.
11. **The `selected` candidate names the lock in `agrees`, and the
    element's own `version` entry does not.** Q3 and Q13 b say that a
    selected candidate equals its standing claim, key for key. Reason: the
    entry is written today, so adding `agrees` to it changes the SBOM.
    Slice 7a decides: `agrees` on the entry too, or the exception ruled.
12. **A candidate's claim of another field, or with an element, is a
    problem** (`candidate-field-differs`, `candidate-names-element`): the
    statement writes neither, so both would be lost unsaid. No builder
    makes one.

## The licence record of step 7

A candidate of `extract/_license_claims_conflict.py` is its claim whole,
with no element. What it gained: the form written, the change and its
tool, the resolutions, and the `rule` of the concluded claim
(`variant-default`). The no-claim reason of a licence only named
(`near-miss`) is in its claim; `not-comparable` is the candidate's
`eligibility_rule`. `License: GPLv2` beside `MIT`, before (the
asserter, basis and source left out here):

```json
{"value": "GPL-2.0", "status": "coexisting", "slot": "license_declared",
 "tool": "licenseid==0.10.4"}
```

After:

```json
{"value": "GPL-2.0", "status": "coexisting", "slot": "license_declared",
 "tool": "licenseid==0.10.4", "written": "GPLv2", "change": ["respelled"],
 "resolution": {"1": "GPLv2 -> GPL-2.0 (separator, version_spelling)"},
 "superseded": "GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later)"}
```

How a licence is resolved, and the order of the candidates (#827), are not
changed.

## Loss, and what is left

- An `agrees` entry has no place for a location, a container or a listed
  name of its source, nor for that source's own
  spelling of the value (`3.6` beside a pin of `3.6.0`). The first is
  the entry's ruled shape; the second stays lost
  ([slice 7a](dependency-conflicts-as-built.md)).
- `Rule: explicit-pin` on the element's `version` entry, and its `agrees`
  (point 11 above): built in slice 7a.
- `conclusion_claims` still has no caller in `src` (slice 10).
