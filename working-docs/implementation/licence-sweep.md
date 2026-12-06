---
Created: 2026-12-05
Last-Modified: 2026-12-05
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The licence sweep harness, and a baseline on `main`

See also: [reconcile-0-25-2.md](../design/provenance-taxonomy/reconcile-0-25-2.md)
(the rulings D1 to D11 this measures for),
[reconcile-0-25-2-plan-inputs.md](../design/provenance-taxonomy/reconcile-0-25-2-plan-inputs.md)
(its "Left to the plan" asks for the three thresholds; what the owner
ruled from this page), [adoption-0-10-1.md](licenseid/adoption-0-10-1.md) (the
earlier sweep of 301 files), `scripts/licence_sweep/` (the harness),
[licence-sweep-thresholds.md](licence-sweep-thresholds.md) (the thresholds,
measured), `tests/scripts/test_licence_sweep*.py`.

**Status:** the harness is built and changes no behaviour of Pitloom. The
owner accepted three values on 2026-12-05 (near miss, "matches
nothing", the gate on `score`); the D8a value was accepted and withdrawn
the same day, and rule X, measured below, takes its place as a proposal.
Since ruled (2026-12-05): rule X at 0.99, its tie let through with a
tie-break of Pitloom's own; where this page says "proposed" or "still
has to rule", the plan-inputs page holds the ruling.
No code applies any of them yet. Baseline: `main` ba3e4075 (0.25.2), LicenseID 0.10.1 (list
3.29.0), Python 3.13, Linux, 2026-12-05.

## Running it

```shell
licenseid update --source packaged          # once per environment
.venv/bin/python scripts/licence_sweep --out OUT                 # this tree
.venv/bin/python scripts/licence_sweep --base MAIN --head TREE --out OUT
.venv/bin/python scripts/licence_sweep --out OUT --manifest OLD/manifest.jsonl
.venv/bin/python scripts/licence_sweep --out OUT --only 'case-*' --files 'probe/*'
```

`MAIN` and `TREE` are two checkouts (two git worktrees). Each tree runs in
its own processes with `PYTHONPATH` set to its `src`; a run fails if the
`pitloom` a worker imported is not that tree's. Both trees use the
interpreter that runs the harness, so its environment (LicenseID, the
installed distributions) is the same for both. The corpus always comes
from one checkout (`--corpus-root`, default: the one holding the
harness). `SOURCE_DATE_EPOCH` is pinned. A full run of two trees takes
about two minutes with `-j 6`.

The network is blocked by `_netguard/sitecustomize.py`, on the
`PYTHONPATH` of every worker after the tree's `src`: Python imports it
at start-up in the worker and in each Python process the worker starts
with that environment. `connect`, `connect_ex`, `create_connection` and
`getaddrinfo` fail there, and each attempt is written to a file the
run counts (`network_attempts`). A worker without the guard stops.

A file over Pitloom's cap of 256 KiB, or one that cannot be read, is not
dropped: the manifest lists it as `skipped` with the reason and no
digest, stdout counts it (`CORPUS_SKIPPED`) and stderr names it. A
fixture that is no readable archive, a duplicate record id or a path
into the hostile fixtures ends the run with one `ERROR:` line.

Written to `OUT`:

| File | Holds |
| --- | --- |
| `manifest.jsonl` | one line per licence file: shown path, kind, distribution and version, sha256, size |
| `base.jsonl`, `head.jsonl` | the records of each tree, sorted; no machine path, no clock |
| `counters.json`, `counters.txt` | the counters of the base tree, with the list behind each and the threshold trials |
| `diff.json`, `diff.txt` | with two trees: every record that moved, by kind of move, counts on top |

Records: `file` (one licence file read alone: `read_license_text` with
nothing stated and with 11 stated values, LicenseID's first five rows,
the best `similarity` over all rows, an `SPDX-License-Identifier` tag
and what stands beside it, and where a fragment ranks first the rows of
the text without its copyright notice lines), `target` (one SBOM: its outcome and its
`INFO:`, `WARNING:` and `ERROR:` lines) and `element` (declared and
concluded licences, licence conflicts, and the provenance keys on the
element, the relationship and the licence element).

Kinds of move: record gained or lost; declared changed; concluded
gained, lost or changed; conflict gained or lost; provenance key
changed (a key appears on, or leaves, a role's licences); provenance
value changed (same keys and licences, another value); root changed;
stderr line changed; outcome changed; reading changed (per stated
value); detection changed (LicenseID's rows). A record can be listed
under several.

Checked: `main` against this branch gives 0 moves and byte-identical
record files (the branch changes nothing under `src/`); a scratch copy
of `main` with `_FRAGMENT_COVERAGE` set to 0.05 gives 49 moves (38
readings, 2 declared, 1 concluded gained, 1 conflict gained, 3
provenance keys, 1 provenance value, 3 stderr lines).

## The corpus of this run

465 licence files, 289 distinct by sha256; none skipped. Digest of the
whole manifest: `e5417e04080e...`.

| Kind | Files | Digest (first 12) | Follows |
| --- | ---: | --- | --- |
| `fixture`: licence-named files under `tests/fixtures/`, all of `license-texts/` | 44 | `af07bbcf6532` | the repository |
| `sdist`: licence-named members of the 21 `.tar.gz` fixtures, at any depth | 127 | `72289af1a855` | the repository |
| `probe`: 65 texts built from fixtures and fixed lines (`_sweep_probes.py`, `_sweep_probe_headers.py`, `_sweep_probe_texts.py`) | 65 | `03be9e21a761` | the repository |
| `dist`: all of `.dist-info/licenses/`, and licence-named files of `.dist-info/`, of 164 installed distributions | 229 | `02407bd72b77` | the environment |

This is not the corpus of the 301-file sweep: that environment is gone,
sympy is not installed here, and this one counts every member of an
sdist and every file under `licenses/` (so `AUTHORS` and `CHANGELOG`
files too). The first three digests are the same on any machine at this
commit; the `dist` one changes with every upgrade. Nothing under
`tests/fixtures/aimodels/hostile/` is listed or opened (the walk does
not enter it, and a path naming it is refused).

SBOM targets, 90: 21 fixture projects, 21 sdists, 23 built cases each
as a project and as a wheel (no wheel is among the fixtures), one model
folder (a safetensors fixture and an MIT text) and the installed
environment. One target fails on every tree
(`sampleproject-hatchling-dynver`, an invalid version on purpose).

## Baseline on `main`

File level, the 400 real files (probes apart), nothing stated: 304 give
an id (295 `single-text`, 8 `variant-default`, 1 `text-variant`), 17 hold
several texts, 11 are a notice, 68 give nothing (42 are under 100
characters). With `Apache-2.0` stated the 11 notices give `Apache-2.0`
(`stated-agrees`); no other stated value moves more than 3 answers.

Element level: 315 element records in 90 targets; 287 with a declared
licence, 28 with a concluded one (17 sdist roots, 11 built projects; no
dependency, no wheel), 24 with a licence conflict (12 in the
environment, each a classifier text beside a file's id), 28 roots with
no licence at all, 40 tagged stderr lines, 0 network attempts.

| Counter | Files | Distinct | Real, distinct |
| --- | ---: | ---: | ---: |
| A fragment ranks first (`coverage` under 0.8, not in `texts`) | 59 | 46 | 12 |
| Holds an `SPDX-License-Identifier` tag | 6 | 6 | 4 |
| A tie at the top (two texts, at or over the gate) | 4 | 4 | 0 |
| First row under the gate of 0.85 | 14 | 7 | 6 |
| No row from LicenseID (100 characters or more) | 20 | 20 | 19 |
| Best `similarity` under 0.85 | 32 | 23 | 18 |
| Under 100 characters | 44 | 10 | 8 |
| An id although the first row's `similarity` is under 0.85 | 9 | 8 | 8 |
| Only one side has a `WITH` (elements) | 1 | | 0 |
| Wheel root with a licence file and no licence | 10 | | built cases |
| Metadata states an SPDX licence, a file read alone gives another | 32 | | 11 packages |

## The lists

**A fragment ranks first.** The 12 real files, with the first row's
`similarity`:

| File (one copy of each) | First row | `similarity` | `coverage` | `score` | Today |
| --- | --- | ---: | ---: | ---: | --- |
| sortedcontainers `LICENSE` | Apache-2.0 | 0.9274 | 0.0571 | 1.0 | notice |
| cachecontrol `LICENSE.txt` (3 copies) | Apache-2.0 | 0.9238 | 0.0571 | 1.0 | notice |
| msgpack `COPYING` (4 copies) | Apache-2.0 | 0.9023 | 0.0596 | 0.993 | notice |
| coverage `NOTICE.txt` | Apache-2.0 | 0.8647 | 0.0677 | 0.9554 | notice |
| tzdata `LICENSE` | Apache-2.0 | 0.8638 | 0.0639 | 0.9545 | notice |
| watchdog `COPYING` | Apache-2.0 | 0.8488 | 0.069 | 0.9395 | notice |
| packaging `LICENSE`, a pointer to two files (6 copies) | RPL-1.1 | 0.7441 | 0.0061 | 0.7441 | none |
| sniffio `LICENSE`, a pointer | MVT-1.1 | 0.6629 | 0.012 | 0.6629 | none |
| cyclonedx-python-lib `NOTICE` | Apache-1.1 | 0.6103 | 0.0532 | 0.6103 | none |
| numpy `splitmix64/LICENSE.md`, a CC0 dedication | Unlicense | 0.5222 | 0.2513 | 0.5222 | none |
| certifi `LICENSE`, prose then the MPL notice (3 copies) | MPL-2.0 | 0.4854 | 0.0669 | 0.5301 | none |
| python-dateutil `LICENSE`, a notice then BSD-3-Clause (2 copies) | Apache-2.0 | 0.4738 | 0.2639 | 0.9187 | several |

For each of the six Apache notices the next row is `FSL-1.1-ALv2`, and
in four its `similarity` is higher than Apache-2.0's (0.9653 against
0.9238 for cachecontrol). The built probes:

| Probe | First row | `similarity` | `coverage` | Today |
| --- | --- | ---: | ---: | --- |
| a GPL 2 "or later" notice alone | GPL-2.0-or-later, `variant_stated` | 1.0 | 0.0144 | notice |
| BSD-3-Clause without its disclaimer | BSD-3-Clause | 0.9345 | 0.4633 | notice |
| MIT, the grant paragraph only | MIT-advertising | 0.9071 | 0.3687 | notice |
| MIT without the warranty paragraph | MIT | 0.9041 | 0.5471 | notice |
| msgpack's notice, then "Commercial use is prohibited." | Apache-2.0 | 0.8786 | 0.0621 | notice |
| the notice, then a no-commerce sentence (19 words) | Apache-2.0 | 0.8721 | 0.0708 | notice |
| the notice, then "the remainder is proprietary" | Apache-2.0 | 0.8552 | 0.0708 | notice |
| the notice, then a Commons Clause condition | Apache-2.0 | 0.7353 | 0.0953 | notice |
| the notice, then both | Apache-2.0 | 0.6813 | 0.1066 | notice |

Every one of the five "notice, then a restriction" probes gives
`Apache-2.0` by `stated-agrees` when `Apache-2.0` is stated: today's
rule reads a stated id into a notice whatever follows it.

**A tag.** boolean.py `README.rst` (`BSD-2-Clause`; 2,800 characters
beside it, no licence text), dulwich `COPYING` (`Apache-2.0 OR
GPL-2.0-or-later`; 29,513 characters beside it that LicenseID reads as
no one text), license-expression `NOTICE` (`Apache-2.0`; beside it an
Apache notice, 0.8785), the SPDX model's `LICENSE` (`CC-BY-4.0`; beside
it the text of `Community-Spec-1.0`, 0.9989: the tag and the text
differ). Probe: an `Apache-2.0` tag over the MIT text reads as
`Apache-2.0`, `single-text` (beside it MIT, 0.9751). A tag alone in a
file (28 characters) gives nothing today: LicenseID has the row
(`method` `tag`), Pitloom's length test comes first.

**Ties.** None in the 400 real files as they are. Five probes, each
`score` 1.0 and `similarity` 1.0 for every text tied, and each gives
nothing: the clean Apache header alone and with a trailing blank
(`Apache-2.0`, `FSL-1.1-ALv2`), the GPL 3 notice (`GPL-3.0-or-later`,
`LGPL-3.0-or-later`), the MPL 1.1 header (`MPL-1.1`, `NPL-1.1`) and the
MIT warranty paragraph alone (`ECL-1.0`, `FSL-1.1-MIT`, `Linux-OpenIB`,
`MIT`, `MIT-0`). Under a copyright line the MPL 1.1 header no longer
ties and reads as a notice of `MPL-1.0`, the wrong version (`score`
0.9432, `similarity` 0.9016).

**Under the gate.** Six real files: the five "none" rows of the first
table (0.4854 to 0.7441) and numpy `highway/LICENSE` (Apache-2.0, 0.7008,
`coverage` 1.0, three texts held: several). The nearest id is wrong for
four of them (RPL-1.1, MVT-1.1, Apache-1.1, Unlicense) and right for
certifi's, the lowest. Probe: the Apache notice then the MIT text gives
MIT at 0.7811 (`score` 0.8128) and nothing today.

**Low against everything.** 19 real files have no row: 5 hold several
texts (`texts()` names them), 14 are `AUTHORS`, `CONTRIBUTORS`,
`CHANGELOG` and `CODE_OF_CONDUCT` files that wheels ship under
`licenses/`. Files with rows and a best `similarity` under 0.85: the six
above, and those of the next list.

**An id although `similarity` is under 0.85** (the gate reads `score`):
ast-serialize `crates/LICENSE` and ruff `LICENSE` (MIT, 0.1051: the MIT
text first, then 20,000 characters of other notices), pymdown-extensions
`LICENSE.md` (MIT, 0.4168), license-expression `README.rst` (Apache-2.0,
0.4729, `coverage` 0.9347, not in `texts`: a README read as a licence),
numpy `random/LICENSE.md` (BSD-3-Clause, 0.5887), mdurl (MIT, 0.6413),
tqdm (MIT, 0.7248), onnx `NOTICE` (BSD-3-Clause, 0.8181), numpy
`dragon4_LICENSE.txt` (MIT, 0.8479). Seven of the nine hold the text
whole. Of the 303 answers that have a `similarity`, 262 are at 0.95 or
over, 21 from 0.90, 11 from 0.85 and 9 under.

**Only one side has a `WITH`.** No real element. The built case (row
15: `GPL-2.0-only WITH Classpath-exception-2.0` stated, the plain GPL 2
text): declared as stated, concluded `GPL-2.0-only` by `stated-twin`,
one conflict Annotation.

**Wheel roots.** Each of the ten built wheels that holds a licence file
and states nothing ends with no licence (one text under `licenses/` or
right in `.dist-info`, twins, an id line, a tag, a notice, several
texts). The 13 that state a licence keep it alone: no concluded licence,
no conflict (`Apache-2.0` stated over the MIT text). The model folder's
root has none either, with an MIT `LICENSE` beside the model.

**Metadata against a file read alone**, 32 pairs in 11 packages of the
environment (today these files are not read, since the metadata states
an SPDX licence):

- 3, only the variant parts them (the stated id has the file's text):
  astroid `LGPL-2.1-or-later` and fickling `LGPL-3.0-or-later` and pylint
  `GPL-2.0-or-later`, each against the bare text read as `-only`.
- 14, the file's id is one term of the stated expression (D6): numpy
  (11), packaging (2), tqdm (1).
- 2, a top-level file of another licence: ml-dtypes `LICENSE.eigen`
  (`MPL-2.0` beside `Apache-2.0`), onnx `NOTICE` (`BSD-3-Clause` beside
  `Apache-2.0`).
- 13, a bundled part's file deeper down: pip's vendored packages (8),
  h5py (3), flit-core (1), numpy `lapack_lite` (1).

So a dependency setting that compares every file would raise 15
conflicts here that are no disagreement about the package's own licence.

**The case table, run.** Project route as the table says, with three
readings to correct in `reconcile-0-25-2.md` (since noted on the
plan-inputs page):

| Row | Case | Project today | Wheel today |
| --- | --- | --- | --- |
| 1 | none; MIT text | declared MIT, `single-text` | no licence |
| 2 | none; GPL 2 text | declared GPL-2.0-only, `variant-default` | no licence |
| 3 | none; "or later" notice, then the GPL 2 text | declared GPL-2.0-only, `variant-default` | no licence |
| 4 | none; `Apache-2.0` as the whole file | declared, `stated-in-file` | no licence |
| 4 | none; a tag line alone | no licence | no licence |
| 5 | none or MIT; an Apache notice | none from it, one `INFO:` | as stated |
| 7 | none; several texts | none, one `INFO:` | no licence |
| 8 | MIT; MIT text | declared and concluded MIT | declared only |
| 9 | LGPL-3.0-or-later; LGPL 3 text | declared and concluded as stated | declared only |
| 9 | Apache-2.0; an Apache notice | declared and concluded, `stated-agrees` | declared only |
| 10 | `GPLv2`; GPL 2 text | declared GPL-2.0, concluded GPL-2.0-only, a conflict | declared only |
| 11 | `GPLv2`; notice, then the text | as row 10: concluded GPL-2.0-only, `variant-default` | declared only |
| 12 | Apache-2.0; MIT text | declared Apache-2.0, concluded MIT, a conflict | declared only |
| 13 | MIT; GPL 2 text | concluded GPL-2.0-only, a conflict | declared only |
| 14 | GPL-2.0-only; notice, then the text | declared and concluded GPL-2.0-only, no conflict | declared only |
| 15 | GPL-2.0-only `WITH` Classpath; GPL 2 text | concluded GPL-2.0-only, `stated-twin`, a conflict | declared only |
| 16 | MIT OR Apache-2.0; MIT text | declared `Apache-2.0 OR MIT`, concluded MIT, a conflict | declared only |
| - | classifier `BSD License`; BSD-3-Clause text | declared a custom text, concluded BSD-3-Clause, a conflict | declared only |

1. Row 10 as run has a conflict Annotation (`GPL-2.0` against
   `GPL-2.0-only`), which the table's "today" does not say.
2. Rows 3, 11 and 14: LicenseID sets `variant_stated` only for the notice
   alone. An "or later" notice in front of the whole GPL 2 text reads as
   the bare text (`variant_stated` false, `GPL-2.0-only` by the default),
   so "the text states its variant" is reached today only by a file that
   is nothing but the notice, which is a fragment and gives no id without
   a stated one. Rows 11 and 14 "today" (`text-variant`) do not happen
   with a whole text.
3. Row 15, now run: the stated exception is dropped from the conclusion.

## D11: a wheel root, were its licence files read

A wheel's own licence files give it no licence today. Two trials
(`_sweep_wheels.py`) say what reading them would move; neither is a
reading by Pitloom's wheel route.

**The 23 built cases**, each as a wheel beside the same files as a
project, whose root the project route reads:

| The wheel, read as its project is | Cases |
| --- | ---: |
| gains a licence (it has none today) | 6 |
| gains a concluded licence that agrees with the stated one | 4 |
| gains a concluded licence and a conflict with the stated one | 7 |
| the same (a notice or several texts with nothing stated that agrees, a tag line, no file) | 6 |

The seven conflicts are those the project route gives today, the ones
D1, D4 and D6 are about among them (a bare deprecated id, a stated
exception, one term of a stated expression).

**The 163 installed distributions**, each taken as a wheel root: what
its Core Metadata states itself beside what each licence file of its
`.dist-info` reads as alone, by which files speak for it:

| Outcome | Every licence file | Only the files at the top |
| --- | ---: | ---: |
| States an id, every id read agrees | 132 | 134 |
| States an id, a file reads as its other variant | 3 | 3 |
| States an id, a file reads as one term of it | 2 | 2 |
| States an id, a file reads as another | 6 | 2 |
| States an id, no file gives an id | 11 | 13 |
| States no id, the files give one id | 3 | 3 |
| No licence file | 6 | 6 |

- 3 gain a licence (html5rdf, pip-api, pyshacl); as dependencies they
  have it from the file already, by the dependency route.
- "Every licence file" makes 6 conflicts, 4 of them by a bundled
  part's file deeper down (flit-core, h5py, numpy, pip). At the top 2
  are left, each a second file beside the licence: ml-dtypes
  `LICENSE.eigen` (`MPL-2.0`) and onnx `NOTICE` (`BSD-3-Clause`).
- The other variant (astroid, fickling, pylint: "or later" stated, the
  text reads `-only`) and one term (packaging, tqdm) are a conflict or
  not by D1 and D6, not by D11: 5 more or none.
- No file gives an id, at the top: 4 are a notice of the stated id
  (cachecontrol, msgpack, sortedcontainers, tzdata; rule X of D8a), 8
  hold several texts, and certifi's reads as nothing.
- A third rule, the files at the top named as a licence file, gives
  the same counts: it only leaves `AUTHORS` and `CONTRIBUTORS` out.

So for 134 of 163 the root would get a concluded licence equal to the
stated one; what D11 costs is between 2 and 11 conflicts, by the file
rule and by D1 and D6. Limits: installed distributions stand in for
wheels (no real wheel is in the corpus), and each file is read alone,
so no rule that joins a root's files was tried.

## The search for the next licence file (open decision 6)

Today the search takes the first file that gives an id; a file of
several texts ends it with none, and any other file with no id is
passed over. The trial (`_sweep_search.py`) puts each root's files in
order, each with what it reads as alone. Of 200 roots, 25 have two
files or more, all of them installed distributions (no sdist or
fixture root has two files the project route reads). Where the rule
decides:

| A file of this kind comes before the id | Roots | Were it to end the search |
| --- | ---: | --- |
| no row from LicenseID (`AUTHORS`, `CONTRIBUTORS`, `CHANGELOG`) | 11 | all 11 lose their id; path order puts these names first |
| a notice | 2 | tzdata and watchdog lose `Apache-2.0`, the id of the notice itself |
| under the gate | 1 | packaging loses `Apache-2.0` (its `LICENSE` points to the two texts) |
| a tie, a near miss, a short text | 0 | nothing in this corpus decides |

- A file of several texts stands before an id in 2 roots: ml-dtypes
  (`LICENSE.eigen`, `MPL-2.0`, a bundled part's) and numpy (bundled
  parts' files). Ending the search there loses no id of the root's
  own.
- The first id is not the whole answer in 6 roots, whose files give
  more than one: packaging is the one dual licence (`Apache-2.0`
  taken, `BSD-2-Clause` left, `Apache-2.0 OR BSD-2-Clause` stated);
  onnx's `NOTICE` reads `BSD-3-Clause`; flit-core, h5py, numpy and pip
  hold bundled parts' files.

So no outcome but "several texts" can end the search without losing a
right id here, and "no row" must not: it is how prose files are
skipped. The three kinds the question names beside it (a near-tie, a
score under the gate, a short text) decide one root between them.
Limits: an installed distribution's files are in path order, the
order of its `License-File` fields is not recorded; the dependency
route runs this search only where the metadata states no id; each
file is read with nothing stated.

## The line for each licence file read, counted (D11)

The plan proposes one `INFO:` line for each licence file read for the
root, and for a dependency only with `-v`. Counted, not written
(`_sweep_lines.py`):

- **Roots.** Of the 89 targets that are not the environment, 62 have
  one licence file, one has two, one has three and 25 have none: a
  line or none for all but two, three at most. Today 63 of the 90
  targets write no `INFO:` or `WARNING:` line at all and the most is
  five, so the line is the only one for most runs.
- **Dependencies with `-v`**, the 163 of the installed environment:

| Files read | Lines |
| --- | ---: |
| every licence file | 229 |
| up to the end of today's search (the first id, or several texts) | 174 |
| the same, only where the metadata states no id (today's route) | 3 |

Of the 229: 187 give an id, 14 have no row (prose), 13 hold several
texts, 8 are a notice, 6 are under the gate and one is short. So 28
would be a D8 case (several texts, a notice, under the gate, short),
and the estimate of "150 lines or more" holds for either rule that
reads the files of every dependency.

## The thresholds

Split out: [licence-sweep-thresholds.md](licence-sweep-thresholds.md)
holds rule X of D8a with its measurement and the tie-break trial, the
D8b near miss, "matches nothing" by route and by a second condition,
and the gate (D10).

## Not checked

- Windows and macOS: the harness was run on Linux only. Its tests carry
  the `platform` marker; path masking is tested with Windows spellings.
- Linters: every one of `CLAUDE.md` is clean on `scripts/licence_sweep/`
  (pylint run from inside the folder, as its modules import each other
  by bare name). `pyrefly check` keeps its 4 errors of `main` (`fuzz/`,
  `scripts/check_sbom_license.py`). CI lints none of `scripts/`.
- The 301-file corpus was not rebuilt, and no number here was compared
  with that sweep's.
- Real wheels: every wheel target is built by the harness. Real
  wheels' `METADATA` and licence files are covered at file level only
  (the installed distributions; "D11: a wheel root" above).
- Hugging Face, Git and PyPI URL targets, `embed-wheel --project-dir`,
  the Hatchling hook and the CLI: not swept (library API, local targets).
- The stated values are 11; the adoption sweep used 13 to 16 others.
- Thresholds: tried on six real notices, all Apache 2.0, and on 65
  built texts. No real notice of another licence, no real near miss, no
  real tie and no real licence text in a project's own words is in the
  corpus. Rule X and its tie-break were tried on built headers of
  Apache 2.0, ECL 2.0, MPL 1.1 and 2.0, GPL 2 and 3, AGPL 3, LGPL 2.1
  and 3, EPL 1.0 and 2.0 and CDDL 1.0. The BSD and MIT licences give no
  header: a file says them with the text or a tag. The headers were
  typed from the licences' own words, not fetched, and no real file was
  found to check them against.
- The second condition of "matches nothing": the licence words are
  English, the built texts are nine, and the two conditions on a file's
  name cannot be tried on a built text.
- Rule X drops a line by its text: a line the notice finder leaves out
  by its place (the FSF's own notice heading a GNU licence) and that is
  spelt like a notice elsewhere in the file would go too. None is in
  the corpus.
- The network guard does not cover a program that is not Python, nor a
  Python started without the environment or with `-I`, `-E` or `-S`.
  The model folder is generated without `offline`: for a local model
  file Pitloom answers that option with a `WARNING:` that it has no
  effect.
- Provenance is read from the `fields` Annotations; the `comment` text
  of an element is not compared. A licence element shared by several
  packages carries the provenance of one (`shared` in the record).
- The harness imports one private name, `read_license_text` of
  `pitloom.extract._license_text_match`, and keeps copies of five
  private values (the 256 KiB cap, the 100-character floor, the 0.85
  gate, the 0.8 fragment bound, the project route's file names); a test
  compares each with its source. The corpus's name rule is wider than
  Pitloom's (`NOTICE`, `LICENSE.APACHE`).
- Mutation testing of the harness, the manual CLI checks and coverage
  of the new files were not run (no change under `src/`).
