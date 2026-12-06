---
Created: 2026-12-05
Last-Modified: 2026-12-06
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence statements, relations and conclusions, typed

See also:
[reconcile-0-25-2.md](../design/provenance-taxonomy/reconcile-0-25-2.md)
(the rulings D1 to D11 this builds),
[licence-statements-typed-sweep.md](licence-statements-typed-sweep.md)
(these modules run over the sweep corpus, and the mutation run repeated),
[licence-statements-typed-elements.md](licence-statements-typed-elements.md)
(every statement of each real distribution),
[licence-statements-typed-notice-over-text.md](licence-statements-typed-notice-over-text.md)
(rows 3, 11 and 14),
[licence-statements-typed-digest.md](licence-statements-typed-digest.md)
(what the three pages measured, for the plan),
`licence-sweep.md` in this folder (the before/after sweep, built
beside this in another branch), [recurring-bug-patterns.md](recurring-bug-patterns.md).

**Status:** built and tested, wired into nothing Pitloom writes. Three
modules under `src/pitloom/extract/`:

| Module | Gives |
| --- | --- |
| `_license_statement.py` | `LicenseStatement`: one statement read alone by `read_statement()`, with no stated hint |
| `_license_relation.py` | `Relation`: `relate()` of two statements |
| `_license_conclude.py` | `Conclusion`: `conclude()` of the statements of one element and a convention |

The one change to existing code: `_license_text_match._ask_detector()`,
the detector call with its two failure handlers, taken out of
`read_license_text()` so that both readers share it. Its behaviour is
that of the lines it replaces.

## Measured (LicenseID 0.10.1, database build 11, 2026-12-05)

- `resolve("GPLv2")` and `resolve("GPL-2.0")`: `GPL-2.0`, `assumed_only`,
  candidates `GPL-2.0-only`, `GPL-2.0-or-later`.
- The GPL 2 text (pylint's `LICENSE`, with the appendix, and cut before
  it): first `GPL-2.0-only`, `variant_stated` false, `same_text`
  `GPL-2.0-or-later`. `detect(variant="as-written")` gives the same row:
  no option of `detect()` gives the bare id for a text.
- An "or (at your option) any later version" notice alone:
  `GPL-2.0-or-later`, `variant_stated` true, `coverage` 0.0275. The same
  notice before or after the whole GPL 2 text: `variant_stated` false.
  So with 0.10.1 a text states its variant only as a notice.
- A "version 2 only" notice alone scored 0.8395 in one wording (under
  the gate) and 0.9054 in another: the gate decides by the wording.
- The GFDL 1.3 text: six ids share it, `variant_stated` false, and
  `resolve("GFDL-1.3-invariants")` names nothing.
- The MPL 2.0 text: `MPL-2.0` first, `variant_stated` `None`.
- `SPDX-License-Identifier: MIT` (28 characters): a `tag` row.
- One sentence of the MIT grant: 20 ids at score 1, each a fragment.

## Decisions where the rulings were silent

1. **The bare id of a text** is the first id with its `-only` or
   `-or-later` cut, when `variant_stated` is false and `resolve()` of
   the cut id lists the first id among its candidates. An addition
   (`WITH`) is kept beside the bare id.
2. **Twins with no bare id** (the GFDL families) are a tie of the ids
   that share the text: the statement declares none. A stated id among
   them concludes by `stated-tie`. The same holds when LicenseID gives
   no twin (a `name` match): a guessed `-only` with no bare id is a tie
   of its two forms, never declared.
3. **A text of two ids that are no variants** (the MPL 2.0 text) declares
   LicenseID's first, `MPL-2.0`, and alone concludes it by
   `sole-statement` (0.25.2 says `variant-default`, which is now the
   convention of D1 only). A stated twin concludes by `stated-twin`.
4. **Thresholds (D8)** are fields of `ReadingThresholds`, taken by the
   reader, since the outcome is the reader's; `conclude()` takes none.
   The gate is 0.85 on `score` (as 0.25.2) and a near miss is from
   `similarity` 0.80, both the owner's values after the sweep
   (`licence-sweep.md`). A notice declares from `similarity` 0.9,
   provisional: the sweep showed no value of `similarity` alone serves,
   and the rule proposed there (take out the copyright lines first) is
   not ruled, so it is not built.
   The third threshold of D8, "matches nothing", is not a parameter: it
   decides a custom text, which nothing here writes.
5. **A notice** always names its licence (`candidates`). At or over the
   notice threshold it declares it and is a claim like any other, so it
   concludes alone by `sole-statement` (D8a against row 5, which is then
   the notice under the threshold). Under it, it is a claim once it
   agrees with one statement (`stated-agrees`; `text-variant` when its
   words narrow a bare id), and what it says against a third then
   counts; it blocks when it differs from one in the variant or the
   exception (row 14); when it agrees with none (another licence) it
   gives nothing and the other statements decide.
6. **A tie, a near miss, no match, not read** give nothing; the other
   statements decide (rows 5 and 6 read as "none from it").
7. **A value that names no licence**, short (`BSD License`) or long
   (the terms of a proprietary licence), is a claim with no match, and
   its relation to any other statement is `unknown`: no conclusion.
   Alone it concludes nothing, reason `no-statement`. A file whose text
   matches nothing is no claim. An unknown short name in a file is not
   read, as in 0.25.2.
   A placeholder (`UNKNOWN`, `NOASSERTION`) and a blank value are not
   read and change nothing; `NONE` is read as itself.
8. **A file's short text** is read by LicenseID before its length is
   judged when it is one line: `MIT License` in a `LICENSE` is `MIT`,
   and `Foo` is nothing (0.25.2 takes any id-shaped line as written).
9. **`differs` outranks `silent`**: `GPL-2.0-only WITH
   Classpath-exception-2.0` beside the bare GPL 2 text is exception
   `differs`, though the variant level parts first.
10. **The level of two different ids** is `levels == ("family",
    "member")`, and `Relation.level` is `None`.
11. **A `LicenseRef-`** beside another id is `unknown`; equal ones are
    `same`.
12. **Two expressions of several terms** are `same` when equal, else
    `unknown`: not compared term by term.
13. **A file that says more than one term of a stated expression**
    (`GPL-2.0 OR MIT` beside an "or later" notice) concludes nothing,
    reason `not-combined`: the expression is not rewritten.
14. **Two files that each corroborate a term** of a stated expression
    are not compared with each other (D6, row 16).
15. **The convention `none`** concludes the bare id, by the rule of the
    agreement (`sole-statement`, `statements-agree`).
16. **The rule of a `silent` variant**: `text-variant` when the side
    that says more is a matched text, `stated-twin` when it is read
    (also for two read ids, `GPL-2.0` and `GPL-2.0-only`).
17. **One rule is named** when several apply, the first of
    `CONCLUSION_RULES`: a rule that changes the licence before one that
    confirms it.
18. **The reason of no conclusion** is `differs` when any two
    statements differ, else `unknown`, whatever their order.
19. **`variant_stated` of a read value** is derived as LicenseID defines
    it for a detection; `exact` is `None` for it (`resolve()` has a
    category, not `exact`).
20. **A one-sentence pointer** read by LicenseID's `name` method has no
    coverage, so it is an id, as in 0.25.2.

## Rows and cells that cannot be built

LicenseID 0.10.1 has no families, so these give `unknown` and are
tested as that:

- the level table: family `differs` (`Apache Software License`, the MIT
  text), member `silent` (`BSD License`, the BSD-3-Clause text),
  exception `silent` (`BSD License`, a text with an exception);
- the rule `narrowed`: tested on a hand-made `Relation` only;
- row 3 with a whole text: 0.10.1 states a variant only for a notice, so
  the whole-text case uses a made-up row;
- row 15, "the text of S with an exception": no such text was tried;
  the row is tested with `WITH` in a stated value.

## Not checked

- Real targets were not rebuilt from typed statements; files and built
  cases were ([licence-statements-typed-sweep.md](licence-statements-typed-sweep.md)).
  The notice threshold is the one value still provisional, and that
  page shows what it lets through.
- Twins of one text that are no `-only`/`-or-later` pair are known as
  twins only through an open matched statement: two read ids `MPL-2.0`
  and `MPL-2.0-no-copyleft-exception` differ at "family or member".
- Deprecated ids that hold an exception in their name: measured,
  `GPL-2.0-with-classpath-exception` beside `GPL-2.0-only WITH
  Classpath-exception-2.0` `differs` (family or member), so nothing is
  concluded; they are not mapped to the `WITH` form.
- `conclude()` takes expressions as `read_statement()` writes them; a
  hand-built statement with a non-canonical expression is not checked.
- An `AND`/`OR` structure: a term is corroborated whatever the operator.
- Windows and macOS: not run here; the test of the real LicenseID is
  marked `platform`.
- Mutation testing was a home-made textual run (177 mutants of 22
  operators), not a tool's.
