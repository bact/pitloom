---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 4: the output change, one real example per kind

See also: [pull-requests.md](pull-requests.md) ("PR 4.2: the output
change", the examples drawn by hand before the build),
[project-metadata-sweep.md](../../../implementation/project-metadata-sweep.md)
(the sweep that made these runs).

Every "before" and "after" below is cut from a real run of the
project-metadata sweep (2026-12-09): base `main` at `4b589ae3`, head the
PR 4.2 tree, `--offline`, `SOURCE_DATE_EPOCH=1767225600`,
`format = "annotation"`, `detail = "full"`, the inputs copied out of the
checkout. Statements are shown as canonical JSON, cut to the keys of the
change (`asserter` and `basis` left out of most records).

## Claim form, a manifest key (`projects/installed-metadata-conflict`)

```text
before  "legacy": {"name": {"location": "project.name", "source": "pyproject.toml"}, ...}
after   "field": {"name": {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": "project.name", "source": "pyproject.toml"}, ...}
```

## Computed by a backend (`projects/sampleproject-flit`)

```text
before  "version": {"method": "flit_dynamic_metadata", "source": "pyproject.toml"}
after   "version": {"kind": "package-file", "location": "__version__", "method": "parsed", "source": "src/sampleproject_flit/__init__.py", "technique": "module-attribute", "tool": "flit-core 4.2.0"}
before  "description": {"method": "flit_dynamic_metadata", "source": "pyproject.toml"}
after   "description": {"kind": "package-file", "method": "parsed", "source": "src/sampleproject_flit/__init__.py", "technique": "module-docstring", "tool": "flit-core 4.2.0"}
```

## A table per part, a field renamed (`real-world-extras/poetry/cachy-0.3.0`)

```text
before  "urls": {"location": "tool.poetry.homepage/repository/documentation", "source": "pyproject.toml"}
after   "project_url.Homepage": {"kind": "manifest", "location": "tool.poetry.homepage", "source": "pyproject.toml"}
before  "authors": {"location": "tool.poetry.authors", "source": "pyproject.toml"}
after   "author": {"kind": "manifest", "location": "tool.poetry.authors", "source": "pyproject.toml"}
```

## Several keys of one file, and two files (scratch `p9-both-files`)

```text
before  "authors": {"location": "setup(author=...), metadata.author/author_email", "source": "setup.py, setup.cfg"}
after   "author": [{"kind": "manifest", "location": "author", "method": "parsed", "source": "setup.py", "technique": "call-keyword"},
                   {"kind": "manifest", "location": "metadata.author_email", "source": "setup.cfg"}]
```

A wheel's authors from both headers (scratch `handwheel-1.0.0`):
`"author": {"container": "handwheel-1.0.0-py3-none-any.whl", "kind":
"core-metadata", "location": ["Author", "Author-email"], "source":
"METADATA"}`; the comment writes `Location: Author, Author-email`.

## Entries that did not exist (scratch `handwheel-1.0.0`)

The wheel's `description` (`Location: Summary`) and
`project_url.Homepage` (`Home-page`) and `project_url.Source`
(`Project-URL`) are new; before, the wheel wrote no entry for them.

## Stand-ins (`loom env`; scratch `nometa-1.0.0`)

```text
before  "legacy": {"name": {"method": "synthetic environment root", "source": "Pitloom generator"}, "version": {...the same}, "dependencies": {...}}
after   "legacy": {"dependencies": {...}}, "stand_in": {"description": "stand-in-root", "name": "stand-in-root", "version": "stand-in-root"}
before  (a wheel with no METADATA) no fields statement on the package
after   {"kind": "fields", "schema": ".../fields/2", "stand_in": {"name": "stand-in-name"}}
```

## The version `unknown` gone (scratch `no-version`)

```text
before  "software_packageVersion": "unknown"
after   no software_packageVersion; the document id unchanged
```

## Dropped by ruling, with the conflict record (`projects/installed-metadata-conflict`)

```text
before  "legacy": {..., "requires_python": {"location": "project.requires-python", "source": "pyproject.toml"}, ...}
        {"field": "requires_python", "kind": "conflict", "candidates": [... ">=3.10" ..., ... ">=3.9" ...]}
after   neither; no WARNING: [metadata-conflict] line for it
```

## A conflict record's source (the same input)

```text
before  {"source": "Source: sampleproject_installed_conflict.egg-info | File: PKG-INFO", "value": "1.0.1"}
after   {"source": "Source: PKG-INFO | Kind: core-metadata | Location: Version | Container: sampleproject_installed_conflict.egg-info | Asserter: originator | Basis: declared", "value": "1.0.1"}
```

## A version the manifest fills (a test's sdist, not in the corpus)

`PKG-INFO` holds `Name: q6demo` only; the archived `pyproject.toml` states
`version = "2.0"` (pinned by
`tests/extract/project/test_project_claims_backends.py`,
`test_a_version_the_manifest_fills_changes_the_ids`; the "before" run on
`main` 4b589ae3, the library call with `offline=True`):

```text
before  software_packageVersion "unknown", no software_packageUrl
        document https://spdx.org/spdxdocs/q6demo-5a864241-c866-5428-b1a4-de3bfb014c7d
after   software_packageVersion "2.0", software_packageUrl "pkg:pypi/q6demo@2.0"
        document https://spdx.org/spdxdocs/q6demo-942702d3-7377-588d-b083-0b250352dc99
```

Every `spdxId` of the SBOM is under the document's id, so every one
changes.
