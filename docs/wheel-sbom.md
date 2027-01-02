---
Created: 2026-10-07
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wheel SBOMs and PEP 770 embedding

See also: [Command line](cli.md) for every other subcommand and the common
flags, [Hatchling build hook](hatchling-build-hook.md) and
[GitHub Action](github-action.md) for embedding at build time or in CI, and
[Wheel SBOMs from Python](wheel-sbom-from-python.md) for the same operations from code.

Commands that read or rewrite built `.whl` files: `loom wheel`,
`embed-wheel`, `verify-wheel` and `validate-wheel`.

## Embed an SBOM (`embed-wheel`)

Generate an SPDX 3 SBOM and embed it in one or more built wheels, writing to
`.dist-info/sboms/` and updating `.dist-info/RECORD`:

```bash
loom embed-wheel dist/*.whl --project-dir .
```

`--project-dir` rescans the source project so the SBOM carries project metadata
(dependencies, licence, AI models). It is never inferred from the current directory,
even when the shell sits in the project root: that directory may not be the wheel's own
project. With it, the file list and hashes still come from the wheel itself, so they are
accurate for any build backend. Only `--content-type` and `--extract-file-header` can be
affected by the [Source SBOM limitation](cli.md#generate-an-sbom), for a backend on the
Hatchling-based fallback: that per-file enrichment can silently fail to attach (no data
for a file, never wrong data).

Without `--project-dir` (and without `--sbom`), `embed-wheel` embeds a standalone-wheel
SBOM built from the wheel's own contents: no project scan, so no AI-model enrichment and
no `[tool.pitloom]` beyond an explicit `--config` (run in a directory holding a
`pyproject.toml`, it says so with one `INFO:`,
[`option-missing/project-dir`](message-codes-options.md#option-missingproject-dir)). AI
models inside the wheel are still found (see `--scan-model-usage`):

```bash
loom embed-wheel dist/mypackage-1.0.0-py3-none-any.whl
```

Or embed an existing SBOM:

```bash
loom embed-wheel dist/*.whl --sbom sbom.spdx3.json
```

The SBOM's declared subject name/version (PEP 503/440-normalised) is checked
against the wheel's own `.dist-info/METADATA` *before* anything is written. A
mismatch is an `ERROR:` that aborts the embed (exit 1, nothing written);
`--allow-mismatch` downgrades it to a `WARNING:` and embeds anyway (for
best-effort CI). A Pitloom-generated SBOM (no `--sbom`) is never checked: it
is built from the same metadata. An external SBOM is embedded verbatim, byte
for byte (line endings included; `-o` writes the same bytes), and may list
`.dist-info` files. It must be a regular file of at most 50 MiB and 20
million JSON values: a directory, FIFO or device is `[input-not-found]` and a
larger file `[over-cap]`. It must be UTF-8, as JSON is: other bytes are an `ERROR:`
(`FILE=<file>: SBOM is UTF-16, not UTF-8 as JSON requires; save it as UTF-8 and
embed it again [file-unreadable/not-utf8]`; the encoding is named, as UTF-16 or
UTF-32, only when the first bytes prove it), and a UTF-8 byte order mark is dropped with a `WARNING:`
(RFC 8259 section 8.1: `FILE=<file>: SBOM starts with a byte order mark,
which JSON text must not have; dropped [json-malformed/bom]`).
`loom id import` refuses these files with the same codes and drops a byte
order mark with the same `WARNING:`. A file that is not valid JSON (an empty
one included) or not a JSON object
(`FILE=<file>: not valid JSON for the SBOM; <failure> [json-malformed]`), or
named `.spdx3.json` but not SPDX 3 JSON-LD (a CycloneDX file, say:
`FILE=<file>: named .spdx3.json but not SPDX 3 JSON-LD [sbom-wrong-format]`),
or whose `@graph` is not a list of objects
(`FILE=<file>: SBOM @graph is not a list [sbom-invalid]`, with or without
`--validate`) is an `ERROR:` and exit 1, and no wheel is written. So, with
`--validate`, is one that `spdx3-validate` refuses: each of its findings is one
`ERROR: loom embed-wheel: spdx3-validate: <line>` line, then one coded line ends the run
(`FILE=<file>: SBOM is not valid; no wheel was written [sbom-invalid]`), or
[`[validation-network-failed]`](message-codes-network.md#validation-network-failed) when
`spdx.org` could not be reached and the check did not run
([`/replaced`](message-codes-network.md#validation-network-failedreplaced) when
a sign-in or proxy page came in place of a file). A JSON
object in another format under another name is embedded, with a `WARNING:`
that its name and version cannot be cross-checked
([`wheel-sbom-unusable`](message-codes-wheel-sboms.md#wheel-sbom-unusable)).
The file is stored as `<basename>.spdx3.json`, whatever it is called: CycloneDX
JSON as `<basename>.cdx.json` and SPDX 2 JSON as `<basename>.spdx.json`. An
SBOM already there under the same base name with another of these extensions is
kept, with a `WARNING:`
([`wheel-sbom-conflict/held`](message-codes-wheel-sboms.md#wheel-sbom-conflictheld)).

A file the SBOM lists under the name of a wheel's file, with another SHA-256 or
SHA-512, means an SBOM of other source or of another build: one `WARNING:` with
the count and the first name
([`wheel-sbom-conflict`](message-codes-wheel-sboms.md#wheel-sbom-conflict)), and
the SBOM is embedded. Files only one side has are not compared, nor is anything
under the wheel's own `.dist-info`; `verify-wheel` compares no hash.

An external SBOM is also checked for a credential in a URL field: it is
embedded unchanged, with a `WARNING:` per value (file names past the first 10 are
counted in one line), or, with
`--refuse-url-credentials`, refused (exit 1, no wheel written) unless
`--accept-url-credential` accepts it; a `[tool.pitloom]` setting does not apply
to a file Pitloom did not make. See
[Credentials in URLs](url-credentials.md).

Embedding again replaces a file of the new SBOM's own name, with a `WARNING:`
when the file does not say Pitloom made it (it names no creator or tool Pitloom,
cannot be read as SPDX 3 JSON-LD, or is not read, being over 64 MiB and over
twice the new SBOM's size); `--sbom-basename` with another name keeps both. It
replaces an earlier SBOM of another name only when Pitloom made it, it is a
build or analyzed SBOM (`software_sbomType`), and it is of the same name and
version as the wheel: a version that is no PEP 440 version must be the same
text, and a name or version that neither of the two states counts as the same.
Any other `.dist-info/sboms/*.spdx3.json` made by Pitloom, or one that cannot be
compared, stays, with one `WARNING:` naming it
([`wheel-sbom-conflict/held`](message-codes-wheel-sboms.md#wheel-sbom-conflictheld)). This includes the build SBOM the
Hatchling hook embedded: embedding an external `--sbom` replaces it.

Or use `--embed` on `loom wheel`:

```bash
loom wheel dist/mypackage-1.0.0-py3-none-any.whl --embed
```

It embeds the same kind of SBOM as `embed-wheel`: RFC 8785 canonical JSON, no
relationship descriptions, no registry update. So `--pretty`,
`--describe-relationship` and `--update-id-registry` warn and have no effect,
and `-o FILE` writes a copy of exactly what was embedded.

Other flags:

- `--sbom-basename NAME` sets the embedded file's basename. A trailing
  `.spdx3.json` is optional and dropped with a `WARNING:`. A path (a `/`, `\`,
  `:` or NUL) or a character Windows refuses (`"<>|?*`) is an
  [`option-invalid`](message-codes-options.md#option-invalid) `ERROR:`, raised
  before the SBOM is generated (exit 1, nothing written); an empty name is
  refused by the option itself (exit 2), not read as the default. The default is
  `<name>-<version>.spdx3.json` from the wheel's own name (`My-Package` is `my_package`) and version, with a
  control character, whitespace, `/`, `\`, `:` or `"<>|?*` becoming `_`; with
  no name or version in `METADATA` (a `Name` of `UNKNOWN`, the placeholder legacy
  setuptools writes, is no name; a `Version` of `UNKNOWN` is no version), or
  a name over 255 characters, the wheel's `.dist-info` directory name
  (escaped the same way) is used: `p-1.0.0.dist-info` whose `METADATA`
  states `UNKNOWN` gives `p-1.0.0.spdx3.json`.
- `-o`/`--output FILE` also writes a copy of the embedded SBOM to *FILE* and
  prints `PITLOOM_SBOM_OUTPUT_PATH=<FILE>`; it is an `ERROR:` with more than one
  wheel (ambiguous). Each wheel is always modified in place.
- `--verify`/`--validate` run the checks below on the wheel just embedded. A
  failure is reported and sets the exit code, but the embed is not rolled
  back; an `INFO:` line says so, as it does when the `-o` copy cannot be
  written. With `--sbom FILE --validate`, an SPDX 3 file is validated first:
  one that fails is refused (`ERROR:`, exit 1) and the wheel is not written. A
  file in a format with no validator is embedded, with a `WARNING:`.

```bash
loom embed-wheel dist/*.whl --project-dir . --verify --validate
```

### What an SBOM lists

Every wheel-reading command (`loom wheel`, `generate <whl>`, `embed-wheel`,
`wheel --embed`) lists the wheel's payload only: nothing under the wheel's own
`.dist-info` (`METADATA`, `WHEEL`, `RECORD`, `licenses/`, `sboms/`,
signatures). An SBOM describes the packaged project, not its container, so a
listed hash never goes stale when the embed rewrites `RECORD` and adds
`sboms/`. The Hatchling hook and `loom project` list no
`.dist-info/licenses/*` file either.

A wheel's own `.dist-info` is the top-level directory its file name names
(PEP 503/440 comparison). Where the file name names none, it is the only
top-level `.dist-info`, with a `WARNING:` if the file name is a wheel name. A
`.dist-info` vendored deeper in the tree is never the wheel's own. With none,
or several not picked out by the file name, `loom wheel` and `loom generate`
warn and name the package `unknown`; `wheel --embed`, `embed-wheel`,
`verify-wheel` and `validate-wheel` refuse the wheel. `METADATA` is read for
its headers only (at most 16 MiB and 10,000 headers); past a cap, one
`WARNING:` per command and the name is `unknown`. That placeholder is no
PyPI project, so the package has no PURL, and it is not looked up in or
recorded into an ID registry: the package gets a per-document id and, with
a registry declared, one `INFO:` says so (once per `embed-wheel` batch).
The same holds for `wheel --embed` and `embed-wheel`, with or without
`--project-dir`. The ids of an
unidentified wheel depend on its base file name (as given, no case folding,
the same on every OS) as well as its payload: the same file name and bytes
give the same SBOM, two such wheels with one payload but different file names
get different ids, and a renamed copy gets new ids.

**Authors.** A wheel's `METADATA` does not keep `[project].authors` as
declared. Backends write a name-only author into the free-text `Author`
field, so authors with an email address are read first, then name-only
ones; several name-only authors joined in one `Author` read as one author
(an `INFO:` says it may list several when it holds `,`, `;` or `and`,
[`author-ambiguous`](message-codes-authors.md#author-ambiguous));
a name-only author beside a single email-only one reads as one author, but
one beside two read as three (never paired by position); and poetry-core
writes only the first author. With `embed-wheel --project-dir` (and the
GitHub Action) the project's declared authors are used instead, with no
`WARNING:` for the wheel's split `Author` or `Author-email` (one for a
split in the project's own free-text `author` or `author_email`,
`--config` or not); when the project's name differs from the wheel's, a
`WARNING:` says so and the wheel's authors are kept
([`metadata-conflict`](message-codes-metadata.md#metadata-conflict)), as they
are when the project's metadata cannot be read
([`project-unreadable`](message-codes-authors.md#project-unreadable)).
How `Author` (cut only next to an address) and `Author-email` (split) are
read and what each author becomes: [How authors are
read](metadata-provenance-authors.md#how-authors-are-read).

**Dependencies.** The wheel's `Requires-Dist` lines, extras included, become
the same packages and relationships as from a source directory; see [Extras
and the optional edge](dependency-sources.md#extras-and-the-optional-edge).

### Signed wheels

**SECURITY:** a wheel with a `RECORD` signature (`RECORD.jws`, `RECORD.p7s`)
is refused, and left untouched, by `embed-wheel` and `wheel --embed`: the
embed rewrites `RECORD`, so the signature would stop verifying
([`wheel-unusable/signed`](message-codes-wheels.md#wheel-unusablesigned)).
`--allow-signed-wheel` removes the signature files and embeds (one
`INFO: ARCHIVE='<archive>' ENTRY='<member>': signature removed; re-sign the
wheel [wheel-unusable/signed]` per file); re-sign afterwards. Like
`--allow-build`, it has no `[tool.pitloom]`
equivalent: it is a per-run decision.

Pitloom sees only signatures inside the wheel. Any embed changes the wheel
file's own digest, so a signature or attestation over the file (detached GPG
`.asc`, Sigstore bundle, PEP 740 attestation) and a recorded wheel hash (lock
file, `pip --hash`) stop matching, and Pitloom cannot detect them. Embed
first, then sign, attest, upload and hash.

### Refused archives

`loom wheel`, `generate`, `wheel --embed` and `embed-wheel` read every member.
They refuse a file that is not a ZIP, and a wheel with a member that cannot be
read (damaged, encrypted, a name that is not UTF-8:
[`wheel-unreadable`](message-codes-wheels.md#wheel-unreadable)), with one name
twice (also as `a/M` and `a\M`: the line names both), or with a NUL in a name (`zipfile` cuts it
there, so an installer extracts it under another member's name:
[`wheel-invalid`](message-codes-wheels.md#wheel-invalid)). `wheel --embed` and
`embed-wheel` also refuse a wheel whose own `.dist-info` has a non-conforming
member name, or no `RECORD`: one written by the embed would list the SBOM alone
and no other file of the wheel
([`wheel-unusable`](message-codes-wheels.md#wheel-unusable)). They also refuse one
whose `RECORD` is over 67108864 bytes (`over-cap`) or is not CSV that Python reads (`wheel-unreadable`).
An SBOM over 256 MiB or 20 million JSON values is not embedded (the build hook fails
the build), and a wheel with one that the embed has to read is refused (`over-cap`).

An archive (a wheel or an sdist) far beyond any real one is refused too, before its
files are read (a tar sdist is unpacked up to the limit to be measured, which can take
about 20 seconds): more than 200000 members (files, directories and links), more than 8
GiB unpacked, a file name of more than 4096 characters, a ZIP index of more than
67108864 bytes, more than 110000 directories, or directory names of more than 10000000
characters in all ([`over-cap`](message-codes-files.md#over-cap)). So is a tar sdist
with a file in more than 1300 parts with holes between them (`over-cap`), and one whose
headers state one path, link target or size for every file
([`sdist-unreadable`](message-codes-wheels.md#sdist-unreadable)). A tar sdist cut short
between two files, or with a damaged header, is read up to there, with a warning
([`sdist-unreadable/no-end`](message-codes-wheels.md#sdist-unreadableno-end)). So is one
that takes over 120 seconds of processor time to read (`over-cap`); waiting for a disk
or a network is not counted, so a drive that does not answer is not stopped by it.

`verify-wheel` reads only the member names, the own `.dist-info`'s `METADATA`
and the embedded SBOM; `validate-wheel` only the names and the embedded SBOM.
A damaged other member does not fail them, but a damaged member they read, a
duplicate or NUL name, or a file `zipfile` cannot open does.

Each refusal is one `ERROR:` naming the archive and, where there is one, the
member, and ending `; wheel refused` and a `[code]`, for example
`ERROR: ARCHIVE='demo-1.0-py3-none-any.whl' ENTRY='demo/a.py': duplicate
member name; wheel refused [wheel-invalid]`
(a command's own prefix, such as `ERROR: loom wheel: ARCHIVE=...`, comes
before the `ARCHIVE=`). Exit
1, nothing written (not even the `-o` copy). With several wheels the others are
still processed. The library raises `WheelRefused`, a `ValueError` that carries the code.

A wheel's name and version come from its own top-level `.dist-info`. Where
there is none, or several and the file name picks none, `loom wheel` and
`generate` go on and name the wheel `unknown`
(`WARNING: ARCHIVE='<archive>': no top-level .dist-info directory; identity
unknown [dist-info-missing]`),
while `embed-wheel`, `wheel --embed`, `verify-wheel` and `validate-wheel` print
only the `ERROR:` (`... wheel refused`; also
[`dist-info-ambiguous`](message-codes-wheels.md#dist-info-ambiguous)). A file
name that names no top-level `.dist-info`, where exactly one other exists, is
read as that one, with a `WARNING:`
([`dist-info-conflict`](message-codes-wheels.md#dist-info-conflict)), and not a
second one for the same file name
([`wheel-name-conflict`](message-codes-wheels.md#wheel-name-conflict)).

A member that does not install where its name says is not a refusal. In an SBOM
it makes (so nothing is said of an SBOM given with `--sbom`), Pitloom
lists it under its install name
(`WARNING: ARCHIVE='<archive>' ENTRY='<member>': non-conforming name; listed
as '<install-name>' [archive-member-invalid]`),
or leaves it out of a wheel or sdist read with `; not listed`
(`WARNING: ARCHIVE='<archive>' ENTRY='<member>': no safe install location;
not listed [archive-member-unsafe]`,
or
[`archive-member-conflict`](message-codes-wheels.md#archive-member-conflict)),
and, on the `--allow-build` route, does not extract it from the built wheel:
`; not copied` instead.

Every wheel line ends with a `[code]` that a script or an agent can key on;
[Message codes: Wheels](message-codes-wheels.md) and
[Message codes: Embedded SBOMs](message-codes-wheel-sboms.md) list each line,
what it means and what Pitloom did.

## Verify (`verify-wheel`)

Check that a wheel's embedded SBOM is at the PEP 770 location
(`.dist-info/sboms/`), uses its format's recommended extension, and declares a
subject name/version matching the wheel's own `.dist-info/METADATA`:

```bash
loom verify-wheel dist/*.whl
loom verify-wheel dist/mypackage-1.0.0-py3-none-any.whl --sbom-filename mypackage-1.0.0.spdx3.json
loom verify-wheel dist/*.whl --fail-on-mismatch
```

- A missing SBOM is an `ERROR:` (exit 1,
  [`wheel-sbom-missing`](message-codes-wheel-sboms.md#wheel-sbom-missing)).
- A `.spdx3.json` entry that is broken (cut short, empty, not JSON, holding
  `NaN`, or JSON that is not an object) is an `ERROR:` and `STATUS=failed` (exit 1,
  [`json-malformed`](message-codes-text.md#json-malformed)), with or without
  `--fail-on-mismatch`; the other wheels are still checked. So is any JSON entry
  (SPDX 3, SPDX 2 or CycloneDX, whatever its name) that is not UTF-8 (UTF-16,
  UTF-32, Latin-1), in the words `embed-wheel --sbom` uses
  ([`file-unreadable/not-utf8`](message-codes-files.md#file-unreadablenot-utf8)).
  An XML or tag-value entry is not held to JSON's rule.
- An SBOM over 256 MiB or 20 million JSON values is not read, here and in
  `validate-wheel`: an `ERROR:` and `STATUS=failed` (exit 1, [`over-cap`](message-codes-files.md#over-cap)).
- A non-conventional extension is a `WARNING:` only (exit 0,
  [`wheel-sbom-wrong-format`](message-codes-wheel-sboms.md#wheel-sbom-wrong-format)).
- Several `sboms/` entries need `--sbom-filename` to pick one, else an `ERROR:`
  listing the names to choose from (at most 10)
  ([`wheel-sbom-ambiguous`](message-codes-wheel-sboms.md#wheel-sbom-ambiguous)).
- A name/version mismatch is a `WARNING:` (exit 0); `--fail-on-mismatch` makes
  it an `ERROR:` (exit 1,
  [`wheel-sbom-conflict`](message-codes-wheel-sboms.md#wheel-sbom-conflict)).
- An SBOM that is not SPDX 3 JSON-LD (CycloneDX, SPDX 2) is one `WARNING:`:
  neither its extension nor its name and version are checked.
- If the subject name/version cannot be extracted (SPDX 3 with an unexpected
  graph shape), the cross-check is skipped with a
  `WARNING:` naming why, regardless of `--fail-on-mismatch`
  ([`wheel-sbom-unusable`](message-codes-wheel-sboms.md#wheel-sbom-unusable)).
  So is the name's half for a wheel whose `METADATA` states no `Name`, or the
  placeholder `UNKNOWN`: `embed-wheel` skips it the same way. Without a
  `METADATA`, or with one over a cap, the line that says so
  ([`dist-info-missing`](message-codes-wheels.md#dist-info-missing)) is the only
  one.
- A summary closes a run that found every wheel's SBOM; it carries no code:
  `INFO: verify-wheel: <number> wheel(s) OK`, or, when a `WARNING:` said
  something of some of them, `INFO: verify-wheel: <number> wheel(s) hold an
  SBOM, <warned> with a WARNING above` (exit 0 too).

## Validate (`validate-wheel`)

Validate the embedded SBOM's content against its format's schema and SHACL
rules (SPDX 3 JSON-LD only, via the `spdx3-validate` library also behind
[`loom fragment validate`](fragments-validate.md); needs `pip
install "pitloom[validate]"`):

```bash
loom validate-wheel dist/*.whl
```

An embedded file in an unrecognised format prints a `WARNING:` and skips
validation (exit 0, `STATUS=skipped`): unsupported is not invalid. A
`.spdx3.json` entry that is not a JSON object is broken, not unsupported: an
`ERROR:` (exit 1, `STATUS=failed`,
[`json-malformed`](message-codes-text.md#json-malformed)); so is a JSON entry of
any name and format that is not UTF-8
([`file-unreadable/not-utf8`](message-codes-files.md#file-unreadablenot-utf8)),
as in `verify-wheel`. An invalid
SBOM prints each finding of `spdx3-validate` once, as
`ERROR: loom validate-wheel: spdx3-validate: <line>`, then one coded
`ERROR: FILE=<file>: not valid SPDX 3 (<number> finding(s) above) [sbom-invalid]`
line (`FILE=` names the SBOM as `<wheel>/<member>`), and the wheel is reported
`STATUS=failed`; there is no empty `ERROR:` line. Without access to `spdx.org`
and `spdx.github.io` the SBOM is not checked: also `STATUS=failed`, with
[`[validation-network-failed]`](message-codes-network.md#validation-network-failed),
or `[validation-network-failed/replaced]` when a sign-in or proxy page answered.

## Package hash

The package element's `verifiedUsing` holds a SHA-256 Merkle root over the
wheel's payload, with a comment that says so. What it covers follows the SBOM type:

- **Analyzed** (`loom wheel`, `generate <whl>`, `embed-wheel` without a
  project directory, `wheel --embed`): the wheel as built.
- **Source** (`loom project`) and the **Build** SBOM of the Hatchling hook:
  the source files the build backend selects, hashed before the build. When
  the build adds payload of its own (shared data, scripts, generated or
  repaired files) the root differs from the built wheel's, as the two describe
  different things.
- **Build** with `embed-wheel --project-dir`: the wheel as built, so it can
  differ from the hook's root for the same wheel.
- An **sdist** (`loom project <sdist>`): no root. Each file of the archive
  keeps its own hashes.

The SBOM of a wheel or sdist file, local or from a [PyPI
URL](pypi-urls.md#what-the-sbom-records), also has the SHA-256 of the file
itself, after the root, with the comment `SHA-256 of the archive file`: the one
to compare with `sha256sum`. Its provenance entry names a local file by its
kind (`Source: wheel` or `sdist`), as a renamed file gives the same SBOM.
Embedding changes the wheel, so:

- the SBOM `embed-wheel` (without `--sbom`) or `wheel --embed` makes, and its
  `-o` copy, have no such hash;
- an SBOM given with `embed-wheel --sbom`, or to `embed_sbom_in_wheel()`, that
  states a SHA-256 of the wheel file is embedded as it is, with one `WARNING:`
  ([`wheel-sbom-conflict`](message-codes-wheel-sboms.md#wheel-sbom-conflict)).

The root's provenance entry says that Pitloom computed it: `verified_using`,
`Asserter: sbom-tool | Method: derived | Technique: merkle-root | Basis:
measured`, with no `Source` (it is made from the files' hashes).

With a Git LFS pointer among the files, `loom project` writes no root and no
entry: the pointer only states its content's hash. Run `git lfs pull` first to
get one. A wheel or the hook ships the pointer text itself, so that text is
measured and the root stays.

When a file the backend selects cannot be read, `loom project` and the hook write
no root and no entry either: it would cover the other files only. The file is
left out with a `WARNING:`
(`FILE=<path>: could not read for file scanning; <failure>; the package gets no hash`,
[`file-unreadable`](message-codes-files.md#file-unreadable)), and the package has
a [source outcome](metadata-provenance-source-outcomes.md) for it. The document id is
taken from the files read and the names of those not read, so it is not the id of
the project without the file, and is the same at each run. The same
holds for a directory that could not be listed (`[dir-unlistable]`), and for a file
the project of a Git URL lists from outside its repository
(`[file-unreadable/outside-repository]`), whose outcome names no path. A build
backend can list a directory before it applies an exclusion. With Hatchling, a
directory that `exclude` or `.gitignore` covers costs no hash, unless a `!` pattern,
`artifacts` or `force-include` could put a file back. With any other backend, one that
cannot be listed costs the package its hash even when an exclusion covers it.

A wheel's `<name>-<version>.data/` directory (PEP 427: files installed outside
`site-packages`, such as `scripts/`, `data/` and `headers/`) is payload, not
packaging metadata. It is listed and hashed under its path in the wheel, e.g.
`demo-1.0.data/data/share/demo/d.txt`, not its install destination. The hook
and `loom project` cannot see it before the build, one reason their root
differs from the built wheel's.

To recompute the root of a built wheel:

1. Take every wheel member except those under the wheel's own `.dist-info`
   (the top-level directory its file name names, compared per PEP 503 names and
   PEP 440 versions). Another `*.dist-info` deeper in the tree is payload.
   Directory entries are not members.
2. Name each by its install-location path (POSIX, normalised). A member name
   that is not one (`\`, `./`, `//`, `..`, an absolute path) is normalised
   (`; listed as '<install-name>'`) or left out (`; not listed`) by Pitloom,
   each with a `WARNING:` (see [Refused archives](#refused-archives)); the
   snippet below reads names as stored, so it reproduces the root of a
   conforming wheel only.
3. Sort by that path (Python `sorted`, code-point order).
4. A leaf is the raw 32-byte SHA-256 of the member's bytes.
5. Combine adjacent pairs as `sha256(left || right)`; an odd last node is
   promoted unchanged; repeat until one node remains.
6. The root is that node in lowercase hex. A single file's root is its own
   digest; an empty payload has no hash.

A wheel with no single own `.dist-info` has none to leave out: `loom wheel`
lists and hashes every member (with a `WARNING:`, `identity unknown`), and the
embed commands refuse it. SBOM
relationships and directory elements are not part of the root.

```python
import hashlib
import zipfile


def package_hash(wheel: str, own_dist_info: str) -> str | None:
    leaves = {}
    with zipfile.ZipFile(wheel) as zf:
        for name in zf.namelist():
            if name.endswith("/") or name.split("/")[0] == own_dist_info:
                continue
            leaves[name] = hashlib.sha256(zf.read(name)).digest()
    level = [leaves[name] for name in sorted(leaves)]
    if not level:
        return None
    while len(level) > 1:
        nxt = [
            hashlib.sha256(level[i] + level[i + 1]).digest()
            for i in range(0, len(level) - 1, 2)
        ]
        if len(level) % 2:
            nxt.append(level[-1])
        level = nxt
    return level[0].hex()


print(package_hash("pkg-1.0-py3-none-any.whl", "pkg-1.0.dist-info"))
```
