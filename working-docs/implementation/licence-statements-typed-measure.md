---
Created: 2026-12-07
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The typed licence modules, measured before and after the rulings

See also: [licence-statements-typed.md](licence-statements-typed.md)
(the modules; "Built 2026-12-08" holds the same measure on macOS, by a
scratch script), [licence-statements-typed-elements.md](licence-statements-typed-elements.md)
(the first measure, whose method this repeats),
[licence-sweep.md](licence-sweep.md) (the harness),
[reconcile-0-25-2-plan-inputs.md](../design/provenance-taxonomy/reconcile-0-25-2-plan-inputs.md)
(the rulings), `scripts/licence_sweep/_sweep_typed.py` and
`_sweep_typed_report.py` (the trial),
`tests/scripts/test_licence_sweep_typed*.py`.

**Status:** measured; nothing under `src/` changed. The measure is now
a trial of the sweep harness, so it can be run again on any two trees.
With the four rulings built, 27 more of 163 installed distributions and
4 more of 21 sdist roots conclude a licence, none concludes another
licence or loses one, and none changes its rule.

## How it was run

- Base: `main` 45710c62. Head: this branch, whose `src/` is that of
  7d52efd5 (`licence-rulings-in-typed-modules`, PR 676, not merged at
  the time).
- LicenseID 0.10.1 (list 3.29.0, `licenseid update --source packaged`),
  Python 3.13.18, Linux (Ubuntu 24.04, x86-64), 2026-12-07 by this
  machine's clock, network blocked by the harness.
- The environment: a new `.venv` holding `.[ai,content-type]` and the
  `dev` group, 163 distributions (Pitloom itself, an editable install,
  is one of them).

```shell
git worktree add --detach MAIN origin/main
licenseid update --source packaged
.venv/bin/python scripts/licence_sweep --base MAIN --head . --out OUT -j 6
# the trial alone, about 20 seconds:
.venv/bin/python scripts/licence_sweep --base MAIN --head . --out OUT \
    --only 'typed:*' --files none -j 6
```

Both trees run in the harness's own way: one interpreter, each tree's
`src` first on `PYTHONPATH`, the trial's code from this checkout. The
numbers are those of `OUT/typed.txt` (`typed.json`); the tables of
elements below were written from the `typed` records of `base.jsonl`
and `head.jsonl`. The full run and the trial alone wrote the same
`typed` records and the same `typed.json`, byte for byte. In the full
run no other record moved (37 moves, all `typed`): the rulings change
nothing Pitloom writes.

What is gathered for one element, each value read alone by
`read_statement()`, then `conclude()` over all of them:

- `License-Expression`; `License`; the classifiers as the one value
  `license_from_classifiers()` gives;
- installed distribution: each file of `dist_license_files()` (the
  `License-File` values in their order, else the licence-named files
  at the `.dist-info` root), its text through `read_dist_info_text()`;
- sdist root: each `License-File` value of the `PKG-INFO` in the
  sdist's one folder, read from the archive. Not the set 0.25.2 reads
  for an sdist (the licence-named files at its root); that second
  gathering of the elements page was not repeated.

On `main` `read_statement()` reads with the provisional thresholds (a
notice declares from 0.90), on the head with the ruled ones (rule X).
`main`'s `Conclusion` has no `blocked_by` and no `left_out`: the
records give them empty there. In the tables a file is named by its
path under `.dist-info` (and `licenses/`); the records hold the whole
`RECORD` entry. The number after a reading is LicenseID's `similarity`.

## Before and after

| | Installed, before | Installed, after | sdist roots, before | sdist roots, after |
| --- | ---: | ---: | ---: | ---: |
| Elements | 163 | 163 | 21 | 21 |
| Concluded | 123 | 150 | 16 | 20 |
| Nothing: `unknown` | 27 | 0 | 4 | 0 |
| Nothing: `several-texts` | 9 | 9 | 0 | 0 |
| Nothing: `differs` | 3 | 3 | 1 | 1 |
| Nothing: `no-statement` | 1 | 1 | 0 | 0 |
| Nothing: `statement-blocks` | - | 0 | - | 0 |
| Rule `statements-agree` | 111 | 124 | 15 | 18 |
| Rule `sole-statement` | 3 | 16 | 1 | 2 |
| Rule `stated-agrees` | 5 | 6 | 0 | 0 |
| Rule `stated-twin` | 4 | 4 | 0 | 0 |
| A value left out (`left_out` not empty) | - | 28 | - | 4 |

Moves, base to head:

| | Installed | sdist roots |
| --- | ---: | ---: |
| Gains a conclusion | 27 | 4 |
| Loses one, concludes another licence, another rule | 0 | 0 |
| Nothing on both sides, another reason | 0 | 0 |
| Same conclusion, a statement or `left_out` read otherwise | 5 | 0 |

The statements, by source and outcome, are the same in both trees but
for the notices: installed, `License-Expression` 96 `id`; `License` 45
`id`, 7 `no-match`, 1 `not-read`; classifiers 36 `id`, 26 `no-match`;
files 184 `id`, 22 `no-match`, 13 `several-texts`, 8 `notice`, 2
`not-read`. sdist roots: `License-Expression` 12 `id`; `License` 9
`id`; classifiers 6 `id`, 4 `no-match`; files 18 `id`, 2 `no-match`, 1
`not-read`. 4 installed distributions and 1 sdist root make one
statement, 96 and 13 two, 63 and 7 three or more. No listed file was
without a text (`no_text` is empty everywhere).

## Every element that changed

All 31 that gain a conclusion had the reason `unknown` before, and
each has a classifier or a `License` value that names no licence,
which the head leaves out. Their statements are the same in both
trees, but for sortedcontainers' notice (0.9274 before, 1.0 by rule X).

Installed distributions (27: 13 `statements-agree`, 13
`sole-statement`, 1 `stated-agrees`):

| Element | Statements | After | Left out |
| --- | --- | --- | --- |
| Jinja2 3.1.6 | `classifiers`: no-match; `LICENSE.txt`: id `BSD-3-Clause` 0.9922 | `BSD-3-Clause`, `sole-statement` | `classifiers` |
| colorama 0.4.6 | `classifiers`: no-match; `LICENSE.txt`: id `BSD-3-Clause` 0.9753 | `BSD-3-Clause`, `sole-statement` | `classifiers` |
| cyclonedx-python-lib 11.14.0 | `License`: id `Apache-2.0`; `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 1.0; `NOTICE`: no-match | `Apache-2.0`, `statements-agree` | `classifiers` |
| defusedxml 0.7.1 | `License`: no-match; `classifiers`: no-match; `LICENSE`: id `PSF-2.0` 0.988 | `PSF-2.0`, `sole-statement` | `License`, `classifiers` |
| dill 0.4.1 | `License`: id `BSD-3-Clause`; `classifiers`: no-match; `LICENSE`: id `BSD-3-Clause` 0.9015 | `BSD-3-Clause`, `statements-agree` | `classifiers` |
| flatbuffers 25.12.19 | `License`: id `Apache-2.0`; `classifiers`: no-match | `Apache-2.0`, `sole-statement` | `classifiers` |
| ghp-import 2.1.0 | `License`: no-match; `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 0.9963 | `Apache-2.0`, `sole-statement` | `License`, `classifiers` |
| hf-xet 1.8.0 | `License-Expression`: id `Apache-2.0`; `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 1.0 | `Apache-2.0`, `statements-agree` | `classifiers` |
| httpcore2 2.18.1 | `License-Expression`: id `BSD-3-Clause`; `classifiers`: no-match; `LICENSE.md`: id `BSD-3-Clause` 0.9502 | `BSD-3-Clause`, `statements-agree` | `classifiers` |
| httpx2 2.18.1 | `License-Expression`: id `BSD-3-Clause`; `classifiers`: no-match; `LICENSE.md`: id `BSD-3-Clause` 0.9502 | `BSD-3-Clause`, `statements-agree` | `classifiers` |
| huggingface_hub 2.6.0 | `License`: id `Apache-2.0`; `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 1.0 | `Apache-2.0`, `statements-agree` | `classifiers` |
| magika 1.0.3 | `License`: id `Apache-2.0`; `classifiers`: no-match | `Apache-2.0`, `sole-statement` | `classifiers` |
| mccabe 0.7.0 | `License`: no-match; `classifiers`: id `MIT`; `LICENSE`: id `MIT` 0.9258 | `MIT`, `statements-agree` | `License` |
| mkdocs 1.6.1 | `License-Expression`: id `BSD-2-Clause`; `classifiers`: no-match; `LICENSE`: id `BSD-2-Clause` 0.9769 | `BSD-2-Clause`, `statements-agree` | `classifiers` |
| nodeenv 1.12.0 | `License`: no-match; `classifiers`: no-match; `LICENSE`: id `BSD-3-Clause` 0.9464; `AUTHORS`: no-match | `BSD-3-Clause`, `sole-statement` | `License`, `classifiers` |
| pip_api 0.0.35 | `License`: id `Apache-2.0` 0.9927; `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 0.9927 | `Apache-2.0`, `statements-agree` | `classifiers` |
| pip_audit 2.10.1 | `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 0.9911 | `Apache-2.0`, `sole-statement` | `classifiers` |
| py-serializable 2.2.0 | `License`: id `Apache-2.0`; `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 1.0 | `Apache-2.0`, `statements-agree` | `classifiers` |
| pyelftools 0.33 | `License`: no-match; `classifiers`: no-match; `LICENSE`: id `Unlicense` 0.9094 | `Unlicense`, `sole-statement` | `License`, `classifiers` |
| pyshacl 0.40.2 | `License`: id `Apache-2.0` 1.0; `classifiers`: no-match; `LICENSE.txt`: id `Apache-2.0` 1.0 | `Apache-2.0`, `statements-agree` | `classifiers` |
| rdflib 7.6.0 | `License`: id `BSD-3-Clause`; `classifiers`: no-match; `LICENSE`: id `BSD-3-Clause` 0.9741 | `BSD-3-Clause`, `statements-agree` | `classifiers` |
| requests 2.34.2 | `License`: id `Apache-2.0`; `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 0.9927; `NOTICE`: not-read | `Apache-2.0`, `statements-agree` | `classifiers` |
| rfc8785 0.1.4 | `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 0.9911 | `Apache-2.0`, `sole-statement` | `classifiers` |
| safetensors 0.8.0 | `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 1.0 | `Apache-2.0`, `sole-statement` | `classifiers` |
| semantic-version 2.10.0 | `License`: no-match; `classifiers`: no-match; `LICENSE`: id `BSD-2-Clause` 0.9733 | `BSD-2-Clause`, `sole-statement` | `License`, `classifiers` |
| sortedcontainers 2.4.0 | `License`: id `Apache-2.0`; `classifiers`: no-match; `LICENSE`: notice `Apache-2.0` 1.0 | `Apache-2.0`, `stated-agrees` | `classifiers` |
| trove-classifiers 2026.9.21.13 | `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 1.0 | `Apache-2.0`, `sole-statement` | `classifiers` |

sdist roots (4):

| Element | Statements | After | Left out |
| --- | --- | --- | --- |
| httpx 0.28.1 | `License`: id `BSD-3-Clause`; `classifiers`: no-match | `BSD-3-Clause`, `sole-statement` | `classifiers` |
| netcal 1.4.0 | `License`: id `Apache-2.0`; `classifiers`: no-match; `LICENSE.txt`: id `Apache-2.0` 1.0 | `Apache-2.0`, `statements-agree` | `classifiers` |
| numpydoc 1.10.0 | `License`: id `BSD-2-Clause` 0.9321; `classifiers`: no-match; `LICENSE.txt`: id `BSD-2-Clause` 0.9321 | `BSD-2-Clause`, `statements-agree` | `classifiers` |
| requests 2.34.2 | `License`: id `Apache-2.0`; `classifiers`: no-match; `LICENSE`: id `Apache-2.0` 0.9927; `NOTICE`: not-read | `Apache-2.0`, `statements-agree` | `classifiers` |

Same conclusion, a statement read otherwise (5, installed):

| Element | Before | After |
| --- | --- | --- |
| CacheControl 0.15.0 | `LICENSE.txt`: notice `Apache-2.0` 0.9238 | notice `Apache-2.0` 1.0 |
| msgpack 1.2.4 | `COPYING`: notice `Apache-2.0` 0.9023 | notice `Apache-2.0` 1.0 |
| pip 26.3 | its copies of the two files above, 0.9238 and 0.9023 | both notice `Apache-2.0` 1.0 |
| watchdog 7.1.1 | `COPYING`: notice, declares none (names `Apache-2.0`) 0.8488 | notice `Apache-2.0` 1.0 |
| ply 3.11 | `left_out` empty (`main` has no such field) | `left_out`: `License` |

Rule X in this environment: 8 notice files, all Apache 2.0. 6 declare
`Apache-2.0` at 1.0 once the copyright lines are out (the four above
with pip's two, and sortedcontainers); `main` declared 5 of them
through the provisional 0.90 and not watchdog's. coverage `NOTICE.txt`
(0.8647) and tzdata `LICENSE` (0.8638) declare none in either tree and
agree with what is stated (`stated-agrees`).

## Every element that still concludes nothing

None of the 14 moved: each concludes nothing on `main` for the same
reason.

Installed distributions (13):

| Element | Statements | Reason |
| --- | --- | --- |
| auditwheel 6.8.2 | `License`: id `MIT`; `classifiers`: id `MIT`; `LICENSE`: several-texts (names `BSD-2-Clause`, `MIT`) | `several-texts` |
| flit_core 4.2.0 | `License-Expression`: id `BSD-3-Clause`; `LICENSE`: id `BSD-3-Clause` 0.969; `flit_core/vendor/tomli-1.2.3.dist-info/LICENSE`: id `MIT` 0.9816 | `differs` |
| h5py 3.16.0 | `License-Expression`: id `BSD-3-Clause`; 7 files: 4 id BSD-3-Clause, 1 id BSD-3-Clause-HP, 1 id HDF5, 1 id PSF-2.0 | `differs` |
| librt 0.17.0 | `License-Expression`: id `MIT`; `LICENSE`: several-texts (names `BSD-2-Clause`, `MIT`, `Python-2.0.1`) | `several-texts` |
| ml_dtypes 0.7.0 | `License-Expression`: id `Apache-2.0`; `LICENSE`: several-texts (names `Apache-2.0`, `BSD-3-Clause`); `LICENSE.eigen`: id `MPL-2.0` 1.0 | `several-texts` |
| mypy 2.4.1 | `License-Expression`: id `MIT`; `LICENSE`: several-texts (names `BSD-2-Clause`, `MIT`, `Python-2.0.1`); `mypy/typeshed/LICENSE`: several-texts (names `Apache-2.0`, `MIT`) | `several-texts` |
| numpy 2.5.5 | `License-Expression`: id `0BSD AND BSD-3-Clause AND CC0-1.0 AND MIT AND Zlib`; 17 files: 1 id 0BSD, 6 id BSD-3-Clause, 1 id BSD-3-Clause-Open-MPI, 3 id MIT, 1 id Zlib, 1 no-match, 4 several-texts | `several-texts` |
| pip 26.3 | `License-Expression`: id `MIT`; 22 files: 3 id Apache-2.0, 2 id BSD-2-Clause, 1 id BSD-3-Clause, 1 id ISC, 9 id MIT, 1 id Python-2.0.1, 3 no-match, 2 notice Apache-2.0 | `differs` |
| ply 3.11 | `License`: no-match | `no-statement` |
| python-dateutil 4.0.0 | `License-Expression`: id `BSD-3-Clause`; `AUTHORS.md`: no-match; `LICENSE`: several-texts (names `Apache-2.0`, `BSD-3-Clause`) | `several-texts` |
| types-PyYAML 6.0.12.20261206 | `License-Expression`: id `Apache-2.0`; `LICENSE`: several-texts (names `Apache-2.0`, `MIT`) | `several-texts` |
| types-setuptools 84.2.0.20261204 | `License-Expression`: id `Apache-2.0`; `LICENSE`: several-texts (names `Apache-2.0`, `MIT`) | `several-texts` |
| typing_extensions 4.16.0 | `License-Expression`: id `PSF-2.0`; `LICENSE`: several-texts (names `0BSD`, `Python-2.0.1`) | `several-texts` |

- `several-texts` (9): a licence file holds the texts of several
  licences, which ends the conclusion whatever the metadata states.
  For numpy four files do, and its other files name parts of the
  stated expression.
- `differs` (3): flit_core, h5py and pip list the licence files of
  bundled parts, which name other licences than the one stated.
- `no-statement` (1): ply states `License: BSD` alone, which names no
  licence and is left out; it has no licence file.

sdist roots (1):

| Element | Statements | Reason |
| --- | --- | --- |
| sniffio 1.3.1 | `License`: id `Apache-2.0 OR MIT`; `classifiers`: id `MIT AND LicenseRef-loom-classifier-Apache-Software-License`; `LICENSE`: no-match; `LICENSE.APACHE2`: id `Apache-2.0` 1.0; `LICENSE.MIT`: id `MIT` 0.979 | `differs` |

sniffio: its two classifiers are joined into one value that reads as
an `id`, half of it a `LicenseRef-` for `Apache Software License`. It
is not a value that names no licence, so it is not left out, and it
differs from `Apache-2.0 OR MIT`. See "Found beside".

No element has the reason `statement-blocks` in either kind: no
notice, tie or near miss here names only licences the other
statements conflict with.

## Against the macOS numbers

"Built 2026-12-08" of [licence-statements-typed.md](licence-statements-typed.md)
reports 174 distributions on macOS (Python 3.10, a scratch script):
concluded 129 to 160, `unknown` 31 to 0, `several-texts` 10, `differs`
3, `no-statement` 1. Here:

| | macOS, as reported | Linux, this run |
| --- | ---: | ---: |
| Installed distributions | 174 | 163 |
| Concluded, before and after | 129, 160 | 123, 150 |
| `unknown`, before and after | 31, 0 | 27, 0 |
| `several-texts` | 10 | 9 |
| `differs`, `no-statement` | 3, 1 | 3, 1 |
| Gained by `statements-agree`, `sole-statement`, `stated-agrees` | 15, 14, 2 | 13, 13, 1 |
| Notice files; declaring by rule X | 8; 6 | 8; 6 |

- The installed set differs (another interpreter, another platform,
  an environment made anew), so no count but the last row and
  `differs`, `no-statement` is equal. The macOS list of
  distributions is not in the repository, so the two sets were not
  compared name by name.
- The shape is the same: every `unknown` goes, each through a value
  left out; nothing else moves; the same four elements remain by
  bundled parts or by stating nothing (flit_core, h5py, pip, ply).
- watchdog gained by `stated-agrees` on macOS. Here watchdog 7.1.1
  lists a `LICENSE` with the whole Apache 2.0 text beside `COPYING`,
  so it concluded on `main` already, and only its notice's reading
  moves.
- The sdist roots were not run on macOS; the 16 of the base are the
  16 the elements page reports on `main` 4b25b6e, the same 21 roots.

## Found beside

No defect was found in the modules under `src/`. One thing for the
code stage, not a fault of a module as it is specified:

- **A joined classifier value hides a name that names no licence.**
  `license_from_classifiers()` joins sniffio's two classifiers to
  `MIT AND LicenseRef-loom-classifier-Apache-Software-License`.
  `read_statement()` reads that as an `id`, so the ruling of
  2026-12-08 (a value that names no licence is left out) does not
  reach it, and the element ends `differs`. One statement for each
  classifier would leave `Apache Software License` out. The elements
  page noted the same of the feeding; with the rulings built it is the
  one sdist root that concludes nothing.

Beside the measure, in the standard library: `Distribution.files`
leaves out a `RECORD` entry that is not on disk (Python 3.13), so a
listed licence file that is missing never reaches
`dist_license_files()`, and the trial's `no_text` shows only a file
that is there and gives no text.

## Not checked

- macOS and Windows: one run, on Linux. The trial's tests carry the
  `platform` marker and build their own distributions and sdists.
- The sdist roots through the files 0.25.2 reads; the wheel route, the
  project route from source, Hub models.
- One statement for each classifier; any convention but the default.
- Whether each value left out is of the family of the licence
  concluded: read by eye on macOS, not repeated here. The values are
  in the tables above.
- The trial imports three more private names of the swept tree
  (`read_statement` and `StatementSource`, `conclude`) and three of
  0.25.2's readers (`license_from_classifiers`, `dist_license_files`,
  `read_dist_info_text`); a tree that renames one fails the run.
- Mutation testing of the trial, the manual CLI checks and coverage:
  not run (no change under `src/`). `pyrefly check` keeps the 4 errors
  of `main`; pylint was run from inside `scripts/licence_sweep/`.
