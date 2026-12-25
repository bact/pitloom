---
Created: 2026-12-25
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the steps for each licence operand, as built

See also: [output-plan-form.md](output-plan-form.md) (the plan, 7.3d),
[output-plan.md](output-plan.md) (question 8),
[licence-claim-form.md](licence-claim-form.md) (7.3a) and
[licence-resolution-provenance.md](../../licence-resolution-provenance.md) (the
rules and the worked cases).

**Status:** built, slice 7.3d. The choices below are **taken, owner to
confirm**. Only `resolution` and `expansion` of a licence claim changed.

`Apache2 OR gpl-2.0+` gives `Resolution-1: Apache2 -> Apache-2.0 (separator,
version_spelling)` and `Expansion-2: gpl-2.0+ -> GPL-2.0-or-later
(plus_to_or_later)`. Code: `value_change` in `extract/_license_change.py`, and
`core/claim/numbered_keys.py` for the numbers.

## Taken, owner to confirm

1. **Question 8 as recommended:** `Expansion-<n>` is `from -> to (kind)`, the
   kinds of form alone (`id_case`, `reorder`) are left out, and a compound with
   an operand not read (`Apache2 OR Foo`) has no steps.
2. **A number not used is an empty string in the JSON list**
   (`"resolution": ["", "Apache2 -> ..."]`), and no segment in the comment. The
   list form is ruled; without the empty item the number would be lost there.
   The list ends at the last operand that has a step. Other choice: an object
   keyed by number, which an older reader refuses.
3. **`numbering-gap` is a problem only past number 100**, where places are not
   kept: a short hostile string must not make a long list.
4. **An operand re-spelt and expanded** (`GPLv2+`) has both entries under its
   number, each to the recorded id. The category page shows the step between
   (`GPLv2+ -> GPL-2.0+`), which LicenseID does not give for an operand.
5. **Several classifiers** are a claim each since 7.3a, so each has the number 1
   in its own claim. "One number per classifier" has no value to number.
6. **A step between the operands** (`MIT/MIT`: the slash) belongs to none, so
   the claim has `written`, `change` and `tool` and no `resolution`.
7. **Today's string form keeps the whole value** (`normalization_notes`): the
   licence entry of a model, a dataset or a source file until 7.3b, and the
   `source` of a `conflict/1` record until 8.2c.

## Found, not changed

- `GPL-2.0+ OR StandardML-NJ`: LicenseID's category of the whole is
  `plus_to_or_later`, so `_decided` calls it a change of form: no `INFO:`, and
  `change` is `expanded` alone. The claim now has `Resolution-2` for the
  renamed operand beside it. A fix adds a stderr line and a `respelled`.
