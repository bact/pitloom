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

**Status:** measured on the final code of the rulings; nothing under
`src/` changed. The measure is a trial of the sweep harness, so it can
be run again on any two trees. With the four rulings built, 31 more of
174 installed distributions and 4 more of 21 sdist roots conclude a
licence, none concludes another licence or loses one, and none changes
its rule. An earlier run on Linux measured an older commit of the
rulings (7d52efd5: 123 to 150 of 163 installed, 16 to 20 of 21 sdist
roots); this page replaces its numbers.

## How it was run

- Base: `main` 45710c62bf692c60f77e50e869e189f9aa71d33c. Head:
  `licence-rulings-in-typed-modules`, full SHA
  eb5cea0b57fe4652df69bc6bdd67faa64fe5d8f0 (PR 676, not merged at the
  time; three commits after 7d52efd5). Both trees were read from
  exported trees (`git archive <commit> src`), not from checkouts. The
  worker of each tree checks that its `pitloom` came from that tree's
  `src`; for the head, `pitloom.extract._license_notice.__file__`
  printed `.../w677/final/src/pitloom/extract/_license_notice.py`
  (copied from the run; the directory is scratch).
- Harness: the head of PR 677, 0ac087fdbee2a08ba4177e26ae1317e1669f42cd,
  with the fixes of its review (uncommitted when run).
- LicenseID 0.10.1, Python 3.10.19, macOS 26.6.2 (arm64), 2026-12-08.
  The versions and the platform were read from the interpreter that
  ran the harness (`importlib.metadata`, `sys.version`,
  `platform.platform()`), the date from the machine's clock. Network
  blocked by the harness.
- The environment: the repository's `.venv`, 174 distributions
  (Pitloom itself, an editable install, is one of them).
- The sdist roots: the 21 fixtures with a `PKG-INFO` under
  `tests/fixtures` of this checkout, read in the same run; nothing was
  downloaded.

The commands below are reconstructed, not copied from the run (the
real ones used absolute scratch paths):

```shell
git archive origin/main src | tar -x -C MAIN/
git archive origin/licence-rulings-in-typed-modules src | tar -x -C FINAL/
.venv/bin/python scripts/licence_sweep --base MAIN --head FINAL --out OUT \
    --only 'typed:*' --files none -j 6
```

Both trees run in the harness's own way: one interpreter, each tree's
`src` first on `PYTHONPATH`, the trial's code from the checkout of the
harness. The numbers are those of `OUT/typed.txt` (`typed.json`); the
lists below were written from the `typed` records of `base.jsonl` and
`head.jsonl`. An sdist whose `PKG-INFO` is a link or over the cap is
not dropped: the trial writes a `typed-skipped` record with the reason
and lists it under "Not read" (none here).

What is gathered for one element, each value read alone by
`read_statement()`, then `conclude()` over all of them:

- `License-Expression`; `License`; the classifiers as the one value
  `license_from_classifiers()` gives;
- installed distribution: each file of `dist_license_files()` (the
  `License-File` values in their order, else the licence-named files
  at the `.dist-info` root), its text through `read_dist_info_text()`;
- sdist root: each `License-File` value of the `PKG-INFO` in the
  sdist's one folder, read from the archive, each path as written
  once. Not the set 0.25.2 reads for an sdist (the licence-named files
  at its root); that second gathering of the elements page was not
  repeated.

On `main` `read_statement()` reads with the provisional thresholds (a
notice declares from 0.90), on the head with the ruled ones (rule X).
`main`'s `Conclusion` has no `blocked_by` and no `left_out`: the
records give them empty there. The number after a reading is
LicenseID's `similarity`.

## Before and after

| | Installed, before | Installed, after | sdist roots, before | sdist roots, after |
| --- | ---: | ---: | ---: | ---: |
| Elements | 174 | 174 | 21 | 21 |
| Concluded | 129 | 160 | 16 | 20 |
| Nothing: `unknown` | 31 | 0 | 4 | 0 |
| Nothing: `several-texts` | 10 | 10 | 0 | 0 |
| Nothing: `differs` | 3 | 3 | 1 | 1 |
| Nothing: `no-statement` | 1 | 1 | 0 | 0 |
| Nothing: `statement-blocks` | - | 0 | - | 0 |
| Rule `statements-agree` | 118 | 133 | 15 | 18 |
| Rule `sole-statement` | 3 | 17 | 1 | 2 |
| Rule `stated-agrees` | 4 | 6 | 0 | 0 |
| Rule `stated-twin` | 4 | 4 | 0 | 0 |
| A value left out (`left_out` not empty) | - | 35 | - | 4 |
| Concluded, a statement names another variant of it | - | 0 | - | 0 |
| Not read (`PKG-INFO` a link or over the cap) | - | 0 | - | 0 |

The variant row counts, among the concluded elements, those with a
statement that declares no licence and names a candidate that is
another variant of the licence concluded. It compares operand by
operand: the concluded expression and each candidate are split on
`AND`, `OR`, `WITH` and parentheses (a plain token split, no
parser), and the element counts when some operand of a candidate has
the same id as some operand of the concluded expression once a
trailing `-only`, `-or-later` or `+` is removed, and is not the
identical id (`GPL-2.0-only` beside a near miss of `GPL-2.0-or-later`;
`MIT OR GPL-2.0-only` likewise). None of the 160 installed and none of
the 20 sdist roots has one. The measure was run again with this
operand-by-operand rule: the counts did not change.

Moves, base to head:

| | Installed | sdist roots |
| --- | ---: | ---: |
| Gains a conclusion | 31 | 4 |
| Loses one, concludes another licence, another rule | 0 | 0 |
| Nothing on both sides, another reason | 0 | 0 |
| Same conclusion, a statement or `left_out` read otherwise | 7 | 0 |

The statements of the head, by source and outcome, installed:
`License-Expression` 99 `id`; `License` 49 `id`, 9 `no-match`, 1
`not-read`, 1 `several-texts`; classifiers 42 `id`, 32 `no-match`;
files 181 `id`, 21 `no-match`, 11 `several-texts`, 8 `notice`, 2
`not-read`. sdist roots: `License-Expression` 12 `id`; `License` 9
`id`; classifiers 6 `id`, 4 `no-match`; files 18 `id`, 2 `no-match`, 1
`not-read`. 4 installed distributions and 1 sdist root make one
statement, 100 and 13 two, 70 and 7 three or more. No listed file was
without a text (`no_text` is empty everywhere).

## Every element that changed

All 35 that gain a conclusion had the reason `unknown` before, and
each has a classifier or a `License` value that names no licence,
which the head leaves out. Their statements are the same in both
trees but for the notices below.

Installed distributions gaining a conclusion (31: 15
`statements-agree`, 14 `sole-statement`, 2 `stated-agrees`): Jinja2
3.1.6, colorama 0.4.6, cyclonedx-python-lib 11.13.0, defusedxml 0.7.1,
dill 0.4.1, flatbuffers 25.12.19, ghp-import 2.1.0, hf-xet 1.8.0,
httpcore 1.0.9, httpcore2 2.14.0, httpx 0.28.1, httpx2 2.14.0,
huggingface_hub 2.5.0, isodate 0.7.2, magika 1.0.3, mccabe 0.7.0,
mkdocs 1.6.1, mpmath 1.3.0, nodeenv 1.12.0, pip_api 0.0.35, pip_audit
2.10.1, py-serializable 2.2.0, pyshacl 0.40.2, rdflib 7.6.0, requests
2.34.2, rfc8785 0.1.4, safetensors 0.8.0, semantic-version 2.10.0,
sortedcontainers 2.4.0 and watchdog 6.0.0 (the two `stated-agrees`),
trove-classifiers 2026.9.21.13. Each element's statements are in
`typed.txt` under "Moved, gained".

sdist roots gaining a conclusion (4: 3 `statements-agree`, 1
`sole-statement`): httpx 0.28.1, netcal 1.4.0, numpydoc 1.10.0,
requests 2.34.2; each leaves out its classifiers.

Same conclusion, a statement read otherwise (7, installed):

| Element | Before | After |
| --- | --- | --- |
| CacheControl 0.15.0 | `LICENSE.txt`: notice `Apache-2.0` 0.9238 | notice `Apache-2.0` 1.0 |
| msgpack 1.2.4 | `COPYING`: notice `Apache-2.0` 0.9023 | notice `Apache-2.0` 1.0 |
| pip 26.3 | its copies of the two files above, 0.9238 and 0.9023 | both notice `Apache-2.0` 1.0 |
| numpy 2.2.6 | `left_out` empty (`main` has no such field) | `left_out`: `classifiers` |
| ply 3.11 | `left_out` empty | `left_out`: `License` |
| python-dateutil 3.0.0 | `left_out` empty | `left_out`: `License` |
| sympy 1.14.0 | `left_out` empty | `left_out`: `License`, `classifiers` |

Rule X in this environment: 8 notice files, all Apache 2.0, in
CacheControl, coverage, msgpack, pip (2), sortedcontainers, tzdata and
watchdog 6.0.0. 6 declare `Apache-2.0` at 1.0 once the copyright lines
are out (CacheControl, msgpack, pip's two, sortedcontainers,
watchdog); `main` declared 5 of them through the provisional 0.90 and
not watchdog's (0.8488). coverage `NOTICE.txt` (0.8647) and tzdata
`LICENSE` (0.8638) declare none in either tree.

## Every element that still concludes nothing

None of the 15 moved: each concludes nothing on `main` for the same
reason.

Installed distributions (14): `several-texts` (10) exceptiongroup
1.3.2, librt 0.17.0, ml_dtypes 0.7.0, mypy 2.4.1, numpy 2.2.6,
python-dateutil 3.0.0, sympy 1.14.0, types-PyYAML 6.0.12.20261122,
types-setuptools 84.2.0.20261122, typing_extensions 4.16.0; `differs`
(3) flit_core 4.2.0, h5py 3.16.0, pip 26.3; `no-statement` (1) ply
3.11.

- `several-texts`: a licence file holds the texts of several
  licences, which ends the conclusion whatever the metadata states.
- `differs`: flit_core, h5py and pip list the licence files of
  bundled parts, which name other licences than the one stated.
- `no-statement`: ply states `License: BSD` alone, which names no
  licence and is left out; it has no licence file.

sdist roots (1): sniffio 1.3.1, `differs`: its two classifiers are
joined into one value that reads as an `id`, half of it a
`LicenseRef-` for `Apache Software License`. It is not a value that
names no licence, so it is not left out, and it differs from
`Apache-2.0 OR MIT`. See "Found beside".

No element has the reason `statement-blocks` in either kind: no
notice, tie or near miss here names only licences the other
statements conflict with.

## Against the macOS numbers

"Built 2026-12-08" of [licence-statements-typed.md](licence-statements-typed.md)
reports 174 distributions on macOS (Python 3.10, a scratch script):
concluded 129 to 160, `unknown` 31 to 0, `several-texts` 10, `differs`
3, `no-statement` 1, gained by `statements-agree`, `sole-statement`,
`stated-agrees` 15, 14, 2. This run, on the same environment and the
final code, gives the same count in every row of that list, so the
scratch script and the trial agree.

## Found beside

No defect was found in the modules under `src/`. One thing for the
code stage, not a fault of a module as it is specified:

- **A joined classifier value hides a name that names no licence.**
  `license_from_classifiers()` joins sniffio's two classifiers to
  `MIT AND LicenseRef-loom-classifier-Apache-Software-License`.
  `read_statement()` reads that as an `id`, so the ruling of
  2026-12-08 (a value that names no licence is left out) does not
  reach it, and the element ends `differs`. One statement for each
  classifier would leave `Apache Software License` out.

Beside the measure, in the standard library: `Distribution.files`
leaves out a `RECORD` entry that is not on disk (Python 3.13), so a
listed licence file that is missing never reaches
`dist_license_files()`, and the trial's `no_text` shows only a file
that is there and gives no text.

## Not checked

- Linux and Windows: this run is on macOS. The trial's tests carry the
  `platform` marker and build their own distributions and sdists.
- The sdist roots through the files 0.25.2 reads; the wheel route, the
  project route from source, Hub models.
- One statement for each classifier; any convention but the default.
- Whether each value left out is of the family of the licence
  concluded: read by eye on macOS, not repeated here.
- The trial imports three more private names of the swept tree
  (`read_statement` and `StatementSource`, `conclude`) and three of
  0.25.2's readers (`license_from_classifiers`, `dist_license_files`,
  `read_dist_info_text`); a tree that renames one fails the run.
- Mutation testing of the trial, the manual CLI checks and coverage:
  not run (no change under `src/`).
