---
Created: 2026-09-29
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom known limitations: detail

See also: `../SKILL.md` ("Known limitations", which holds the rule for
each case: say so plainly, do not paper over it); AI models are on
`known-limitations-ai-models.md`.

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
  nothing more. `loom env` edges are plain `dependsOn`.
- Every `[project].authors` entry is `originatedBy` of the main package;
  maintainers are not. The authors never make the copyright text: it is the
  notice lines found in the project's own `LICENSE`/`COPYING` files, else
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
  <t@x.org>` is one author), with a `WARNING:`; a name and addresses are
  never paired by position (`Jane, Bob` plus two addresses is three
  authors). A bare wheel's
  `METADATA` loses the declared order and poetry-core writes only the
  first author; `embed-wheel --project-dir` and an sdist with
  `pyproject.toml` keep it.
- Detail: <https://bact.github.io/pitloom/dependency-sources/#extras-and-the-optional-edge>
  <https://bact.github.io/pitloom/metadata-provenance-authors/#how-authors-are-read>
  and <https://bact.github.io/pitloom/metadata-provenance-licences/#how-the-copyright-text-is-found>.

## AI model formats

Moved to `known-limitations-ai-models.md`: which formats Pitloom reads, the
stub model (an `ai_AIPackage` that was not read) and the stderr code that says
why, producer and parameter count, cut names, escaped characters and how to
read values back. Read it for any question about an AI model.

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

## Wheel SBOM contents and signing

A wheel SBOM (`loom wheel`, `generate <whl>`, `embed-wheel`, `wheel --embed`)
lists the payload only: nothing under the wheel's own `.dist-info`, `licenses/`
included. `embed-wheel` and `wheel --embed` refuse a wheel with `RECORD.jws` or
`RECORD.p7s` unless `--allow-signed-wheel` (deletes the signature files, one
`INFO:` each; re-sign afterwards). Pitloom cannot see signatures or hashes over
the wheel file itself (GPG `.asc`, Sigstore, PEP 740, lock-file hash); any embed
invalidates them, so embed first, then sign, attest, upload and hash.

### Signed wheels: what to tell the user

Use when `unzip -l <wheel>` shows `RECORD.jws` or `RECORD.p7s`, or `embed-wheel`
/ `wheel --embed` refused with a signature `ERROR:`.

1. **Plain explanation.** The wheel carries a signature over its file list
   (`RECORD`). Embedding adds the SBOM and rewrites that list, so the old
   signature would no longer verify. Pitloom stops rather than leave a broken
   signature or delete one silently.
2. **The choice.** `--allow-signed-wheel` deletes the signature file(s) (one
   `INFO:` each) and embeds. Afterwards the wheel is unsigned until the user
   re-signs it. Or skip embedding, or embed before the wheel is first signed.
3. **Order of operations.** Build, embed, then sign, attest (Sigstore, PEP 740),
   upload and record hashes (lock file, `pip --hash`): anything made over the
   whole `.whl` stops matching after an embed, and Pitloom cannot detect it.
4. **Context.** For wording matching the wheel's situation (publishing, an
   internal index, verifying someone else's wheel), fetch
   <https://bact.github.io/pitloom/wheel-sbom/#signed-wheels>
   with WebFetch or `curl` and relay the relevant part; fall back to 1-3.
5. **Never** add the flag on your own. Non-interactive: report the refusal, the
   explanation and the exact re-run command with the flag.

### Refused wheels and unknown identity

A wheel's name and version come from its own top-level `.dist-info` only.
`wheel`, `generate`, `wheel --embed`, `embed-wheel`, `verify-wheel` and
`validate-wheel` refuse a file that is not a ZIP, or a wheel with a member
they cannot read (damaged, encrypted, a name that is not UTF-8:
`wheel-unreadable`), two members of one name or a NUL in a name
(`wheel-invalid`): one `ERROR:`, exit 1, nothing written (in a batch the other
wheels run). It ends `; wheel refused` and the code, and reads (each command
puts its own name before `ARCHIVE=`)
`ERROR: loom wheel: ARCHIVE='demo-1.0-py3-none-any.whl' ENTRY='demo/a.py':
duplicate member name; wheel refused [wheel-invalid]`.
Every wheel line ends with a code: `references/messages-wheels.md` lists each
one, what it means and what to tell the user.

`verify-wheel`, `validate-wheel` and the two embeds also refuse a wheel with no
single own `.dist-info` (`dist-info-missing`, `dist-info-ambiguous`); the
embeds also refuse one whose own `.dist-info` has a member stored under a
non-conforming name (`./`, `\`: `wheel-unusable`). `wheel` and `generate`
refuse neither: with no single own `.dist-info`, or a `METADATA` that is
missing or over a cap, they only warn (`WARNING: ARCHIVE='<archive>': no
top-level .dist-info directory; identity unknown [dist-info-missing]`) and
write an SBOM (exit 0) that names the wheel `unknown`; an ID registry neither
looks up nor records that placeholder (one `INFO:` when a registry is
declared); its ids derive from the wheel's file name and payload, so a renamed
copy gets new ids. The embeds do the same (one registry `INFO:` per batch) for
a `METADATA` that is missing or over a cap. Where the file name names no top-level
`.dist-info` but one other exists, every one of these commands uses it and logs
`WARNING: ... the file name names no top-level .dist-info; using ...`
(`dist-info-conflict`): report that line, as the name and version then come
from a directory the file name does not name. It is not a model bound.

A member that does not install where its name says (a `\` separator, a `./`,
an absolute path, a `..` segment) is not a refusal: the SBOM lists it under its
install name (`; listed as '<install-name>'`), or leaves it out (`; not
listed`; on the `--allow-build` route `; not copied`), each with a `WARNING:`
(`archive-member-invalid`, `archive-member-unsafe`, `archive-member-conflict`).
Say which member and why, as the line does; never repack the archive for the
user.

## Licence detection unavailable

Prepare the database before the first run of a session that reads licences:
`licenseid update --source packaged` (without an install, `uvx --from
"licenseid>=0.10.0,<0.11" licenseid update --source packaged`). It uses the copy
in the `licenseid` wheel: no network. On a missing database it creates it
(`Update complete.`, then a `... STATUS=updated PATH=<path>` line); on a
current one it prints `Database is already at version <v>. Skipping update.`
(`STATUS=unchanged`) and changes nothing, so
run it again without checking first. It may print `WARNING: popularity.csv:
missing` (no ranking data offline): harmless, not a Pitloom line. A packaged
copy older than the database is refused (`older than the database`): the
database is kept and the preflight counts as failed. The database is per user,
`~/.local/share/licenseid/licenses.db` (on Windows
`%USERPROFILE%\.local\share\licenseid\licenses.db`), so any environment's
Pitloom reads it.

`WARNING: licenseid database not found: '<path>'; licence text detection
skipped; run 'licenseid update --source packaged' [license-db-missing]` (once
per run): the LicenseID SPDX database is not built, so the preflight was
skipped or failed. No `LICENSE` text is matched to an id, so the SBOM is
thinner; a declared value is still read (`Apache2` as `Apache-2.0`, from the
SPDX License List the `licenseid` wheel ships, 0.23.0 and later). Report the
line and the command. When the project declares a licence, the same line is
an `INFO:`: only the `LICENSE` file is not matched. A declared full licence
text (`license = {file = "LICENSE"}`) is a `WARNING:` even then: it stays as
written, not read as an id. A declared name with no `LICENSE` file (`New
BSD`) needs no database and gives neither line. An empty, invalid or
unreadable database is `WARNING: licenseid database cannot be used: <reason>;
licence text detection skipped [license-db-unusable]` whenever a lookup is
needed (a `LICENSE` file, a long text, or no declared licence); rebuild it with
`licenseid update --source packaged --force`.

`WARNING: licenseid database cannot be used: database: not found: no home
directory; pass --db; licence text detection skipped [license-db-unusable]`
(always a `WARNING:`, declared licence or not): the account has no home
directory (`HOME`, or `USERPROFILE` on Windows, is blank, or unset with no
account entry), so LicenseID cannot find its database, and `licenseid update`
fails the same way. `loom` has no `--db` option: tell the user to run it with
a home directory set. A declared licence is still read.

`WARNING: licenseid: <subject>: <condition>...` is a warning of LicenseID
itself, relayed once per run. `WARNING: licenseid: database: build v11 newer:
current v10`: a newer LicenseID built the database and this one can still
read it; detection runs. Report the line. A database an older LicenseID
built is refused instead (`build v7 outdated`, `[license-db-unusable]`):
the preflight command rebuilds it. `INFO: licenseid: input: variant not stated: GPL-2.0; using
GPL-2.0-only` is a guess LicenseID made while detecting a licence file's
text (a GPL, LGPL or AGPL text that states no `-only` or `-or-later`; a bare
deprecated id in a tag stays as written, no guess): report it with the licence
it concerns. LicenseID's `input: too few words for
text` (a licence file too short to match) is not shown: nothing to report.
A `LICENSE` file holding the texts of several licences (the project's, then
a bundled library's) gives no detected licence, silently, and no later licence
file is read: no single id is its licence. Not a failure.

If the preflight failed, generate anyway and report the line. Do not run a
network `licenseid update` or regenerate unasked: ask; non-interactive: report
only. A regenerate after fixing needs the same `-o`, `--config` and target.
With an ID registry, file, package and model ids are unchanged (keyed by path
or name), but the licence, relationship and annotation ids can change, and a
run updates the declared registry unless `--no-update-id-registry` is given (a
thin run stores a `SimpleLicensingText` entry that the later run replaces by a
`LicenseExpression` one).
Ask before regenerating over a registry the user pinned; non-interactive:
report only.

## A licence that looks like a broken expression

Text with an operator or parenthesis and a known id (`MIT OR`, `(MIT`, `MIT
OR Foo`) is kept as `SimpleLicensingText`, not dropped, with one stderr line
per value: `license-expression-malformed` when LicenseID cannot parse it (an
operator with no operand, a parenthesis without its match),
`license-expression-invalid` when an operand names no licence it knows, e.g.:

```text
WARNING: LICENSE='MIT OR': malformed SPDX license expression (parse failed: Unexpected 'OR'); recorded as licence text [license-expression-malformed]
WARNING: LICENSE='MIT OR Foo': not a valid SPDX license expression (operand not resolved: Foo); recorded as licence text [license-expression-invalid]
```

Fix the source value to get a `LicenseExpression`.

A single-line value LicenseID (`resolve`) reads as one licence (`Apache2`,
`MIT License`, `GPLv2+`, a `License ::` classifier's name), or as several
joined by `AND`, `OR` or `WITH` (`Apache2 OR MIT`), is recorded as that id
(`Apache-2.0`, `MIT`, `GPL-2.0-or-later`, `Apache-2.0 OR MIT`), with one
`INFO:` line per value (`license-expression-invalid/resolved`; a lone
classifier's name has no `FIELD=`, one of several `FIELD=classifiers`) and
the reading in the
licence element's provenance `comment`: `Normalized-From: <value as written>`,
`Method: licenseid_resolution`, `Resolution-1: <value> -> <id> (<steps>)`,
`Expansion-1: plus_to_or_later` for a `+` (`stated_qualifier` for a stated "or
later": `MIT or later` is `MIT+`), and `Tool: licenseid==<version>`. A change
of case or `+` alone (`mit`, `GPL-2.0+`) has no `Method` or `Resolution-1`
and no `INFO:` (`Normalized-From` and `Tool`, a `+` also `Expansion-1`). A
value LicenseID refuses stays text, with no `INFO:`: a stray mark
(`-MIT`, `MIT -`, `MIT...`), a list number (`1. MIT`), a comment word
(`REM MIT`) or a plus after a space (`GPLv3 +`). Report the line; the result
is the resolver's reading, not the author's words:

```text
INFO: FIELD=project.license LICENSE='Apache2': read as Apache-2.0 (separator, version_spelling) [license-expression-invalid/resolved]
INFO: LICENSE='MIT License': read as MIT (listed_name) [license-expression-invalid/resolved]
INFO: LICENSE='https://opensource.org/licenses/MIT': read as MIT (license_url) [license-expression-invalid/resolved]
```

LicenseID is the only reader of a declared value, so every rewrite names
it (`Tool: licenseid==<version>`), a change of case too. A deprecated id the
author re-spelt (`GPLv3`, `LGPL v3`) is read as that id (`GPL-3.0`), never
as `-only` or `-or-later`; a bare one (`GPL-2.0`) stays as written. Both get
`Deprecated-License-Id: <id> (<id>-only or <id>-or-later)`. A licence's prose
name (`BSD 3-Clause License`) and a classifier's name (`GNU General Public
License v3 (GPLv3)`) are read as their id too, and so is a licence URL:
`https://opensource.org/licenses/MIT` as `MIT`,
`https://www.apache.org/licenses/LICENSE-2.0` as `Apache-2.0`, the page of a
deprecated id (`https://www.gnu.org/licenses/gpl-3.0.html`) as `GPL-3.0` with
a `Deprecated-License-Id` note. A control or format character at either end of
a value is dropped; the provenance keeps the original, escaped. Licences
joined by `;` (`MIT; Apache-2.0`) name no operator: they stay text, warned
only in a field that holds an SPDX expression only (`operator not stated: ;`).

A field that holds an SPDX expression only (`project.license` string,
`License-Expression`, PyPI `license_expression`, `SPDX-License-Identifier`,
GGUF `general.license`) whose value is not one and LicenseID reads as none
(`Acme-Terms`, `MIT OR Foo`, `BSD`) is kept as text, with one line
per value naming the field:

```text
WARNING: FIELD=project.license LICENSE='Acme-Terms': not read as an SPDX license expression (not found: Acme-Terms); recorded as licence text [license-expression-invalid]
```

Report the line and suggest the listed id (`Apache-2.0`); do not rewrite the
value in the SBOM.
