---
Created: 2026-12-05
Last-Modified: 2026-12-28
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
[licence-statements-typed-measure.md](licence-statements-typed-measure.md)
(the same measure as a trial of the sweep harness, before and after
the rulings),
[licence-statements-typed-notice-over-text.md](licence-statements-typed-notice-over-text.md)
(rows 3, 11 and 14),
[licence-statements-typed-digest.md](licence-statements-typed-digest.md)
(what the three pages measured, for the plan),
`licence-sweep.md` in this folder (the before/after sweep, merged
in 677), [recurring-bug-patterns.md](recurring-bug-patterns.md).

**Status:** built and tested, wired into nothing Pitloom writes. The
rulings of 2026-12-05 to 2026-12-08
([reconcile-0-25-2-plan-inputs.md](../design/provenance-taxonomy/reconcile-0-25-2-plan-inputs.md))
are built since 2026-12-08; see "Built 2026-12-08" below. Five
modules under `src/pitloom/extract/`:

| Module | Gives |
| --- | --- |
| `_license_statement.py` | `LicenseStatement`: one statement read alone by `read_statement()`, with no stated hint |
| `_license_thresholds.py` | `ReadingThresholds`: the numbers a reading is judged by (`RULED_THRESHOLDS`) |
| `_license_relation.py` | `Relation`: `relate()` of two statements |
| `_license_pairs.py`, `_license_many.py`, `_license_apart.py`, `_license_each.py` | The relations that count for a conclusion: of every pair, or, of many statements, found by licence id with the same answer |
| `_license_conclude.py` | `Conclusion`: `conclude()` of the statements of one element and a convention |
| `_license_notice.py` | a text without its copyright lines, the licence a text names, a licence file by its name |
| `_license_variant.py` | a bare id and its `-only` and `-or-later` forms (split out of the first for size) |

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
   (`licence-sweep.md`). A notice declares by rule X (built
   2026-12-08): the text without its copyright lines is a fragment
   ranked first with `similarity` at or over 0.99 and `coverage` under
   0.2; of several licence texts ranked first alike, the one the text
   names, and none when it names none or several.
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
   blocks (ruled 2026-12-07; decision 6).
6. **A notice that is not the whole file, a tie, a near miss**: when
   one of the licences it names agrees with a statement, it gives
   nothing and the others decide (a tie the stated id is one of, the
   input more than a fragment of it, by `stated-tie`); when none
   agrees, nothing is concluded, reason `statement-blocks`, and
   `Conclusion.blocked_by` names each such file. **No match, not read** name
   no licence and give nothing.
7. **A value that names no licence**, short (`BSD License`) or long
   (the terms of a proprietary licence), is left out of the relations
   (ruled 2026-12-08): it neither agrees nor conflicts, and
   `Conclusion.left_out` names it. Alone it concludes nothing, reason
   `no-statement`. A file whose text matches nothing is no claim. An
   unknown short name in a file is not read, as in 0.25.2.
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

## Built 2026-12-08

The four rulings of 2026-12-05 to 2026-12-08 that the modules can hold:
rule X with its tie-break, the file that blocks, the value left out,
and `is_licence_file_name()` (`NOTICE` is none). The last is a helper
only: the custom text it gates is written by nothing here (decision 4).

Run on the 174 distributions installed in the repository's `.venv`
(Python 3.10, LicenseID 0.10.1, macOS, 2026-12-08), each statement read
as in
[licence-statements-typed-elements.md](licence-statements-typed-elements.md)
(the three metadata values and the files of `dist_license_files()`), by
a scratch script, before on `main` 45710c62 and after on this tree:

| | Before | After |
| --- | ---: | ---: |
| Concluded | 129 | 160 |
| Nothing: `unknown` | 31 | 0 |
| Nothing: `several-texts` | 10 | 10 |
| Nothing: `differs` | 3 | 3 |
| Nothing: `no-statement` | 1 | 1 |

- No distribution that concluded before concludes another licence or
  nothing, and none changes its rule.
- The 31 are all a classifier or a `License` value that names no SPDX
  licence (`Apache Software License`, `BSD License`, `BSD`, `PSFL`,
  `Expat license`): 15 conclude by `statements-agree`, 14 by
  `sole-statement`, 2 by `stated-agrees` (sortedcontainers, watchdog: an
  Apache notice). Read by eye, each value is of the family of the
  licence concluded, so none would turn into a conflict with family
  data.
- Rule X: of the 8 notice files, 6 declare `Apache-2.0` (CacheControl,
  msgpack, sortedcontainers, watchdog and two copies in pip), all at
  1.0 once the copyright lines are out (0.8488 to 0.9274 before);
  coverage's `NOTICE.txt` (0.8647) and tzdata's `LICENSE` (0.8638)
  declare none and agree with what is stated. watchdog's `COPYING`
  declared none under the provisional 0.9.
- No file blocks in this environment: no notice, tie or near miss
  names only licences the metadata conflicts with. The block is shown
  on built texts only (`test_license_statement_licenseid.py`).
- Still nothing: 10 by a file of several texts, flit_core, h5py and pip
  by the files of bundled parts, ply (it states nothing).

Run again as a trial of the sweep harness, with the sdist
roots:
[licence-statements-typed-measure.md](licence-statements-typed-measure.md).

Ruled 2026-12-25 (F3 of the message review): a part of the Apache 2.0 notice
that LicenseID tells is of that licence (its first sentence) declares it as the
whole notice does. The result stays; `docs/licence-decision-rules.md` says so.

Not done here: the custom text and its second condition; the pointer
file as a `parsed` statement; the record of a source read with no
claim; the sdist roots (not run again).

Found by an independent review of the first build (2026-12-08) and
fixed in it: the block is held against the statement the others
conclude by, so a vaguer statement that agrees with a candidate does
not lift it; the matches ranked first are taken in an order of
Pitloom's own (a stated variant first, then by id), never LicenseID's;
a second reading that fails leaves the first as it is; a text of
copyright lines only is not read again.

Ruled by the owner after that review (2026-12-08) and built:

- **A restriction on a copyright line stays in the text.**
  `find_copyright_notices()` gives the whole line, so "Copyright 2020
  Jane Doe. Not for commercial use." above the Apache header was taken
  out and the rest read 1.0 (run). Now a notice line goes only when it
  holds nothing else (`is_plain_notice()`): it is at most 300
  characters and has a letter; an e-mail address (`x@y.z`, no `/`) and
  a URL of a host alone aside, it has no other URL; after its first
  year no sentence goes on (after `;`, `:`, `|`, a `/` or a dash set off
  by spaces, the full stop of a word that is no `Inc.` or `Ltd.`); no
  token anywhere on the line is shaped like a licence id (letters and a
  version after a hyphen, `Apache-2.0`, `CC-BY-NC-4.0`; capitals and a
  version, `GPLv3`, also before the year) or like a version after a
  word; every word in small letters is one a notice is written with;
  and no word, in any case, is one of a condition, a licensing
  statement or a short licence name (`no`, `only`, `commercial`,
  `licensed`, `released`, `under`, `terms`, `domain`, `secret`,
  `patent`, `copyleft`, `free`, `gpl`, `mit`, `isc`, `ofl`, `eupl`,
  `nc`, `sa`, ...). `apache`, `psf`, `boost` and `x11` are no words of
  the list: they name holders too (`The Apache Software Foundation`).
  A version is a number of up to three digits (a year has four) with up
  to three parts after a full stop, after letters or none (`2`, `2.0`,
  `Apache2`, `v1.1`); it is licence talk when it has letters or follows
  a token with a letter, and either has a full stop or ends the line or
  its clause (`Apache 2.0`, `(Apache 2)`, `, Apache 2`). A number a
  word follows is a holder's (`Studio 54 Ltd`, `Area 51 Systems`,
  `Level 3 Communications`), and years and ranges are none. It errs
  towards keeping the line, a line kept costing less than a condition
  lost: a holder with a word of the list stays (`Free Software
  Foundation, Inc.`, `Nestle SA`), as does one that ends in a number
  (`Studio 54, Inc.`, `Web3`) or has small letters (`H2O.ai`, `20th
  Century Fox`), while `ACME`, `IBM`, `LLC`, `Web3 Labs`, `3M` and
  `7-Zip` do not. Of the 184 distinct notice lines in the licence files
  of the 174 distributions, 156 are plain and 28 stay (a holder or
  project in small letters, the FSF's, `(see AUTHORS file)`, a notice
  wrapped onto a second line, a Markdown link); no conclusion of the
  174 depends on them. It is a test of shape and of two word lists, so
  it is not closed: a condition in words of neither list (`Jane Doe
  Keep Out`, `Jane Doe, Apache`), a name and a number with more words
  after it (`Jane Doe Apache 2 and others`) and one in a script with no
  case pass. A line of any length costs no time: a longer one than 300
  characters is not read.
- **Any statement can block,** not only a licence file: a long
  `License` value that is an Apache header with a restriction is the
  same evidence as that text in a file.

Open after the reviews, for the plan:

- **A variant by convention is not held against a candidate.**
  `GPL-2.0` stated, the GPL 2 text and a near miss that names
  `GPL-2.0-or-later` conclude `GPL-2.0-only` by `variant-default`, with
  no block: the candidate agrees with the bare id that was stated, and
  `-only` is the convention's, not a statement's. The ruling of
  2026-12-07 ("the licence the other statements would conclude") can
  be read the other way.
- **What a tie measures.** Its `similarity` and `coverage` are those of
  the row first by id, which is stable and means nothing in particular.
- **The words a restriction is told by** are a list in
  `_license_notice.py`; LicenseID could say which words of the input
  its first match leaves unmatched (the hand-off's "residue").

- **The name rule** takes plurals (`LICENSES`,
  `THIRD_PARTY_LICENSES.txt`), a REUSE sidecar (`foo.png.license`) and
  `license.c`, which the ruling's list does not name, and leaves out
  `UNLICENSE` and `COPYING3`. It gates nothing yet; one name rule for
  both routes is the plan's.
- **`detector.db`** (`names_licence()`) is a public attribute of
  LicenseID 0.10.1's detector that its `__all__` and metadata do not
  list; `get_license_details` itself is exported. A name with one word
  before its version (`BSD-3-Clause`) breaks no tie. A candidate for
  the hand-off: a public way to ask a licence's name.

## Rows and cells that cannot be built

LicenseID 0.10.1 has no families, so these gave `unknown` and were
tested as that. The first two are built with LicenseID 0.10.4
([licence-families-built.md](licenseid/licence-families-built.md)):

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
  That page was run with the provisional notice threshold of 0.9,
  since replaced by rule X.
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
