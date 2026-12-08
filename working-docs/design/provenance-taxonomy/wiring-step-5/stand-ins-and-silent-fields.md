---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: stand-ins, tool-made values, values with no entry

See also: [inventory.md](inventory.md) (the runs),
[claims.md](claims.md), [hashes.md](hashes.md),
[versions.md](versions.md),
[../wiring-step-4/stand-ins-and-silent-fields.md](../wiring-step-4/stand-ins-and-silent-fields.md)
(the same for the main package),
[../wiring-step-4/questions.md](../wiring-step-4/questions.md) (Q3: the
map `stand_ins`; Q4: the version `unknown` goes for dependencies in this
step; Q5: `NOASSERTION` is no stand-in), [../method.md](../method.md)
("Stand-ins").

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([questions.md](questions.md#names-are-singular))
makes them singular at each output change (the map `stand_ins` is
`stand_in`).

Counts are of the dependency packages of the runs, counted by a script
from the SBOMs: 774 in the corpus, 174 in the environment run, 48 in
scratch. An offline run fills a dependency's fields from the installed
copy of the same version, so the counts below that depend on it hold for
this environment only ([dependencies.md](dependencies.md), "How it was
measured").

## Stand-ins and tool-made values on dependency packages

| Value | Where written | Corpus | Env | Recorded today | After PR 5.2 |
| --- | --- | --- | --- | --- | --- |
| version `unknown` | `deps_installed.py`, `_resolve_version` (`return "unknown", None`); `_document_deployed.py`, `_deployed_version`; `deps_phantom.py` | 153 | 0 | nothing | no `software_packageVersion` (ruled, step 4 Q4); so no `stand_ins` mark either |
| package URL with no version (`pkg:pypi/<name>`) | `deps.py`, `_finish_dependency_enrichment`, `build_pypi_purl(name, None)` for `unknown` | 153 | 0 | nothing | the run-record default `package_url` (its rule is visible in the URL) |
| package URL | the same, and `deps_installed.py` again when an installed copy matches | 774 | 174 | nothing | the default `package_url` (name proposed) |
| primary purpose `library` | `deps.py`, `_document_deployed.py`, `deps_phantom.py` (a constant) | 774 | 174 | nothing | the default `primary_purpose` (name proposed) |
| copyright `NOASSERTION` | `deps.py` when no copyright was found; `deps_phantom.py` | 640 | 52 | nothing | as today: the format's own word, no mark (ruled, step 4 Q5); the field is step 7's |
| name of a bundled library (the file name's stem) | `extract/binary.py`, `find_phantom_dependencies` | 0 | 0 | the note `Phantom dependency bundled in distribution artifact` | a claim, `synthesized`, `file-name-stem` ([claims.md](claims.md), D10) |
| version `unknown` of a bundled library | `deps_phantom.py` | 0 (scratch 1) | | nothing | no version |
| the attribution sentence | `deps_originator.py`, `get_or_create_originator_agent` (offline; `--content-type-method extension`; a repository URL with fewer than two path segments; a host other than `github.com` or `gitlab.com`; a URL that is not `http` or `https`; a failed fetch) | 16 | 6 | a wrong note, "Fetched from AUTHORS" | a `synthesized` claim with no source ([claims.md](claims.md), D8) |
| `unknown` as the scope of a contributor group's agent key | `deps_originator.py` (`repo_url or package_name or "unknown"`) | | | | not a stand-in: part of an internal key ([method.md](../method.md), "Stand-ins", "looked at and not members") |

The literal `unknown` is written or read back for a dependency at these
places (read; the same literal PR 4.1 moves to one constant in
`core/stand_in_values.py`): `deps_installed.py` (`_resolve_version`,
twice in `_enrich_from_installed`), `deps.py` (`_enrich_from_pypi`,
`_finish_dependency_enrichment`), `deps_pypi.py`
(`_prefetch_pypi_release_infos`), `_document_deployed.py`
(`_deployed_name` for a missing name, `_deployed_version`),
`deps_phantom.py`. When the version goes, each read-back ("no version")
becomes a test for absence; the name `unknown` of
`_deployed_name` (pipdeptree with no `key`) cannot happen after
`_validated_node_list` (read) and is no stand-in in practice.

## Fields under a run-record default

| Field | Default | Dependency packages it covers (corpus, env) |
| --- | --- | --- |
| package URL | ruled; name and technique proposed | 774, 174; not a bundled library (none written) |
| primary purpose | ruled; name and technique proposed | 774, 174 |
| hash | none: the default names a file and a model only (O-13) | 0: every package hash gets an entry ([hashes.md](hashes.md)) |

## Values with no entry today

A property of a dependency package that has a value and no entry for it,
in the corpus run (the environment run in brackets).

| Property | With value | No entry | Where the value comes from | Covered by |
| --- | --- | --- | --- | --- |
| name | 774 (174) | 774 (174) | the requirement or lock string; pipdeptree | a claim per [claims.md](claims.md): D3 for a declared or lock-only package, D9 for an environment; a bundled library's by D10 |
| version | 621 not `unknown` (174) | 406 (174) | pin, lock, environment, pipdeptree ([versions.md](versions.md)) | a claim each |
| hash | 426 (0) | 426 | lock; index online; a bundled file | a claim each ([hashes.md](hashes.md)) |
| description | 167 (172) | 167 (172) | the installed copy's `Summary` | a claim, `installed metadata`, `originator`, `declared`, location `Summary` ("an entry in its area's step", the measured page) |
| home page | 111 (145) | 111 (145) | the installed copy's `Home-page` or `Project-URL` labels | the same; location the header or `Project-URL` |
| download location | 7 (11) | 7 (11) | `Download-URL` or the label `download` | the same |
| originators | 167 (170) | 0: the entry is `originatedBy` | the installed copy; online the PyPI JSON API | the claim of D7 under the field `author` (Q8, ruled 2026-12-09) |
| attribution text | 16 (6) | 0: a wrong note | a sentence or the AUTHORS file | D8, the field `attribution_text` (Q8, ruled 2026-12-09) |
| package URL | 774 (174) | 774 | composed | default |
| primary purpose | 774 (174) | 774 | a constant | default |
| copyright text | 134 not `NOASSERTION` (122) | 134 | the installed copy's licence files | step 7 |
| licence | | | | step 7 |

The other way round, entries with no property:

| Entry | Count | Why no property | After PR 5.2 |
| --- | --- | --- | --- |
| `declared_constraint` | 774 | SPDX 3.0.1 has no property for a requirement's version range or marker (run: of the public attributes of the bindings' `software_Package`, only `software_packageVersion` names a version; not checked against the specification text); the relationship holds the edge, its comment the extras | dropped by the rule on entries; a format-gap entry for the range |
| `dependencies` on a dependency package | 774 | its value is the relationship (R1), held by the SBOM | kept as the edge's claim; where it sits: on the dependency package (Q1, ruled A) |
| `dependencies` and `locked_dependencies` on the main package | 48 and 17 | the lists are held as relationships | kept ("said, not ruled" in step 4, Q8; read here as held) |
| `version` notes | 215 | a version is held | become version claims |

## What the `stand_ins` map holds for this step

Nothing. The version `unknown` of a dependency is the only stand-in this
step writes today, and it goes at PR 5.2 (Q4 of step 4: "step 5 does the
dependency packages"), so the value is absent and carries no mark. A
`NOASSERTION` is no stand-in. Between PR 5.1 and PR 5.2 the value is
still written; 5.1 does not add a mark (it changes no output).
