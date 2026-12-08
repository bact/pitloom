---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: fields from several keys or files, and silent choices

See also: [inventory.md](inventory.md) (the sites),
[claims.md](claims.md) (the facets), [questions.md](questions.md) (Q6,
Q8), [../asserter-licence-points.md](../asserter-licence-points.md)
(the ruling on pairs that are one statement),
[../source.md](../source.md) ("Rules", 2 and 4),
[../conflict.md](../conflict.md) ("Rules", "What is recorded"),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md)
("Ruled for steps 4 and 6: a field from several keys or sources").

The three forms the rulings give:

- **Per part**: a field that is a table gets an entry per part
  (`urls.Homepage`, location `project.urls.Homepage`).
- **Location list**: one value from several keys of one file is one
  claim whose location is a JSON list; the comment joins the keys with
  a comma.
- **Two claims**: one value from two files is two claims for one field.

"Read" is read in the code; "run" is a CLI run (corpus or scratch).

## URL tables

| Backend | What is read | How joined | Entry today | Entries the rulings give |
| --- | --- | --- | --- | --- |
| `[project]` | the table `project.urls`, every key (read) | kept as a table, labels as written | one: `Field: project.urls` (run, 23) | per part: `urls.<label>`, location `project.urls.<label>` |
| Poetry | three keys only: `homepage`, `repository`, `documentation`, under the labels `Homepage`, `Repository`, `Documentation`; `[tool.poetry.urls]` is not read (read) | a table of up to three | one: `Field: tool.poetry.homepage/repository/documentation` (run, 4) | per part: `urls.Homepage` from `tool.poetry.homepage`, and so on; the three-key string goes |
| `setup.cfg` | `metadata.url` and `metadata.project_urls` (read) | `url` becomes `Homepage`; then `project_urls` is laid over it, so a `Homepage` label there wins (read, `_urls`) | one: `Field: metadata.url/project_urls` (run, 1) | per part: `urls.Homepage` from `metadata.url` or `metadata.project_urls.Homepage`, whichever stands; other labels from `metadata.project_urls.<label>` |
| `setup.py` | the keywords `url` and `project_urls`, literals only (read) | the same function | one: `Field: setup(url=...)` (run, 1) | per part, as `setup.cfg`; location the keyword (Q7) |
| `setup.py` with `setup.cfg` | each option from the file that has it; a keyword overrides the same option in `setup.cfg` (read) | the same function, over the merged options | one: `Source: setup.py, setup.cfg \| Field: setup(url=...), metadata.url/project_urls` (run, scratch) | per part; each part has one file, so no part needs two claims |
| sdist, wheel, installed | the headers `Home-page` and `Project-URL` (read, `parse_project_urls`) | `Home-page` becomes `Homepage`; a `Project-URL` of the same label wins; a `Project-URL` that is not `label, url` is dropped without a word | one entry with no location (sdist: run, 19); a wheel has no `urls` entry at all (run, scratch) | per part: `urls.Homepage` from `Home-page` or `Project-URL`, others from `Project-URL` |
| Hatchling hook | Hatchling's `core.urls` (read) | as given | one: `Field: project.urls` (run by library call) | per part, source `Hatchling build backend` |

A label may hold a dot or a comma (`"Bug Tracker, Issues"` parses;
run). How a location writes such a key is "Not ruled" in the measured
page (a quoted part, as TOML writes it, is proposed there); this plan
adds nothing to it.

## Author and e-mail

| Backend | What is read | How joined | Entry today | Entries the rulings give |
| --- | --- | --- | --- | --- |
| `[project]` | `project.authors`, a list of tables (read) | one author per table | `Field: project.authors` (run, 39 with the sdist route) | one claim, location `project.authors` |
| Poetry | `tool.poetry.authors`, a list of `Name <address>` strings (read) | one author per string | `Field: tool.poetry.authors` (run, 6) | one claim |
| `setup.cfg` | `metadata.author` and `metadata.author_email` (read) | paired by `read_author_fields`; a field may be split; the placeholder `UNKNOWN` gives way | `Field: metadata.author/author_email` (run, 2) | location list `["metadata.author", "metadata.author_email"]`, or one string when only one key is set; `list-split` and a `split` change when a field was split |
| `setup.py` | the keywords `author`, `author_email` (read) | the same | `Field: setup(author=...)`: one label for both keywords (run, 1) | location list of the keywords present |
| `setup.py` with `setup.cfg` | the name from one file and the address from the other is possible (read) | the same, over the merged options | `Source: setup.py, setup.cfg \| Field: setup(author=...), metadata.author/author_email` (run, scratch) | two claims, one per file |
| sdist, wheel | the headers `Author`, `Author-email` (read) | the same | no location (sdist: run, 2; wheel: run, scratch) | location list `["Author", "Author-email"]` |
| sdist with `pyproject.toml` | the archived manifest's authors replace those of `PKG-INFO` (read, `_apply_declared_authors`) | the manifest wins whole | `Source: pyproject.toml \| Field: project.authors` (run, 18) | one claim from the manifest; the choice: below |

Today's entry names both keys even when one is set: the text is a
fixed label of the table row. A location list has to be built from
the keys that held a value, which the writer does not keep today.

## Dependencies and optional dependencies

| Backend | What is read | Entry today | Entry the rulings give |
| --- | --- | --- | --- |
| `[project]` | `project.dependencies`; `project.optional-dependencies` when it has entries (read) | `Field: project.dependencies` (6) or `Field: project.dependencies, project.optional-dependencies` (17) (run) | one claim; a string, or the list `["project.dependencies", "project.optional-dependencies"]` |
| Poetry | `tool.poetry.dependencies`, with `tool.poetry.extras` (read) | `Field: tool.poetry.dependencies` (6), `..., tool.poetry.extras` (1) (run) | the same form |
| setuptools in `pyproject.toml` | `tool.setuptools.dynamic.dependencies` and `.optional-dependencies` (read) | both keys, joined by a comma (run, 1) | the same form; the values come from the files a `file:` directive names, which the entry does not say (read) |
| `setup.cfg`, `setup.py` | `options.install_requires`, `options.extras_require`; the keywords (read) | `Field: options.install_requires` (run, 1); `Field: setup(extras_require=...)` (run, 1) | one claim per file; two claims when the two lists come from two files (`Source: setup.py, setup.cfg \| Field: setup(extras_require=...), options.install_requires`: run, scratch) |
| sdist, wheel | the `Requires-Dist` headers (read) | no location (sdist: run, 15) | location `Requires-Dist` |

This entry is not about a property of the main package: the string is
passed on and written as the `dependencies` entry of each direct
dependency package (`assemble/spdx3/_dep_groups.py`, `deps.py`, read),
with the default `Unknown source` when the reader gave none
(`document.py`, line 291). So the claim built in this step is read by
step 5's writers; until step 5 it crosses that boundary as today's
string ([pull-requests.md](pull-requests.md)).

## `setup.py` with `setup.cfg`

Read in `setuptools.py` and `_setuptools_conflicts.py`: a `setup.py`
keyword overrides the same option of `setup.cfg`. A conflict is
recorded for name, version, `python_requires` and the licence only.
Run on a scratch project where every option differs:

| Option | Outcome | Record |
| --- | --- | --- |
| version, `python_requires` | `setup.py` wins | a conflict Annotation and `WARNING:` `metadata-conflict` |
| description | `setup.py` wins (`from py` over `from cfg`) | none |
| `url` | `setup.py` wins | none |
| authors, dependencies, urls | built from both files | one entry with the joint label |

[conflict.md](../conflict.md), "Rules": the two files "are one
statement", settled by `source-order`; and the ruling it cites
([asserter-licence-points.md](../asserter-licence-points.md),
2026-11-23): "a difference inside one statement is still recorded,
with a `WARNING:`". So the description and the URL get a conflict
record, as the version does today; the code does not compare them
yet, which is a change of behaviour and not of form
([pull-requests.md](pull-requests.md), "Left out"). A field built from
both files gets two claims (measured page, "Ruled for steps 4 and
6").

## Static against installed metadata

Read in `_installed_reconcile.py`:

| Fields | What happens | Record today |
| --- | --- | --- |
| version, `requires_python`, licence name | static wins; compared; a difference is a conflict (for `requires_python` no longer recorded after PR 4.2: ruled, Q8) | conflict Annotation, `WARNING:` (run: 3 version, 1 `requires_python`) |
| description, keywords, urls | installed fills in only when static has none; never compared | none when static wins and the two differ |
| name, authors, dependencies, readme | installed is not used | none |

When installed metadata fills a gap, its entry moves into the record
with its own source (run: 1, a version from an `egg-info` folder), so
the two sources never share one claim. The second row is a selection
with no record; static and installed metadata are "one statement" too,
so a difference is to be recorded by the same ruling. To start
comparing these three fields is a change of behaviour, not of form,
and is left out of this step
([pull-requests.md](pull-requests.md), "Left out").

## Selections between differing values that leave no record

Every one found, by reading and, where marked, by a run.

| # | Selection | Where | Seen |
| --- | --- | --- | --- |
| S1 | download location: the URL labelled `Source`, else `Homepage`, by exact spelling | `_document_main_package.py`, `build_main_package` | run: 40 packages have a download location; 26 equal the home page, 14 do not |
| S2 | home page: the label `Homepage`, by exact spelling | the same | run: 32 packages; 16 with a `urls` entry have none |
| S3 | supplier: the first creator that is not a software agent | the same | read |
| S4 | description of a setuptools project: `description`, else `summary` | `setuptools_cfg.py` | read |
| S5 | description and URL: `setup.py` over `setup.cfg` | `setuptools.py` | run (scratch) |
| S6 | `Homepage`: `project_urls` over `url`; `Project-URL` over `Home-page` | `_setuptools_options.py`, `_core_metadata.py` | read |
| S7 | `[project]` over `[tool.poetry]`, field by field | `core/project.py`, `merge_project_metadata` | read; no fixture has both with differing values (not checked by a run) |
| S8 | sdist authors and name: the archived `pyproject.toml` over `PKG-INFO` | `sdist.py` | run: 18 authors entries name the manifest |
| S9 | static over installed for description, keywords, urls | `_installed_reconcile.py` | read |
| S10 | a Poetry readme list: the first file only | `poetry.py` | read |
| S11 | version source order: Flit, PDM, `[tool.setuptools.dynamic]`, `tool.hatch.version.path`, the eight paths | `pyproject_dynamic.py` | read |
| S12 | `attr:` candidates: `<mod>.py`, `<mod>/__init__.py`, then under `src/` | `_setup_cfg_directives.py` | read |

What the rulings give each:

- S5, S8, S9: pairs that [conflict.md](../conflict.md) ("Rules")
  calls one statement, settled by `source-order`; a difference is
  recorded, with a `WARNING:` (asserter-licence-points.md, ruling of
  2026-11-23). The code compares four options of S5, three fields of
  S9 and nothing of S8. S8 also runs against the order in the rule
  table as it stood (`PKG-INFO` over the archived manifest). Ruled
  (Q6): `PKG-INFO` first for every field, the archived manifest
  filling in what it lacks; authors the other way round (the manifest
  first when it gives a literal list, `PKG-INFO` the fallback); the
  name as the code has it (from the manifest); a difference between
  the two is recorded as a conflict.
- S7: two tables of one file; not named in that ruling. Read here as
  the same case (one file, merged by the reader); said so, not ruled.
- S4, S6, S10, S11, S12: a choice inside one source, or between files
  of one project that are not two statements of one field; the claim's
  location or source says which was taken, once the location is the
  key or file used. Nothing more is recorded.
- S1, S2: not a choice between sources but the mapping of a read
  field to a property of the element. Ruled (Q8): a fixed mapping in
  the user page, no record on the entry; and a `urls.<label>` entry
  only for a label the SBOM uses (`Source`, `Homepage`).
- S3: the supplier comes from the SBOM author's own settings, not
  from project metadata; not seen in a run and not taken further.
