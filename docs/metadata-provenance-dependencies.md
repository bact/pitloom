---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: dependencies and lock files

See also: [Metadata provenance](metadata-provenance.md) (the statement, the
comment lines and the `detail` levels),
[Project metadata](metadata-provenance-project.md),
[Source outcomes](metadata-provenance-source-outcomes.md),
[Dependency sources and precedence](dependency-sources.md).

> **Note:** The schema is in beta and can change without notice between
> releases.

The provenance of a project's dependency list, of its lock or pin file and
of each dependency package is recorded in the claim form: a claim record
under `field` in the [`fields/2` statement](metadata-provenance.md#provenance-examples),
and a claim string on the `Metadata provenance/2:` comment line when the
`minimal` detail keeps it. A dependency's licence and copyright, a version
read from the environment, a dependency's attribution sentence and the
packages of `loom env` keep today's form under `legacy` until their own
change.

## Fields

On the main package:

| Field | What it says |
| --- | --- |
| `dependencies` | where the declared dependency list is stated: one claim per file, its keys a location (`project.dependencies`, `project.optional-dependencies`) |
| `locked_dependency` | the lock or pin file the locked versions come from: kind `lock-file` (`pylock.toml`, `uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock`) or `pin-file` (`requirements.txt`); `Note: supersedes poetry.lock` when a higher-priority lock replaced it |

On each dependency package:

| Field | What it says |
| --- | --- |
| `dependencies` | how the package came to be listed: the main package's claim of its declared list, or, for a package only the lock lists, the lock's claim with `Package: <name>` |
| `version` | where `software_packageVersion` came from (below) |
| `author` | the installed metadata (`installed metadata`, kind `environment`) or the PyPI JSON API (kind `registry`) that named the authors, `Package: <name>`; `Method: parsed`, `Technique: list-split` when the fields name several people |
| `attribution_text` | the note of a sentence Pitloom composed (today's form) |

The version claim follows the way the version was chosen
([Dependency sources and precedence](dependency-sources.md)):

| Way | Claim |
| --- | --- |
| an exact pin of the requirement (`six==1.0.0`) | the declared list's claim, `Method: parsed` |
| the lock's version | the lock's claim, `Location: version` (a pin file names no key), `Package: <name>` |
| the environment Pitloom runs in | today's note, `Version resolved: Build-time environment (importlib.metadata)` |
| none | no entry, and no `software_packageVersion` (an earlier release wrote `unknown`) |

`Rule: explicit-pin` is on the version claim when it stood over a value it
disagreed with: an exact pin over the lock's version, or the lock's version
over a declared range it does not meet. The `dependency_version` conflict
record names both, as before.

The declared requirement text (`requests>=2.0; extra == "dev"`) gets no
entry: no element of the SBOM holds it, and an entry is about a value the
SBOM holds. An extra still gives the relationship `hasOptionalDependency`
with its `extras:` comment. A credential in a direct reference's URL is no
longer written into the SBOM, so it is not reported either.

## A lock entry that cannot be used

A lock entry with no registry pin to record (a directory, path, VCS or URL
source, a version per marker, a `Pipfile.lock` version that is no exact pin)
is skipped with its `WARNING:` (`lock-entry-unusable`), and the lock source
records it on the main package: one `partial` [source
outcome](metadata-provenance-source-outcomes.md) per package, reason
`entry-unusable`, the package in `Note`. A `requirements.txt` with such a line
is not read at all, so it records none. A package pinned at several versions
in one lock is not this outcome.

## Examples

From the offline run of `real-world-locks/uv/flask-3.1.3` (`uv.lock`),
`detail = "full"`, the main package:

```json
"dependencies": {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": ["project.dependencies", "project.optional-dependencies"], "source": "pyproject.toml"},
"locked_dependency": {"asserter": "originator", "basis": "declared", "kind": "lock-file", "source": "uv.lock"}
"source_outcome": ["Source: uv.lock | Kind: lock-file | Outcome: partial | Reason: entry-unusable | Note: click"]
```

Its dependency `jinja2`, declared `jinja2>=3.1.2`, its version from the
lock, and its authors from the installed metadata:

```json
"dependencies": {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": ["project.dependencies", "project.optional-dependencies"], "source": "pyproject.toml"},
"version": {"asserter": "originator", "basis": "declared", "kind": "lock-file", "location": "version", "package": "jinja2", "source": "uv.lock"}
"author": {"asserter": "originator", "basis": "declared", "kind": "environment", "package": "jinja2", "source": "installed metadata"}
```
