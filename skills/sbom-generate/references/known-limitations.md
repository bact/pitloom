---
Created: 2026-09-29
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom known limitations: general

See also: `../SKILL.md` ("Known limitations", which holds the rule for
each case: say so plainly, do not paper over it). The other cases, by topic:
[known-limitations-ai-models.md](known-limitations-ai-models.md) (model
formats, stub models, caps and Hub models),
[known-limitations-wheels.md](known-limitations-wheels.md) (wheel SBOM
contents, signed and refused wheels) and
[known-limitations-licences.md](known-limitations-licences.md) (the licence
database, a licence that looks like a broken expression).

Pitloom's dependency/supplier/licence extraction is Python-packaging-native:
it reads `pyproject.toml`/`setup.cfg`/`setup.py`, installed
`importlib.metadata`, and the PyPI JSON API. Outside that world, coverage
drops.

## No Python packaging markers

Typical files: `package.json`, `Cargo.toml`, `go.mod`, `pom.xml`/
`build.gradle`, `Gemfile`, `composer.json`, a `.csproj`/`.sln`. The
refusing `ERROR:` names `pyproject.toml`, `setup.cfg` and `setup.py`.

## Mixed-ecosystem repos

The SBOM inventories `[project.dependencies]`, the project's extras and what
is importable; every non-Python dependency leaves no element, no error and no
placeholder. Look for non-Python ecosystem files beside `pyproject.toml`.

## Non-PyPI dependencies

`git+https://...`, a local path requirement or a private-index-only
package: unless it is installed locally (its installed metadata is read),
supplier/licence/hash enrichment has nothing to look up, so the copyright
lands on `NOASSERTION`, supplier and hash stay empty, and the package gets
no licence relationship -- Pitloom never asserts a licence it was not told
(a source that itself says `UNKNOWN`/`NOASSERTION` gives the
`NoAssertionLicense` individual).

## Extras, edge kinds and authors

- **Extras** (`[project.optional-dependencies]`, Poetry extras, setuptools
  `extras_require`, `[tool.setuptools.dynamic]` or `setup.cfg` `file:`
  requirements files) are
  listed on every route except `loom env`. PEP 735 dependency-groups,
  Poetry `group.*` and PDM `dev-dependencies` are not (a wheel has no
  equivalent).
- A required or locked dependency is `dependsOn` with lifecycle scope
  `runtime`; one only under extras is `hasOptionalDependency`, **no** scope,
  comment `extras: a, b`, even when a lock resolved it. Never read a
  lifecycle from an extra's name (`dev`, `test`): say it is optional,
  nothing more. `loom env` edges are `dependsOn` with no scope. All are of
  type `LifecycleScopedRelationship`: search for that, not `Relationship`.
- A bundled native library is `dependsOn` only in a vendoring directory
  (`<package>.libs/`, `.dylibs/`); one told by its suffix alone may be the
  project's own, so the project `contains` it.
- Every `[project].authors` entry is `originatedBy` of the main package;
  maintainers are not. The authors never make the copyright text: it is the
  notice lines found in the project's own `LICENSE*`/`COPYING*` files, else
  `NOASSERTION`. A name field (`Author`, `setup.cfg`/`setup.py` `author`)
  is one author: `Jane, Bob` or `Ann and Bob` there is one author
  (backends write a name-only author so; a free-text list of names is one
  author too: for the project's own, holding `,`, `;` or `and`, one `INFO:
  AUTHOR=...: read as one author; it may list several [author-ambiguous]`).
  It is cut only
  next to an address (after a closed `<address>` or a bare address, before
  a bare address, between two `<address>` entries), with a `WARNING:`:
  `Ann <a@x.org>; Bob <b@x.org>` and `Ann <a@x.org> and Bob <b@x.org>` are
  two authors, `Doe, Jane <j@x.org>` one. An address field (`Author-email`,
  `author_email`) is split on `,` and `;`, never `and` (`Ann and Bob
  <t@x.org>` is one author), with a `WARNING:` where a cut follows a name
  (none between two addresses); a name and addresses are
  never paired by position (`Jane, Bob` plus two addresses is three
  authors). A bare wheel's
  `METADATA` loses the declared order and poetry-core writes only the
  first author; `embed-wheel --project-dir` and an sdist with
  `pyproject.toml` keep it.
- Detail: <https://bact.github.io/pitloom/dependency-sources/#extras-and-the-optional-edge>
  <https://bact.github.io/pitloom/metadata-provenance-authors/#how-authors-are-read>
  and <https://bact.github.io/pitloom/metadata-provenance-licences/#how-the-copyright-text-is-found>.

## Unsupported build backend

Hatchling, setuptools, Poetry, PDM-backend and Flit-core get accurate
file-level discovery (files, hashes, Merkle root) by default; no
`build-backend` declared means setuptools (PEP 517). Any other
backend (`uv_build`, or one still without its own toolchain, e.g.
`maturin`/`scikit-build-core`/`meson-python`) falls back to a
Hatchling-based heuristic. Project-level metadata (name, version,
dependencies, licence, authors) is read independently and unaffected
either way. Full detail: [docs/cli.md's Generate an SBOM
section](https://bact.github.io/pitloom/cli/#generate-an-sbom).
