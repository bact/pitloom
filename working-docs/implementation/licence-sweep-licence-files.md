---
Created: 2026-12-06
Last-Modified: 2026-12-07
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The licence sweep: a root's own licence files, measured

See also: [licence-sweep.md](licence-sweep.md) (the harness, the corpus
and the baseline every number here is read from; "Not checked" there
covers this page too),
[licence-sweep-thresholds.md](licence-sweep-thresholds.md) (the
thresholds of D8), `scripts/licence_sweep/_sweep_wheels.py`,
`_sweep_search.py`, `_sweep_lines.py` and `_sweep_stated.py` (the
trials).

Five trials on the records of one tree; none changes or runs a
reading by Pitloom's wheel route.

## D11: a wheel root, were its licence files read

Written before slice 7.2f, when a wheel's own licence files gave it no licence
(they do now). Two trials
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
`.dist-info` reads as alone, with nothing stated, by which files speak
for it:

| Outcome | Every licence file | The files a `License-File` field names | The files at the top |
| --- | ---: | ---: | ---: |
| States an id, every id read agrees | 120 | 110 | 122 |
| States an id, a file reads as its other variant alone | 2 | 2 | 2 |
| States an id, a file reads as one term of it | 2 | 2 | 2 |
| States an id, a file reads as another | 6 | 5 | 2 |
| States an id, no file gives an id | 11 | 10 | 13 |
| States no id, the files give one id | 16 | 13 | 16 |
| No licence file under the rule | 6 | 21 | 6 |

- The middle column is not the dependency route: 15 distributions
  have licence files and no `License-File` field, and for 12 of them
  the route falls back to the root-level files with a licence name
  (defusedxml, protobuf and rdflib among them); it finds none for
  onnx, RapidFuzz and wheel-filename, whose files are under
  `licenses/`: the fallback looks at the root of the `.dist-info`
  only.
- "States" is what Pitloom declares from the metadata itself (a
  `License-Expression`, a `License` value or a classifier,
  normalised): 146 of the 163. An id it read from the distribution's
  own file is not stated, and neither is a `License` value it could
  not name. That is the test by which the dependency route reads the
  files, and a test compares the two.
- 16 gain a licence; as dependencies they have it from the file
  already, by the dependency route. 12 of them state a licence in
  words (`PSFL`, `Public domain`, `BSD`), which Pitloom keeps as a
  text beside the file's id: colorama, defusedxml, ghp-import, jinja2,
  mccabe, nodeenv, pip-audit, pyelftools, rfc8785, safetensors,
  semantic-version and trove-classifiers. The `License` value of the
  other 4 is a licence body, which becomes the file's id (fickling,
  html5rdf, pip-api, pyshacl). defusedxml, rfc8785 and
  semantic-version have no `License-File` field.
- "Every licence file" makes 6 conflicts, 4 of them by a bundled
  part's file deeper down (flit-core, h5py, numpy, pip). At the top 2
  are left, each a second file beside the licence: ml-dtypes
  `LICENSE.eigen` (`MPL-2.0`) and onnx `NOTICE` (`BSD-3-Clause`). By
  the fields 5: the four, and ml-dtypes; onnx has no field.
- The other variant (astroid, pylint: "or later" stated, the text
  alone reads `-only`) is no conflict under the real call: the search
  passes the stated licence to the reading, and a stated variant
  settles a twin (`stated-twin`, as the built case of that name
  shows). These two agree. One term (packaging, tqdm) is a
  conflict or not by D6: 2 more or none.
- No file gives an id, at the top: 4 are a notice of the stated id
  (cachecontrol, msgpack, sortedcontainers, tzdata; rule X of D8a), 8
  hold several texts, and certifi's reads as nothing.
- A fourth rule, the files at the top named as a licence file, gives
  the same counts as "at the top": it only leaves `AUTHORS` and
  `CONTRIBUTORS` out.

So in 124 of 163 (122 with every file, 112 by the fields) no file read
alone speaks against the stated id; what D11 costs is between 2 and 8
conflicts, by the file rule and by D6. That is not a concluded licence
for each of them: "every id read agrees" also holds a root whose first
file is several texts or a notice beside an agreeing one, and no
search or join of a root's files was run here. Limits: installed
distributions stand in for wheels (no real wheel is in the corpus),
and each file is read alone with nothing stated.

## The search for the next licence file (open decision 6)

Today the search takes the first file that gives an id (a file of one
line that looks like an id or an expression states it, before any
reading); a file of several texts ends it with none, and any other
file with no id is passed over. The trial (`_sweep_search.py`) puts
each root's files in the order its search reads them, each with what
it gives alone: for an installed distribution the files its
`License-File` fields name, in the order of the fields (with no
field, the root files the project route's names pick). Of 197 roots,
26 have two files or more, all of them installed distributions (no
sdist or fixture root has two files the project route reads). Where
the rule decides:

| A file of this kind comes before the id | Roots | Were it to end the search |
| --- | ---: | --- |
| no row from LicenseID (`AUTHORS`) | 4 | Pygments, beautifulsoup4, pip and pytest-cov lose their id |
| a notice | 1 | tzdata loses `Apache-2.0`, the id of the notice itself |
| under the gate | 1 | packaging loses `Apache-2.0` (its `LICENSE` points to the two texts) |
| a tie, a near miss, a short text | 0 | nothing in this corpus decides |

- Most distributions list `LICENSE` first and `AUTHORS`,
  `CONTRIBUTORS` or `CHANGELOG` after (astroid, pylint, nodeenv,
  stevedore): by path the prose would come first, by the fields it
  does in the four above only.
- A file of several texts stands before an id in 2 roots: ml-dtypes
  (`LICENSE.eigen`, `MPL-2.0`, a bundled part's) and numpy (bundled
  parts' files). Ending the search there loses no id of the root's
  own.
- The first id is not the whole answer in 5 roots, whose files give
  more than one: packaging is the one dual licence (`Apache-2.0`
  taken, `BSD-2-Clause` left, `Apache-2.0 OR BSD-2-Clause` stated);
  flit-core, h5py, numpy and pip list bundled parts' files.

So no outcome but "several texts" can end the search without losing a
right id here, and "no row" must not: it is how prose files are
skipped, in 4 roots. The three kinds the question names beside it (a
near-tie, a score under the gate, a short text) decide one root
between them. Limits: `CITATION.cff` and `codemeta.json`, which the
project route reads first, are not modelled; the dependency route
runs this search only where the metadata states no id; each file is
read with nothing stated. Tests compare the one-line test, the order
of a distribution's files and the end of the search with Pitloom's
own (`tests/scripts/test_licence_sweep_search.py`).

## The search with the stated licence (D11)

The trials above read each file alone with nothing stated. Pitloom
passes the stated licence to each reading, so each file of an
installed distribution is read once more with the one SPDX expression
Pitloom declares from its Core Metadata (215 of the 233 files; `own`
in the file record; 14 of the 146 expressions are normalised from a
classifier or from a `License` value such as `Apache 2.0`), and the
search is run over the files the dependency route reads, in its order
(`_sweep_stated.py`). The 163 distributions, each taken as a root read
as a project is:

| The search, beside what is stated | Roots |
| --- | ---: |
| ends with the stated id | 126 |
| ends with one term of the stated expression (packaging, tqdm) | 2 |
| ends with another id: a conflict | 0 |
| ends at a file of several texts, with none | 9 |
| no file read gives an id (certifi, under the gate) | 1 |
| states an id, the route reads no file | 8 |
| states no id, ends with an id (the 16 above) | 16 |
| states no id, the route reads no file (ply) | 1 |

- The stated licence moves 5 roots: three notices give the stated id
  (cachecontrol, msgpack, sortedcontainers: `stated-agrees`) and two
  twins are settled (astroid, pylint: `stated-twin`).
- No root that states an id ends with one its metadata does not
  name. The conflicts of "each file read alone" above come from a
  second file or a bundled part's, which the search does not reach:
  it stops at the first id or at a file of several texts (and onnx
  has no file on the route).
- Of the 16 that state none, fickling ends with `LGPL-3.0-only` here
  and with `LGPL-3.0-or-later` in Pitloom: the trial reads their
  files with nothing stated, the route with the licence the
  classifiers name.
- The 9 at several texts would get no concluded licence: auditwheel,
  librt, ml-dtypes, mypy, numpy, python-dateutil, types-PyYAML,
  types-setuptools and typing-extensions. Their first file holds more
  than one text, and not only for bundled parts: python-dateutil's
  `LICENSE` (after an `AUTHORS.md` with no row) is its own dual
  licence by date of contribution, typing-extensions' the CPython
  licence stack (`0BSD` and `Python-2.0.1` are read in it, not the
  stated `PSF-2.0`), and the two typeshed packages' Apache 2.0 with
  a note that parts are under other licences such as MIT. So the stop
  at several texts loses the root's own licence there, not a part's.
- So D11 by today's search, on these 163: 126 concluded licences equal
  to the stated one, 2 that D6 decides, and no new conflict.

Limits: one stated expression a distribution (none states two here);
a dependency with no licence fact at all has no element record and is
in no trial (none here); where the metadata names no licence and the
file's id is one another package states, Pitloom's SBOM does not say
the id came from the file, so the harness reads the metadata's
licence fields itself (`claims`; none here);
the dependency route itself runs the search only where the metadata
states no id, and passes the licence the classifiers name, not this
one; installed distributions stand in for wheels.

## Rules that join a root's files (D11)

Today's rule is the first id. Where the files a root's route reads
give more than one id, three wider rules were tried beside it, each
compared with the terms of the stated expression (`join_trial`). 13
roots have more than one id under the widest rule:

| Rule | The stated expression, term for term | Some of its terms | An id it does not name | No id |
| --- | ---: | ---: | ---: | ---: |
| the first id (today) | 3 | 1 | 0 | 9 |
| every id of a file at the top | 4 | 0 | 1 | 8 |
| every id of a file the route reads | 1 | 0 | 5 | 7 |
| the same, with the ids LicenseID names in a file of several texts | 1 | 0 | 12 | 0 |

- packaging is the one dual licence: the first id gives `Apache-2.0`
  alone, every wider rule gives both terms of `Apache-2.0 OR
  BSD-2-Clause`. A join says which ids, not the operator.
- "At the top" is right for flit-core, h5py and pip too (their other
  ids are bundled parts' files deeper down) and wrong once: ml-dtypes
  `LICENSE.eigen` (`MPL-2.0`) sits beside a `LICENSE` of several
  texts.
- Every file the route reads brings in an id the metadata does not
  name in 5 roots, and with the ids of a file of several texts in 12
  of the 13. numpy's stated five-term expression is not what its
  files join to (`BSD-3-Clause-Open-MPI`, `GPL-3.0-only` and
  `Apache-2.0` come in).
- So a join at the top would complete one root (packaging) and add
  one wrong id (ml-dtypes); no wider join is safe here. The 9 roots
  with no first id are those of several texts above.

Limits: 13 roots, one dual licence; the ids are compared as sets of
terms, so `AND` and `OR` are not told apart.

## The line for each licence file read, counted (D11)

The plan proposes one `INFO:` line for each licence file read for the
root, and for a dependency only with `-v`. Counted, not written
(`_sweep_lines.py`):

- **Roots.** By the names the project route reads today, no root
  would write more than one line: of the 89 targets that are not the
  environment, 63 have one such file and 26 have none (requests'
  `NOTICE`, sniffio's `LICENSE.APACHE2` and `LICENSE.MIT` and
  pydocstyle's `LICENSE-MIT` are named as licence files and read by
  no route). 22 of the 63 are the built case wheels, whose file is not
  read today; it would be under D11. Today 63 of the 89 write no
  `INFO:` or `WARNING:` line at all (19 write one, 6 two, one four),
  so the line is the only one for most runs. The environment target
  is apart: it writes five today, by what is installed.
- **Dependencies with `-v`**, the 163 of the installed environment:

| Files read | Lines |
| --- | ---: |
| every licence file | 233 |
| the files the dependency route reads, up to the end of today's search (the first id, or several texts) | 161 |
| the same, only where the metadata states no id (today's route) | 16 |

Of the 233: 188 give an id, 16 have no row (prose), 13 hold several
texts, 8 are a notice, 6 are under the gate and 2 are short. So 29
would be a D8 case (several texts, a notice, under the gate, short),
and the estimate of "150 lines or more" holds for either rule that
reads the files of every dependency.
