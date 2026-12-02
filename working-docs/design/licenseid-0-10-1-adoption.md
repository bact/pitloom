---
Created: 2026-12-02
Last-Modified: 2026-12-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Adopting LicenseID 0.10.1

Status: plan, nothing built. LicenseID 0.10.1 is not tagged (2026-12-02);
the pin `licenseid>=0.10.0,<0.11` admits it when it is, and nothing of
Pitloom's breaks at run time under it. No change before the tag is
confirmed. Pitloom never edits the LicenseID repository.

See also: [roadmap.md](roadmap.md),
[licenseid-handoff.md](licenseid-handoff.md) (the asks),
[licenseid/README.md](../implementation/licenseid/README.md) (the 0.23.0
adoption), [license-rules.md](license-rules.md),
[licences-and-licenseid.md](known-bugs/licences-and-licenseid.md).

## What was measured

Measured by a run, 2026-12-02: Pitloom (the tree of #588) against
LicenseID `main` 5466fd0a, installed apart with its own database, and
against 0.10.0, on 220 real licence files (the 14 of
`tests/fixtures/license-texts/` and every licence file of the packages
installed in the development environment).

| Measure | 0.10.0 | main |
| --- | --- | --- |
| Files Pitloom reads a licence in, none stated | 173 | 187 |
| Files with a `coverage` above 1 | 146 | 0 |
| Files where the near-tie rule drops LicenseID's top row | 19 | 2 |
| Rows returned, all files | 842 | 306 |
| Files of several texts | 12 | 12 |

- The 14 new answers: 8 Apache-2.0 files (the `Pixar` look-alike row is
  gone) and 6 MIT texts with more words after them (mdurl, tqdm, ruff,
  beautifulsoup4, mypy_extensions, a second copy of ruff's). None lost, none
  changed to another licence.
- The 2 files still dropped (pathspec `LICENSE`, ml_dtypes
  `LICENSE.eigen`): `MPL-2.0` and `MPL-2.0-no-copyleft-exception` both
  `score` 1.0, `similarity` 1.0, `exact`; each names the other in
  `same_text`.
- sympy `LICENSE`: LicenseID answers `BSD-3-Clause` (`score` 1.0,
  `similarity` 0.326) with `texts` `[BSD-3-Clause, MIT]`; Pitloom's
  several-texts rule (#554) gives no licence.
- `resolve()`: the 14 List names of
  `pitloom.extract._license_names.UNREAD_LISTED_NAMES` are all read (6
  `assumed_only`, 8 `deprecated_ambiguous`); `MIT\nOR ISC` is refused
  (`line break: U+000A`).
- Licence tests against `main`: 1314 passed, 15 failed, all from those 14
  names (the drift guard of `tests/extract/test_license_names.py`, and
  `test_a_deprecated_id_and_its_list_name_are_no_conflict`).

Not measured: the full suite, the manual CLI checks, Windows, a damaged
database, the count of warnings under the filter `always`.

## What LicenseID says (its replies of 2026-12-02)

Declared by LicenseID, not measured here unless the list above says so:

- A row beside two `texts` is intended: the first licence text a file
  holds whole is the answer. `several texts` with no row means none of
  them could be. A caller takes a row whatever the length of `texts`, and
  applies its own several-texts rule only when there is no row.
- With no row: prefer the licence the package states when `texts` holds
  it; never read the first id of a file named `NOTICE` or `*third-party*`.
- A later row whose id is in the first row's `same_text` is the same
  text, not a rival.
- A rule that means "these two fit equally well" compares `similarity` or
  `exact`, not `score`: a whole-and-first answer has `score` 1.0 beside a
  low `similarity`.
- Not in 0.10.1: an MPL-2.0 header notice in a licence block (certifi),
  exception texts (numpy), licence families.

## Work, in order

All in `pitloom.extract._license_text_match` unless said. Each is a
change of output for some input: one before/after sweep of the 220 files
and the fixture SBOMs covers them together.

1. **Raise the floor to 0.10.1** (`pyproject.toml`, every spelling of the
   floor). Items 2 to 6 are wrong under 0.10.0: they remove what 0.10.0
   needs.
2. **Drop the clamp** `min(coverage, 1.0)` in `_fit`.
3. **Drop the table** `UNREAD_LISTED_NAMES` and `same_licence`'s use of
   it (`_license_names.py`, callers `_field_agreement`,
   `assemble/spdx3/deps_license.py`). A deprecated id and its List name
   become one licence element where they were two: CHANGELOG "Changed".
4. **`same_text` is no rival**: in `_decisive`, a later row named in the
   top row's `same_text` does not make a tie. Then measure whether the
   0.01 window still fires on anything but a `-only`/`-or-later` pair
   (`_family`); if not, the window goes.
5. **Compare `similarity`, not `score`**, where a rule asks whether two
   rows fit equally well (`_decisive`, `_stated_among`,
   `_best_readings`). `score` stays the test against the threshold.
6. **Take a row beside several texts** (to rule, see below): the
   several-texts rule only when `detect()` returns no row; then the
   stated licence when `texts` holds it, and no reading of a `NOTICE` or
   third-party file's first id (`license_from_candidates`,
   `extract/_license.py`).
7. **Re-measure the second reading** without copyright lines
   (`_reading_inputs`, the PyYAML case): remove it if no file needs it.
8. **Fixtures and docs**: `tests/fixtures/license-texts/expected.json`
   and its README (written for LicenseID 0.4), `license-rules.md`, the
   ledger entries this closes (rfc8785 and `Pixar`, #569).

## To rule (user)

- Item 6 reverses part of #554 ("several texts: no licence, ends the
  search") for a file LicenseID gives a row for. It needs the
  reversal sweep (HEAD against the tree, every input that changes
  listed) and the user's word.
- Whether this lands before or after the provenance taxonomy rescan and
  T14 ([licence-resolution-provenance.md](licence-resolution-provenance.md)),
  which reads the same module.
