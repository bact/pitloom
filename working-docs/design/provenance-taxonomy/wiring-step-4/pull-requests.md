---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: the pull requests and their proof

See also: [project-metadata.md](project-metadata.md) (the step page),
[inventory.md](inventory.md) (the sites), [claims.md](claims.md) (what
each becomes), [questions.md](questions.md) (what 4.2 waits for),
[../wiring-step-2/content-facts.md](../wiring-step-2/content-facts.md)
(the pattern: a sweep, an output-neutral conversion, then the change),
[../wiring-step-2/flip.md](../wiring-step-2/flip.md) (the new form),
[content-facts-sweep.md](../../../implementation/content-facts-sweep.md)
(the sweep tool of step 2).

## In order

| PR | Content | Output | Waits for |
| --- | --- | --- | --- |
| 4.0 | the sweep learns to read project metadata; corpus cases; a baseline note | none | nothing |
| 4.1 | typed claims at the sites through `claim_entry`, printed as today's strings; each claim fits today's legacy row | none | nothing, on that condition: a claim with `module-attribute` or `vcs-tag` cannot be built before the names are registered (Q1 and Q2 are answered; `claim_problems` refuses an unregistered technique and one in the wrong class) |
| 4.2 | project entries in the claim form; entries for values the SBOM does not hold dropped; per-part URLs; location lists; two claims for two files; stand-in marks; missing entries of the wheel reader; docs, skills, golden values, CHANGELOG, format-gap ledger | changes | the three new techniques registered (all eight questions answered 2026-12-08) |

No release from `main` in between, as for every step.

## PR 4.1: the conversion that changes no output

Each writer builds a `Claim` and prints it through
`legacy_claim_entry(claim, LegacyForm(method, field, evidence))`
(`src/pitloom/core/legacy_entry.py`), as the content-fact writers did
in PR 2.2. Since PR 2.3b the module has two printers: `claim_entry(claim)`
gives the claim string (`ClaimText`) of an area flipped, and
`legacy_claim_entry`, the printer of PR 2.2 renamed, gives today's string
with the legacy-row check, `LegacyForm` and `NO_FIELD` as they were. 4.1,
built on a branch before 2.3b, calls it `claim_entry(claim, form)`: the
call is renamed at that branch's merge. Below, `claim_entry` in 4.1's
rows means `legacy_claim_entry`. Order, smallest risk first:

| # | Sites | Why here |
| --- | --- | --- |
| 1 | nothing in the legacy mapping: its rows stay, and the Flit and PDM claims are built to fit them (`read`, `build-backend`) | `claim_entry` checks the method and evidence rows only; a label is not looked up ([claims.md](claims.md), "The legacy lookup") |
| 2 | `core/field_origin.py` (`field_provenance`, `FieldOrigin`) and `core/project.py` (`record_dependencies_origin`) | the helper behind P7 (every `dependencies` entry, 31 in the run, and the hook's) and P9 (`SetupOption`, 20). It does not reach P1 or P11: those are literal strings (`FIELD_PROVENANCE` apart from its `dependencies` row, `_PYPROJECT_AUTHORS_SOURCE`, `POETRY_AUTHORS_SOURCE`, `PYPROJECT_NAME_SOURCE`), converted one by one in 3, 4 and 6 |
| 3 | P1, P2 (the `FIELD_PROVENANCE` table and the literals of `build_provenance`; its licence row keeps its string); P3 is removed as dead code or left alone | the largest site: 188 of 430 entries |
| 4 | P8 (Poetry) | a dictionary literal, same shape as 3 |
| 5 | P9 (the two setuptools tables, `_joint_source`) | the joint label stays one string here; the two claims come in 4.2 |
| 6 | P10, P13, P15 (Core Metadata: sdist, installed, wheel); P11, P12 (the three literal constants of the sdist route) | one shape, three readers |
| 7 | P4, P5, P6 (`directive_source`, Flit, PDM) | P6 takes `module-attribute` (the registered `assignment-scan`, renamed in this PR: ruled, Q1; no written entry carries either name) and `file-directive`; P4 and P5 fit today's rows |
| 8 | P14 (the Hatchling hook) | not reached by a CLI run: proved by the hook's own tests and a library call |
| 9 | P16 (the environment root) | a stand-in is no claim: the writer holds a `StandIn` record and prints today's string from it; `claim_entry` cannot print it, so this needs a small sibling function |

What stays a plain string between reader and encoders in 4.1:

- `ProjectMetadata.provenance` stays `dict[str, str]`, one string per
  field. The claim lives only inside the writer, as in PR 2.2. So
  `merge_project_metadata`, `_installed_reconcile.py`,
  `filter_high_signal` and `TRANSPARENT_SOURCES`
  (`_provenance_encoders.py`), and the encoders need no change.
- The `dependencies` string, which `_dep_groups.py` and `deps.py` copy
  onto each direct dependency package, with its default
  `Unknown source`.
- The `source` text inside a conflict record
  (`"Source: pyproject.toml | Field: project.version"`).
- Every licence entry and `locked_dependencies`.

What 4.1 cannot do, because `claim_entry` prints only source, file,
field, method, value and evidence: a claim with two sources (the joint
label is printed from a form that names both, as today), a location
list (printed as today's fixed text), `Tool`.

## PR 4.2: the output change

One real "before" for each kind of change, from the runs of
[inventory.md](inventory.md); each "after" is drawn by hand from the
rulings (no builder exists), trimmed to the keys that matter, and
follows the owner's answers of 2026-12-08
([questions.md](questions.md)). The
statement's address after PR 683 is
`https://bact.github.io/pitloom/provenance/fields/2`.

**(a) A manifest key** (`projects/sampleproject-flit`, name):

```text
before  name: Source: pyproject.toml | Field: project.name
after   name: Source: pyproject.toml | Kind: manifest | Location: project.name | Asserter: originator | Basis: declared
```

**(b) A computed field** (`projects/sampleproject-flit`):

```text
before  version: Source: pyproject.toml | Method: flit_dynamic_metadata
after   version: Source: <the module file> | Kind: package-file | Location: __version__ | Asserter: originator | Method: parsed | Technique: module-attribute | Basis: declared | Tool: flit-core 4.2.0
before  description: Source: pyproject.toml | Method: flit_dynamic_metadata
after   description: Source: <the module file> | Kind: package-file | Asserter: originator | Method: parsed | Technique: module-docstring | Basis: declared | Tool: flit-core 4.2.0
```

The module file's name is not in today's output; it is what the
reader has to learn ([computed-fields.md](computed-fields.md)).

**(c) A table, per part** (`real-world-extras/poetry/cachy-0.3.0`):

```text
before  "urls": {"location": "tool.poetry.homepage/repository/documentation", "source": "pyproject.toml"}
after   "urls.Homepage": {"source": "pyproject.toml", "kind": "manifest", "location": "tool.poetry.homepage", "asserter": "originator", "basis": "declared"}
        (no entry for Repository or Documentation: not in the SBOM, see (i))
```

**(d) Several keys of one file** (`projects/sampleproject-setuptools`):

```text
before  "authors": {"location": "metadata.author/author_email", "source": "setup.cfg"}
after   "authors": {"source": "setup.cfg", "kind": "manifest", "location": ["metadata.author", "metadata.author_email"], "asserter": "originator", "basis": "declared"}
comment authors: Source: setup.cfg | Kind: manifest | Location: metadata.author, metadata.author_email | Asserter: originator | Basis: declared
```

**(e) Two files** (scratch project with both files):

```text
before  "authors": {"location": "setup(author=...), metadata.author/author_email", "source": "setup.py, setup.cfg"}
after   "authors": [{"source": "setup.py", "kind": "manifest", "location": "author", ...},
                    {"source": "setup.cfg", "kind": "manifest", "location": "metadata.author_email", ...}]
```

**(f) Core Metadata** (`real-world-projects/flit/flit-4.0.2.tar.gz`):

```text
before  "urls": {"file": "flit-4.0.2.tar.gz", "source": "sdist PKG-INFO"}
after   "urls.Source": {"source": "PKG-INFO", "kind": "core-metadata", "container": "flit-4.0.2.tar.gz", "location": "Project-URL", "asserter": "originator", "basis": "declared"}
```

The label `Source` is an example of the form; which labels that
archive holds was not listed.

**(g) A stand-in** (`loom env`, scratch; and a project with no version):

```text
before  "name": {"method": "synthetic environment root", "source": "Pitloom generator"}
after   no entry under "fields"; the mark, in the form ruled (Q3):  "stand_ins": {"name": "stand-in-root", "version": "stand-in-root"}
before  software_packageVersion "unknown", no entry
after   no software_packageVersion (ruled, Q4)
```

**(h) An entry that did not exist** (a wheel, scratch): the
description and the two URLs the SBOM uses get entries of form (f).

**(i) An entry for a value the SBOM does not hold** is dropped (ruled,
Q8, point 2; `projects/sampleproject-setuptools` and the Poetry
example of (c)):

```text
before  "requires_python": {"location": "options.python_requires", "source": "setup.cfg"}
after   no entry (the SBOM has no property for it); the same for "readme" and "keywords"
before  "urls": {"location": "tool.poetry.homepage/repository/documentation", "source": "pyproject.toml"}
after   "urls.Homepage" only; no "urls.Repository", no "urls.Documentation"
```

In the run this takes away 102 entries on 71 main packages (`readme`
20, `keywords` 21, `requires_python` 61), plus the unused URL labels,
which the SBOMs do not let one count.

**(j) A conflict record for such a field** is no longer written
(ruled, Q8; `projects/installed-metadata-conflict`):

```text
before  {"field": "requires_python", "kind": "conflict", "candidates": [{"source": "Source: pyproject.toml | Field: project.requires-python", "value": ">=3.10"}, {"source": "Source: sampleproject_installed_conflict.egg-info | File: PKG-INFO", "value": ">=3.9"}]}
after   no record; the version conflict of the same project stays
```

1 such record in the corpus run (static against installed metadata:
`_installed_reconcile.py`, `_reconcile_conflict_checked_field`) and 1
in a scratch run (`setup.py` against `setup.cfg`:
`_setuptools_conflicts.py`). Each has a `WARNING:` line today
(`metadata-conflict`); what becomes of the comparison and that line
is decided with the rest of the field, in this PR.

Also changed in 4.2, with no example: `minimal` must keep exactly what
it keeps today ([flip.md](../wiring-step-2/flip.md), R-3), and today it
drops an entry by its label (`TRANSPARENT_SOURCES`: `pyproject.toml`,
`setup.cfg`, `setup.py`, `wheel metadata`, `sdist pkg-info`,
`hatchling build backend`). New labels (`PKG-INFO`, `METADATA`, a
module path) need the rule restated by kind, with a test that the kept
set is equal on the corpus.

## Left out of step 4

Faults seen and not part of the form; each needs its own issue or PR,
and each changes values, not entries:

- the empty name for a `pyproject.toml` with no `[project]` name;
- the PyPI package URL of an environment root;
- the PDM `scm` version taken from an enclosing repository;
- the line scan that ends a run on a computed version;
- lower-case URL labels not used for the home page;
- the comparisons the ruling on one statement asks for and the code
  lacks: `setup.py` against `setup.cfg` beyond its four options,
  static against installed description, keywords and URLs, an sdist's
  two files;
- `[tool.poetry.urls]` not read.

## The proof

### What the sweep must read

`scripts/content_sweep` compares, per run, the bytes of the SBOM,
stdout, stderr and the exit code, and reads content-fact records only:
`verifiedUsing` digests, sizes, counts, each with its entry
([content-facts-sweep.md](../../../implementation/content-facts-sweep.md),
"What is compared"). For 4.1 the byte comparison is the whole proof
(no difference). For 4.2 it must read, per main package (measured
page, "What a sweep for these steps must read", made specific here):

1. every entry of the `fields` statement, by field, with all its keys,
   and the entries of the comment line;
2. each property of the element with a value (name, version,
   description, originators, download location, home page, package
   URL, primary purpose, copyright text, hash), so that a value with no
   entry, and an entry with no value, are both listed; the package's
   hash is expected to have neither entry nor default until step 5;
3. the conflict records on the element, with every candidate;
4. the stand-in values (`unknown`, `deployed-environment`, `0.0.0`),
   the empty name `""` (a fault, not a stand-in), and a copyright
   text of `NOASSERTION` (the format's own word, not a stand-in:
   ruled, Q5), each so that a change is seen;
5. the `dependencies` entry of each direct dependency package, since
   step 4's string is copied there.

And classify: an entry lost with its value kept is the failure to
catch; an entry lost for `readme`, `keywords`, `requires_python` or an
unused URL label, and a conflict record on `requires_python`, are
expected (Q8, point 2), and the sweep has to list
those apart, by field, so that nothing else hides among them (the rule
in `CLAUDE.md`, "A ruling that reverses a reading
needs a before/after sweep").

### The corpus

| Need | Input |
| --- | --- |
| a project per backend | `tests/fixtures/projects`: `sampleproject-hatchling`, `-setuptools`, `-setuptools-merged`, `-poetry`, `-flit`, `-pdm`; the 9 of `real-world-extras` (Flit, Hatchling, Poetry, setuptools) |
| Flit with computed fields | `projects/sampleproject-flit` (version and description) |
| PDM `file` | `projects/sampleproject-pdm` |
| PDM `scm` | a scratch repository with its own tag, made by the sweep; not `real-world-locks/pdm/*` in place (finding 1) |
| `attr:`, `file:`, `tool.hatch.version.path`, the eight paths | scratch projects, as made for this plan (no fixture reaches P6) |
| `setup.py` with `setup.cfg`, every option differing | a scratch project |
| installed metadata | the nine `projects/installed-metadata-*` folders (gap fill, conflict, tie-break) |
| sdists | the 21 of `real-world-projects` |
| a wheel; a wheel with no `METADATA` | zipped by hand, as the sweep already does for one wheel |
| the environment root | `loom env`, with the environment pinned |
| the Hatchling hook | a library call of `metadata_from_hatchling`; a real build only where the sweep already runs one |
| P12 | an sdist with no `PKG-INFO` (none exists today). P3 needs no input: it is unreachable code |

Both detail levels and both formats, a pinned time, and a pinned
environment ([project-metadata.md](project-metadata.md), "Two runs").
Project inputs are copied out of the checkout, as `content_sweep`
already copies its project cases.

### Tests that pin the strings

By `grep` for the old field texts, method words and labels over the
test folders by name (`tests/assemble`, `cli`, `conformance`, `core`,
`export`, `extract`, `id_registry`, `logging`, `messages`, `scripts`,
and `tests/*.py`; never `tests/fixtures`): 234 lines in 61 files. A
string built in parts is not seen by the pattern.

| Folder | Files |
| --- | --- |
| `tests/extract` | 25 |
| `tests/assemble` | 20 |
| `tests/core` | 9 |
| `tests/*.py` | 6 |
| `tests/messages` | 1 |

Most lines: `tests/extract/project/test_pdm.py` (28),
`tests/assemble/test_annotation_provenance_emit.py` (21),
`tests/extract/project/test_flit.py` (17), `test_setuptools_cfg.py`
(15), `tests/core/test_project_metadata.py` (13),
`test_annotation_provenance_core.py` (9),
`test_setup_cfg_directives.py` (8),
`test_deps_enrichment_pypi_fallback.py` (8),
`test_pyproject_dynamic.py` (7),
`test_provenance_minimal_claims.py` (6; its `_DIVERGING_ROWS` pins
`flit_dynamic_metadata` and `pdm_dynamic_version`, so PR 4.2 changes
that test with the rows).

4.1 must leave all of them green; 4.2 changes them. No
golden file was found for project metadata, as step 3 has one for
models; whether one should be added in 4.0 is a choice for that PR.

### Pages that show the old forms (listed, not edited)

| File | Lines |
| --- | --- |
| `docs/metadata-provenance.md` | 34, 73, 97, 102, 103, 116, 117, 242 |
| `docs/metadata-provenance-licences.md` | 56, 283 to 285 (licence entries of a manifest: step 7) |
| `docs/cli.md` | 241 |
| `docs/metadata-provenance-licences.md` | 352 (says a copyright of `NOASSERTION`: stays true, Q5) |
| `docs/id-registry-keys.md` | 92 (mentions the `unknown` version: to check against Q4; the id input stays) |

`docs/message-codes-authors.md` (103), `docs/message-codes-metadata.md`
(137) and four skill files
(`skills/sbom-generate/references/messages-authors.md`, `...-metadata.md`,
and the same two under `skills/sbom-enrich/`) match only the words
"wheel METADATA" inside a message line: a message, not an entry form.
They change only if a message's wording does. No `SKILL.md` shows an
old project entry (by the same `grep`). Line numbers are of
`00c18018`.
