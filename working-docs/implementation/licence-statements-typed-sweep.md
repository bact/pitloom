---
Created: 2026-12-05
Last-Modified: 2026-12-05
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The typed licence modules over the sweep corpus

See also: [licence-statements-typed.md](licence-statements-typed.md)
(the modules and their decisions), [licence-sweep.md](licence-sweep.md)
(the harness, the corpus and the baseline of 0.25.2),
[reconcile-0-25-2.md](../design/provenance-taxonomy/reconcile-0-25-2.md)
(the case table) and
[reconcile-0-25-2-plan-inputs.md](../design/provenance-taxonomy/reconcile-0-25-2-plan-inputs.md)
(rule X, the thresholds as ruled).

**Status:** measured, nothing built and nothing changed. This page says
what `read_statement()` and `conclude()` give for the files and cases
of the sweep, beside what 0.25.2 gives, for the plan of the code stage.
The modules are still wired into nothing Pitloom writes.

## How it was run

- Tree: `main` 454d0e8 (0.25.2 with the typed modules; near miss 0.80,
  notice 0.90 provisional, gate 0.85). LicenseID 0.10.1, Python 3.13,
  Linux, 2026-12-05, in a cloud container with the network blocked.
- Baseline: `scripts/licence_sweep --out OUT` on that tree; its
  `base.jsonl` holds 0.25.2's reading of each file and the SBOM of each
  case.
- Corpus: 410 files, 238 distinct, digest `c5331ec4...cb55eb`. It is not
  the corpus of `licence-sweep.md` (434 files, 258 distinct): the
  installed distributions differ here, so watchdog and tzdata, two of
  the twelve fragment rows there, are absent.
- Typed side: a scratch script, kept out of the repository. For each
  file, `read_statement(text, StatementSource("LICENSE", "LICENSE"))`,
  then `conclude()` of that statement alone and beside each of the
  harness's eleven stated values (`_sweep_files.STATED`, each read by
  `read_statement(value, StatementSource("project.license"))`), under
  the three conventions. For each of the 23 built cases
  (`_sweep_cases.CASES`), the same with the case's stated value and
  text.
- "Old" at file level is `read_license_text(text[, stated=...])`: with a
  value stated, 0.25.2 writes that reading as the concluded licence and
  the stated value as the declared one.

## One statement alone

What `read_statement()` gives, by outcome:

| Outcome | Distinct | Files | Of which probes (distinct) |
| --- | ---: | ---: | ---: |
| `id` | 170 | 309 | 6 |
| `notice` | 27 | 32 | 23 |
| `no-match` | 19 | 26 | 2 |
| `several-texts` | 12 | 16 | 0 |
| `not-read` | 7 | 24 | 0 |
| `tie` | 3 | 3 | 3 |
| `near-miss` | 0 | 0 | 0 |

No file is a near miss at 0.80, as the sweep found.

## Nothing stated: the file alone

`conclude([file])` beside 0.25.2's reading of the file with no hint:

| Convention | Same id | Both none | Gained | Lost | Changed |
| --- | ---: | ---: | ---: | ---: | ---: |
| `only` | 167 (289 files) | 49 (77) | 22 (44) | 0 | 0 |
| `or-later`, `none` | 163 (282) | 49 (77) | 22 (44) | 0 | 4 (7) |

Under `only` no file loses its licence and none changes it. The four
that change under the other conventions are the bare GNU texts (pylint
GPL 2, astroid LGPL 2.1, fickling LGPL 3, and the probe of the GPL 2
text under an "or later" notice): `-or-later`, or the bare id.

The rule names move as the rulings say: `single-text` to
`sole-statement` (160 distinct), `variant-default` kept (4), and
`variant-default` to `sole-statement` for the two MPL 2.0 texts
(decision 3 of the design note: `MPL-2.0` is no guessed variant).

The 22 gained (0.25.2 reads no id from the file alone):

| What | Distinct | Files | Typed result |
| --- | ---: | ---: | --- |
| An Apache notice at `similarity` 0.90 or over: cachecontrol, msgpack, sortedcontainers | 3 | 9 | `Apache-2.0`, `sole-statement` |
| The same header with a line added (probes): a restriction (6), a title, a URL, "All rights reserved.", copyright lines (4) | 12 | 12 | `Apache-2.0`, `sole-statement` |
| The GPL "or later" notice alone (probe) | 1 | 1 | `GPL-2.0-or-later` |
| A truncated text (probes): BSD-3-Clause without its disclaimer, MIT without its warranty, the MIT grant alone | 3 | 3 | `BSD-3-Clause`, `MIT`, `MIT-advertising` |
| A one-line file: `MIT License` (pdm-backend's demo projects), `Apache-2.0`, an `SPDX-License-Identifier` tag (probes) | 3 | 19 | `MIT`, `Apache-2.0`, `MIT` |

## What the provisional notice value lets through

The notice threshold in the modules is still the plain `similarity`
0.90 that the owner withdrew. Measured here, it does what the ruling
says it must not:

- **Six restriction probes declare `Apache-2.0`** ("Commercial use is
  prohibited.", "No commercial use.", "Not for military use.",
  "Non-commercial.", `NC`, and a copyright line with "No commercial
  use."), at 0.9091 to 0.9472. Rule X at 0.99 keeps every one out.
- **Three truncated texts declare an id as a notice**: `coverage`
  0.4633, 0.5471 and 0.3687. The `coverage` under 0.2 test of rule X
  keeps them out. The MIT grant alone reads `MIT-advertising`
  (`similarity` 0.9071), a licence the text is not.
- The modules do not strip copyright lines, so the bare header and the
  header with a trailing blank are a `tie` (`Apache-2.0`,
  `FSL-1.1-ALv2`) and conclude nothing, while one copyright line in
  front makes the same header a notice: the effect the plan inputs
  describe.

So rule X and its tie-break are needed before the modules are wired
in; with them the three real notices (9 files) keep `Apache-2.0` and
the 15 probes above lose it.

## A stated value beside a file

Each distinct file beside each of the eleven stated values: 2,618
pairs. Most are mismatches on purpose (an Apache id beside an MIT
text), so the counts say how the rules behave, not how real projects
would move.

| Old reading | Typed conclusion | Pairs | What it is |
| --- | --- | ---: | --- |
| the file's id, another licence than stated | none, `differs` (family or member) | 1,576 | rows 12 and 13: 0.25.2 concludes the file against the stated value |
| none | the stated value, `sole-statement` | 325 | the file gives nothing; see "Open for the plan" |
| both none | | 332 | several texts (132); a notice (173) or a one-line file (27) of another licence than stated |
| the same | | 172 | |
| one term of `MIT OR Apache-2.0` (`MIT` or `Apache-2.0`) | the whole expression, `statements-agree` or `stated-agrees` | 133 | row 16 (D6) |
| none | the stated bare `GPL-2.0` as `GPL-2.0-only`, `variant-default` | 37 | the convention on a stated value alone |
| none | `MIT OR Apache-2.0`, `sole-statement` | 29 | as the second row |
| the file's id | none, `differs` (variant) | 4 | row 14, with the notice alone |
| none | the stated value, `statements-agree` | 6 | a one-line file that 0.25.2 does not read |
| `GPL-2.0-only`, `stated-twin` | none, `differs` (exception) | 2 | row 15 (D4) |
| none | `GPL-2.0-or-later`, `text-variant` | 1 | stated `GPL-2.0` beside the "or later" notice alone |
| dulwich's `Apache-2.0 OR GPL-2.0-or-later` | none, `unknown` | 1 | two expressions of several terms (decision 12) |

No pair concludes an id that neither the stated value nor the file
names.

## The case table, as run

All 23 built cases. "Typed" is under the convention `only`; "0.25.2" is
the root of the project SBOM (the wheel root never has a concluded
licence there, as the sweep found).

| Row | Case | Typed concluded | 0.25.2 declared / concluded | Against "Proposed concluded" |
| --- | --- | --- | --- | --- |
| 1 | one text | `MIT`, `sole-statement` | `MIT` / none | as proposed |
| 2 | twins | `GPL-2.0-only`, `variant-default` | `GPL-2.0-only` / none | as proposed |
| 3 | the text states its variant | `GPL-2.0-only`, `variant-default` | `GPL-2.0-only` / none | **not as proposed** (`GPL-2.0-or-later`) |
| 4 | an id line; a tag line | the id, `sole-statement` | `Apache-2.0` / none; nothing | as proposed |
| 5 | a notice alone | `Apache-2.0`, `sole-statement` | nothing | D8a: msgpack's notice declares at 0.9023 |
| 5 | a notice, `MIT` stated | none, `differs` | `MIT` / none | the notice declares, so it conflicts |
| 7 | several texts (two cases) | none, `several-texts` | nothing | as proposed |
| 8 | the same | `MIT`, `statements-agree` | `MIT` / `MIT` | as proposed |
| 9 | a notice that agrees; a stated twin | the stated id, `stated-agrees`; `stated-twin` | the same | as proposed |
| 10 | `GPLv2`, the bare text | `GPL-2.0-only`, `variant-default` | `GPL-2.0` / `GPL-2.0-only` | as proposed |
| 11 | `GPLv2`, the text under an "or later" notice | `GPL-2.0-only`, `variant-default` | `GPL-2.0` / `GPL-2.0-only` | **not as proposed** (`GPL-2.0-or-later`, `text-variant`) |
| 12 | another licence | none, `differs` | `Apache-2.0` / `MIT` | as proposed |
| 13 | twins of another licence | none, `differs` | `MIT` / `GPL-2.0-only` | as proposed |
| 14 | `GPL-2.0-only`, the text under an "or later" notice | `GPL-2.0-only`, `stated-twin` | the same | **not as proposed** (none) |
| 15 | an exception stated | none, `differs` | stated / `GPL-2.0-only` | as proposed |
| 16 | an expression, one term's text | the expression, `statements-agree` | expression / `MIT` | as proposed |
| | a classifier (`BSD License`), the BSD-3-Clause text | none, `unknown` | a `LicenseRef-` / `BSD-3-Clause` | no family data (D3) |
| | a tag over another text | `Apache-2.0`, `sole-statement` | `Apache-2.0` / none | the tag wins, as today |
| | stated, no file | `MIT`, `sole-statement` | `MIT` / none | see below |

Rows 3, 11 and 14 fail for one cause, already in the plan inputs:
LicenseID 0.10.1 says `variant_stated` false for a whole text with an
"or later" notice over it, so the statement is the bare `GPL-2.0` and
the words are lost. The modules read the notice alone correctly
(`GPL-2.0-or-later`; beside `GPL-2.0` it concludes by `text-variant`,
beside `GPL-2.0-only` it differs). The proposed cells need either
LicenseID to say the variant for the whole text, or Pitloom to read the
notice apart from the text.

## Open for the plan

Not decided here; each is something the run showed and the rulings do
not settle in so many words.

1. **A stated value alone concludes** (`sole-statement`): 325 pairs and
   the case "stated, no file". 0.25.2 writes a declared licence and no
   concluded one there. Row 1 gives the rule for a file alone; whether
   it holds for a manifest value alone is the plan's.
2. **The convention on a stated bare id alone**: `GPL-2.0` in the
   manifest with no readable file concludes `GPL-2.0-only` by
   `variant-default` (37 pairs). D1 words the convention for a text.
3. **A one-line file is read by LicenseID** (decision 8): `MIT License`
   in pdm-backend's 16 demo projects becomes `MIT`. 0.25.2 does not read
   them. None is a root of a target here.
4. **A classifier** is passed to the modules as its last segment (`BSD
   License`), which names nothing, so beside the BSD-3-Clause text
   nothing is concluded where 0.25.2 concludes `BSD-3-Clause`. With no
   family data this is D3 as ruled; it is a visible loss.
5. **Rule X is not in the modules** (above): the notice value is the
   one thing in them known to be wrong against a ruling.

## Mutation run, repeated

The home-made textual run of the design note, on `main` 454d0e8, after
the review fixes: 180 mutants of 22 operators over the three modules,
against the five test files of the modules (the real-LicenseID file
aside). 39 survive:

| Survivors | Kind | Verdict |
| ---: | --- | --- |
| 29 | `\|` to `&` in a type annotation | equivalent: with `from __future__ import annotations` no annotation is evaluated |
| 2 | `<` to `<=` on two id sets, in `_licences()` | equivalent: equal sets return on the line before |
| 7 | `[0]` to `[-1]` on a sequence of one item, or on `("family", "member")` where either end gives the same answer | equivalent as the callers build them; `_as_claim()` would differ for a hand-built notice of several candidates |
| 1 | `results[0]` to `results[-1]` in `_from_results()`, the `texts` of a `several-texts` statement | **a test gap**: no test gives two rows whose `texts` differ |

The one gap is a recorded fact only (`LicenseStatement.texts`), read by
neither `relate()` nor `conclude()`. No test was added: this change
holds documents only.

## Not checked

- Real targets: the element-level records of the sdists, projects and
  the installed environment were not rebuilt from typed statements.
  That needs the statements of each element gathered as the code stage
  will gather them; a hand replication would measure the replication.
- The wheel route, the dependency route and Hub models (D11).
- More than one licence file per element: every run here is one file,
  alone or beside one stated value.
- watchdog and tzdata, absent from this corpus.
- Windows and macOS: the run was on Linux only.
- The scratch script is not in the repository and has no tests; its
  counts were read from one run.
