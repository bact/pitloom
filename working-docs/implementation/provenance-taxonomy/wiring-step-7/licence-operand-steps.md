---
Created: 2026-12-25
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the steps for each licence operand, as built

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [output-plan-form.md](../../../design/provenance-taxonomy/wiring-step-7/output-plan-form.md) (the plan, 7.3d),
[output-plan.md](../../../design/provenance-taxonomy/wiring-step-7/output-plan.md) (question 8),
[licence-claim-form.md](licence-claim-form.md) (7.3a) and
[licence-resolution-provenance.md](../../../design/licence-resolution-provenance.md) (the
rules and the worked cases).

**Status:** built, slice 7.3d. Choice 2 is **ruled**; the others below are
**confirmed (owner, 2026-12-25)**, but for item 3. What changed is in the licence claim, on the package and as a
candidate of its `conflict/2` record: `resolution` and `expansion`, and the
`change` and `written` of items 6 and 8.

`Apache2 OR gpl-2.0+` gives `Resolution-1: Apache2 -> Apache-2.0 (separator,
version_spelling)` and `Expansion-2: gpl-2.0+ -> GPL-2.0-or-later
(plus_to_or_later)`. In the JSON: `{"expansion": {"2": "..."}, "resolution": {"1": "..."}}`. Code:
`value_change` in `extract/_license_change.py`, and
`core/claim/numbered_keys.py` for the numbers.

## Confirmed (owner, 2026-12-25), but for item 3

1. **Question 8 as recommended:** `Expansion-<n>` is `from -> to (kind)`, the
   kinds of case and order (`id_case`, `operator_case`, `reorder`) are left out,
   and a compound with an operand not read (`Apache2 OR Foo`) has no steps. Each
   other kind of an operand that was decided is listed, one LicenseID classes as
   form too: `MIT License (MIT)` is `(trailing_name, listed_name)`, as its
   `INFO:` line says.
2. **In the JSON, `resolution` and `expansion` are objects by number**
   (`"resolution": {"2": "Apache2 -> ..."}`; one licence alone: `{"1": "..."}`).
   **Ruled by the owner, 2026-12-25**, in place of the list for these two keys
   (`change` stays a list). Why: the numbers are sparse, and the object says
   what the comment says with no rule for the places not used. The list, never
   released, held an empty string there; it is not read, and no shim is kept.
   RFC 8785 sorts `"10"` before `"2"`: the key gives the place, not the order.
   The comment is in the order of the numbers.
3. **Taken, owner to confirm: a bad key or value is left out as a problem of
   the parser** (a code, which a merge does not print), the rest of the object is
   read; a conflict record with one is passed over whole, as with any problem of
   a candidate: `map-not-object`, `map-empty`, `unknown-key` (`"0"`, `"01"`, a
   word, seven digits), `value-not-string`, and `empty-string` for an empty value, also
   in the comment (`Resolution-1: ` with nothing after it). With no places to
   fill, `numbering-gap` and the limit of 100 are gone.
4. **An operand re-spelt and expanded** (`GPLv2+`) has both entries under its
   number, each to the recorded id. The category page shows the step between
   (`GPLv2+ -> GPL-2.0+`), which LicenseID does not give for an operand.
5. **Several classifiers** are a claim each since 7.3a, so each has the number 1
   in its own claim. "One number per classifier" has no value to number.
6. **A step between the operands** (`MIT/MIT`: the slash) belongs to none, so
   the claim has `written`, `change` and `tool` and no `resolution`. Also
   beside a deprecated id kept as written (`GPL-2.0/MIT`), whose category hides
   the slash in that of the whole.
7. **A licence candidate of `conflict/2`** (8.2c, built) holds the same claim,
   so its steps are by operand too, and so has the licence claim of a model, a
   dataset or a source file (7.3b).
8. **A library caller's claim that names its own `tool`** keeps it, and the
   change LicenseID made is said beside it (`change`, `written` and the steps)
   with no tool of its own; a claim of a match has no `written`, by the rule of
   the claim model. A claim holds one tool, so a reader may take the
   change for the caller's tool's. Other choice: no `change` and no `written`,
   which loses the slash of `MIT/Zlib` and what the numbers count.

## Found, not changed

- `GPL-2.0/MIT` has no `INFO:` line, as before: `_decided` reads the category.
- `GPL-2.0+ OR StandardML-NJ`: LicenseID's category of the whole is
  `plus_to_or_later`, so `_decided` calls it a change of form and it has no
  `INFO:` line, as before. The claim is right: `change` is `respelled` and
  `expanded`, from the operands. A fix of `_decided` adds a stderr line.
- A library caller that sets `license_name` and keeps the provenance: a value
  set over several classifiers, or over a licence known only from `LICENSE`, is
  not used. Said since by `metadata-no-effect/caller-license`; the lines that
  named `pyproject.toml` for such a value name the script.
