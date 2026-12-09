---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: the output change, before and after

See also: [pull-requests.md](pull-requests.md) (PR 5.2, what it holds and
what waits), [../../../implementation/dependencies-sweep.md](../../../implementation/dependencies-sweep.md)
(the sweep these come from), [claims.md](claims.md).

Real entries, one per source, from the sweep run of 2026-12-09 (base
`origin/main` a4b5c845 against the tree of the change), `annotation-full`,
the `fields/2` entries of one package (`field` and `legacy` maps merged;
licence and copyright entries, step 7's, left out). "Before" is `main`,
"after" the change.

**A manifest requirement** (`real-world-locks/uv/flask-3.1.3`, `click`,
declared `click>=8.1.3`, its version from the environment):

```text
before  declared_constraint: {"note": "click>=8.1.3"}
        dependencies: {"location": "project.dependencies, project.optional-dependencies", "source": "pyproject.toml"}
        originatedBy: {"package": "click", "source": "installed metadata"}
        version: {"note": "Version resolved: Build-time environment (importlib.metadata)"}
after   author: {"asserter": "originator", "basis": "declared", "kind": "environment", "package": "click", "source": "installed metadata"}
        dependency: {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": ["project.dependencies", "project.optional-dependencies"], "source": "pyproject.toml"}
        version: {"asserter": "sbom-tool", "basis": "measured", "kind": "environment", "method": "derived", "package": "click", "source": "installed metadata", "technique": "environment-inspection"}
```

**`uv.lock`** (`flask-3.1.3`): the main package and the dependency
`jinja2`, declared `jinja2>=3.1.2`:

```text
before  locked_dependencies: {"method": "resolved_lockfile", "source": "uv.lock"}
after   locked_dependency: {"asserter": "originator", "basis": "declared", "kind": "lock-file", "source": "uv.lock"}
        source_outcome: ["Source: uv.lock | Kind: lock-file | Outcome: partial | Reason: entry-unusable | Note: click"]
before  version: {"note": "Version resolved: Project lock file"}
after   version: {"asserter": "originator", "basis": "declared", "kind": "lock-file", "location": "version", "package": "jinja2", "source": "uv.lock"}
```

**`poetry.lock`** (`real-world-locks/poetry/cleo-2.1.0`, main package):

```text
before  locked_dependencies: {"method": "resolved_lockfile", "source": "poetry.lock"}
after   locked_dependency: {"asserter": "originator", "basis": "declared", "kind": "lock-file", "source": "poetry.lock"}
```

**`pdm.lock`** (`real-world-locks/pdm/unearth-0.18.3`, main package):

```text
before  dependencies: {"location": "project.dependencies, project.optional-dependencies", "source": "pyproject.toml"}
        locked_dependencies: {"method": "resolved_lockfile", "source": "pdm.lock"}
after   dependency: {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": ["project.dependencies", "project.optional-dependencies"], "source": "pyproject.toml"}
        locked_dependency: {"asserter": "originator", "basis": "declared", "kind": "lock-file", "source": "pdm.lock"}
```

**`Pipfile.lock`** (`real-world-locks/pipfile/responder-2.0.0`, main
package; the lock lists the project itself by path):

```text
before  dependencies: {"location": "setup(extras_require=...)", "source": "setup.py"}
        locked_dependencies: {"method": "resolved_lockfile", "source": "Pipfile.lock"}
after   dependency: {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": "extras_require", "method": "parsed", "source": "setup.py", "technique": "call-keyword"}
        locked_dependency: {"asserter": "originator", "basis": "declared", "kind": "lock-file", "source": "Pipfile.lock"}
        source_outcome: ["Source: Pipfile.lock | Kind: lock-file | Outcome: partial | Reason: entry-unusable | Note: responder"]
```

**`pylock.toml` replacing `poetry.lock`** (scratch `s2`, the lock-only
package `colorama`):

```text
before  declared_constraint: {"note": "colorama==0.4.6"}
        dependencies: {"method": "resolved_lockfile", "note": "supersedes poetry.lock", "source": "pylock.toml"}
        originatedBy: {"package": "colorama", "source": "installed metadata"}
after   author: {"asserter": "originator", "basis": "declared", "kind": "environment", "package": "colorama", "source": "installed metadata"}
        dependency: {"asserter": "originator", "basis": "declared", "kind": "lock-file", "note": "supersedes poetry.lock", "package": "colorama", "source": "pylock.toml"}
        version: {"asserter": "originator", "basis": "declared", "kind": "lock-file", "location": "version", "package": "colorama", "source": "pylock.toml"}
```

**A pin file** (scratch `s1`, `requirements.txt`): `idna` declared
`idna>=99`, pinned `3.10`; `six` declared `six==1.0.0`, pinned `1.16.0`;
`urllib3` only pinned:

```text
before  idna     version: {"note": "Version resolved: Project lock file"}
after   idna     version: {"asserter": "originator", "basis": "declared", "kind": "pin-file", "package": "idna", "rule": "explicit-pin", "source": "requirements.txt"}
before  six      (no version entry)
after   six      version: {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": "project.dependencies", "method": "parsed", "rule": "explicit-pin", "source": "pyproject.toml"}
before  urllib3  dependencies: {"method": "pinned_requirements", "source": "requirements.txt"}
after   urllib3  dependency: {"asserter": "originator", "basis": "declared", "kind": "pin-file", "package": "urllib3", "source": "requirements.txt"}
                 version: {"asserter": "originator", "basis": "declared", "kind": "pin-file", "package": "urllib3", "source": "requirements.txt"}
```

**An environment** (`loom env`, `pipdeptree`):

```text
before  originatedBy: {"method": "parsed_author_list", "package": "pipdeptree", "source": "deployed package metadata"}
        package: {"source": "pipdeptree (deployed environment)"}
after   author: {"asserter": "originator", "basis": "declared", "kind": "environment", "method": "parsed", "package": "pipdeptree", "source": "deployed package metadata", "technique": "list-split"}
        name: {"asserter": "originator", "basis": "declared", "kind": "environment", "package": "pipdeptree", "source": "pipdeptree", "tool": "pipdeptree 4.2.5"}
        version: {"asserter": "sbom-tool", "basis": "measured", "kind": "environment", "method": "derived", "package": "pipdeptree", "source": "pipdeptree", "technique": "environment-inspection", "tool": "pipdeptree 4.2.5"}
        dependency: {"asserter": "sbom-tool", "basis": "detected", "kind": "environment", "method": "matched", "package": "pipdeptree", "source": "pipdeptree", "technique": "installed-requirement-match", "tool": "pipdeptree 4.2.5"}   (R-b)
```

A package no other requires (`dependency` under the root, R-b), and the
root's `dependency` (`dependencies` before), are Pitloom's own finding:

```text
before  dependencies: {"source": "pipdeptree"}   (the root)
after   dependency: {"asserter": "sbom-tool", "basis": "measured", "kind": "environment", "method": "derived", "source": "pipdeptree", "tool": "pipdeptree 4.2.5"}
```

A name whose PEP 503 form differs from the distribution's own (`PyYAML`)
adds `"change": ["form"]` to its `name` claim.

**Archive metadata**: an sdist (`real-world-projects/flit/flit-4.0.2`,
`requests`) and a wheel (scratch `s4demo`, `six`, `Requires-Dist:
six==1.16.0`):

```text
before  requests  dependencies: {"file": "flit-4.0.2.tar.gz", "source": "sdist PKG-INFO"}
after   requests  dependency: {"asserter": "originator", "basis": "declared", "container": "flit-4.0.2.tar.gz", "kind": "core-metadata", "location": "Requires-Dist", "source": "PKG-INFO"}
before  six       dependencies: {"file": "s4demo-1.0.0-py3-none-any.whl", "source": "wheel METADATA"}
                  declared_constraint: {"note": "six==1.16.0"}
after   six       dependency: {"asserter": "originator", "basis": "declared", "container": "s4demo-1.0.0-py3-none-any.whl", "kind": "core-metadata", "location": "Requires-Dist", "source": "METADATA"}
                  version: {"asserter": "originator", "basis": "declared", "container": "s4demo-1.0.0-py3-none-any.whl", "kind": "core-metadata", "location": "Requires-Dist", "method": "parsed", "source": "METADATA"}
```

**A bundled library** in a vendoring tool's directory (scratch `s4demo`,
`libfoo-1a2b3c`); version `unknown` before, none after:

```text
before  package: {"note": "Phantom dependency bundled in distribution artifact"}
after   name: {"asserter": "sbom-tool", "basis": "inferred", "kind": "artifact-name", "method": "synthesized", "source": "s4demo.libs/libfoo-1a2b3c.so", "technique": "file-name-stem"}
        primary_purpose: {"asserter": "sbom-tool", "basis": "inferred", "kind": "artifact-name", "method": "synthesized", "source": "s4demo.libs/libfoo-1a2b3c.so", "technique": "library-file-suffix"}   (R-a)
        dependency: {"asserter": "sbom-tool", "basis": "inferred", "kind": "artifact-name", "method": "synthesized", "source": "s4demo.libs/libfoo-1a2b3c.so", "technique": "bundled-library"}
```

One found by its suffix alone (scratch `s5demo`, `s5demo/libbar.so`) gets
the `name` and `primary_purpose` claims, no `dependency` claim; its
`package` note goes (R-a, ruled 2026-12-09, "A: primary_purpose").
