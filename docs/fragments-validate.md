---
Created: 2026-12-25
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Validate an SPDX 3 document

See also: [SBOM fragments](fragments.md) (merge, list),
[SBOMs in wheels](wheel-sbom.md) (`validate-wheel`).

```bash
loom fragment validate combined.spdx3.json
loom fragment validate base.spdx3.json fragment.spdx3.json  # + merged-graph check
```

Checks JSON Schema and SHACL conformance via
[`spdx3-validate`](https://pypi.org/project/spdx3-validate/)'s library
API (requires the `validate` extra, see [Installation](cli.md#installation)).
Works on any SPDX 3 JSON document, not just Pitloom's own output. Passing
more than one path also validates the graph formed by merging them, which
catches type errors across `ExternalMap` references -- pass `--no-merge`
to skip that and check each document only in isolation. Non-zero exit reports every
finding to stderr, each line
`ERROR: loom fragment validate: spdx3-validate: <line>` -- a SHACL
violation's Severity/Source Shape/Focus Node breakdown spans several lines, not
just one, and a finding given twice is said once. Each document then gets one
coded `ERROR: FILE=<file>: not valid SPDX 3 (<number> finding(s) above)
[sbom-invalid]` line (`ERROR: the SBOMs together are not valid SPDX 3 (<number>
finding(s) above) [sbom-invalid]` for the merged graph), and no empty `ERROR:`
line. A file that cannot be read (`[file-unreadable]`), is over 50 MiB or
20 million JSON values ([`[over-cap]`](message-codes-files.md#over-cap)), or holds no JSON object
(`[json-malformed]`), gets that one line, each such file its own, and no
document is checked. The values are counted without a parse, as the commas,
colons and opening brackets of the text, also those inside strings: about three
times the number of values in an SBOM of Pitloom. Another document the validator could not load says why the
same way, then ends
`could not be validated; spdx3-validate says why above`. See
[Message codes: SBOM fragments](message-codes-fragments.md#sbom-invalid).

The validator downloads the SPDX 3 context, schema and shapes from `spdx.org`,
which redirects to `spdx.github.io`, on every run. When it cannot, the line is
`FILE=<file>: not checked, a file the check needs was not downloaded; spdx3-validate says why above`
([`validation-network-failed`](message-codes-network.md#validation-network-failed)):
the exit code is 1, but the SBOM was not checked and may be valid. When
something else comes in place of one of the files (the sign-in page of a
network, a page of a proxy, an empty or cut file), the line is
`FILE=<file>: not checked, what spdx.org returned is not the SPDX 3 file needed; a sign-in or proxy page may have answered`
([`validation-network-failed/replaced`](message-codes-network.md#validation-network-failedreplaced)),
exit code 1 too. Pitloom looks at what the files hold, not at a checksum, so a
mirror that answers for `spdx.org` works.

`FILE=<file> STATUS=valid` lines are printed only when every check
passes: if only the merged check fails, no document gets one, though each
is valid on its own.

A comment line that starts `Source: `, holds a `Kind`, `Asserter` or `Basis`
segment and does not read as a claim string
(see [Metadata provenance](metadata-provenance.md)) gets one `WARNING:` per
file ([`fragment-invalid/claim-string`](message-codes-fragments.md#fragment-invalidclaim-string));
it does not change the exit status.

**The merged check can fail two valid SBOMs.** spdx3-validate builds the
merged graph by joining the documents' blank nodes, which are local to
each file, by their labels. Two valid SBOMs whose `created` times differ
(two Pitloom runs at different times, each with its own
`_:CreationInfo0`) then fail the merged check with `More than 1 values on
... _:CreationInfo0` (`sh:MaxCountConstraintComponent` on `created`),
exit 1. To check several separate SBOMs, pass `--no-merge`. To check a
base SBOM and its fragments together, validate the output of [`loom
merge`](fragments.md#merge-fragments) (or of a `loom project` build that merges them):
it gives each `CreationInfo` an id of its own and validates.

A Pitloom enrichment fragment names its base SBOM's ids directly, with no
`ExternalMap`, so it usually fails on its own and paired with its base,
even when it is correct: validate the merged SBOM instead.
