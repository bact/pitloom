---
Created: 2026-12-29
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Dependency sources, messages

See also: [Dependency sources and precedence](dependency-sources.md) for the
lock formats and how one is chosen.

## What Pitloom says about a lock file or a requirement

A lock file entry or a requirement Pitloom cannot use is said on stderr, in
a line that ends with its `[code]`; the SBOM is still written. The clause
after the last `;` says what Pitloom did: `skipped` leaves the pin or
requirement out; `pin kept` keeps the pin but does not follow what the line
names; an `extra-gate-*` line records the requirement, as required or as
optional. Each code, its causes and what to do about it are on
[Lock files](message-codes-lock-files.md) and
[Dependencies](message-codes-dependencies.md). One line of each, with a value
in place of each `<name>`:

| Code | A line of it |
| :--- | :--- |
| `lock-entry-conflict` | `WARNING: FILE=<file> PACKAGE=<package>: pinned to several versions; skipped, dropped <dropped> [lock-entry-conflict]` |
| `lock-entry-malformed` | `WARNING: FILE=<file> PACKAGE=<package>: referenced but not in the lock's package table; skipped [lock-entry-malformed]` |
| `lock-entry-unsupported` | `WARNING: FILE=<file> PACKAGE=<package>: source is '<source-kind>', not a registry version; skipped [lock-entry-unsupported]` |
| `lock-file-conflict` | `WARNING: two lock files hold resolved dependencies; kept <kept>, dropped <dropped> [lock-file-conflict]` |
| `lock-file-malformed` | `WARNING: FILE=<file>: does not parse: <failure>; no pins read from it [lock-file-malformed]` |
| `lock-file-unusable` | `WARNING: FILE=<file>: no entry for the project (no editable or virtual source); no pins read from it [lock-file-unusable]` |
| `lock-file-wrong-format` | `WARNING: FILE=<file>: <lock-key> <lock-value> is a major version Pitloom does not read (it reads <number>); no pins read from it [lock-file-wrong-format]` |
| `requirement-invalid` | `WARNING: dependency <dependency> (<declared-in>): optional and in no extra; skipped [requirement-invalid]` |
| `requirement-unusable` | `WARNING: dependency <dependency> (<declared-in>): a local <source-kind> source, not portable; skipped [requirement-unusable]` |
| `extra-gate-unusable` | `WARNING: PACKAGE=<package>: the extra marker of <dependency> cannot be isolated; recorded as required [extra-gate-unusable]` |
| `extra-gate-ambiguous` | `WARNING: dependency <dependency>: needs extras <extra> together; recorded as optional for any of them [extra-gate-ambiguous]` |
| `dependency-name-ambiguous` | `INFO: PACKAGE=<package>: a direct reference; not looked up on PyPI [dependency-name-ambiguous]` |

## What Pitloom says about the project metadata it reads

Project metadata that Pitloom cannot read, or reads two ways, is said on
stderr in a line that ends with its `[code]`. A `WARNING:` line means the
SBOM is still written, with what Pitloom could read; the clause after the
last `;` says what it did (`ignored`, `skipped`, `kept` and `dropped`
name the value it used). An `ERROR:` line means no SBOM. Each code, its
causes and what to do about it are on
[Project metadata](message-codes-metadata.md),
[Dynamic project fields](message-codes-dynamic-fields.md) and
[Dependencies](message-codes-dependencies.md). One line of each, with a
value in place of each `<name>`:

| Code | A line of it |
| :--- | :--- |
| `metadata-invalid` | `WARNING: FILE=<file>: [project] has no name; read setup.cfg and setup.py instead [metadata-invalid]` |
| `metadata-malformed` | `WARNING: FILE=<file>: not valid Python; <failure> [metadata-malformed]` |
| `project-name-missing` | `ERROR: FILE=<file>: neither [tool.poetry] nor [project] has a project name [project-name-missing]` |
| `metadata-conflict` | `WARNING: DIR=<dir>: <field>: setup.py and setup.cfg disagree; kept setup.py's <kept>, dropped setup.cfg's <dropped> [metadata-conflict]` |
| `metadata-no-effect` | `WARNING: FILE=<file>: [tool.poetry] <entries> not read: build-backend <backend> does not read them; ignored [metadata-no-effect]` |
| `dynamic-field-needs-build` | `WARNING: FILE=<file>: dynamic <metadata_fields> not resolved without PKG-INFO; skipped [dynamic-field-needs-build]` |
| `dynamic-field-unusable` | `WARNING: FILE=<file>: PDM dynamic version not resolved; <failure> [dynamic-field-unusable]` |
| `installed-metadata-unusable` | `WARNING: DIR=<dir>: <entry> declares name <name>, not the project's; ignored [installed-metadata-unusable]` |
| `installed-metadata-ambiguous` | `WARNING: DIR=<dir>: several installed-metadata candidates (<files>); used <entry> [installed-metadata-ambiguous]` |
| `dependency-pin-conflict` | `WARNING: PACKAGE=<package>: lock and declared exact pin disagree; kept the declared <kept>, dropped the locked <dropped> [dependency-pin-conflict]` |
