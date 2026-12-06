---
Created: 2026-12-06
Last-Modified: 2026-12-06
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The typed licence modules over real distributions

See also: [licence-statements-typed.md](licence-statements-typed.md)
(the modules), [licence-statements-typed-sweep.md](licence-statements-typed-sweep.md)
(one file beside one stated value; its "Open for the plan" is
counted here), [licence-sweep.md](licence-sweep.md) (the harness and the
baseline), [reconcile-0-25-2-plan-inputs.md](../design/provenance-taxonomy/reconcile-0-25-2-plan-inputs.md)
(D11).

**Status:** measured, nothing built and nothing changed. This page
takes every statement a real distribution makes about its licence, all
of its licence files included, and says what `conclude()` gives, beside
what 0.25.2 writes for the same package.

## How it was run

- Tree: `main` 4b25b6e, LicenseID 0.10.1, Python 3.13, Linux,
  2026-12-06, network blocked. Baseline: the `base.jsonl` of
  `scripts/licence_sweep` run on 454d0e8 (the licence code is the same).
- Elements: the 143 distributions installed in the environment (the
  dependency route) and the 21 sdists among the fixtures that hold a
  `PKG-INFO` (the root of an sdist target).
- Statements of one element, each read alone by `read_statement()`:
  `License-Expression`; `License`; the classifiers, as one value, the
  one `license_from_classifiers()` gives today; each licence file of
  the distribution. For an installed distribution the files are those
  Pitloom reads today, through its own `dist_license_files()` and
  `read_dist_info_text()`: the `License-File` values in their order,
  else the licence-named files at the `.dist-info` root (11
  distributions list none and have one). For an sdist root, the
  `License-File` values of `PKG-INFO`.
- 0.25.2 takes the first of the three metadata values that states a
  licence, and reads a dependency's licence files only when that value
  names no SPDX licence (`license_from_dist_files()`); the typed side
  takes every one as a statement, and they must agree. That difference
  is what this page measures.
- A scratch script, kept out of the repository. The three conventions
  give the same result for all 164 elements: no element has a bare GNU
  text without a stated variant, and none states a bare id.

## What the elements state

| | Installed (143) | sdist roots (21) |
| --- | ---: | ---: |
| One statement | 4 | 1 |
| Two | 88 | 13 |
| Three or more | 51 | 7 |
| No licence file | 9 | 4 |
| One file | 111 | 14 |
| Two or more (at most 22: pip) | 23 | 3 |

By source and outcome, installed distributions:

| Source | `id` | `no-match` | Other |
| --- | ---: | ---: | --- |
| `License-Expression` | 81 | 0 | |
| `License` | 42 (4 of them a whole text, matched) | 6 | |
| Classifiers | 30 | 23 | |
| A licence file | 165 | 20 | `several-texts` 12, `notice` 6, `not-read` 2 |

The values that name no licence LicenseID reads: the classifiers
`Apache Software License` (14), `BSD License` (7), `Python Software
Foundation License`, `Public Domain`; the `License` values `BSD` (3),
`PSFL`, `Expat license`, `Public domain`.

## What is concluded

| | Installed (143) | sdist roots (21) |
| --- | ---: | ---: |
| Typed concludes what 0.25.2 concludes | 0 (0.25.2 concludes none here) | 13 |
| Typed concludes what 0.25.2 declares | 107 | 3 |
| Typed concludes another licence | 0 | 0 |
| Typed concludes nothing: `unknown` | 24 | 4 |
| Typed concludes nothing: `several-texts` | 8 | 0 |
| Typed concludes nothing: `differs` | 3 | 1 |
| Typed concludes nothing: `no-statement` | 1 | 0 |

The rules of the 107: `statements-agree` 97, `sole-statement` 3,
`stated-twin` 4 (astroid and fickling `-or-later`, pylint
`GPL-2.0-or-later`, pathspec `MPL-2.0`), `stated-agrees` 3
(CacheControl, coverage, msgpack: an Apache notice the metadata agrees
with).

No element concludes a licence other than the one 0.25.2 declares or
concludes. The cost is the 41 elements with no conclusion.

## Why 41 elements conclude nothing

Each row leaves one more kind of statement out and counts again; the
rows are cumulative. They are what-ifs for the plan, not proposals.

| Left out | Installed concluded | sdist concluded | Elements it frees |
| --- | ---: | ---: | --- |
| nothing (as built) | 107 | 16 | |
| a classifier that names no SPDX id | 126 | 20 | 19 and 4: the classifier is `unknown` beside statements that agree (requests, huggingface_hub, httpx, dill, ...) |
| a `License` value that names no SPDX id | 131 | 20 | defusedxml (`PSFL`), mccabe (`Expat license`), nodeenv and semantic-version (`BSD`), pyelftools (`Public domain`) |
| a file that holds several texts | 137 | 20 | auditwheel, librt, mypy, types-PyYAML, types-setuptools, typing_extensions |
| a licence file not at the root (a path with `/`) | 141 | 20 | flit_core, h5py, pip, numpy: the files of bundled parts |

For defusedxml, rfc8785 and semantic-version the metadata holds only
vague values; the id 0.25.2 declares for them comes from their licence
file, which it reads because the metadata names no SPDX licence. The
typed side reads the same file and concludes nothing while the vague
value stands beside it.

Still nothing after all four:

- ply: its one statement is `License: BSD`, and it has no licence
  file. 0.25.2 declares a `LicenseRef-` for it.
- ml_dtypes: `LICENSE.eigen` at the root is the MPL 2.0 text of a
  bundled part, beside `Apache-2.0` stated.
- sniffio (sdist): two classifiers, which 0.25.2 joins with `AND`
  (`MIT AND LicenseRef-loom-classifier-Apache-Software-License`),
  beside `MIT OR Apache-2.0` stated and one file per term.

## What this says to the open questions

Counted for "Open for the plan" of the sweep page and for D11:

1. **A vague classifier is the largest single cause** (23 of 41). It
   is redundant in every case here: another statement of the same
   element names the licence. D2 makes its relation `unknown`; a rule
   for a statement that is only `unknown`, beside statements that
   agree, would decide these.
2. **Bundled parts** (D11, "the dependency setting needs a rule"): 4
   installed distributions list the licence files of vendored code
   (pip 22 files, numpy 17, h5py 7, flit_core 2) and differ from their
   own stated licence only through those. A rule on the path is not
   enough alone: ml_dtypes keeps its bundled text at the root.
3. **A file of several texts ends the conclusion** even where the
   metadata states one licence (8 installed; 6 of them only for that
   reason). Row 7 of the case table says "none"; these are packages
   whose `LICENSE` appends the texts of what they bundle.
4. **A stated value with no licence file**: 9 installed elements have
   no file statement: 3 conclude by `sole-statement`, 3 by
   `statements-agree` (two metadata values), 3 conclude nothing (a
   vague value). Of 4 sdist roots: 1, 2 and 1.
5. **A stated bare id** (`GPL-2.0`): none in 164 elements.
6. **A one-line licence file**: none. Three files hold an
   `SPDX-License-Identifier` tag in prose and read as that id: two
   `README.rst` and a `NOTICE` listed as `License-File` (boolean.py,
   pip-requirements-parser, license-expression).
7. **Classifiers alone**: no installed distribution states nothing
   else; 14 have classifiers and files only.
8. **The provisional notice value**: 6 notice statements in real
   distributions; the 3 that conclude do so because the metadata
   agrees (`stated-agrees`), not through the 0.90 value alone.

## Not checked

- The statements were gathered by a scratch script. The files of an
  installed distribution come from Pitloom's own functions; the
  metadata fields and the sdist roots were read by hand, and how the
  code stage will order, label and scope statements may differ. A
  classifier set is one statement here; one statement per classifier
  was not run.
- The sdist roots were read from `PKG-INFO` and its `License-File`
  list, not through the project route, which looks for 16 file names
  at the root.
- The wheel route, the project route from source, Hub models.
- Rule X is not in the modules; the five notice statements are read
  with the provisional value.
- The what-if rows drop statements before `conclude()`; a real rule
  would also say what it writes (an `INFO:`, a conflict record) for
  what it drops.
- One environment (this container's), one run, Linux only. The counts
  move with what is installed.
