---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: project metadata (plan; nothing built)

See also: [inventory.md](inventory.md) (every writing site, and the
corpus run), [claims.md](claims.md) (the claim each site becomes, the
legacy lookup), [computed-fields.md](computed-fields.md) (fields a
build backend computes), [joined-fields.md](joined-fields.md) (fields
from several keys or files, selections with no record),
[stand-ins-and-silent-fields.md](stand-ins-and-silent-fields.md)
(stand-ins, values with no entry), [pull-requests.md](pull-requests.md)
(the PR plan and its proof), [questions.md](questions.md) (questions
for the owner, and what was not checked),
[../wiring-step-2/content-facts.md](../wiring-step-2/content-facts.md)
(the step plan),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md)
(the first measurement and the rulings of 2026-12-08).

Status (2026-12-09): PR 4.1 merged (#691): the writers build typed claims
and print today's strings. PR 4.2 built, not merged: project entries in
the claim form, the ruled drops, stand-in marks, the version `unknown`
gone for the main package; proof and examples in
[pull-requests.md](pull-requests.md) ("PR 4.2: the output change") and
[output-change-examples.md](output-change-examples.md).

Status of the plan (2026-12-08): no file under `src/`, `tests/`, `docs/`,
`skills/` or `scripts/` was changed. Read and run at commit `00c18018`
of `main`; the corpus was run a second time at `2924fb07` (the merge
of PR 683, which moved the schema markers), with the result under
"Two runs" below. Line numbers and counts are of that day; check them
again before use.

## Scope

Project metadata is what Pitloom records about the main package from a
project's own description: name, version, description, authors, URLs,
Python requirement, keywords, readme and the declared dependency list,
read from `pyproject.toml` (`[project]`, Poetry), `setup.cfg`,
`setup.py`, an sdist's `PKG-INFO`, a wheel's `METADATA`, installed
metadata, the Hatchling hook, and the root of an environment document.

Not in this step, by the step table of
[content-facts.md](../wiring-step-2/content-facts.md): the licence
fields (`license`, `license_concluded`, `copyright_text`; step 7) and
`locked_dependencies` with every dependency package (step 5). Both
are written by the same readers, in the same tables, so the conversion
has to leave their strings alone ([pull-requests.md](pull-requests.md)).

## How it was measured

| What | How | Where |
| --- | --- | --- |
| Writing sites | a syntax-tree script over the 34 files of `src/pitloom/extract/project/` and the files outside it that write a main package's entry, then read by hand | [inventory.md](inventory.md) |
| Entries written | the offline CLI on 73 inputs, one pass, plus 18 scratch inputs | [inventory.md](inventory.md) |
| Legacy lookup | `legacy_lookup` called on every distinct label and method word seen | [claims.md](claims.md) |
| How each value is obtained | read in the code; the backends' own code read in the installed packages | [computed-fields.md](computed-fields.md) |
| Old strings in tests, docs, skills | `grep` over named folders (never `tests/fixtures`) | [pull-requests.md](pull-requests.md) |

The environment: Linux, Python 3.13.18, Pitloom 0.25.2 installed
editable from the checkout, flit-core 4.2.0, pdm-backend 2.5.0,
hatchling 1.33.0, setuptools 84.2.1, poetry-core 2.5.0,
pyproject-metadata 0.12.1, LicenseID 0.10.1 with its packaged
database. Every run: `--offline`, `SOURCE_DATE_EPOCH=1767225600`, and
a config file with `[tool.pitloom.provenance]`, `format = "annotation"`
(scratch runs: `"both"`), `detail = "full"`. No fixture was built or
installed; `--allow-build` was never passed; nothing under
`tests/fixtures/aimodels` was opened or listed.

## The numbers

All run on 2026-12-08, counted by a script from the SBOMs.

| Number | Value |
| --- | --- |
| Inputs run | 73: 21 `tests/fixtures/projects`, 9 `real-world-extras`, 22 `real-world-locks`, 21 sdists of `real-world-projects` |
| SBOMs written | 71; 2 inputs ended with an error (below) |
| Entries on the 71 main packages | 580 |
| of these, project metadata (this step) | 430 |
| of these, licence fields (step 7) | 133 |
| of these, `locked_dependencies` (step 5) | 17 |
| Entries assigned | 580 of 580: 430 to 10 project sites of this step, 133 to the licence writers (step 7), 17 to the lock writers (step 5) |
| Project entries with a method word | 5 of 430 (2 `flit_dynamic_metadata`, 3 `pdm_dynamic_version`) |
| Conflict Annotations on main packages | 6 (3 version, 1 `requires_python`, 2 licence) |
| Writing sites for project fields | 16, of which 10 reached by the corpus, 4 more by scratch inputs, 1 reached by no run (P12), 1 unreachable code (P3) |

### Two runs

The corpus was run at `00c18018` and again at `2924fb07`. Same exit
codes; stderr equal byte for byte in all 73. The 580 entries and the 6
conflict records of the main packages are equal but for the schema
address. Of the 71 SBOMs, 60 differ in that address only. Of the other
11, two are the PDM projects of finding 1, whose version followed the
checkout (`0.25.3.dev101+g00c18018`, then `0.25.3.dev103+g2924fb07`);
nine differ in entries of dependency packages only. Between the two
runs packages were added to the session's environment (the `validate`
extra), and an offline run fills a dependency's fields from the
environment Pitloom runs in; the nine were not traced further than
two of them (`attrs`, `colorama`, both now installed). So a sweep for
this step has to pin the environment as well as the time.

### No SBOM

The two inputs with no SBOM:
`projects/sampleproject-hatchling-dynver` (exit 1, `metadata-invalid`:
the line scan read the text `1.0." + str(2 + 3)` as the version, see
[computed-fields.md](computed-fields.md)) and
`real-world-locks/pipfile/requests-html-0.10.0` (the name in its
`setup.py` is not a literal).

## Against the earlier 215 entries on 33 packages

[wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md)
("Step 4: project metadata") gives 215 entries on 33 project packages.
That page does not list its 33 inputs, and no combination of the four
fixture groups run here gives 33 SBOMs, so the two corpora cannot be
compared input by input. What can be said:

- The earlier page is not consistent in itself: "34 projects run; two
  gave no SBOM" beside "33 project packages".
- The earlier 215 holds licence entries (it counts the labels `LICENSE`,
  `LICENSE.md` and `LICENSE.txt`, 15 entries). The like figure here is
  580, not 430.
- This run adds the 21 sdists (190 entries) and all 22 lock fixtures
  (201 entries on 21 SBOMs).
- Per package: 215 / 33 = 6.5 then, 580 / 71 = 8.2 now. The sdists
  raise it (190 / 21 = 9.0); the 20 project fixtures give 93 / 20 = 4.7.
- Method words: 24 of 215 then; 100 of 580 now, of which 95 are
  licence or lock words. The project words agree in kind: Flit 2 and 2;
  PDM 2 then (one `scm`, one `file`) and 3 now (two `scm`, one `file`).
- Conflicts: 3 version, 1 `requires_python`, 4 licence then; 3, 1 and
  2 now. The two missing licence conflicts were not traced.

## Findings that are not questions

Each was seen in a run; none is fixed by this plan.

1. **A PDM project with `source = "scm"` inside another repository
   gets that repository's version.** The fixtures
   `real-world-locks/pdm/dep-logic-0.7.2` and `findpython-0.8.0` were
   written as version `0.25.3.dev101+g00c18018`, with the package URL
   `pkg:pypi/dep-logic@0.25.3.dev101%2Bg00c18018`: the tag and commit
   of the Pitloom checkout that holds the fixtures (and
   `0.25.3.dev103+g2924fb07` one merge later). pdm-backend also
   printed a `UserWarning` line with no `WARNING:` tag on stderr. The
   value changes with the checkout, so a sweep that compares two trees
   has to copy such a project out, or use a scratch repository with its
   own tag.
2. **The text line scan can end a run.** A Hatchling project with
   `tool.hatch.version` `source = "code"` is read by cutting a line at
   `=`; the result is not a version and the run ends
   (`metadata-invalid`).
3. **A `pyproject.toml` with no `[project]` table gives a main package
   with the name `""`** (`real-world-locks/pylock/pip-26.2.1-build-project`):
   exit 0, nothing on stderr, document id
   `https://spdx.org/spdxdocs/-5da32ae4-...`.
4. **The root of an environment document gets a PyPI package URL**,
   `pkg:pypi/deployed-environment@0.0.0`, for a package that does not
   exist.
5. **Lower-case URL labels are not used.** With `homepage` and
   `Repository` under `[project.urls]`, the `urls` entry is written and
   the package gets no home page and no download location; nothing is
   said.
6. **Two overrides of `setup.cfg` by `setup.py` are silent**
   (description, URL); the version and the Python requirement are
   recorded as conflicts ([joined-fields.md](joined-fields.md)).
7. **An sdist's authors come from its archived `pyproject.toml`, over
   `PKG-INFO`**; the rule table of [conflict.md](../conflict.md)
   ("Rules", `source-order`) named the other order, and was narrowed
   by the ruling on Q6.

## The owner's answers

Eight questions, in [questions.md](questions.md); four were narrowed
after a review to what the pages leave open. All eight are answered (owner,
2026-12-08). The
conversion PR (4.1 in [pull-requests.md](pull-requests.md)) needs none
of them as long as its claims fit today's legacy rows, which is how it
is planned; the output change (4.2) needs the three new techniques registered.