---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: the writing sites and the corpus run

See also: [project-metadata.md](project-metadata.md) (the step page),
[claims.md](claims.md) (what each site becomes),
[computed-fields.md](computed-fields.md) (sites P4 to P6 in detail),
[joined-fields.md](joined-fields.md) (sites that join keys or files).

Read and run at commit `00c18018`, 2026-12-08; the corpus run again at
`2924fb07` with the same entries ([project-metadata.md](project-metadata.md),
"Two runs").

## The script

Kept outside the repository (a scratch folder of the session); 60
lines of Python on `ast`. For each file it walks the tree and lists
five kinds of node, each with file, line, enclosing function and the
source text of the node:

| Kind | What it matches | Found |
| --- | --- | --- |
| `SET` | an assignment to a subscript of a name or attribute holding `prov` (`metadata.provenance["version"] = ...`) | 61 |
| `CALL` | a call of `provenance_source`, `provenance_segment`, `provenance_note`, `field_provenance`, `lock_provenance`, `claim_entry`, `record_claim`, `evidence_segment` or `classifier_provenance` | 28 |
| `STR` | a string constant, not a docstring, holding `Source:`, `Field:` or `Method:` | 30 |
| `FSTR` | an f-string holding one of the three | 3 |
| `DICTOP` | `update`, `pop` or `setdefault` on such a name | 3 |

125 nodes in 23 files: 16 of the 34 files of
`src/pitloom/extract/project/`, and `core/field_origin.py`,
`core/lock_origin.py`, `core/project.py`, `extract/_core_metadata.py`,
`extract/env.py`, `extract/wheel.py`,
`assemble/spdx3/_document_deployed.py`.

What the script does not see, found by `grep` and by reading:

- A table row built by a constructor: `FieldOrigin(...)` (7 places),
  the rows of `_PLAIN_OPTIONS` and `_OPTIONS`.
- A method word passed as an argument:
  `directive_source(path, "attr_directive")` and the like.
- A string built in parts across functions (none found for a project
  field; not proved absent).

`assemble/spdx3/_document_main_package.py` (`build_main_package`) was
read by hand: it writes no entry. Several nodes are one site (a table
and the loop over it), so the 125 nodes fold into the sites below; the
fold was done by hand.

## Sites

"Today" is the exact string, with `<x>` for a varying part. The reader
is the route that reaches the site. Counts in the last column are
entries on the 71 main packages of the corpus run.

| Id | File, function | Fields | Today | Route | Entries |
| --- | --- | --- | --- | --- | --- |
| P1 | `_pyproject_fields.py`, `build_provenance`, table `FIELD_PROVENANCE` | name, version, description, urls, authors, keywords, readme (and `license`: step 7) | `Source: pyproject.toml \| Field: project.<key>` | `read_project`, static `[project]` | 158 |
| P2 | `pyproject.py`, `read_pyproject` | requires_python | `Source: pyproject.toml \| Field: project.requires-python` | the same | 30 |
| P3 | `pyproject.py`, `_read_pyproject_fallback` (line 97) | name | `Source: pyproject.toml \| Field: project.name` | none: unreachable code (below) | 0 |
| P4 | `pyproject_dynamic.py`, `prepare_dynamic_version`; `flit.py` | version, description | `Source: pyproject.toml \| Method: flit_dynamic_metadata` | Flit, field listed in `dynamic` | 2 |
| P5 | `pyproject_dynamic.py`; `pdm.py`, `resolve_pdm_dynamic_version` | version | `Source: pyproject.toml \| Method: pdm_dynamic_version(<file or scm>)` | PDM, `[tool.pdm.version]` | 3 |
| P6 | `_setup_cfg_directives.py`, `directive_source`; callers in `pyproject_dynamic.py`, `_setuptools_dynamic.py`, `setuptools_cfg.py` | version | `Source: <project-relative path> \| Method: <attr_directive, file_directive or dynamic_extraction>` | `attr:` and `file:` directives; `tool.hatch.version.path`; eight conventional file names | 0 |
| P7 | `core/project.py`, `record_dependencies_origin`; `_optional_dependencies.py`; `PROJECT_DEPENDENCIES_ORIGIN` | dependencies | `Source: pyproject.toml \| Field: <key>[, <key>]` | every `pyproject.toml` route | 31 |
| P8 | `poetry.py`, `_build_poetry_provenance` | name, version, description, readme, authors, urls, requires_python, keywords | `Source: pyproject.toml \| Field: tool.poetry.<key>` | `[tool.poetry]` | 47 |
| P9 | `_setuptools_options.py`, `_provenance`; tables `_PLAIN_OPTIONS` (`setuptools_cfg.py`) and `_OPTIONS` (`setuptools_py.py`) | name, version, description, readme, requires_python, keywords, dependencies, authors, urls | `Source: setup.cfg \| Field: metadata.<key>`; `Source: setup.py \| Field: setup(<keyword>=...)`; `Source: setup.py, setup.cfg \| Field: <a>, <b>` | `setup.cfg`, `setup.py` | 20 |
| P10 | `sdist.py`, `_parse_pkg_info` | name, version, description, requires_python, urls, dependencies, authors | `Source: sdist PKG-INFO \| File: <archive name>` | an sdist | 120 |
| P11 | `sdist.py`, `_apply_declared_authors`, `_apply_declared_name` | authors, name | `Source: pyproject.toml \| Field: project.authors` (or `tool.poetry.authors`) | an sdist with a `pyproject.toml` | 18 |
| P12 | `_sdist_pyproject.py`, `metadata_from_pyproject` | name, dependencies | as P1 and P7 | an sdist with no `PKG-INFO` | 0 |
| P13 | `installed.py`, `_parse_installed_metadata`; label from `reader.py`, `_apply_installed_metadata` | name, version, description, requires_python, keywords, urls | `Source: <name>.egg-info \| File: PKG-INFO` (or `<name>.dist-info`, `METADATA`) | a project with installed metadata beside it | 1 |
| P14 | `hatchling.py`, `metadata_from_hatchling` | name, version, description, readme, requires_python, authors, urls, dependencies, keywords | `Source: Hatchling build backend \| Field: project.<key>` | the Hatchling hook | 0 |
| P15 | `extract/wheel.py`, `_populate_metadata_from_email` | name, version, dependencies, authors | `Source: wheel METADATA \| File: <wheel name>` | a wheel | 0 |
| P16 | `extract/env.py`, `read_environment` | name, version, dependencies | `Source: Pitloom generator \| Method: synthetic environment root`; `Source: pipdeptree` | `loom env` | 0 |

The same functions also write the licence entries (step 7): one row of
`FIELD_PROVENANCE`, `_pyproject_license.py` (3 nodes), three
assignments in `hatchling.py`, one each in `sdist.py`, `installed.py`,
`extract/wheel.py` and `poetry.py`, and the licence option of P9.

Not a site of this step: `assemble/spdx3/_document_deployed.py` (line
169) writes `Source: pipdeptree (deployed environment)` as the
`package` entry of each dependency package of an environment, not on
the root. It belongs to step 5 (pointed out in review).

Sites that copy an entry and write no text of their own:
`core/project.py` `merge_project_metadata` (Poetry values into a
`[project]` read) and `_installed_reconcile.py` (three assignments
that move an installed entry into the merged record).

## Table-driven helpers

| Helper | Where | Rows | What a row holds |
| --- | --- | --- | --- |
| `FIELD_PROVENANCE` | `_pyproject_fields.py` | 7: description, urls, dependencies, authors, license, keywords, readme | field, and the `project.<key>` text |
| `_PLAIN_OPTIONS` | `setuptools_cfg.py` | 8: `metadata.name`, `metadata.license`, `metadata.keywords`, `metadata.author/author_email` (2 rows), `metadata.url/project_urls` (2 rows), `options.python_requires` | option, and the field text |
| `_resolved_options` | `setuptools_cfg.py` | 4: version, description, long_description, classifiers | options whose value may be a directive |
| `_OPTIONS` | `setuptools_py.py` | 14 keywords under 12 labels (name, version, description, long_description, license, classifiers, keywords, author, url, install_requires, python_requires, extras_require) | keyword, and the label in `setup(<label>=...)` |
| `_VALUE_GATED`, `_PRESENCE_GATED` | `_setuptools_options.py` | 3 and 5 | which options feed which field, and whether an empty value still counts |
| `_build_poetry_provenance` | `poetry.py` | 8 fields | a dictionary literal, not a table: field to text |

A conversion that changes one row changes every field of the table at
once; `FIELD_PROVENANCE` holds a licence row that must not change in
this step.

## The corpus run

73 inputs under `tests/fixtures/`: the 21 folders of `projects`, the 9
of `real-world-extras`, the 22 project folders of `real-world-locks`
(one level below the lock format), the 21 sdist archives of
`real-world-projects`. One `loom` run each, with the settings in
[project-metadata.md](project-metadata.md). A second script read each
SBOM, took the root element of the `software_Sbom`, and listed the
`fields` Annotation on it.

| Group | Inputs | SBOMs | Entries | Project | Licence | Lock |
| --- | --- | --- | --- | --- | --- | --- |
| `projects` | 21 | 20 | 93 | 84 | 8 | 1 |
| `real-world-extras` | 9 | 9 | 96 | 71 | 25 | 0 |
| `real-world-locks` | 22 | 21 | 201 | 137 | 48 | 16 |
| `real-world-projects` (sdists) | 21 | 21 | 190 | 138 | 52 | 0 |
| Total | 73 | 71 | 580 | 430 | 133 | 17 |

### Every entry assigned to a site

A third script gave each of the 580 entries a site from its keys
(`source`, `location`, `method`, `file`) and its input group. None
was left unassigned.

| Site | Entries | By field |
| --- | --- | --- |
| P1 | 158 | name 39, description 28, urls 23, authors 22, version 18, keywords 16, readme 12 |
| P2 | 30 | requires_python 30 |
| P4 | 2 | version 1, description 1 |
| P5 | 3 | version 3 (`scm` 2, `file` 1) |
| P7 | 31 | dependencies 31 |
| P8 | 47 | name 7, version 7, readme 7, requires_python 7, description 6, authors 5, keywords 4, urls 4 |
| P9 | 20 | name 3, description 3, requires_python 3, authors 3, version 2, dependencies 2, urls 2, keywords 1, readme 1 |
| P10 | 120 | name 21, version 21, description 21, requires_python 21, urls 19, dependencies 15, authors 2 |
| P11 | 18 | authors 18 |
| P13 | 1 | version 1 |
| step 7 (licence) | 133 | license 59, license_concluded 40, copyright_text 34 |
| step 5 (lock) | 17 | locked_dependencies 17 |

The assignment reads the written keys, not the code path: two sites
that write the same string cannot be told apart by it. That holds for
P1 against P3 and P12 (the same `project.name` text). P3 cannot run
(below); P12 is counted as unreached because no input of the corpus
has its condition, which was read, not traced at run time.

### The distinct strings of the project entries

Counted by the same script; `file` is the archive name.

| Source | Location | Entries |
| --- | --- | --- |
| `pyproject.toml` | `project.name` 39, `project.authors` 39, `project.requires-python` 30, `project.description` 28, `project.urls` 23, `project.version` 18, `project.keywords` 16, `project.readme` 12 | 205 |
| `pyproject.toml` | `project.dependencies, project.optional-dependencies` 17, `project.dependencies` 6, `tool.poetry.dependencies` 6, `tool.poetry.dependencies, tool.poetry.extras` 1, `tool.setuptools.dynamic.dependencies, tool.setuptools.dynamic.optional-dependencies` 1 | 31 |
| `pyproject.toml` | `tool.poetry.name` 7, `.version` 7, `.readme` 7, `.dependencies.python` 7, `.description` 6, `.authors` 6, `.keywords` 4, `tool.poetry.homepage/repository/documentation` 4 | 48 |
| `pyproject.toml` | none; method `flit_dynamic_metadata` 2, `pdm_dynamic_version(scm)` 2, `pdm_dynamic_version(file)` 1 | 5 |
| `sdist PKG-INFO` | none (file: the archive) | 120 |
| `setup.cfg` | `metadata.name` 2, `metadata.version` 2, `metadata.description` 2, `metadata.author/author_email` 2, `options.python_requires` 2, `metadata.keywords` 1, `metadata.long_description` 1, `metadata.url/project_urls` 1, `options.install_requires` 1 | 14 |
| `setup.py` | `setup(name=...)`, `setup(description=...)`, `setup(author=...)`, `setup(url=...)`, `setup(python_requires=...)`, `setup(extras_require=...)`, 1 each | 6 |
| `sampleproject_installed_dynver.egg-info` | none (file: `PKG-INFO`) | 1 |

205 + 31 + 48 + 5 + 120 + 14 + 6 + 1 = 430.

### Sites the corpus does not reach

| Site | Why | Reached another way |
| --- | --- | --- |
| P3 | unreachable: `read_pyproject` calls the fallback only when `[project]` is absent or its name is empty, and `_project_name` gives `""` for both, so the fallback's `if name:` never holds (read; pointed out in review). A clean-up candidate, not a site to convert | no |
| P6 | the one fixture for it (`sampleproject-hatchling-dynver`) ends with an error | yes: scratch projects, the repository itself, `examples/sentimentdemo-aibom` |
| P12 | no fixture sdist lacks `PKG-INFO` | no |
| P14 | the hook runs inside a build, and no build was run | yes: a library call of `metadata_from_hatchling` on a scratch project, with Hatchling's `ProjectMetadata`, no build |
| P15 | the corpus holds no wheel | yes: two wheels zipped by hand |
| P16 | `loom env` reads the running environment, not a fixture | yes: `loom env` on the session's own environment |

## Scratch runs

18 inputs made for this plan, format `both`; every run ended with exit
code 0. The strings they gave, as written:

| Input | Entry |
| --- | --- |
| `setup.cfg`, `version = attr: pkg.__version__` | `version: Source: pkg/__init__.py \| Method: attr_directive` |
| `setup.cfg`, `version = file: VERSION` | `version: Source: VERSION \| Method: file_directive` |
| `[tool.setuptools.dynamic]`, `version = {attr = ...}` and `{file = ...}` | the same two strings |
| `setup.cfg`, `long_description = file: README.md` | `readme: Source: setup.cfg \| Field: metadata.long_description` |
| `tool.hatch.version.path` | `version: Source: src/hatch_path/__about__.py \| Method: dynamic_extraction` |
| no backend table, `generic_about/__version__.py` | `version: Source: generic_about/__version__.py \| Method: dynamic_extraction` |
| the repository itself; the example project | `Method: dynamic_extraction`, on the project's version file |
| PDM, `source = "scm"`, own repository, tag `v1.2.3` | `version: Source: pyproject.toml \| Method: pdm_dynamic_version(scm)`, value `1.2.3` |
| PDM, `source = "call"` | no entry; version `unknown`; `WARNING:` `dynamic-field-needs-build` |
| `setup.py` and `setup.cfg` together | `authors: Source: setup.py, setup.cfg \| Field: setup(author=...), metadata.author/author_email`; the like for `dependencies` and `urls` |
| `[project.urls]` with four keys | one entry, `urls: Source: pyproject.toml \| Field: project.urls` |
| no version anywhere | no `version` entry; value `unknown`; no package URL |
| a wheel | `name`, `version`, `license`, `dependencies`, `authors`: `Source: wheel METADATA \| File: handwheel-1.0.0-py3-none-any.whl` |
| a wheel with no `METADATA` | name `unknown`, version `unknown`, no entry; `WARNING:` `dist-info-missing` |
| `loom env` | `name` and `version`: `Source: Pitloom generator \| Method: synthetic environment root`; `dependencies: Source: pipdeptree` |
| Hatchling hook route, by library call | `Source: Hatchling build backend \| Field: project.name` (and `version`, `description`, `urls`); `Field: project.dependencies, project.optional-dependencies` |
