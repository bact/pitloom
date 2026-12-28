---
# Created: 2026-08-10
# Last-Modified: 2026-12-26
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

name: sbom-validate
description: >-
  Check any SPDX 3 JSON document (an SBOM/AIBOM, Pitloom-generated or not)
  for schema and SHACL conformance with `loom fragment validate` or
  spdx3-validate, and check a wheel's PEP 770 embedded SBOM. `verify-wheel`
  is structural (present, right place, name/version match); `validate-wheel`
  checks content (schema/SHACL). Triggers: "validate/check/verify this
  SBOM/BOM", "is this SBOM valid", "is it a valid SBOM", "is this SBOM in
  good shape", "validate the merged output", "run spdx3-validate". Wheel
  content, runs both: "is the wheel's SBOM valid", "check validity of SBOM in
  wheel", "check the SBOM in this wheel", "validate wheel SBOM", "validate
  SBOM embedded in wheel". Presence only, runs verify-wheel alone and offers
  a content check: "does this wheel have an SBOM", "check if the wheel has an
  SBOM", "is SBOM in correct location in the wheel", "where is the SBOM in
  this wheel". A quick @graph check is not a substitute. Not for NTIA,
  FSCT, CISA 2026, G7 AI or BSI completeness (sbom-enrich).
license: Apache-2.0
compatibility: >-
  Requires a shell, Python 3.10+ and pitloom >= 0.25.2 with the validate
  extra (pitloom[validate], which brings spdx3-validate) via pip, uvx or
  pipx, or spdx3-validate alone. Needs network access to install them, and to
  spdx.org for each validation. Not usable where packages cannot be
  installed, e.g. Claude API code execution.
---

# Validate an SPDX 3 document

A syntactically valid JSON file (or a file that merely contains a
`@graph` array) can still fail the SPDX 3 spec: a missing required
property, a malformed relationship, an `spdxId` that
doesn't match its own `ExternalMap` entry. This skill runs
[`spdx3-validate`](https://github.com/JPEWdev/spdx3-validate) -- schema
(JSON Schema) plus shape (SHACL) validation, with SPDX-3-aware handling of
`ExternalMap`-declared IDs that plain `pyshacl`/`check-jsonschema` gets
wrong. It works on any SPDX 3 JSON document, not just Pitloom's own
output: a hand-authored fragment, a merged SBOM, a third-party file.

It does not check the type at either end of a relationship: a
`hasDeclaredLicense` to a bare `SimpleLicensingText` (not an
`AnyLicenseInfo`) still validates. Pitloom's fragment merge rejects that one
(`license-relationship-invalid`).

Nor does it read a provenance record, JSON text in an `Annotation`'s
`statement`. Its `schema` value comes from the SBOM, so it is untrusted: fetch
only if it starts with `https://bact.github.io/pitloom/provenance/` and holds
no `..`, `?` or `#`, then validate with `jsonschema` (installed with
spdx3-validate) against that value plus `/schema.json`. No schema here:
`fields/1` and `https://pitloom.dev/...` of older releases, and `conflict/1`,
which this version still writes for a library caller's list with provenance
text it does not recognise.

Part of a trio with `sbom-generate` and `sbom-enrich` (install all three):
it refers to sections of `sbom-generate`.

Pitloom's CLI splits two checks, and users treat the words as synonyms:

| Check | Command | Answers |
| :--- | :--- | :--- |
| Verify (structural) | `loom verify-wheel` | Is an SBOM present at the PEP 770 location, with the right extension and a name/version matching the wheel's METADATA? |
| Validate (content) | `loom fragment validate`, `loom validate-wheel` | Does the SBOM conform to the SPDX 3 schema and SHACL shapes? |

Neither implies the other; a generic "is it valid" runs the content check
(for a wheel, both, verify first).

**"Valid" is not "complete."** This skill only checks that what's present
conforms to the spec's shape -- it says nothing about whether the SBOM
covers everything it should. A Pitloom-generated SBOM for a mixed-ecosystem
project (Python plus a JS/Rust/Go/etc. component) will validate cleanly
even though the non-Python dependencies are simply missing, not
flagged -- see `sbom-generate`'s "Known limitations" section.
Several id namespaces in one SBOM (a registry's beside
`spdx.org/spdxdocs/...`) are valid: not a finding.
When a user asks "is this SBOM valid?" meaning "is it complete?", answer both.
Completeness against a named standard (NTIA 2021, FSCT 2024, CISA 2026, G7
SBOM for AI 2026, BSI TR-03183-2 v2.1), with or without the
`ntia-conformance-checker` (`sbomcheck`), is `sbom-enrich`'s "Complete a
standard's minimum elements".

Triggers on natural-language requests (see the description), or explicitly
with `/sbom-validate [sbom-file]` (`/pitloom:sbom-validate` via the Claude
Code plugin; `$sbom-validate` in Codex). `sbom-file` is optional: name one
when a project has more than one SBOM; omit it to let the agent find the one
to validate. For copy-paste recipes, read `references/examples.md`.

## Requirements

Python >= 3.10 and **pitloom >= 0.25.2**, the `loom`/`pitloom` entry point or the
standalone `spdx3-validate` CLI. `loom fragment validate` and `validate-wheel`
need the `validate` extra (`pip install "pitloom[validate]>=0.25.2"`): without
it, `ERROR: ... required library not installed ... [library-missing]`, exit 1,
says nothing about the SBOM.

## Run the validator

Snippets are POSIX shell. On Windows use `python` or `py` for `python3`,
and PowerShell equivalents (PowerShell 5.1 has no `&&`: run the commands
one per line).

```bash
pip install "pitloom[validate]>=0.25.2"  # if not already installed
loom fragment validate <sbom-file>
```

Without a persistent install: `uvx --from "pitloom[validate]>=0.25.2"
loom fragment validate <sbom-file>`.

Exit code `0` means valid: stdout has one `FILE=<path> STATUS=valid` line
per document and stderr `INFO: fragment validate: N document(s) valid`. A
non-zero exit code means at least one schema or SHACL error, or a file that
could not be read (no stdout line, not even for the files that passed),
printed to stderr, each finding line
`ERROR: loom fragment validate: spdx3-validate: <line>` (a SHACL
violation's Severity/Source Shape/Focus Node breakdown spans several lines, and
a merged-graph failure is labelled `(merged)`), then one coded `[sbom-invalid]`
`ERROR:` line per document (`FILE=<path>: not valid SPDX 3 (<number>
finding(s) above)`; one that could not be loaded says why above, then
`FILE=<path>: could not be validated; spdx3-validate says why above`), or for
the merged graph (`the SBOMs together are not valid SPDX 3 ...`); a missing
file is one `ERROR:` (`[input-not-found]`), so is one that cannot be read
(`[file-unreadable]`) or holds no JSON object (`[json-malformed]`), exit 2 a wrong
command line. With several files, a missing or unloadable one (`the SBOMs could not be
validated ...`) stops the run before any is checked: run the others without it.

`No @context found in <file>` means the file is not SPDX 3 (an SPDX 2 or
CycloneDX file, say), `has unknown version @context` a version the validator
does not know: report "not checked, not SPDX 3.0", never "invalid SBOM".
`Failed to read @context https://spdx.org/... <urlopen error ...>` means the
validator could not reach `spdx.org` (it redirects to `spdx.github.io`), which
it needs on every run. The line
after it ends `[validation-network-failed]` (exit 1; `validate-wheel` prints
`STATUS=failed`) and says nothing about the SBOM, and no file is at fault:
leaving one out does not help. Report "not checked, no network access to
spdx.org and spdx.github.io", never "invalid SBOM".
`[validation-network-failed/replaced]` (`not checked, what spdx.org returned is
not the SPDX 3 file needed`) means that a sign-in or proxy page came in place of
a file: report "not checked", never "valid" or "invalid", and ask the user to
sign in to the network, or to have the proxy let both hosts through.

To validate several related documents (e.g. a base SBOM plus a fragment
that declares an `ExternalMap` for the base ids it uses) and additionally
check the *merged* graph, pass more than one path:

```bash
loom fragment validate base.spdx3.json fragment.spdx3.json
```

Add `--no-merge` to skip the merged-graph check and validate each
document only in isolation.

**Separate SBOMs: use `--no-merge`.** The merged check can fail two valid
SBOMs, Pitloom's included, whose `created` times differ: spdx3-validate
merges each file's local blank nodes into one (`Focus Node: _:CreationInfo0`,
`More than 1 values on ...`, `sh:MaxCountConstraintComponent`), exit 1. A
single document, `loom merge` output included, is not affected. Report such a
failure as this limit of the merged check, not as an invalid SBOM, and check
the files with `--no-merge`.

**A Pitloom enrichment fragment is not such a fragment.** It names the
base SBOM's ids directly, with no `ExternalMap`, so it usually fails SHACL
alone and paired with its base (exit 1), even when correct. To check one,
validate the **merged** SBOM: regenerate the project with the fragment
registered (`sbom-enrich`, steps 8-10) and run `loom fragment
validate <merged-sbom-file>`.

(The standalone `spdx3-validate --json <file>` CLI checks the same rules
with the same exit codes, but writes its report to *stdout*, only each
document's header line `ERROR:`-tagged (none for a file it cannot load), with
no `[sbom-invalid]` line.)

## Validate a wheel's embedded SBOM

For "is this wheel's SBOM valid" rather than a standalone document, run
**both** checks, the cheap structural one first -- a wheel can pass one
and fail the other:

```bash
loom verify-wheel dist/mypackage-1.0.0-py3-none-any.whl     # present, right place, name/version match
loom validate-wheel dist/mypackage-1.0.0-py3-none-any.whl   # schema/SHACL content check
```

Each prints one stdout line per wheel, `WHEEL=<name> STATUS=<status>`:
`ok`/`failed` for `verify-wheel`, `valid`/`skipped`/`failed` for
`validate-wheel` (a failure's reason is the `ERROR:` on stderr; its schema/SHACL
findings, then the `[sbom-invalid]` line, name the SBOM inside the wheel as
`<wheel>/<member>`, in a fixed order).
**Exit 0 is not always a clean pass.** A name/version mismatch in `verify-wheel`
is only a `WARNING:` (exit 0, still `STATUS=ok`) unless `--fail-on-mismatch` is
given: report any `WARNING:`, and add `--fail-on-mismatch` in CI.
`validate-wheel` on an SBOM in a format it has no validator for prints
`STATUS=skipped` and exits 0: report it as "not validated". A
`.spdx3.json` entry that is damaged (cut short, `NaN`, no JSON object) is
`STATUS=failed`, exit 1, on both commands (`[json-malformed]`): the user embeds
the SBOM again. So is any JSON entry not saved as UTF-8 (`[file-unreadable/not-utf8]`:
`SBOM is UTF-16, not UTF-8 as JSON requires; save it as UTF-8 and embed it
again`). When a `.spdx3.json` entry is still skipped (JSON of another format),
extract it to a temporary file (recipe: `references/examples.md`) and run `loom
fragment validate` on it.
A wheel with several `.dist-info/sboms/` entries needs `--sbom-filename NAME` on
either command, else an `ERROR:` listing the names to pass; none there is `[wheel-sbom-missing]`, exit 1.

A wheel Pitloom refuses gets one `ERROR:` ending `; wheel refused` and a
`[code]` (`wheel-unreadable`, `wheel-invalid`, `dist-info-missing`,
`dist-info-ambiguous`) and exit 1; the other wheels are still checked (a wheel
path that does not exist, `[input-not-found]`, or an unexpected, uncoded
`ERROR:` stops the batch instead). `verify-wheel` reads only the member names, the own
`.dist-info`'s `METADATA` and the embedded SBOM, and `validate-wheel` only the
names and the embedded SBOM, so they refuse a file that is not a ZIP, and a
wheel with one of those unreadable, two members with one name, a NUL in a name
or no single own `.dist-info` (where `wheel` and `generate` only warn,
`identity unknown`, and write an SBOM): a damaged other member does not fail
them. `WARNING: ... the file name names no
top-level .dist-info; using ...` (`[dist-info-conflict]`) means the file name
and the wheel's `.dist-info` disagree: report it.

### Presence/location only -- ask before validating content

A narrower request -- "is SBOM in correct location in the wheel", "does
this wheel have an SBOM", "where is the SBOM in this wheel" -- asks only
whether an SBOM is present and correctly placed, not whether it's valid.
Answer that with `verify-wheel` alone; do not also run `validate-wheel`
unasked. **Presence in the right place says nothing about content**, so
after reporting the `verify-wheel` result (and any `WARNING:`), ask: "Do you
also want me to check whether the SBOM content itself is valid (well-formed and
SPDX 3 conformant)?" Only run `validate-wheel` if they say yes.

**Non-interactive session (CI/batch, no human to answer):** don't block
waiting for a reply -- report the `verify-wheel` result, explicitly state
that content validity was not checked, and stop there, without running
`validate-wheel`.

A wheel that was embedded with `--allow-signed-wheel` has no `RECORD`
signature any more: if `verify-wheel`/`validate-wheel` passes but the user
expected the wheel to be signed, say so and remind them to re-sign (see
`sbom-generate`'s "Signed wheels"); never re-embed with the flag yourself.
Pitloom wheel SBOMs list the payload only (nothing under the wheel's own
`.dist-info`), so a missing `RECORD` file element is expected, not a defect.

Right after an embed, `loom embed-wheel dist/*.whl --project-dir .
--verify --validate` runs both checks in the same command
(`sbom-generate`'s "Embed an SBOM into a wheel" section): a pass prints no
line of its own, a failure the same `ERROR:` lines and exit 1, with the SBOM
already embedded. With `--sbom FILE --validate` an SPDX 3 file is validated
first: one that fails is refused and the wheel is not written (an `@graph`
that is not a list of objects is refused, `[sbom-invalid]`, even without
`--validate`). If the user
asked for `embed-wheel --allow-build`, always pass an explicit
`--build-timeout` (see `sbom-generate`'s "Choosing `--build-timeout`").

## An SBOM generated from a PyPI URL

`loom wheel`, `project` or `generate` on a `pypi.org/project/` page (Pitloom
0.24.0 or later) writes an ordinary SPDX 3 file: `loom fragment validate
<sbom-file>` applies, and a clean generated file passes. Its provenance record
on the main package (`download_url`, `version` and `verified_using` claims, as
an `Annotation` and as `Metadata provenance/2:` comment text) is nothing to fix; nor is a run record's `asked`, nor a yank in
`software_sourceInfo` (claim `source_info`), nor, for a local wheel too, two
SHA-256 hashes on that package (a Merkle root and the archive's, told apart by
`comment`). `verify-wheel`, `validate-wheel` and
`embed-wheel` take a local `.whl` file, never a URL (`ERROR: loom <command>: FILE=<file>: not a .whl file [target-wrong-format]`):
a wheel's own embedded SBOM is a different document from the one Pitloom writes
for the URL, and checking it needs the wheel on disk (do not download it
unasked; non-interactive: report that). Asked to validate "the SBOM of
<pypi-url>" with no file, hand off to `sbom-generate` first (the ask names the
URL, so generating is fine; add no flag), then validate its output. Detail
and the combined asks: `sbom-generate`'s "A PyPI URL".

## Report the result

- **Valid:** say so plainly; no need to reproduce validator output for a
  clean pass.
- **Invalid:** show the validator's error output (it already includes the
  failing JSON path and a description) and explain in plain language what
  it means, rather than just pasting the raw error. Do not attempt to
  auto-fix a hand-authored fragment's SPDX-shape errors without asking --
  the fix usually requires understanding intent (which relationship type
  was meant, which element a dangling reference should point to).

## See also

- `references/examples.md`: read it for copy-paste recipes, including
  multi-file and merged-graph validation.
  <https://github.com/bact/pitloom/blob/main/skills/sbom-validate/references/examples.md>
- `sbom-generate`: produces the SBOM this skill validates.
  <https://github.com/bact/pitloom/blob/main/skills/sbom-generate/SKILL.md>
- `sbom-enrich`: this skill is its mandatory post-merge check.
  <https://github.com/bact/pitloom/blob/main/skills/sbom-enrich/SKILL.md>
- `docs/resources.md`: SPDX 3 spec, ontology, JSON-LD and JSON Schema links
  (including the per-minor-version URL pattern), and the `spdx3-validate`
  validator this skill wraps.
  <https://bact.github.io/pitloom/resources/>
