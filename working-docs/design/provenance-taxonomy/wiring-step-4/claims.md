---
Created: 2026-12-08
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: the claim each site becomes

See also: [inventory.md](inventory.md) (the sites P1 to P16),
[computed-fields.md](computed-fields.md) (P4 to P6),
[joined-fields.md](joined-fields.md) (locations of several keys, two
files), [questions.md](questions.md) (the cells marked Q),
[../method.md](../method.md), [../source.md](../source.md),
[../asserter.md](../asserter.md), [../basis.md](../basis.md).

Techniques are the constants of `src/pitloom/core/claim/_techniques.py`
by name; "new" means proposed here and not registered. A cell marked
"ruled, Qn" shows the owner's answer of 2026-12-08 to question n of
[questions.md](questions.md). Every row was derived by reading the code
and the taxonomy pages; no claim was built or checked by
`claim_problems`.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## The facets, by site

Common to every row unless said: asserter `originator`, basis
`declared` ([basis.md](../basis.md), "Rules", rule 4: `originator` has
`declared` only), no `Rule`, no note. `Tool` is empty unless a
program other than Pitloom did the reading.

| Site | Source label, kind | Class, technique | Location | Tool |
| --- | --- | --- | --- | --- |
| P1, P2, P3 | `pyproject.toml`, `manifest` | `read`, none | `project.<key>`; `urls` per part: `project.urls.<label>` | none |
| P7 | `pyproject.toml`, `manifest` | `read`, none | one key, or a JSON list: `["project.dependencies", "project.optional-dependencies"]` | none |
| P8 | `pyproject.toml`, `manifest` | `read`, none | `tool.poetry.<key>`; `urls.Homepage`: `tool.poetry.homepage`, `urls.Repository`: `tool.poetry.repository`, `urls.Documentation`: `tool.poetry.documentation` | none |
| P8, authors | the same | `read`: one list item is one author; the cut of `Name <address>` into name and address has no registered technique (`list-split` is one text cut into several values) and none is proposed | `tool.poetry.authors` | none |
| P9, `setup.cfg` literal | `setup.cfg`, `manifest` | `read`, none | `metadata.<key>`, `options.<key>`; authors: `["metadata.author", "metadata.author_email"]`; `urls.Homepage`: `metadata.url`, `urls.<label>`: `metadata.project_urls.<label>` | none |
| P9, `setup.cfg` authors | the same | `parsed`, `list-split` when a field was split; else `read` | as above | none |
| P9, `setup.py` keyword | `setup.py`, `manifest` | `parsed` (ruled, Q7), new `call-keyword` | the keyword, `name` | none |
| P9, readme by `file:` | the file named, `package-file` | `read`, `file-directive` | none (the whole file) | none |
| P6, `attr:` | the module file, `package-file` | `parsed`, `module-attribute` (ruled, Q1: the registered `assignment-scan` is renamed) | the attribute, `__version__` | none |
| P6, `file:` | the file named, `package-file` | `read`, `file-directive` | none | none |
| P6, line scan | the version file, `package-file` | `parsed`, `module-attribute` | `__version__` | none |
| P4, version | the module file, `package-file` (today: `pyproject.toml`) | `parsed`, `module-attribute` | `__version__` | `flit-core <version>` |
| P4, description | the module file, `package-file` | `parsed`, new `module-docstring` (ruled name, not registered) | none | `flit-core <version>` |
| P5, `file` | the file of `tool.pdm.version.path`, `package-file` | `parsed`, `module-attribute` | `__version__` or `VERSION`, as matched | `pdm-backend <version>` |
| P5, `scm` | the repository, `repository` | `synthesized`, `vcs-tag` (ruled, Q2); asserter `sbom-tool`, basis `inferred` | none: the tag's name is not returned | `pdm-backend <version>` |
| P10 | `PKG-INFO`, `core-metadata`; container: the archive | `read`, none; authors `parsed`, `list-split` when split | the header: `Name`, `Version`, `Summary`, `Requires-Python`, `Requires-Dist`; `urls.Homepage`: `Home-page`; `urls.<label>`: `Project-URL` | none |
| P11, P12 | `pyproject.toml`, `manifest`; container: the archive | as P1, P7, P8 | as P1, P7, P8 | none |
| P13 | `PKG-INFO` or `METADATA`, `core-metadata`; container: `<name>.egg-info` or `<name>.dist-info` | `read`, none | the header | none |
| P14 | `Hatchling build backend`, `build-backend` | `read`, none | `project.<key>` | `hatchling <version>` |
| P15 | `METADATA`, `core-metadata`; container: the wheel | `read`, none; authors as P10 | the header | none |
| P16, root name and version | none: a stand-in, no claim | technique `stand-in-root` on a stand-in record | none | none |
| P16, dependencies | `pipdeptree`, `environment` | `read`, none | none | not looked at (step 5 owns the dependency entries) |

Notes on the rows:

- **Fields with no claim after PR 4.2.** The rows give the facets of
  every field a site reads. By the ruling on Q8 (point 2) an entry is
  about a value the SBOM holds, so `readme`, `keywords`,
  `requires_python` and every URL label but `Source` and `Homepage`
  get no entry in the new form; their rows describe PR 4.1 only,
  where today's strings are still printed.

- **P10, P13, P15, the label.** [source.md](../source.md) ("Rules",
  rule 7) turns `x.egg-info | File: PKG-INFO` round: the label is the
  file read, the container what holds it. The same turn applied to
  `sdist PKG-INFO | File: <archive>` and `wheel METADATA | File: <wheel>`
  gives the rows above. The legacy mapping has rows for the two old
  labels (kind `core-metadata`); the new label is this plan's reading
  of rule 7, not a recorded ruling for these two.
- **P10, P13, P15, the location.** Today these entries have none. The
  header each field is read from is fixed in the code (`_parse_pkg_info`,
  `_parse_installed_metadata`, `_populate_metadata_from_email`), so the
  location can be written without a new read.
- **P14.** [method.md](../method.md) ("Techniques", the table "Old
  values that need no technique") gives the pattern: `read` from
  `Kind: build-backend`, with `Tool` naming the backend. That row
  names `flit_dynamic_metadata` and `pdm_dynamic_version`, for which
  the ruling of 2026-12-08 supersedes it: the row is stale for those
  two words and still the pattern for a backend's in-memory answer. The hook takes
  Hatchling's answer from memory, for a computed version as for a
  static one, and cannot tell the two apart: today's entry for a
  computed version is the plain `Field: project.version` (run, a
  scratch project with a `regex` version source). Whether the hook
  has Hatchling's own version at hand for `Tool` was not checked.
- **P16, `pipdeptree (deployed environment)`.** [source.md](../source.md)
  ("Rules", rule 3): label `pipdeptree`, kind `environment`.
- **Asserter for P4 and P5 `file`.** Pitloom calls the backend's
  library, which reads the project's file without running it. The
  step 3 ruling for a reader of that kind
  ([../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md),
  step 3: "a tool read the source without running it") gives the
  class `parsed` and the program in `Tool`; the asserter is then the
  source's, the default of the class ([method.md](../method.md),
  "Classes"). The rows follow it.

## Proposed techniques

| Name | Class | One-line definition | Status |
| --- | --- | --- | --- |
| `module-attribute` | `parsed` | the string assigned to a named attribute of a module, found in its source without running it | name ruled 2026-12-08; replaces the registered `assignment-scan` (ruled, Q1) |
| `module-docstring` | `parsed` | the first line of a module's docstring, found in its source without running it | name ruled 2026-12-08; not registered; class proposed here |
| `vcs-tag` | `synthesized` (ruled, Q2) | a version made from the nearest tag of the project's repository | name ruled 2026-12-08; not registered |
| `call-keyword` | `parsed` | a literal keyword argument of a named call, found in source without running it | class ruled (Q7); the name proposed, not objected to |

## The legacy lookup

`legacy_lookup(family, text)` (`src/pitloom/core/claim/`) matches the
whole text only; a method is cut at `(` first. Run on every distinct
method word and source label seen in the corpus and the scratch runs.

Method words:

| Word | Row found | Gives | Should give |
| --- | --- | --- | --- |
| `attr_directive` | yes | `originator`, `declared`, `parsed`, `module-attribute`, `package-file` (renamed from `assignment-scan` in PR 4.1; ruled, Q1) | the same |
| `dynamic_extraction` | yes | the same | the same |
| `file_directive` | yes | `read`, `file-directive`, `package-file` | the same |
| `flit_dynamic_metadata` | yes | `originator`, `declared`, `read`, no technique, `build-backend` | by the ruling of 2026-12-08: `parsed`, `module-attribute` or `module-docstring` by field, `package-file`. One word, two techniques: the row cannot say which without the field |
| `pdm_dynamic_version(file)`, `(scm)` | yes (one row, cut at `(`) | `read`, no technique, `build-backend` | `module-attribute` for `file`, `vcs-tag` for `scm`: the cut at `(` loses what tells them apart |
| `synthetic environment root` | no | nothing | the row `synthetic`: `stand-in-root` |
| `copyright_notice_lines`, `licenseid_detection`, `resolved_lockfile` | yes | (steps 7 and 5) | |

Source labels:

| Label | Row found | Should hit |
| --- | --- | --- |
| `pyproject.toml`, `setup.cfg`, `setup.py` | yes: `manifest` | |
| `Hatchling build backend` | yes: `build-backend` | |
| `wheel METADATA`, `sdist PKG-INFO` | yes: `core-metadata` | |
| `pipdeptree`, `pipdeptree (deployed environment)` | yes: `environment` | |
| `Pitloom generator` | yes: no source | |
| `setup.py, setup.cfg` | no (listed as unmapped: one claim per file) | no row: the writer splits it ([joined-fields.md](joined-fields.md)) |
| `sampleproject_installed_dynver.egg-info` | no | the pattern row `<name>.egg-info \| File: PKG-INFO`: `core-metadata` |
| `VERSION`, `pkg/__init__.py`, `src/hatch_path/__about__.py`, `generic_about/__version__.py`, `hatch_regex/__init__.py` | no | `package-file` (the method row gives the kind; the label has none) |
| `LICENSE` (59 entries), `LICENSE.txt` (11), `LICENSE.md` (3), `COPYING` (1) | no | the pattern row for a licence file name: `package-file` (step 7) |
| `Unknown source` | no (listed as unmapped) | a fault to fix at the reader ([source.md](../source.md), "Rules", rule 5) |

Keys: `File` maps to `Container`, `Field` to `Location`.

What follows for the conversion (PR 4.1), corrected after review:
`claim_entry` checks a claim against `claim_problems` and against the
legacy rows of the form's method and evidence only (`_checked_source`,
`core/legacy_entry.py`, read); a label is never looked up, so a label
that is a path needs nothing. `claim_problems` refuses a technique
that is not registered or sits in another class. So in 4.1 a Flit or
PDM claim is built to fit today's row (`read`, `build-backend`, no
technique); the rows, the two new techniques and the new source come
in 4.2 (Q1 and Q2 are answered; the names are still to be registered).
`synthetic environment root` has no method row, and a stand-in is no
claim: its writer prints today's string from a `StandIn` record,
outside `claim_entry`.