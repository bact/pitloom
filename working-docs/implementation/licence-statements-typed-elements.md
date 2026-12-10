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
  `License-File` values of `PKG-INFO`. That is not the set 0.25.2
  reads for an sdist; see "The sdist roots through the files 0.25.2
  reads" below.
- 0.25.2 takes the first of the three metadata values that states a
  licence (a placeholder such as `UNKNOWN` gives way to a later one),
  and reads a dependency's licence files only when that value names no
  SPDX licence and the classifiers do not name more than one
  (`license_from_dist_files()`); it then takes the first file that
  is a bare SPDX id or that LicenseID identifies, and stops at a file
  of several texts. The file's id replaces a stated value that is
  absent, a placeholder or a text that agrees; beside any other value
  it is a second declared licence. The typed side takes every value
  and every file as a statement, and they must agree. That difference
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
rows are cumulative, in this order. They are what-ifs for the plan, not
proposals. The totals (141 and 20) are the same in every order; the
count of a row is not, so the causes are given apart below the table.

| Left out | Installed concluded | sdist concluded | Elements it frees |
| --- | ---: | ---: | --- |
| nothing (as built) | 107 | 16 | |
| a classifier that names no SPDX id | 126 | 20 | 19 and 4: the classifier is `unknown` beside the other statements, which agree or are one alone (requests, huggingface_hub, httpx, dill, ...) |
| a `License` value that names no SPDX id | 131 | 20 | defusedxml (`PSFL`), mccabe (`Expat license`), nodeenv and semantic-version (`BSD`), pyelftools (`Public domain`); only mccabe by this row alone |
| a file that holds several texts | 137 | 20 | auditwheel, librt, mypy, types-PyYAML, types-setuptools, typing_extensions |
| a licence file not at the root (a path with `/`) | 141 | 20 | flit_core, h5py, pip: the files of bundled parts; numpy, which needs the row above as well |

What each of the 34 installed elements needs, at the least:

| Left out | Elements |
| --- | ---: |
| the vague classifier | 19 |
| the file of several texts | 6 |
| the vague classifier and the vague `License` value | 4 (defusedxml, nodeenv, pyelftools, semantic-version) |
| the files not at the root | 3 (flit_core, h5py, pip) |
| the vague `License` value | 1 (mccabe) |
| the file of several texts and the files not at the root | 1 (numpy) |

**The what-if conclusions rest on fewer statements.** Of the 141, 20
conclude by `sole-statement` (3 as built). The 17 new ones are left
with one statement that names a licence: a file only (colorama,
pip_audit, rfc8785, safetensors, trove-classifiers, defusedxml,
nodeenv, pyelftools, semantic-version); the metadata only, the file
of several texts left out (librt, mypy, numpy, types-PyYAML,
types-setuptools, typing_extensions; for numpy the files not at the
root as well); or the `License` value only,
with no licence file at all (flatbuffers, magika). httpx is the same
among the sdists by the `License-File` list; by the files 0.25.2 reads
it has `LICENSE.md` and, with the classifier left out, concludes by
`statements-agree`. For these
nothing agrees with the one statement.

For ten installed elements 0.25.2 declares two licences: a
`LicenseRef-loom-text-` for a vague metadata value and the id of the
licence file (colorama, defusedxml, mccabe, nodeenv, pip_audit,
pyelftools, rfc8785, safetensors, semantic-version,
trove-classifiers). The typed side reads the same file and concludes
nothing while the vague value stands beside it; the what-if conclusion
for them is one of the two declared values, the file's id. All but
mccabe, whose classifier names `MIT`, have no metadata value that
names a licence.

Still nothing after all four:

- ply: its one statement is `License: BSD`, which names no licence
  (so the reason is `no-statement`), and it has no licence file.
  0.25.2 declares a `LicenseRef-` for it.
- ml_dtypes: `LICENSE.eigen` at the root is the MPL 2.0 text of a
  bundled part, beside `Apache-2.0` stated.
- sniffio (sdist): an effect of how the classifiers were fed, not a
  finding. Its two classifiers were given as the one value
  `license_from_classifiers()` joins with `AND`
  (read as
  `MIT AND LicenseRef-loom-classifier-Apache-Software-License`). That
  reads as an `id`, so the first row does not leave it out, though it
  holds the vague `Apache Software License`. 0.25.2 never writes that
  value for sniffio: it stops at `License`. Without the classifier
  statement sniffio concludes `Apache-2.0 OR MIT`, by
  `statements-agree` with its listed files, and the sdist column ends
  at 21.

## The sdist roots through the files 0.25.2 reads

The sdist column above takes the `License-File` list of `PKG-INFO`.
0.25.2 reads something else for an sdist (`read_sdist()`): the
licence-named files at the root, with `CITATION.cff` and
`codemeta.json`, and never that list. Gathered that way:

| | `License-File` list | Files 0.25.2 reads |
| --- | ---: | ---: |
| No licence file | 4 | 3 |
| One file | 14 | 17 |
| Two or more | 3 | 1 (black: `CITATION.cff` and `LICENSE`) |
| One, two, three or more statements | 1, 13, 7 | 1, 11, 9 |
| Concluded | 16 | 16 |
| Nothing: `unknown`, `differs` | 4, 1 | 5, 0 |

Five elements differ: httpx lists no file and has `LICENSE.md` at the
root; sniffio is read through `LICENSE` only, not its three listed
files; requests and pipenv lose `NOTICE` and `NOTICES`; black gains
`CITATION.cff`, whose bytes were fed as a file text. No conclusion
changes; sniffio's reason moves from `differs` to `unknown`.

## What this says to the open questions

Counted for "Open for the plan" of the sweep page and for D11:

1. **A vague classifier is the largest single cause**: 23 of 41 are
   freed by leaving it out alone (19 and 4), and 4 more need it left
   out with a vague `License` value. Another statement of the same
   element names the licence in each case, but in 8 of the 23 it is
   the only one (7 installed, and httpx by the `License-File` list),
   so nothing agrees with it. D3 and decision 7 of the modules' note
   make the classifier's relation `unknown`; a rule for a statement
   that is only `unknown` would decide these, and must say whether one
   remaining statement is enough.
2. **Bundled parts** (D11 "needs a rule for which files speak for the package"): 6
   installed distributions list a licence file not at the root. For 3
   (pip, 20 such files of 22; h5py, 6 of 7; flit_core, 1 of 2) those
   files are the only cause. A rule on the path is not enough alone:
   numpy (16 of 17) also has a root `LICENSE.txt` of several texts,
   and ml_dtypes keeps its bundled text at the root. mypy and
   ast_serialize list one such file each: ast_serialize concludes as
   built, and mypy's (`mypy/typeshed/LICENSE`) is itself a file of
   several texts, counted under item 3.
3. **A file of several texts ends the conclusion** even where the
   metadata states one licence (8 installed; 6 of them only for that
   reason). Row 7 of the case table says "none"; these are packages
   whose `LICENSE` appends the texts of what they bundle.
4. **A stated value with no licence file**: 9 installed elements have
   no file statement: 3 conclude by `sole-statement`, 3 by
   `statements-agree` (two metadata values), 3 conclude nothing (a
   vague value). Of the sdist roots, by the `License-File` list: 4,
   with 1, 2 and 1; by the files 0.25.2 reads: 3, with 1, 2 and 0
   (httpx has a file).
5. **A stated bare id** (`GPL-2.0`): none in 164 elements.
6. **A one-line licence file**: none. Three files hold an
   `SPDX-License-Identifier` tag in prose and read as that id: two
   `README.rst` and a `NOTICE` listed as `License-File` (boolean.py,
   pip-requirements-parser, license-expression).
7. **Classifiers alone**: no installed distribution states nothing
   else; 14 have classifiers and files only.
8. **The provisional notice value**: 6 notice statements in real
   distributions; the 3 that conclude do so because the metadata
   agrees (`stated-agrees`), not through the 0.90 value alone. With
   the value at 0.0, 0.95 or above 1, no conclusion and no rule
   changes in the 164 elements.

## Not checked

- The statements were gathered by a scratch script. The files of an
  installed distribution come from Pitloom's own functions; the
  metadata fields and the sdist roots were read by hand, and how the
  code stage will order, label and scope statements may differ. A
  classifier set is one statement here; one statement per classifier
  was not run.
- The sdist roots were not read through the project route itself;
  the second gathering uses its file set (`scan_archive()`,
  `license_source_names()`) and reads the metadata by hand.
- The wheel route, the project route from source, Hub models.
- Rule X is not in the modules; the six notice statements are read
  with the provisional value (five declare an id through it; the
  `NOTICE.txt` of coverage, at 0.8647, does not).
- The what-if rows drop statements before `conclude()`; a real rule
  would also say what it writes (an `INFO:`, a conflict record) for
  what it drops.
- One environment (this container's), one run, Linux only. The counts
  move with what is installed.
