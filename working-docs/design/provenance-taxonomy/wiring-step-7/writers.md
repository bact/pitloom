---
Created: 2026-12-08
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: who writes licence provenance today

See also: [licences.md](licences.md) (the step plan),
[typed-run.md](typed-run.md) (the typed modules run beside today's
code), [no-record.md](no-record.md) (the cases with no record),
[agreement-conflict.md](agreement-conflict.md),
[questions.md](questions.md) (questions and what was not checked),
[../wiring-steps-7-to-9-measured.md](../wiring-steps-7-to-9-measured.md)
(the earlier measurement).

Status (2026-12-08): an inventory of `main` at 00c1801, made by a
script over the syntax tree and then by reading each hit. Nothing is
built. Line numbers are of that commit, except the one in
`assemble/spdx3/provenance.py`, which is of `main` after 683; check
them again before use.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## How the inventory was made

A scratch script (`licence_sites.py`, about 110 lines, kept out of the
repository) parses every `*.py` under `src/pitloom` with `ast` and
prints one line per hit: the class, file, enclosing function, line and
source line. First it collects every module-level string constant, so
that a key given as a name (`LICENSE_FIELD`) resolves to its value.
The classes:

| Class | A hit is | Hits outside `core/claim` |
| --- | --- | --- |
| `KEY` | a subscript store whose key is a licence field name (`license`, `license_concluded`, and eight more spellings) | 27 |
| `DICT` | a dict literal with such a key | 13 |
| `SEG` | a call of `provenance_segment` or `provenance_source` with one of `Rule`, `Normalized-From`, `Deprecated-License-Id`, `Resolution-1`, `Expansion-1`, `Tool`, or a licence method word | 12 |
| `SEGL` | any other call of those two builders inside a module or function with `licen` in its name | 12 |
| `LIT` | a string literal holding `licenseid_detection` or `licenseid_resolution` | 5 |
| `NAME`, `KWARG` | an assignment target or keyword argument whose name holds both a licence word and `prov`, `source` or `src` | 10 and 5 |
| `CONFL` | a call of `build_conflict_annotation`, or of a name holding `Conflict` | 5 |

The counts are the script's (one run). A hit is a candidate, not a
writer: 9 of the 13 `DICT` hits are tables of field names, and the
`KEY` hits include receivers that only copy a string made elsewhere.
Each hit was then read, and the writers below are what is left. What
the script cannot see: a string that reaches a writer through a
variable with no licence word in its name, and a value passed by a
library caller. The second is listed under "Not found by the script".

## Where a licence entry lands

A licence provenance string is made by a reader, travels as a plain
`str` (`license_provenance`), and is written in up to three places
(read, and seen in the runs):

| Place | Written by | Key | Seen |
| --- | --- | --- | --- |
| the package's own fields Annotation | the document builders, from `metadata.provenance` | `license`, `license_concluded` | 59 and 40 |
| the licence element (`LicenseExpression`, `SimpleLicensingText`) | `_license_elements.py`, `_get_or_create_expression` (191) and `_get_or_create_text_body` (232) | `license` | 104 and 2 |
| the licence relationship | `_license_relationship.py`, `build_license_relationship`, only when the element existed already and this source's value was normalised | `license` | 2 |

So the licence of the main package is written twice (on the package
and on the element), a dependency's once (on the element), and a
licence element shared by several packages keeps the entry of the
first package that stated it. The element builder also changes the
string: it appends the normalisation keys (W11).

After PR 7.3 (ruled 2026-12-09: [questions.md](questions.md), Q1) a
licence claim is on the package only, under `license`. The entries on
licence elements (106 in the run) and on relationships (2) go. A
dependency's licence entry sits only on the licence element today, so
it moves to the dependency's own package: each dependency then has
its own claim, where today the packages that share an element share
the entry of the first that stated it. The normalisation keys go with
the claim, as its change steps.

## The writers

"Route" names the targets that reach the writer: P a project
directory, H the Hatchling hook, S an sdist, W a wheel, E the installed
environment (a dependency, or the project's own installed metadata), M
a local model, Hub, D a dataset. A route in brackets was read and not
run here.

| Id | Where (file, function) | Field | Today's string | Route |
| --- | --- | --- | --- | --- |
| W1 | `extract/project/_pyproject_fields.py`, `build_provenance` (the constant at 42; override at 71) | `license` | `Source: pyproject.toml \| Field: project.license` | P |
| W2 | `extract/project/_pyproject_license.py`, `_resolve_license_hint`, `stated_pyproject_license` | `license` | `... \| Field: project.license.text`; `Source: pyproject.toml \| Field: project.classifiers` | P, (S with no `PKG-INFO`) |
| W3 | `extract/_license.py`, `stated_license` (241) | `license` | `Source: pyproject.toml \| Field: project.license \| Method: licenseid_detection \| Tool: licenseid==0.10.1` (a `text` or `file` table whose text is matched; no `Rule`) | P, H |
| W4 | `extract/project/hatchling.py`, `_resolve_hatchling_license` (134 to 143) | `license` | the hook's field label, or the classifier label | (H) |
| W5 | `extract/project/poetry.py`, `_resolve_poetry_license` (363) | `license` | `Source: pyproject.toml \| Field: tool.poetry.license` | P |
| W6 | `extract/project/_setuptools_options.py`, `build_setuptools_project` (388) | `license` | `Source: setup.cfg \| Field: metadata.license`; `Source: setup.py \| Field: setup(license=...)` | P |
| W7 | `extract/_core_metadata.py`, `core_metadata_license_with_source` and `classifier_provenance` | `license` | `Source: sdist PKG-INFO \| File: <archive>`; `Source: wheel METADATA \| File: <archive>`; `Source: installed metadata \| Package: <name>`; each with `\| Field: Classifier` when a classifier gave it | S, (W), E |
| W8 | `extract/_license_text_match.py`, `LicenseTextReading.provenance` (396), with `_with_tool_tag` of `extract/_license.py` (96) | `license` or `license_concluded` | `Source: LICENSE[ \| File: <archive>] \| Method: licenseid_detection \| Rule: single-text \| Tool: licenseid==0.10.1` | P, H, S, E, (Hub), (`embed-wheel --project-dir`) |
| W9 | `extract/_license.py`, `license_from_candidates` (120) | the same | `Source: CITATION.cff \| File: <archive> \| Field: license \| Rule: stated-in-file` | P, H, S, E |
| W10 | `assemble/spdx3/_deps_license_files.py`, `license_from_dist_files` (138), `with_dist_license_files` | `license` | `Source: installed metadata \| Package: <name> \| File: <RECORD entry> \| Method: licenseid_detection \| Rule: ... \| Tool: ...`; with `\| Normalized-From: <header text>` when the header's text reads as the file's licence | E |
| W11 | `assemble/spdx3/_license_elements.py`, `get_or_create_license_element`, through `tag_license_normalization`, `tag_deprecated_license_ids` (`extract/_license_classify.py`, 244, 256) and `resolution_notes` (`extract/_license_resolve.py`, 271 to 277) | `license` | appended to any of the above: ` \| Normalized-From: <as written> \| Method: licenseid_resolution \| Resolution-1: <written> -> <id> (<steps>) \| Expansion-1: ... \| Tool: licenseid==0.10.1`, and ` \| Deprecated-License-Id: ...` | every route |
| W12 | `assemble/spdx3/deps_pypi.py`, `_extract_pypi_license` (63) | `license` | `Source: PyPI JSON API \| Package: <name>`, with `\| Field: Classifier` | (a dependency looked up on PyPI: network) |
| W13 | `assemble/spdx3/_document_files.py`, `_emit_file_license_relationship` (257) | `license` | `Source: <path> \| Field: SPDX-License-Identifier` | P |
| W14 | `assemble/spdx3/deps_license.py`, `attach_main_package_license` (495, 512) | `license`, `license_concluded` | two default literals when the reader gave none: `Source: pyproject.toml \| Field: project.license`, `Source: LICENSE \| Method: licenseid_detection` | (library input) |
| W15 | `extract/remote/huggingface_fetch.py`, `_resolve_license` (431, 445, 452), `_detect_license_from_hf_files` (338) | `license` | `Source: Hugging Face Hub \| Field: model card YAML (license)`; `Source: Hugging Face Hub \| File: <name> \| Method: licenseid_detection \| Rule: ...` (no `Tool`); the fallback literal `Source: Hugging Face Hub \| Method: licenseid_detection` | (Hub) |
| W16 | `extract/ai_model/_gguf_licence.py` (47, 51), `onnx.py` (281), `pytorch_pt2.py` (233), `safetensors.py` (177) | `license` | `Source: <file> \| Field: general.license` (and `general.license.name`, the ONNX key, `extra/license`, the Safetensors key) | (M) |
| W17 | `enrich/readme.py`, `ReadmeEnricher.enrich` (354) | `license` | `Source: <card file> \| Method: yaml_frontmatter` | (M with `--enrich`) |
| W18 | `extract/dataset/licence.py`, `field_provenance` (139), used by `card.py` (81), `croissant.py` (185), `apply_dataset_licence` (94) | `license` | `Source: <source> \| Field: <field>` | (D) |
| W19 | `_loom_dataset_meta.py`, `read_sources` (139); `assemble/spdx3/dataset.py`, `add_dataset_license` | `license` | `<caller> \| Field: license_declared`; no default since the ruling of 2026-12-24 | (D, the loom library) |
| W20 | `_embed_overlay.py`, `add_concluded_license` (88) | `license_concluded` | W8's or W9's string, read from the project directory | (`embed-wheel --project-dir`) |
| W21 | `extract/project/_sdist_pyproject.py`, `metadata_from_pyproject` (127; the constant `_PYPROJECT_LICENSE_SOURCE` at 37) | `license` | `Source: pyproject.toml \| Field: project.license`, the default when the `[project]` table declares `license` and the reader gave no string | (S, an sdist read from its `pyproject.toml`: `sdist.py`, 397) |

Twenty-one writers. The earlier page counts "project readers 8, concluded
licence 2, `License-File` 1, licence elements 2, models and datasets
about 12" (25, read). The two counts cut the same code differently:
this table has one row per function that makes a string (the model
readers are one row for five sites, the datasets two rows for five),
and it lists the Hub, PyPI, file tag and default literals, which the
earlier line does not name. Neither count was made by a rule that the
other could be checked against.

Not found by the script, read in
[asserter-licence.md](../asserter-licence.md#licence-relationships):
the library's `license_concluded=` and `license_name=` and the SDK's
`license_declared=`; a fragment's licence entries, which `merge` passes
through.

W21 is the sdist reader's fallback: it runs when the archive has no
readable `PKG-INFO`. By the ruling on an sdist (`PKG-INFO` first, the
archived manifest fills in, a difference is a conflict:
[wiring-step-4/questions.md](../wiring-step-4/questions.md), Q6) it
becomes the fill-in source for a licence `PKG-INFO` lacks
([licences.md](licences.md), "Rulings of step 4 that reach this
step").

W21 was added on review (2026-12-08). The script had listed it (a
`KEY` hit at line 127, a `NAME` hit for the constant); the reading
took the store for a copy of W1's string, because the two strings are
equal, and dropped it. After that every hit of the script (95 lines)
was compared again with this table by file and function: the other
hits not named here are stores of a string a listed writer made
(`sdist.py` 108, `wheel.py` 147, `installed.py` 334, `_license.py`
180 and 183), tables of field names, or not about a licence
(`provenance_acquisition.py` 59, a version). No second writer of
this shape (a store whose right side falls back to a literal or a
constant) was found; that check was by reading the script's lines,
not by a new rule in the script.

## The conflict writers

One builder, `build_conflict_annotation`
(`assemble/spdx3/provenance.py`, 142), called at three sites:

| Id | Site | Field | A licence reaches it from |
| --- | --- | --- | --- |
| C1 | `assemble/spdx3/deps_license.py`, `build_license_elements` (293) | `license` | the main package: stated licence against its licence files (through `attach_main_package_license`); a dependency: its stated text against its licence files (through `_apply_license`, the two-declared mode) |
| C2 | `assemble/spdx3/_document_conflicts.py`, `attach_metadata_field_conflicts` (48) | each key of `metadata.field_conflicts` | the project's metadata against its installed metadata (`_installed_reconcile.py`; the checked fields are `version`, `requires_python`, `license_name`) and `setup.py` against `setup.cfg` (`_setuptools_conflicts.py`) |
| C3 | `assemble/spdx3/deps.py`, `add_dependencies` (475) | `dependency_version` | never |

The typed `ConflictRecord` has one maker
(`extract/_license_claims.py`, `_conflict`), which nothing in `src`
calls.

## Counted in a run

Run here (2026-12-08): `loom project --offline`, time pinned,
Annotation form, detail `full`, on 73 sources (the 21 folders of
`tests/fixtures/projects`, the 21 sdists of `real-world-projects`, the
9 folders of `real-world-extras`, the 22 of `real-world-locks`); 71
SBOMs (two sources end with an error, both known shapes:
`sampleproject-hatchling-dynver` and `requests-html-0.10.0`).
LicenseID 0.10.1, licence list 3.29.0, Python 3.13.18, Linux. A
scratch script (`licence_entries.py`) reads every fields Annotation
and counts the entries whose field starts with `license`. One run,
not repeated.

| | Earlier page (61 SBOMs) | Here, 71 SBOMs | Here, without the 9 `real-world-extras` (62 SBOMs) |
| --- | ---: | ---: | ---: |
| Licence entries | 204 | 207 | 165 |
| No method word | 146, and 1 concluded | 146, and 1 concluded | 121, and 1 |
| `licenseid_detection` | 42 | 51 | 36 |
| of them with no `Rule` | 2, one package | 8, four packages | 2, one package |
| `licenseid_resolution` | 15 | 9 | 7 |
| Declared and concluded the same | 30 SBOMs | 39 | 30 |
| `conflict/1` about a licence | 17 | 2 | 2 |

Why the totals differ, as far as it can be told:

- The corpus. The earlier run is described as 61 SBOMs from 64 sources
  (project fixtures, real sdists, lock fixtures); its list was not
  stored. Without `real-world-extras` this run has 64 sources and 62
  SBOMs, and two of its numbers equal the earlier ones (30 SBOMs that
  agree; 2 entries with no rule in one package), so the earlier corpus
  was probably that one. This is a guess from the counts.
- The environment. A dependency's licence comes from the metadata of
  the environment that runs Pitloom (W7, W10). This run's environment
  holds the project's own dependencies only (42 distributions); the
  repository's `.venv`, by
  [licence-statements-typed-measure.md](../../../implementation/licence-statements-typed-measure.md),
  holds 174. That fits 16 dependency licence conflicts there and 1
  here, and more resolved names there. So the number of licence
  entries is a property of the corpus and of the environment
  together, and no licence count of this page or of the earlier one
  can be repeated without both.
- That the two "no method word" counts are both 146 is not explained;
  the corpora differ.

By shape (71 SBOMs; a `file` key is the old `File`, a `package` key
`Package`):

| Shape of the entry | Count |
| --- | ---: |
| `source`, `location` | 63 |
| `source`, `package` | 42 |
| `source`, `file` | 40 |
| concluded: `source`, `method`, `rule`, `tool`, with or without `file` | 39 |
| `source`, `location`, `method`, `tool` (W3) | 8 |
| with `normalized-from` and `resolution-1` (W11) | 9, in four shapes |
| `source`, `method`, `rule`, `tool` as the declared licence | 4, in three shapes |
| concluded: `source`, `file`, `location`, `rule` (W9) | 1 |
| `source`, `file`, `normalized-from`, `tool` | 1 |

Labels seen: `pyproject.toml` 68, `installed metadata` 46, `sdist
PKG-INFO` 42, `LICENSE` 31, `LICENSE.txt` 8, `setup.cfg` 4,
`LICENSE.md` 2, `setup.py` 2, two `__init__.py` paths, `COPYING` 1,
`CITATION.cff` 1.

Not reached by this run, so their strings are read from the code only:
W4, W12, W14 to W20, and W7's wheel label.

## What the typed modules give in place of each

`core/` is `src/pitloom/core/`; S is `_license_statement.py`, C is
`_license_conclude.py`, A is `_license_claims.py`. "Claim" lists
asserter, method class, technique, tool, basis, kind of source,
location. A read value writes no method class
([method.md](../method.md)); `Rule` sits on a conclusion only (D2,
[reconcile-0-25-2.md](../reconcile-0-25-2.md#the-rulings-owner-2026-12-04)).

| Writer | Typed function | Claim | Not covered yet |
| --- | --- | --- | --- |
| W1, W5, W6 | S `read_statement` (a value), A `statement_claims` | `originator`, read, `declared`, kind `manifest`, location the key | the adapter gives a value's source no kind: the caller must pass a `SourceRef` |
| W2 (classifier) | the same; a name that is no licence gives outcome `inconclusive`, `names-no-license` | as W1, location `project.classifiers` | ruled 2026-11-23: several classifiers of one source are one statement, `Change: expanded`, the classifiers in `Written`, the warning stays ([asserter-licence-points.md](../asserter-licence-points.md), "Several licence classifiers in one source"); whether the adapter marks the join of classifiers as `expanded` was not checked |
| W3 | S `read_statement` (a text), A `statement_claims` | `originator`, `matched`, `license-text`, `licenseid <v>`, `declared`, kind `manifest` | ruled 2026-12-09: location `project.license.file`, one source ([questions.md](questions.md), Q4) |
| W4 | as W1 to W3 | as W1 to W3 | not run |
| W7 | S `read_statement` on the header picked, A `statement_claims` | `originator`, read, `declared`, kind `core-metadata`, container the archive, `Package` for a dependency | `Claim.package` is not set by the adapter; ruled 2026-11-23 (the same page, the next bullet): the three headers of one file are one statement, picked by `source-order`, the others `passed-over`, a difference recorded with a `WARNING:`. Today the first is kept and the others are not compared; the sweep's trial fed them as three statements, which is not the ruled form |
| W8 | S `read_statement` (a file), A `statement_claims` | `originator`, `matched`, `license-text`, `licenseid <v>`, `declared`, kind `package-file`, container the archive | the label is `statement.path` as given: the hand-over's rule for a project-relative POSIX path is not applied |
| W9 | S `read_statement` (the value) | `originator`, read, `declared`, kind `package-file`, location `license` | - |
| W10 | as W7 and W8 | as W8, with the `RECORD` entry | D11 and Q5 of [questions.md](questions.md) (ruled 2026-12-09): beside a stated SPDX licence a dependency's files are read only under a setting, off by default; where none is stated they are read as today ([licences.md](licences.md), PR 7.2); which files speak for a dependency is open in plan-inputs |
| W11 | A `_change` (inside `statement_claims`) | `change` with `Written`, kinds `respelled`, `expanded` or `form`; `Superseded`; `Resolution-<n>`, `Expansion-<n>` | `Expansion-<n>` holds the category only ([handover-0-25-2.md](../handover-0-25-2.md#built-2026-12-08-the-claim-model-as-code)) |
| the concluded licence (W8, W9, W20 when a licence is stated) | C `conclude`, A `conclusion_claims` | `sbom-tool`, `synthesized`, `inferred`, a rule of `CONCLUSION_RULES`, no source | - |
| W12 | S and A as W7 | `originator`, read, `declared`, kind `registry` | not run (network) |
| W13 | S `read_statement` reads a tag (D9) | `originator`, read, `declared`, kind `package-file`, location the tag | a file's own tag is a claim about the file, with one statement: no conclusion step is planned for it |
| W14 | none | none: a default literal is no source | by [asserter-licence.md](../asserter-licence.md#licence-paths-today-and-new), "a value with no source at all" is a bug at the reader |
| W15 | S and A as W8 and W1 | card: kind `card`, location as ruled for brackets (P-4b: `license`); file: kind `package-file`, container the repository, `originator`, `declared` (ruled 2026-12-09: [questions.md](questions.md), Q6) | `Tool` is missing today |
| W16 | S `read_statement` (a value) | `originator`, read, `declared`, kind `artifact-content` | wired in step 3 as a model reader's field, or here: [licences.md](licences.md), "Scope" |
| W17, W18, W19 | S `read_statement` (a value) | kind `card`, `linked-document` or `caller` | datasets: `extract/dataset/licence.py` joins a name and a link into one text, which the typed modules do not model |
| W20 | as W8 and the conclusion | as W8 | by the ruling of 2026-11-23 the directory's match is declared, not concluded |

A `SourceOutcome` and a `ConflictRecord` have no writer row above:
today nothing is written for them. Their cases are in
[no-record.md](no-record.md) and
[agreement-conflict.md](agreement-conflict.md).
