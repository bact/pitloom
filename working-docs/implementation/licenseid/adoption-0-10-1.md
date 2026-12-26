---
Created: 2026-12-03
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# LicenseID 0.10.1: floor, removals and sweeps

What #651 built on LicenseID 0.10.1 (database build 11), what each removal
rests on, and the before/after sweeps. The one item not built (ruled,
planned after 0.25.2) is in
[licenseid-0-10-1-adoption.md](../../design/licenseid-0-10-1-adoption.md).

See also: [README.md](README.md),
[floor-0-9-4-sweep.md](floor-0-9-4-sweep.md) (the sweep this one follows),
[upstream-issues.md](upstream-issues.md) (items 3, 6 and 10, answered),
[license-rules.md](../../design/license-rules.md#4-declared-or-concluded)
(the text-match rule as built),
[licences-and-licenseid.md](../../design/known-bugs/licences-and-licenseid.md).

## Floor

`licenseid>=0.10.1,<0.11` in `pyproject.toml` and every spelling
`tests/test_licenseid_floor_docs.py` checks (README, AGENTS.md, `docs/`,
`skills/`, the `_license_resolve` docstring). The rules below are wrong
under 0.10.0: they drop what 0.10.0 still needs (see "Rule variants").
The CI step `licenseid update --source packaged` builds database 11
unchanged; `DatabaseNotReadyError` is read through `.condition`
(`_missing_database_path`) or relayed as LicenseID words it, so no
Pitloom text matches LicenseID's message wording.

## Built, with the evidence for each removal

The "Evidence" column says which kind each removal has: a test that
fails with LicenseID 0.10.0 and passes with 0.10.1 (the branch's tests,
13 such cases), or the sweep alone (the rule variants below, where taking
the rule out changes no answer on 0.10.1).

| Removed | Why it is no longer needed | Evidence |
| - | - | - |
| `extract/_license_names.py` (`UNREAD_LISTED_NAMES`, `same_licence`) and its drift guard | `resolve()` reads every List name of the bundle as its id, a deprecated id's included (`GNU Free Documentation License v1.3` is `GFDL-1.3`, `assumed_only`, step `listed_name`) | Fails on 0.10.0: `test_every_list_name_reads_as_its_id` (`tests/test_licenseid_contract.py`), 3 cases of `test_a_deprecated_id_agrees_with_its_list_name` (`test_field_agreement.py`), 2 of `test_a_list_name_is_its_id_only_through_the_reading` (`test_deps_license.py`) |
| The `coverage` clamp (`_fit`) and the 1.0-cap branch | `coverage` is at most 1: 0 of 531 rows above 1 on 301 files (0.10.0: 492 of 1,249) | Sweep only: the rule variants below (no answer changes on 0.10.1) |
| The 0.01 near-tie margin, `_fits_worse` and `_family` | `score` is a ranking (a text held whole and first is 1.0); `same_text` names the ids of one text (a GPL `-only`/`-or-later` pair, `MPL-2.0` and its no-copyleft twin) | Fails on 0.10.0: the corpus test on six, setuptools, pyparsing and pydantic_core's MIT texts (0.10.0 also scores `JSON` or `FSL-1.1-MIT` 1.0: a tie). The rule itself: `test_the_first_ranked_decide` (mocked rows) |
| The second reading without copyright notice lines (`_reading_inputs`, `_best_readings`) | LicenseID finds a licence after its notice: every fixture of `tests/fixtures/license-texts/` ranks its licence first as written; the second reading turned msgpack's and watchdog's Apache 2.0 `COPYING` into a tie | Sweep only (the variants below); `test_a_licence_text_is_read_once_as_written` (mocked) holds the one reading |
| The line-break guard in `resolve_value` | `resolve()` refuses a value with any line break (`\n`, `\r`, `\v`, `\f`, U+0085, U+2028, U+2029; reason `line break: U+000D`) | Fails on 0.10.0: 3 cases of `test_a_value_naming_no_single_licence_stays_text` (`\r`, `\x0b`, U+2028) |

Kept, each still needed on 0.10.1:

- The 100-character floor (`_MIN_LICENSE_TEXT_LENGTH`): one line of the
  MIT grant scores 1.0 for `Adobe-Glyph`, `Bitstream-Vera` and `Clips`.
- The `texts()` fallback for several texts: numpy's `LICENSE.txt` gets no
  row from `detect()`.
- `refusal()`'s "more than one line" wording and the classifier's `\n`
  rule: they word Pitloom's own message, not a reading.

The rule as built: the rows sharing the top score are the first ranked
(none when that score is under 0.85). A fragment is an input whose
`coverage` of the row's text is under 0.8 (the bound LicenseID
documents) and whose `texts` does not hold that text.

- One text ranked first (every other first-ranked row in the first's
  `same_text`): a stated id among the first's id and its `same_text`
  wins, whatever the coverage; else the first, unless the input is a
  fragment of its text, which gives none. A stated twin ranked below
  the first counts through `same_text`.
- The text's own variant wins (owner, 2026-12-03): when the row's
  `variant_stated` is `True`, a stated twin of the other variant does
  not win and the row's id stands, so the declared and concluded
  licences differ visibly. An LGPL 2.1 "any later version" notice
  ranks `LGPL-2.1-or-later` 0.9187 first (`variant_stated` `True`) and
  `LGPL-2.1-only` 0.8614 third, and gives `LGPL-2.1-or-later` with
  `-only` stated; a GPL 3 notice gives `GPL-3.0-or-later` beside a
  stated `GPL-3.0-only`. A `variant_stated` absent or not a bool is
  `False`: a verbatim text lets the stated twin win.
- Several texts ranked first: a stated id among them or their twins
  (the first row's own `same_text`, the variant rule above) wins unless
  the input is a fragment of its text; else a tie, none.
- A fragment ranked first alone that nothing stated agrees with is said
  (owner: "docs + INFO line"): one `INFO: FILE=<file>: only a notice or
  fragment of <expression>; not concluded without a stated licence that
  agrees [license-ambiguous/notice]` per file and text per process, on
  every reader of licence files (a project's, a dependency's, a Hub
  repository's), with no conflict reported.

So a fragment ranked first (a notice, one sentence) gives a licence
only when a stated id agrees with it (the owner's ruling, 2026-12-03).
With nothing stated it gives none: a copyright line and one sentence
of the MIT grant ranks `MIT-0` first (coverage 0.23), of the MIT
warranty `HPND-sell-variant-MIT-disclaimer-rev` (0.29), of a GPL 3
notice `GPL-3.0-or-later` (0.008), of the ISC grant `pkgconf` (0.6);
each gives none, and with `MIT` stated the two MIT sentences still give
none, never `MIT-0` or the HPND variant. The one-line MPL 2.0 header
(coverage 0.017 for `MPL-2.0` and its twin) gives the twin stated, else
none. The Apache 2.0 notice (coverage about 0.06) gives `Apache-2.0`
only beside a stated `Apache-2.0`: the bare notices of the sweep below
lose their answer with nothing stated, an accepted loss.

One sentence of the MIT grant scores 1.0 for 20 licences (MIT's
coverage 0.12, the others 0.03 to 0.13), so without the fragment bound
any of them stated would win, and which one LicenseID's 20-row cut
keeps decides; `stated_text_agrees` read a one-sentence `License`
header as agreeing.

Removing the second reading costs nothing on the corpus. Synthetic heavy
notice blocks can drop an HDF5 text below 0.85, or read
`BSD-3-Clause-HP` as `BSD-3-Clause`; that loss is accepted.

Not changed, checked: Pitloom reads no `trust` value, so the trust
classes (eCos2, `resolver_rule`) need nothing; the `whitespace` step now
also marks a non-ASCII space before "or later" (`_as_form` folds it, so a
form-only reading stays form-only).

## Rule variants on 301 files, 14 stated values each

Each rule was changed alone in `main`'s module and run on the 301 licence
files (the fixtures, every licence file of the development environment,
sympy's `LICENSE`, the sdist fixtures') with nothing stated and 13 stated
ids: 4,214 answers per run.

| Change to `main`'s rule | Changed on 0.10.1 | On 0.10.0 |
| - | -: | -: |
| No `coverage` clamp | 0 | 190 |
| No 1.0-cap branch | 0 | 174 |
| 0.01 margin set to 0 | 0 | 185 |
| No `_fits_worse` | 0 | 1,398 |
| One reading, as written | 26 (msgpack, watchdog `COPYING`: none to `Apache-2.0`) | 118 |
| A row in the first's `same_text` is no rival | 26 (pathspec, ml_dtypes `LICENSE.eigen`: none to `MPL-2.0`) | 26 |
| A tie judged by `similarity` (plan item 5) | 91 (cachecontrol, ...: `Apache-2.0` to none) | 131 |
| A stated id judged by `similarity` | 3 (`py_spdx_license` data file: stated GPL-family id to none) | 7 |

Plan item 5 ("compare `similarity`, not `score`") is built as "score only
ranks": no rule compares two scores for closeness, and a tie is judged by
`same_text`. A similarity window was measured and not adopted: it loses
91 answers where a verbatim licence sits beside a longer text that holds
it (`FSL-1.1-ALv2` beside `Apache-2.0`).

## Direct reads: 301 licence files, nothing stated

| Run | Answers | Several texts |
| - | -: | -: |
| `main`, LicenseID 0.10.0 | 233 | 17 |
| `main`, LicenseID 0.10.1 | 251 | 17 |
| #651, LicenseID 0.10.1 | 248 | 17 |

- `main` 0.10.0 to 0.10.1, 18 new, none lost or changed: MIT for mdurl,
  tqdm, ruff, beautifulsoup4, mypy_extensions, ast_serialize's crates
  file; Apache-2.0 for requests (installed and sdist), rfc8785, bandit,
  coverage, packaging's `LICENSE.APACHE` (4 copies), pip-api, pip-audit
  and a pylock fixture.
- 0.10.1, `main` to #651: 2 new, pathspec and ml_dtypes `LICENSE.eigen`
  `MPL-2.0` (`same_text`); 5 lost, the Apache 2.0 notices of
  cachecontrol, sortedcontainers, tzdata, python_dateutil and coverage's
  `NOTICE.txt` (`Apache-2.0` to none: a fragment with nothing stated).
  msgpack and watchdog `COPYING`, the same notice, give none on both.
- `main` on 0.10.0 to #651 on 0.10.1: 20 new, the 2 and 18 above; the
  same 5 lost.
- sympy's `LICENSE` stays several texts (no licence).
- Stated, `main` to #651 on 0.10.1: 105 of 4,816 answers change.
  pathspec and ml_dtypes `LICENSE.eigen` give `MPL-2.0` (28, all but
  the two MPL ids stated). The Apache 2.0 notices give none with
  anything but `Apache-2.0` stated (77): 15 each for cachecontrol,
  sortedcontainers, tzdata, python_dateutil and coverage `NOTICE.txt`,
  and a stated `FSL-1.1-ALv2` (ranked below the first) on msgpack and
  watchdog `COPYING`, `FSL-1.1-ALv2` on `main`. With `Apache-2.0`
  stated all 7 notices give `Apache-2.0`, as on `main`.
- Stated, #651 before and after the agreement rule: the same 105
  answers, the 7 notices giving none with anything but `Apache-2.0`
  stated (15 each); nothing else changes, nothing stated (255 to 248)
  or stated. The stated-twin cases (the MPL header, the LGPL notice)
  are not in the 301 files; the tests carry them.
- The variant rule and a twin in a tie, against e1c80cf9: no answer
  changes on the 301 files, nothing stated (248) or with the 16 stated
  values (4,816). With five `-only` ids stated (GPL 2.0 and 3.0, LGPL
  2.1 and 3.0, AGPL 3.0; 1,505 answers), 10 change, all on two copies
  of the SPDX licence list's `licenses.json` (poetry-core's,
  py_spdx_license's): none to the `-or-later` id. LicenseID ranks seven
  GPL-family `-or-later` rows first there, each `variant_stated`; the
  stated `-only` is the first's twin, so it now counts, and the file's
  stated variant wins. Such a data file is no licence-file name; no
  reader picks it.
- The `INFO:` line: the 7 Apache 2.0 notices name `Apache-2.0` in 105
  of the 4,816 stated answers (every stated value but `Apache-2.0`).
- Two rules from the 0.25.2 review (#652). A notice ranked first beside
  the whole text of a licence outside its text is several texts:
  python_dateutil's `LICENSE` (the Apache 2.0 notice, then BSD-3-Clause;
  `texts` lists only BSD-3-Clause) gives none, whatever is stated, said
  by `license-ambiguous/several-texts`. A stated List name counts as the
  id `classify_license` reads it as (`Apache License 2.0` agrees with the
  Apache 2.0 notice), as the declared licence does. A stated licence text
  that is a notice stays declared as written (owner ruling 2026-12-03:
  nothing from another source changes a declared value). Each licence
  read from a file names its rule (`Rule`, `_license_rules.py`). Sweep in
  the PR description.

## SBOM sweep

`loom` on the fixture projects, seven declared-value probes, site
probes, the environment and Pitloom itself; runs `main`/0.10.0,
`main`/0.10.1 and #651/0.10.1.

- Each deprecated id's List name (`Affero General Public License v1.0`,
  `GNU Affero General Public License v3.0`, `bzip2 and libbzip2 License
  v1.0.5`, `GNU Free Documentation License v1.3`, the Classpath and GCC
  exception names, `wxWindows Library License`) is its id, not a
  `LicenseRef-loom-text-` element; provenance gains `Normalized-From`,
  `Method: licenseid_resolution`, `Resolution-1 (listed_name)` and, where
  ambiguous, `Deprecated-License-Id`; one `INFO: ... read as X
  (listed_name) [license-expression-invalid/resolved]` line each (since
  2026-12-25 none for a classifier: ruling 10 of
  [licence-lists-as-built.md](../licence-lists-as-built.md)).
- Site probes: mdurl, mypy_extensions, ruff and tqdm gain `MIT`;
  requests and rfc8785 `Apache-2.0`; pathspec `MPL-2.0` (#651 only).
- Environment and self SBOM: rfc8785 and pip-audit gain a declared
  `Apache-2.0` from their file beside the `Apache Software License`
  classifier, with a G2 conflict (the open narrowing entry of the known
  bugs, as safetensors has); pip-api's `License` header holding the Apache
  body reads as `Apache-2.0`, not a text element.
- Noise only: the `licenseid` package version; a dirty-tree local
  version suffix on two pdm lock fixtures. Two targets fail alike in
  every run (the dynver fixture, the requests-html Pipfile).
- The agreement rule, re-run on every target: no licence relationship
  read from a file changes. The environment SBOM's cachecontrol,
  coverage, msgpack, sortedcontainers, tzdata and watchdog keep their
  declared `Apache-2.0` and python-dateutil its `BSD-3-Clause`, from
  their metadata; the only differences are packages added to the run's
  environment since the first run.

- The variant rule and the `INFO:` line, re-run on every target: no
  licence relationship changes and no target says
  `license-ambiguous/notice` (the environment's notice packages state an
  SPDX licence, so their files are not read; no fixture project holds a
  notice).

Not measured: Windows, macOS, the manual CLI checks' full run, a
damaged database.

## Plan items

From [licenseid-0-10-1-adoption.md](../../design/licenseid-0-10-1-adoption.md):

1. Floor raised: done.
2. Clamp dropped: done.
3. Name table dropped: done.
4. `same_text` is no rival: done; the 0.01 window fired on nothing else
   and is gone.
5. Score only ranks: done as above; a similarity window rejected.
6. A row beside several texts: ruled (a file's own licence name, matched
   by a text in it), planned after 0.25.2; not built here.
7. Second reading: removed.
8. Fixtures and docs: done (`expected.json` notes and README for 0.10.1,
   `license-rules.md`, the known-bugs entries closed).
