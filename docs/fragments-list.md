---
Created: 2026-12-26
Last-Modified: 2026-12-26
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# List configured fragments

See also: [SBOM fragments](fragments.md) (merge),
[Validate an SPDX 3 document](fragments-validate.md).

```bash
loom fragment list
loom fragment list --project-dir path/to/project
```

Reads `[tool.pitloom.fragment]` from that directory's `pyproject.toml`
(default: cwd) and prints one line per configured fragment (`DESCRIBES` is
the entry's `describes` label; the earlier key `role` is no longer read):

```text
PATH=fragments/model.spdx3.json DESCRIBES=ai_model REQUIRED=false EXISTS=true ELEMENTS=42 SHA256=match MODIFIED=2026-09-10T12:00:00+00:00 SAME_DOCUMENT=false
```

`ELEMENTS` is the fragment's `@graph` entry count -- `1` for one element
alone, with no `@graph` key, `0` for a JSON object with neither, `-` if the file is
missing, unreadable, or holds no JSON object; `SHA256` is
`-`/`unknown`/`match`/`mismatch` depending on whether a `sha256` is
configured and, if so, whether the file could be checked -- display
only, not yet enforced before merge; `SAME_DOCUMENT` is `true` when the
fragment is the document a `loom project` build of the directory would
merge it into (an earlier SBOM of the project), `-` if the file could not
be read or the project's own metadata cannot be (one `WARNING:`).
A missing or broken fragment logs the same `WARNING:` as a real build
would, read by the same reader (a required fragment holding an integer
beyond +-(2**53 - 1) is rejected here too). Exits non-zero only when a
`required = true` fragment is missing, unreadable, fails to parse as valid
SPDX 3 JSON-LD, or is that same document -- the same conditions that would
also fail an actual build (see [Merge fragments](fragments.md#merge-fragments)); a
non-required missing fragment is informational only. A `SHA256` mismatch is
informational too, said once as
`WARNING: FILE=<file>: SHA-256 <sha256> does not match the configured <declared> [fragment-digest-invalid]`.
