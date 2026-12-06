---
Created: 2026-12-06
Last-Modified: 2026-12-06
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The typed licence modules: what was measured, for the plan

See also: [licence-statements-typed.md](licence-statements-typed.md)
(the modules and their decisions),
[licence-statements-typed-sweep.md](licence-statements-typed-sweep.md)
("the sweep page": one file beside one stated value),
[licence-statements-typed-elements.md](licence-statements-typed-elements.md)
("the elements page": all statements of a real distribution),
[licence-statements-typed-notice-over-text.md](licence-statements-typed-notice-over-text.md)
("the notice page": rows 3, 11 and 14),
[licence-sweep.md](licence-sweep.md) (the harness and the baseline) and
[reconcile-0-25-2.md](../design/provenance-taxonomy/reconcile-0-25-2.md)
(the rulings D1 to D11 and the case table).

**Status:** a reading guide, nothing new measured here. Every count is
taken from the page named beside it; that page says how it was run and
what was not checked. Nothing is decided on this page and nothing in
Pitloom is changed: the three modules are wired into nothing.

## What stands

| Fact | Count | Page |
| --- | --- | --- |
| A file alone, convention `only`: the typed side loses or changes no id that 0.25.2 reads | of 238 distinct files: 167 the same, 49 both none, 22 gained, 0 lost | sweep |
| The case table: rows as proposed, of the rows the 23 built cases cover | all but rows 3, 11 and 14; row 5 concludes from a notice through the provisional value, where the table says none. Row 6 has no built case (the three probe files that tie conclude nothing), and row 15 only with the exception in the stated value. Beside the rows, the classifier with the BSD-3-Clause text concludes nothing where 0.25.2 concludes | sweep |
| Real distributions: the typed side concludes another licence than 0.25.2 states | 0 of 164 (143 installed, 21 sdist roots) | elements |
| Real distributions: the typed side concludes what 0.25.2 declares or concludes | 123 of 164 (107 installed, 16 sdist, by either gathering of the sdist files) | elements |
| The three conventions give the same result for every real distribution | 164 of 164: none states a bare id or holds a bare GNU text without a stated variant | elements |
| Mutation run over the three modules | 180 mutants, 39 survive: 38 judged equivalent (7 of them only as the callers build their input), 1 test gap (`texts` of a several-texts statement) | sweep |

## What is open, with its count

Each is a question for the plan of the code stage. Rows 1 to 5
are counted over real distributions; rows 6 to 9 rest mostly on built
cases or probes, with the few real files named in their cells. The
counts are what a what-if or a built case showed, not
a proposal.

| # | Question | What was measured | Page |
| ---: | --- | --- | --- |
| 1 | A statement that names no licence (a vague classifier or `License` value) stands beside one that does. Its relation is `unknown` (D3, decision 7), so nothing is concluded. | 41 of 164 real distributions conclude nothing, for any reason (`unknown` 28, `several-texts` 8, `differs` 4, `no-statement` 1, by the `License-File` gathering of the sdist files); 28 are freed by leaving such values out (19 installed and 4 sdist by the classifier alone, 1 by the value alone, 4 by both). For 12 of those, one statement is left and nothing agrees with it (httpx by the `License-File` list). After every what-if, ply and ml_dtypes still conclude nothing, and sniffio (sdist) through how its classifiers were fed, not as a finding. | elements |
| 2 | A file that holds several texts ends the conclusion (row 7), also where the metadata states one licence. | 8 installed; 6 for that reason only; mypy's one file not at the root is such a file too | elements |
| 3 | Bundled parts: which licence files speak for the package (D11). | 6 installed list a file not at the root; for 3 those files are the only cause. A rule on the path is not enough: numpy and ml_dtypes | elements |
| 4 | A stated value alone concludes (`sole-statement`); 0.25.2 writes only a declared licence there. | 325 file-and-value pairs; 9 installed and 3 or 4 sdist roots have no licence file | sweep, elements |
| 5 | Which files are a distribution's statements. 0.25.2 reads a different set by route. | sdist: the `License-File` list and the root names 0.25.2 reads differ for 5 of 21 roots, no conclusion changes | elements |
| 6 | Rule X is not in the modules; the notice value is the withdrawn plain 0.90. | six restriction probes and three truncated texts declare an id; for a file alone, three real Apache notices declare an id only through it; with all statements of a real distribution, no conclusion and no rule changes at 0.0, 0.95 or above 1 (6 notices; the 3 that conclude do so because the metadata agrees) | sweep, elements |
| 7 | The words over a GNU text (rows 3, 11 and 14). | on one built case (GPL 2), read apart at the title line, the three rows give the proposed licence (row 3 by `text-variant`, not the table's `sole-statement`); it needs a rule of Pitloom's for where the text starts (the pattern tried finds no title in a copy with CRLF line ends) and does not cover a notice after the text; no real file has the GNU notice there; one real file (dulwich) has a tag and a whole Apache text there | notice |
| 8 | A one-line licence file is read by LicenseID (decision 8); 0.25.2 does not read it. | 16 demo projects in the corpus, none the root of a target; no one-line file in 164 real distributions (3 files there hold a tag in prose and read by it) | sweep, elements |
| 9 | The convention on a stated bare id with no file (`GPL-2.0`). | 37 built pairs; none in 164 real distributions | sweep, elements |

Two more that the pages name and did not count: one statement per
classifier, where the pages fed the classifiers as one value; and what
a rule writes (an `INFO:`, a conflict record) for a statement it leaves
out.

## What depends on LicenseID 0.10.1

Where an answer of LicenseID 0.10.1 limits what the modules can say.
The pages do not measure what a better answer would give. For rows 3,
11 and 14 either LicenseID says the variant or Pitloom reads the
notice apart; rule X and a rule for one statement left alone are
Pitloom's in any case:

| What LicenseID 0.10.1 gives | Effect here | Page |
| --- | --- | --- |
| No family data: `BSD License` names nothing | the BSD-3-Clause case of the sweep: "With no family data this is D3 as ruled; it is a visible loss". It is part of question 1, not all of it: other vague values are `Public Domain`, `PSFL`, `Expat license`, and 12 of the 28 need a rule for one statement left alone | sweep, elements |
| `variant_stated` is false for a whole GPL text, whether an "or later" notice is above, below or absent; `texts()` does not report the notice | rows 3, 11 and 14 | sweep, notice |
| An "only" notice in prose is not read as stating the variant (four wordings, 0.8084 to 0.8231, or no match) | a file cannot say `-only` in prose; the mirror of row 14 concludes against the file's words | notice |
| The GPL 3 header alone ties four ways; with a copyright line it is a notice at 0.8242 with no id | an input to rule X, which is a rule of Pitloom's | notice |
| The bare Apache header ties with `FSL-1.1-ALv2` | an input to rule X: the owner let the tie through on the condition of a stable tie-break of Pitloom's, not yet chosen ([plan inputs](../design/provenance-taxonomy/reconcile-0-25-2-plan-inputs.md)); the modules do not strip copyright lines | sweep |

## What nobody measured

- The wheel route, the project route from source and Hub models, at
  the level of all statements of one element.
- Windows and macOS: every run was on Linux, in one environment.
- The statements were gathered by scratch scripts kept out of the
  repository. The files of an installed distribution came from
  Pitloom's own functions; the metadata was read by hand.
- Those scripts have no tests, and each count is from one run.
- The sdist roots were not read through the project route itself.
- Over a GNU text: only GPL 2 was built; not LGPL, AGPL or GFDL texts,
  other titles, or a head with a second notice.
- Row 6 of the case table as a built case, and row 15 with the
  exception in the text.
- watchdog and tzdata, absent from the corpus of the sweep page.
- The baseline `base.jsonl` was taken as the harness wrote it, on
  454d0e8; the licence code is the same on the trees measured.
