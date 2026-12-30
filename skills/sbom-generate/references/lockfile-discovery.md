---
Created: 2026-09-29
Last-Modified: 2026-11-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Automatic lock file discovery and resolved dependencies

Companion to `../SKILL.md`. When generating an SBOM for a project directory
(`loom project .` or `loom generate .`), Pitloom inspects the project root
for lock files to discover exact, pinned dependency versions and transitive
dependencies.

Supported lock formats, in priority order:

1. `pylock.toml` (PEP 751 standard lock file)
2. `uv.lock` (uv workspace/resolver)
3. `poetry.lock` (Poetry resolver)
4. `pdm.lock` (PDM resolver)
5. `Pipfile.lock` (Pipenv resolver)
6. `requirements.txt` (strictly fully-pinned requirement file)

When a lock file is present:

- Direct dependencies declared with version ranges (e.g. `requests>=2.0`)
  resolve to their exact locked version rather than falling back to host
  environment introspection. One the lock holds at several versions (one per
  environment marker) has the installed version only if that is a locked one, else
  none (`dependency-pin-conflict/not-locked`).
- Transitive dependencies from the lock file are emitted as SPDX 3
  `software_Package` elements connected via `dependsOn` relationships with
  lifecycle scope `runtime`.
- `uv.lock`, `poetry.lock` and `pdm.lock` also pin the requirements the
  project's own extras list directly, not their transitive closure
  (`pdm.lock` only for static `[project.optional-dependencies]` keys); the
  others pin no extras. A pinned extra-only requirement stays
  `hasOptionalDependency`.
- SHA-256 package hashes are extracted directly from supported lock files
  for `verifiedUsing` integrity validation, preserved in offline builds and
  prioritised over PyPI lookups. A `--hash` in `requirements.txt` is not
  recorded; its pin is.
- Relationship completeness is conservatively left unset (`None`) to
  avoid overstating completeness for partial closures (e.g. omitted
  VCS/path dependencies or marker-ambiguous variants).

To opt out and fall back to direct dependencies plus environment
introspection only, pass `--no-use-lockfile` (on `project`/`generate`, or on
`enrich` together with `--project-dir`; it has no effect on `enrich`
without `--project-dir`, since no project metadata is read in that case) or
set `[tool.pitloom] use-lockfile = false` in `pyproject.toml`. On by
default; an explicit CLI flag always wins over the config value.

A lock file or entry Pitloom cannot use, or a requirement it skips, is said
on stderr as a coded line (`WARNING:`, or `INFO:` for a direct reference).
Most drop the pin; a line saying `pin kept` or an extra's gate keeps it. Read the line's `[code]` in
[messages-lock-files.md](messages-lock-files.md) (a lock file or an entry in
it) or [messages-dependencies.md](messages-dependencies.md) (a requirement,
an extra's entry, a direct reference) for the cause and what to tell the
user; do not edit or regenerate the lock for them without asking.
