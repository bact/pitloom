---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: the writing sites and the corpus run

See also: [dependencies.md](dependencies.md) (the step page),
[claims.md](claims.md) (what each site becomes),
[hashes.md](hashes.md), [versions.md](versions.md),
[../wiring-step-4/inventory.md](../wiring-step-4/inventory.md) (the
sites P1 to P16 of the main package, whose `dependencies` string this
step copies).

Read and run at commit `5b267982`, 2026-12-09, one pass.

## The script

Kept outside the repository (a scratch folder of the session); about 120
lines of Python on `ast`. It walks 44 files: every `deps*.py` and
`_dep*.py` of `assemble/spdx3/`, `_document_deployed.py`,
`_document_locked_deps.py`, `document.py`, `assemble/_generators_env.py`,
every file of `extract/lock/`, `extract/env.py`,
`extract/dependency_authors.py`, `extract/binary.py`,
`core/lock_origin.py`, `core/project.py`, `core/field_origin.py`,
`extract/project/pyproject.py`, `extract/project/_optional_dependencies.py`
and `extract/wheel.py`. For each it lists five kinds of node, with file,
line, enclosing function and the node's source text:

| Kind | What it matches | Found |
| --- | --- | --- |
| `CALL` | a call of a provenance builder (`provenance_source`, `provenance_segment`, `provenance_note`, `field_provenance`, `lock_provenance`, `package_provenance_source`, `classifier_provenance`, `core_metadata_license_with_source`), of `emit_provenance`, `build_conflict_annotation`, `build_dependency_version_conflict`, `build_relationship`, `add_relationship`, `record_lock_origin`, `record_dependencies_origin`, or of the constructors `LockOrigin`, `FieldOrigin` | 54 |
| `SET` | an assignment to a subscript of a name holding `prov` | 11 |
| `DICT` | a dictionary literal inside a function with a key `dependencies`, `declared_constraint`, `version`, `package`, `originatedBy`, `software_attributionText` or `license` | 6 |
| `STR` | a string constant, not a docstring, holding one of 17 words (`Source:`, `Method:`, `Note:`, `Version resolved`, `resolved_lockfile`, `pipdeptree`, `Phantom dependency`, `Fetched from`, `lock file`, `Unknown source`, `dependency_version`, ...) | 27 |
| `FSTR` | an f-string holding one of them | 3 |

101 nodes in 19 of the 44 files. Several nodes are one site (a table
row and the call that uses it); the fold into the sites below was done
by hand, once. Read by hand besides: `deps_pypi.py`,
`deps_installed.py`, `_document_main_package.py` (the Merkle root),
`extract/lock/_hash_selection.py`, `extract/lock/_lock_io.py`,
`extract/_extract_utils.py` (`fetch_json`).

What the script does not see: a word passed as an argument through
several functions (the `installed_source` label reaches
`package_provenance_source` from two callers); a string built in parts
across functions. Both were followed by reading.

## Entry sites

"Today" is the exact string, with `<x>` for a varying part. Counts are
entries in the corpus run (c), the environment run (e) and the scratch
runs (s).

| Id | File, function | Field, element | Today | Route | c / e / s |
| --- | --- | --- | --- | --- | --- |
| D1 | `core/lock_origin.py`, `lock_provenance`; the method word from `_LOCK_SOURCES` (`extract/lock/cascade.py`) or `_try_read_poetry` (`extract/project/pyproject.py`); stored by `ProjectMetadata.record_lock_origin` | `locked_dependencies`, main package | `Source: <lock file> \| Method: resolved_lockfile` (`pinned_requirements` for `requirements.txt`), and `\| Note: supersedes <lock file>` when a second lock replaced the first | a project with a lock or pin file | 17 / 0 / 2 |
| D2 | `assemble/spdx3/deps_installed.py`, `_DEFAULT_LOCKED_PROVENANCE` | the locked side of a version conflict, and the transitive copy of D3 | `Source: lock file \| Method: resolved_lockfile` | a `ProjectMetadata` with locked dependencies and no lock provenance (a library caller) | 0 / 0 / 0 |
| D3 | `assemble/spdx3/deps.py`, `add_dependencies` (the dictionary `dep_provenance_fields`); the string from `_dep_groups.py` (`group_dependencies`, `project_dependencies`) and `document.py` (`build`) | `dependencies`, each dependency package | a copy: of the main package's `dependencies` string (step 4's P7, P9, P10, P14, P15) for a declared package; of D1's string for a lock-only package; `Unknown source` when the main package has none | every route with dependencies | 774 / 0 / 47 |
| D4 | the same dictionary | `declared_constraint`, each dependency package | `Note: <requirement>`, several joined by ` \| `, sorted; a lock-only package: `Note: <name>==<version>` | the same | 774 / 0 / 47 |
| D5 | `deps_installed.py`, `_resolve_version` | `version`, a dependency package whose version came from a lock or the environment | `Note: Version resolved: Project lock file`, `Note: Version resolved: Build-time environment (importlib.metadata)` | a declared range resolved by a lock, or by an installed copy | 215 / 0 / 8 |
| D6 | `deps.py`, `add_dependencies`; candidates from `deps_installed.py`, `build_dependency_version_conflict` | conflict record, field `dependency_version`, on the dependency | two candidates, `role: declared`, `source` the D3 string and the D1 (or D2) string, values the declared pin or specifier and the locked version | a declared exact pin or range that the lock's version does not meet | 0 / 0 / 2 |
| D7 | `deps_originator.py`, `_emit_originator_provenance`; labels from `deps_installed.py`, `package_provenance_source` (callers `_enrich_from_installed`, `deps.py` `_enrich_from_pypi`) | `originatedBy`, a dependency package | `Source: <installed metadata, deployed package metadata or PyPI JSON API> \| Package: <name>`, with `\| Method: parsed_author_list` when the fields name several people | an installed copy of the right version; online, the PyPI JSON API | 167 / 170 / 7 |
| D8 | the same function | `software_attributionText`, a dependency package | `Note: Fetched from AUTHORS at <repository URL>` | an author field that names a group ("see AUTHORS") with a repository URL | 16 / 6 / 0 |
| D9 | `_document_deployed.py`, `_build_deployed_package` | `package`, each package of an environment | `Source: pipdeptree (deployed environment)` | `loom env` | 0 / 174 / 0 |
| D10 | `deps_phantom.py`, `add_phantom_dependencies` | `package`, each bundled shared library | `Phantom dependency bundled in distribution artifact` (no key; read as a `Note`) | a wheel holding a `.so`, `.dylib` or `.dll` that is no extension module | 0 / 0 / 1 |
| D11 | `extract/env.py`, `read_environment` | `dependencies`, the environment root | `Source: pipdeptree` | `loom env` (site P16 of step 4, its third line) | 0 / 1 / 0 |

The name and version of the environment root (the other two lines of
P16) are step 4's: a stand-in, PR 4.2.

## Relationship sites (no entry today)

| Id | File, function | Relationship | Count (c / e) |
| --- | --- | --- | --- |
| R1 | `deps.py`, `add_dependencies`, kind from `_dep_scope.py` (`DependencyScopes.edge`) | main package to each dependency: `LifecycleScopedRelationship` `dependsOn`, scope `runtime`; or `hasOptionalDependency` with the comment `extras: <names>`; `completeness` from the caller (always unset: `_locked_dependencies_completeness` returns `None`) | 774 / 0 |
| R2 | `_document_deployed.py`, `_build_deployed_inter_relationships` | package to package, `dependsOn`, from pipdeptree's tree | 0 / 294 |
| R3 | `_document_deployed.py`, `_build_deployed_root_relationships` | the root to every package no other package names, `dependsOn` | 0 / 31 |
| R4 | `deps_phantom.py`, `add_phantom_dependencies` | main package to a bundled library, `dependsOn`, scope `runtime` | scratch 1 |
| R5 | the same | the bundled library `contains` its file | scratch 1 |

The licence relationships (`hasDeclaredLicense`, `hasConcludedLicense`)
of a dependency are step 7's ([claims.md](claims.md)).

## Hash sites (no entry today)

| Id | File, function | What | Count (c / e / s) |
| --- | --- | --- | --- |
| H1 | `deps.py`, `_finish_dependency_enrichment` | the lock's SHA-256, through `locked_dependency_hashes` (each `extract/lock/*_hash.py`) | 426 / 0 / 33 |
| H2 | `deps.py`, `_enrich_from_pypi` | the PyPI JSON API's SHA-256, online, version known, no lock hash | 0 (offline) |
| H3 | `deps_phantom.py`, `add_phantom_dependencies` | SHA-256 and SHA-512 of the bundled file, from the wheel's bytes | scratch 1 |
| H4 | `_document_main_package.py`, `build_main_package` | the main package's Merkle root over its payload files (left to this step by step 4) | 10 / 0 / 1 |

Details in [hashes.md](hashes.md).

## The corpus run

The 73 inputs of step 4's run, run again with this worktree's `src`:
the 21 folders of `tests/fixtures/projects` (with the nine
`installed-metadata-*`), the 9 of `real-world-extras`, the 22 project
folders of `real-world-locks` (one level below the format), the 21
sdists of `real-world-projects`. One `loom project` run each. Then `loom
env` once, and the scratch inputs below.

Lock fixtures used per format: `pylock` 8, `uv` 3, `poetry` 4, `pdm` 4,
`pipfile` 2 (one fails, as in step 4), `requirements` 1 (refused whole).
SBOMs whose main package has a lock entry: `poetry.lock` 5 (one is
`projects/sampleproject-poetry`), `pdm.lock` 4, `pylock.toml` 4,
`uv.lock` 3, `Pipfile.lock` 1. The four `pylock` fixtures of a uv export
(`*-uv-export`) hold `pylock.<name>.toml` files only, which the cascade
does not look for, so they are read through their `pyproject.toml`
alone (listed in the folder, not traced).

### Every entry assigned to a site

A second script gave each entry and conflict record a site from its
field, its keys and its element (the main package, a dependency, another
element). None was left unassigned.

| Site | Corpus | Environment | Scratch |
| --- | --- | --- | --- |
| D1 | 17 | 0 | 2 |
| D3, copy of a step-4 string | 448 | 0 | 13 |
| D3, copy of D1 | 326 | 0 | 34 |
| D4 | 774 | 0 | 47 |
| D5 | 215 | 0 | 8 |
| D6 | 0 | 0 | 2 |
| D7 | 167 | 170 | 7 (6 in PR 5.1's proof) |
| D8 | 16 | 6 | 0 |
| D9 | 0 | 174 | 0 |
| D10 | 0 | 0 | 1 |
| D11 | 0 | 1 | 0 |
| step 4 (main package, and its conflicts) | 434 | 2 | 20 |
| step 7 (licence entries and conflicts) | 319 | 51 | 11 |
| another area (`file_type` of a file) | 5 | 0 | 0 |

Step 7's 319 in the corpus: 133 on the main packages, 167 on licence
elements and licence relationships (96 of them name a dependency with
`Package:`), 19 licence conflict records (18 on dependencies).

The assignment reads written keys, not code paths: D3's copies are told
apart by their label only.

D7's scratch count depends on the environment and on the scratch
inputs, which were not kept: PR 5.1's proof (macOS, Python 3.10.19, the
repository's `.venv`, scratch inputs rebuilt from the table below)
counted 167 in the corpus, as here, and 6 in the scratch runs (`s1b` 3,
`s2` 2, `s4` 1, `s1` none), against 7 here. Not traced; likely cause
(read, not run): an installed copy gives authors only when its version
matches the one chosen, so a rebuilt pin that differs from the
installed version drops one.

### Sites the runs do not reach

| Site | Why | Reached another way |
| --- | --- | --- |
| D2 | needs locked dependencies with no lock provenance, which no reader leaves (read) | no |
| D3, `Unknown source` | needs a main package with dependencies and no `dependencies` entry (read: every reader writes one) | no |
| D6 | no fixture has a lock version outside its declared range | yes: scratch `s1` (2 records) |
| D7, label `PyPI JSON API` | online only | no (the measured page's network run saw it: "What the PyPI lookup adds") |
| D8, the fetched text | online only | no |
| D10, R4, R5, H3 | no fixture wheel bundles a shared library | yes: scratch `s4` |
| H2 | online only | no (the measured page: "a hash when the version is known, with no entry") |

## Scratch runs

Made for this plan by a script in the scratch folder; every run exit 0.

| Input | What it shows |
| --- | --- |
| `s1`: `pyproject.toml` with `idna>=99`, `six==1.0.0`, `packaging>=20`, `notinstalledpkgxyz>=1`, `certifi`; `requirements.txt` pinning five | D6 twice: `idna` (the lock's `3.10` kept over `>=99`, `WARNING: ... kept the locked '3.10' ... [dependency-pin-conflict]`) and `six` (the exact pin `1.0.0` kept over the lock's `1.16.0`); `urllib3` a lock-only package; `notinstalledpkgxyz` version `unknown`, package URL `pkg:pypi/notinstalledpkgxyz` with no version |
| `s1b`: the same with no pin file | three versions from the environment (`idna 3.20`, `packaging 26.4`, `certifi 2026.11.20`) with D5's environment note; `six` its pin; one `unknown`; nothing on stderr |
| `s2`: `real-world-locks/poetry/pastel-0.2.1` with the `pylock.default.toml` of `flask-3.1.3-uv-export` beside it as `pylock.toml` | `Note: supersedes poetry.lock` on 34 entries (the main package and each lock-only package); 15 lock entries skipped with a `WARNING:` (14 `lock-entry-conflict`, 1 directory source) |
| `s3`: a `requirements.txt` of 53 MB | refused (`over-cap`), versions from the environment |
| `s4`: a hand-made wheel, two `Requires-Dist`, a file `s4demo.libs/libfoo-1a2b3c.so` | D10, R4, R5, H3: the bundled library is a package named `libfoo-1a2b3c`, version `unknown`, no package URL, SHA-256 and SHA-512, one `Note` entry |
