---
Created: 2026-12-03
Last-Modified: 2026-12-31
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom known limitations: licences

See also: [known-limitations.md](known-limitations.md) (the general
cases and the index of these pages) and `../SKILL.md` ("Known limitations",
which holds the rule for each case: say so plainly, do not paper over it).

## Licence detection unavailable

Prepare the database before the first run of a session that reads licences:
`licenseid update --source packaged` (without an install, `uvx --from
"licenseid>=0.11.4,<0.12" licenseid update --source packaged`). It uses the copy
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
per run and level): the LicenseID SPDX database is not built, so the preflight
was skipped or failed. No `LICENSE` text is matched to an id, so the SBOM is
thinner; a declared value is still read (`Apache2` as `Apache-2.0`, from the
SPDX License List the `licenseid` wheel ships, 0.23.0 and later). Report the
line and the command. When the project declares a licence, the same line is
an `INFO:`: only the `LICENSE` file is not matched. A declared full licence
text (`license = {file = "LICENSE"}`) is a `WARNING:` even then (the `INFO:` can
follow it): it stays as
written, not read as an id. A declared name with no `LICENSE` file (`New
BSD`) needs no database and gives neither line. An empty, invalid or
unreadable database is `WARNING: licenseid database cannot be used: <reason>;
licence text detection skipped [license-db-unusable]` whenever a lookup is
needed (a `LICENSE` file, a long text, or no declared licence). What the user
does depends on `<reason>`:

- `empty`: the preflight command rebuilds it.
- `invalid`, `file is not a database` or `malformed`: the file is damaged, or
  another program's, and `--force` does not repair it. The user deletes it, or
  moves it away, then the preflight command builds a new one. Never delete it
  yourself.
- `unable to open database file` or `Permission denied`: a file permission the
  user fixes.
- `database is locked`: another program is using it; run again later.
- `build vN newer`: `licenseid update --source packaged --force`, or the user
  upgrades `licenseid` (`outdated`: below).

Go by `<reason>` in Pitloom's line only. The preflight command also fails on a
sound database (it says `invalid` for one it has no permission to read): relay
its line, and do not tell the user to delete the file for it.

`WARNING: licenseid database cannot be used: database: not found: no home
directory; pass db_path to LicenseDetector; licence text detection skipped
[license-db-unusable]` (always a `WARNING:`, declared licence or not): the account
has no home directory (`HOME`, or `USERPROFILE` on Windows, is blank, or unset with no
account entry), so LicenseID cannot find its database, and `licenseid update`
fails the same way. `db_path` is for a Python caller, no `loom` option: tell the
user to run it with a home directory set. A declared licence is still read.

`WARNING: licenseid: <subject>: <condition>...` is a warning of LicenseID
itself, relayed once per run. `WARNING: licenseid: database: build v15 newer:
current v14`: a newer LicenseID built the database and this one can still
read it; detection runs. Report the line. A database of an older build
(one that 0.11.2 or older wrote) is refused instead (`build v13 outdated`, `[license-db-unusable]`):
the preflight command rebuilds it. `INFO: licenseid: input: variant not stated: GPL-2.0; using
GPL-2.0-only` says that a licence text (GPL, LGPL or AGPL) states no `-only` or
`-or-later`, and which variant is concluded (`--license-variant` chooses; no
`; using` when none is). The line names no package, and is said once for each
variant used. The packages it may concern declare that licence in the SBOM, by
the bare id or either variant (`GPL-2.0`, `GPL-2.0-only`, `GPL-2.0-or-later`).
None may: a text or notice from which nothing is declared is in no licence of
the SBOM. Do not name a package you cannot tell. LicenseID's `input: too few words for
text` (a licence file too short to match) is not shown: nothing to report.
A `LICENSE` file holding the texts of several licences (the project's, then
a bundled library's; or a notice that LicenseID ranks first beside another
licence's whole text, as in python-dateutil's; when the other text ranks
first, it is read as that text alone) declares no licence. The licence that the
metadata states is concluded when the file holds the text or notice of all it names, with an
`INFO:`; else none is concluded for the project, with a `WARNING:`
(`[license-ambiguous/several-texts]`; an `INFO:` too where the caller
of the library gave the conclusion, and for a dependency). A licence's notice, or a part of it that names
the licence, that is the whole file but for copyright lines declares that
licence; its last sentences alone, or a notice with other words in a text of 30
words or more, declare none
(`[license-ambiguous/notice]`, an `INFO:`). A file closest to a licence, but
not found whole in it or with a word changed, declares none, and none is
concluded, also beside that licence stated (`[license-ambiguous/near-miss]`, a
`WARNING:`; an `INFO:` as above). Where only words differ, the line names the first
(`it reads 'for a small fee' for 'free of charge'`); a typo or a name can be all
there is: the user compares the file, you do not judge it. A term added before or
after the text, or where a name may stand, is mostly missed and the file is
read as that licence: never tell the user that Pitloom checked the text is
unchanged.
A licence file that was not read (over a cap, a Git LFS pointer, a link that leads
nowhere, no permission, a `LICENSE` that is a PDF or UTF-16) leaves none concluded, also beside a stated
licence: a `WARNING:` that says `so Pitloom concludes no licence` and why
(`[over-cap]`, `[license-lfs-pointer]`, `[file-unreadable]`, `[license-unreadable]`).
So does an AI model's card that was not read. Say so, and never tell the user that
the stated licence was confirmed. A licence file outside the project, archive, package
or model folder (`[file-unreadable/outside-project]`, `.../outside-model`) has no effect
on the licence: only its `WARNING:`.
None is a failure; relay the advice. A stated value that names only a family of licences (`BSD License`)
is no conflict with a licence of it (`BSD-3-Clause`), which the SBOM concludes.
Two licences the project declares that disagree are both in the SBOM with a
`conflict` Annotation, and none is concluded: tell the user which files differ.
So for a dependency: name it to the user (its two differing headers are a
`WARNING:` with `PACKAGE=<name>`). A family beside its member in two
metadata sources is an `INFO:` (`[license-ambiguous/family]`): nothing to do.
Every rule, with examples:
<https://bact.github.io/pitloom/licence-decision-rules/>.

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

Fix the source value to get a `LicenseExpression`. Of a licence file whose
only text is such a value, the `INFO:` line of that file says it instead (a
dependency's with `-v` only).

A single-line value LicenseID (`resolve`) reads as one licence (`Apache2`,
`MIT License`, `GPLv2+`, a `License ::` classifier's name), or as several
joined by `AND`, `OR` or `WITH` (`Apache2 OR MIT`), is recorded as that id
(`Apache-2.0`, `MIT`, `GPL-2.0-or-later`, `Apache-2.0 OR MIT`), with one
`INFO:` line per value (`license-expression-invalid/resolved`; none for a
classifier's name) and
the reading in the `license` claim on the package: `written: <value as
written>`, `change: ["respelled"]`, `resolution: {"<n>": "<licence> -> <id>
(<steps>)"}`, `<n>` being the place of the licence as written (one with no
step has no key: `MIT OR Apache2` has `{"2": "Apache2 -> Apache-2.0
(separator, version_spelling)"}`), the same object in `expansion` for a `+` or a
stated "or later" (`MIT or later -> MIT+ (stated_qualifier)`), and
`tool: licenseid <version>`. A change of case alone (`mit`) is
`change: ["form"]` with no `written`, and, as a `+` alone (`GPL-2.0+`), has no
`INFO:`. A value LicenseID refuses stays text, with no `INFO:`: a stray mark
(`-MIT`, `MIT -`, `MIT...`), a list number (`1. MIT`), a comment word
(`REM MIT`) or a plus after a space (`GPLv3 +`). Report the line; the result
is the resolver's reading, not the author's words:

```text
INFO: FIELD=project.license LICENSE='Apache2': read as Apache-2.0 (separator, version_spelling) [license-expression-invalid/resolved]
INFO: LICENSE='MIT License': read as MIT (listed_name) [license-expression-invalid/resolved]
INFO: LICENSE='https://opensource.org/licenses/MIT': read as MIT (license_url) [license-expression-invalid/resolved]
```

LicenseID is the only reader of a declared value, so every claim whose
`change` is `respelled` or `expanded` names it (`tool: licenseid <version>`),
but for a placeholder (`UNKNOWN`), which Pitloom re-spells. A deprecated id the
author re-spelt (`GPLv3`, `LGPL v3`) is read as that id (`GPL-3.0`), never
as `-only` or `-or-later`; a bare one (`GPL-2.0`) stays as written. Both get
`superseded: <id> (<id>-only or <id>-or-later)`. A licence's prose
name (`BSD 3-Clause License`) and a classifier's name (`GNU General Public
License v3 (GPLv3)`) are read as their id too, and so is a licence URL:
`https://opensource.org/licenses/MIT` as `MIT`,
`https://www.apache.org/licenses/LICENSE-2.0` as `Apache-2.0`, the page of a
deprecated id (`https://www.gnu.org/licenses/gpl-3.0.html`) as `GPL-3.0` with
`superseded` too. A control or format character at either end of a value (a
zero-width space) is dropped; the claim keeps the original in `written`,
escaped (`MIT\u200b`). Blank space at either end is dropped and not kept. Licences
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
