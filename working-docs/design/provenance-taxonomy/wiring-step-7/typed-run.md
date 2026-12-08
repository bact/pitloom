---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the typed licence modules beside today's project reader

See also: [licences.md](licences.md) (the step plan),
[writers.md](writers.md) (the writers W1 to W21),
[no-record.md](no-record.md) (cases built to show an outcome),
[licence-statements-typed-digest.md](../../../implementation/licence-statements-typed-digest.md)
(what `scripts/licence_sweep` already compared).

Status (2026-12-08): one run on `main` at 00c1801, LicenseID 0.10.1,
licence list 3.29.0, Python 3.13.18, Linux, network not used. Not
repeated; no test covers the scratch script.

## What was already compared, and what this adds

`scripts/licence_sweep` holds a trial of the typed modules
(`_sweep_typed.py`, `_sweep_typed_report.py`). Its stored results:

- one file read alone, 238 distinct files: 167 the same id as 0.25.2,
  49 none on both sides, 22 gained, 0 lost
  ([licence-statements-typed-sweep.md](../../../implementation/licence-statements-typed-sweep.md));
- all statements of a real distribution, 164 elements (143 installed,
  21 sdist roots): none concludes another licence than 0.25.2 states,
  123 conclude what it declares or concludes, 41 conclude nothing
  ([licence-statements-typed-elements.md](../../../implementation/licence-statements-typed-elements.md));
- after the four rulings were built: 31 more of 174 installed and 4
  more of 21 sdist roots conclude
  ([licence-statements-typed-measure.md](../../../implementation/licence-statements-typed-measure.md)).

The digest names what nobody measured: "the project route from
source", and "the sdist roots were not read through the project route
itself". The trial feeds the three Core Metadata values and the
`License-File` list, which is not what the project reader reads. This
page measures that gap: the statements the project reader itself
holds.

## How it was run

A scratch script (`typed_vs_today.py`, 127 lines, kept out of the
repository; `src` is not changed) calls
`pitloom.extract.project.read_project` on each source. It replaces two
module attributes for the time of the run:

- `pitloom.extract._license.apply_in_package_license`: the wrapper
  notes the stated licence and its provenance, and the licence
  candidates (`LicenseCandidate`), then calls the real function and
  notes what it left (`license_name`, `license_concluded`, both
  provenance strings);
- `stated_license` (in `_license`, `_pyproject_license`, `hatchling`):
  the wrapper notes the raw text of a `text` or `file` table.

The same statements then go through the typed modules: the stated
value (the raw text where LicenseID matched one) and each candidate,
each through `read_statement` alone, then `conclude` (convention
`only`) and `conclusion_claims` with a `SourceRef` per statement
(kind `manifest`, `core-metadata` or `package-file` by the label).
Every claim, outcome and conflict record is passed to
`claim_problems`, `outcome_problems` and `conflict_problems`.

Sources: the 73 of [writers.md](writers.md#counted-in-a-run); 71 were
read (the same two end with an error). Today's values are compared
after `classify_license`, as the element builder writes them.

Its limits: the stated value is the one the reader's cascade chose, so
the `License-Expression`, `License` and classifier headers are one
statement here, not three; the installed metadata was switched off
(`include_installed_metadata=False`); the wheel, environment, model
and Hub routes were not run.

## Result

| | Count of 71 |
| --- | ---: |
| The licence concluded by the typed side equals today's concluded licence, or today's declared one where today concludes none | 59 |
| No licence on either side | 12 |
| A different licence value | 0 |
| Nothing concluded where today has a licence | 0 |
| Declared licence the same on both sides | 70 |
| Declared licence differs | 1 (numpydoc) |
| A claim, outcome or conflict record with a problem | 0 |
| A typed value with no constant (`unmapped`) | 1 (sniffio) |

By what today writes and the rule the typed side gives:

| Today | Today's `Rule` | Typed rule | Statements | Count |
| --- | --- | --- | ---: | ---: |
| declared only, from the manifest or `PKG-INFO` | none | `sole-statement` | 1 | 17 |
| declared only, a second source matches nothing (sniffio) | none | `sole-statement` | 2 | 1 |
| declared only, from a licence file (the manifest is silent) | `single-text` | `sole-statement` | 1 | 1 |
| declared and concluded | `single-text` | `statements-agree` | 2 | 38 |
| declared and concluded (black) | `stated-in-file` | `statements-agree` | 3 | 1 |
| declared and concluded (dulwich) | `text-variant` | `statements-agree` | 2 | 1 |
| none | - | none (`no-statement`) | 0 | 12 |

So on this corpus the wiring changes no licence value, and it changes
the relationships of 19 elements (a concluded licence where today
there is a declared one only: D5 and the direction of 2026-12-04) and
the rule of all 59. The limit of these figures: the root on the
project route, installed metadata off. They predict nothing for a
dependency, a wheel, a model or a Hub route.

The table shows what the modules gave in the run. Under Q4 (ruled
2026-12-09, [questions.md](questions.md): a `file` table is one
source) the four `file`-table manifests (etils, mousebender,
dinglehopper, snowflake-cli), all in the row of 38, move from
`statements-agree` to `sole-statement` after PR 7.2: 34 in that row,
36 `statements-agree` and 23 `sole-statement` in all (by subtraction
from the run's data; not run again).

Two counts of "agree" are on these pages and they count different
things. 40 (36 after Q4) is the typed rule `statements-agree`: the
rows of 38, 1 and 1 above. 39 (35 after Q4), in
[agreement-conflict.md](agreement-conflict.md#counted) and
[writers.md](writers.md#counted-in-a-run), is what today's SBOMs
show: a declared and a concluded relationship to one licence element.
The one between them is numpydoc: today its two relationships go to
two elements with a `conflict/1`, and the typed side reads its header
as the same licence (finding 1).

## Named fixtures

Paths under `tests/fixtures`; an sdist is named by its folder. Each
row is from the run.

| Fixture | Today declared | Today concluded | Typed declared | Typed concluded | Statements, each read alone |
| --- | --- | --- | --- | --- | --- |
| `projects/sampleproject-poetry` | - | - | - | - (`no-statement`) | none |
| `projects/sampleproject-setuptools` | `CC0-1.0` | - | `CC0-1.0` | `CC0-1.0` (`sole-statement`) | `metadata.license`: read |
| `projects/sampleproject-setuptools-license-dotted` | `Apache-2.0` | - | `Apache-2.0` | `Apache-2.0` (`sole-statement`) | `project.license.text`: read |
| `real-world-extras/flit/etils-1.14.0` | `Apache-2.0` | `Apache-2.0` (`single-text`) | `Apache-2.0` | `Apache-2.0` (`statements-agree`) | `project.license`: matched; `LICENSE`: matched |
| `real-world-extras/flit/mousebender-2025.1` | `BSD-3-Clause` | `BSD-3-Clause` (`single-text`) | `BSD-3-Clause` | `BSD-3-Clause` (`statements-agree`) | `project.license`: matched; `LICENSE`: matched |
| `real-world-extras/hatchling/dparse-0.6.4` | `MIT` | `MIT` (`single-text`) | `MIT` | `MIT` (`statements-agree`) | `project.license.text`: read; `LICENSE`: matched |
| `real-world-extras/setuptools/dulwich-1.2.17` | `Apache-2.0 OR GPL-2.0-or-later` | the same (`text-variant`) | the same | the same (`statements-agree`) | `project.license`: read; `COPYING`: read (its tag) |
| `real-world-extras/setuptools/resolvelib-1.2.1` | `ISC` | `ISC` (`single-text`) | `ISC` | `ISC` (`statements-agree`) | `project.license.text`: read; `LICENSE`: matched |
| `real-world-locks/pipfile/responder-2.0.0` | `Apache-2.0` | - | `Apache-2.0` | `Apache-2.0` (`sole-statement`) | `setup(license=...)`: read |
| `real-world-locks/pylock/pip-26.2.1-build-project` | `MIT` (`single-text`) | - | `MIT` | `MIT` (`sole-statement`) | `LICENSE.txt`: matched |
| `real-world-projects/flit/tomli-2.4.1` | `MIT` | `MIT` (`single-text`) | `MIT` | `MIT` (`statements-agree`) | `sdist PKG-INFO`: read; `LICENSE`: matched |
| `real-world-projects/hatchling/black-26.5.1` | `MIT` | `MIT` (`stated-in-file`) | `MIT` | `MIT` (`statements-agree`) | `sdist PKG-INFO`: read; `CITATION.cff`: read; `LICENSE`: matched |
| `real-world-projects/hatchling/httpx-0.28.1` | `BSD-3-Clause` | `BSD-3-Clause` (`single-text`) | `BSD-3-Clause` | `BSD-3-Clause` (`statements-agree`) | `sdist PKG-INFO`: read; `LICENSE.md`: matched |
| `real-world-projects/poetry/pydocstyle-6.3.0` | `MIT` | - | `MIT` | `MIT` (`sole-statement`) | `sdist PKG-INFO`: read |
| `real-world-projects/setuptools/markupsafe-3.0.3` | `BSD-3-Clause` | `BSD-3-Clause` (`single-text`) | `BSD-3-Clause` | `BSD-3-Clause` (`statements-agree`) | `sdist PKG-INFO`: read; `LICENSE.txt`: matched |
| `real-world-projects/setuptools/numpydoc-1.10.0` | a text (the header holds the licence body) | `BSD-2-Clause` (`single-text`) | `BSD-2-Clause` | `BSD-2-Clause` (`statements-agree`) | `sdist PKG-INFO`: matched; `LICENSE.txt`: matched |
| `real-world-projects/setuptools/pipenv-2026.8.0` | `MIT` | `MIT` (`single-text`) | `MIT` | `MIT` (`statements-agree`) | `sdist PKG-INFO`: read; `LICENSE`: matched |
| `real-world-projects/setuptools/requests-2.34.2` | `Apache-2.0` | `Apache-2.0` (`single-text`) | `Apache-2.0` | `Apache-2.0` (`statements-agree`) | `sdist PKG-INFO`: read; `LICENSE`: matched |
| `real-world-projects/setuptools/sniffio-1.3.1` | `Apache-2.0 OR MIT` | - | `Apache-2.0 OR MIT` | the same (`sole-statement`) | `sdist PKG-INFO`: read; `LICENSE`: matched, no match |

## Findings (listed, not fixed)

1. **numpydoc: the declared value differs.** Its `License` header
   holds the BSD-2-Clause text. Today the header is declared as a
   licence text (a `SimpleLicensingText` with a `LicenseRef-`), the
   file's `BSD-2-Clause` is concluded, and a `conflict/1` Annotation
   says the two differ. The typed side matches the header to
   `BSD-2-Clause`: one declared licence from two sources, no conflict.
   This is D7 ("read on its own; two sources, `same`"). It is the one
   value that moves on this corpus, and the one `conflict/1` licence
   record of the project route that goes away.
2. **sniffio: a licence file that matches nothing gives no record.**
   Its root `LICENSE` (184 characters) points to the two real licence
   files. The typed statement is `no-match` for a file named as a
   licence file, and the adapter lists that as a value with no
   constant (`UNMAPPED`: "a custom text, not built"). By the ruling of
   2026-12-08 such a file is a custom text; see
   [no-record.md](no-record.md), case 5. The two files that hold the
   licences (`LICENSE.MIT`, `LICENSE.APACHE2`) are not read on either
   side: the project route reads 16 exact names
   ([reconcile-0-25-2-plan-inputs.md](../reconcile-0-25-2-plan-inputs.md#found-beside-the-sweep-for-the-plan)).
3. **dulwich: a tag decides, on both sides.** Its `COPYING` starts
   with an `SPDX-License-Identifier` tag. Today the entry says
   `Method: licenseid_detection | Rule: text-variant`; the typed
   statement is `read` (D9), so the claim has no method class and no
   technique. The value is the same.
4. **The four `file` tables conclude from one file read twice.**
   etils, mousebender, dinglehopper and snowflake-cli state
   `license = {file = "LICENSE"}`; the manifest's statement and the
   licence file found again are the same bytes, and the rule is
   `statements-agree`. Ruled 2026-12-09
   ([questions.md](questions.md), Q4): it is one source, so the rule
   will be `sole-statement`; the table above shows what the modules
   gave in the run.
5. **19 elements gain a concluded licence** by `sole-statement`. Not
   a disagreement on the value; it is the output change that D5 rules.
   Counted for the root on the project route, installed metadata off only.
6. **No fixture of the project route shows a conflict, a notice, a
   tie or a file of several texts.** Those are shown on built cases
   in [no-record.md](no-record.md) and
   [agreement-conflict.md](agreement-conflict.md); the sweep's stored
   results cover them on installed distributions.
