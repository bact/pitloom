---
Created: 2026-10-29
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Embed an SBOM into a wheel (PEP 770): the forms and what they do

See also: `../SKILL.md` ("Embed an SBOM into a wheel (PEP 770)", which holds
the rules: `--project-dir`, the signed-wheel check and the question before
`--allow-signed-wheel`); [known-limitations-wheels.md](known-limitations-wheels.md)
("Signed wheels: what to tell the user", "Refused wheels and unknown
identity"); [examples.md](examples.md).

For a request to *embed* an SBOM into a built wheel rather than write it as a
standalone file -- PEP 770's `.dist-info/sboms/` convention -- use
`embed-wheel` instead of `wheel`:

```bash
# standalone: no project scan
loom embed-wheel dist/mypackage-1.0.0-py3-none-any.whl
# multiple wheels, Build SBOM
loom embed-wheel dist/*.whl --project-dir .
```

`--project-dir` is required to have `embed-wheel` rescan the source
project (never inferred from the current directory) -- pass it whenever
the user has a project directory to scan; omit it only for a genuinely
standalone wheel (run without it in a directory that holds a `pyproject.toml`,
`embed-wheel` says so with one `INFO:`, `option-missing/project-dir`: the SBOM
is built from the wheel alone). `embed-wheel` also accepts `--allow-build` (see
"Choosing `--build-timeout`" in `../SKILL.md`).

Or embed an already-generated SBOM file directly -- its declared subject
name/version is cross-checked against the wheel's own METADATA first; a
mismatch aborts the embed (`[wheel-sbom-conflict]`, exit 1; tell the user,
`--allow-mismatch` downgrades it to a warning, only when they agree).
A listed file hash that is not the wheel's is a `WARNING:` with the same code
(`<number> file(s) have another hash than the SBOM states`), and the SBOM is
embedded all the same: tell the user it is of other source or of another build;
they generate it and build the wheel from the same source. The same code on
`the SBOM states a SHA-256 of the wheel file (...)` is expected
for any SBOM `loom wheel` wrote (0.26.0 or later): the embed changed the file, so
the hash is not its own any more. Say so; without `--sbom`, `embed-wheel` writes
none. A file whose `@graph` is not a list of objects is refused, with or without
`--validate` (`FILE=<file>: SBOM @graph is not a list [sbom-invalid]`; exit 1,
no wheel written). The SBOM is embedded verbatim, so one from another tool may
list files Pitloom's own never do (a UTF-8 byte order mark is dropped with a
`WARNING:`, `json-malformed/bom`):

```bash
loom embed-wheel dist/*.whl --sbom sbom.spdx3.json
```

Or embed directly on `loom wheel` for a single wheel's own Analyzed SBOM
(no project-directory scanning):

```bash
loom wheel dist/mypackage-1.0.0-py3-none-any.whl --embed
```

`embed-wheel` mutates the `.whl` archive in place and works on any wheel
regardless of build backend, unlike the Hatchling-specific build hook. It
rewrites `RECORD` (the SBOM's row added or updated, rows of an earlier
Pitloom SBOM it replaces dropped) and writes the SBOM under
`.dist-info/sboms/`. A Pitloom SBOM already there under another name that is
not a build or analyzed SBOM of this wheel, or whose name or version cannot be
compared with the wheel's, is kept beside the new one
(`WARNING:`, `[wheel-sbom-conflict/held]`), and so is one of the same name in
another format (CycloneDX is stored as `.cdx.json`, SPDX 2 as `.spdx.json`) or,
from another tool, in another spelling (`My-Project` beside `my_project`):
report it; `verify-wheel` and `validate-wheel` then need `--sbom-filename`.
A file of the new SBOM's own name that does not say Pitloom made it is
replaced (the same code): tell the user whose file is gone. Pitloom's wheel SBOMs
list the payload only (nothing under the wheel's own `.dist-info`), so every
listed hash matches the final wheel. Full flags, including `--output FILE`
(also writes the SBOM, not a wheel, to FILE; the wheel is still changed in
place; rejected when more than one wheel matches) and `--sbom-basename` (a
name without extension; a trailing `.spdx3.json` is dropped with a `WARNING:`; a path
or an empty name is refused, `option-invalid`, before the SBOM is generated):
<https://bact.github.io/pitloom/wheel-sbom/>.

## Check the embedded SBOM in the same command

To check the wheel's embedded SBOM right after this same embed, pass
`--verify`/`--validate` to `embed-wheel` itself -- both checks share the
one disk read this embed already did:

```bash
loom embed-wheel dist/*.whl --project-dir . --verify --validate
```

A pass adds no line; a failure prints `ERROR:` lines and exits 1, after the
wheel was rewritten (an `INFO:` line says that the new SBOM is in it); with
`--sbom FILE --validate`, an SPDX 3 file that
fails validation is refused before any wheel is written (exit 1). `--validate`
needs `pitloom[validate]`: without it, `ERROR:` `[library-missing]`, exit 1 (with
`--sbom` no wheel is written; else the wheel already holds the SBOM,
unchecked): say so. To check an
already-embedded wheel later, use the `sbom-validate` skill ("Validate a
wheel's embedded SBOM").
