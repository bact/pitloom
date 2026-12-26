---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# SPDX model snapshots (offline validation)

Unmodified copies of the SPDX 3.0.1 machine-readable model, in the layout
`spdx3-validate` expects for `model_dir` (`<model_dir>/v3.0.1/`). Tests
validate SBOMs against them without network access.

See also: [fixtures README](../README.md).

## Files

| File | Source |
|---|---|
| `v3.0.1/spdx-context.jsonld` | <https://spdx.org/rdf/3.0.1/spdx-context.jsonld> |
| `v3.0.1/spdx-model.ttl` | <https://spdx.org/rdf/3.0.1/spdx-model.ttl> |
| `v3.0.1/spdx-json-schema.json` | <https://spdx.org/schema/3.0.1/spdx-json-schema.json> |

`v3.0.1/SHA256SUMS` records the checksums; tests compare the files to it.
Never edit the files by hand: `spdx-json-schema.json` uses CRLF line endings,
kept by `-text` in `.gitattributes`.

## SPDX 3.1 draft model

`v3.1-dev/spdx-model.ttl` is an unmodified copy of
<https://spdx.github.io/spdx-spec/v3.1-dev/rdf/spdx-model.ttl>, retrieved
2026-12-25; SHA-256 (also in `v3.1-dev/SHA256SUMS`):

```text
19221054687ab80f5f8ef7e5ec8c86339e400e8c5442e662a0766ce8b6ae4335
```

A **draft**, not a release. Only `tests/_spdx31_relationship_ends.py` reads
it, for its `sh:sparql` rules on `Relationship` and its class hierarchy. It
is not a `model_dir` of `spdx3-validate`. To refresh it, download the file
again and update the date, the digest here and in `SHA256SUMS`, and the
expected findings of `tests/test_spdx31_relationship_ends.py`.

## Copyright and licence

```text
SPDX-FileCopyrightText: 2010-2024 The Linux Foundation and its Contributors
SPDX-License-Identifier: Community-Spec-1.0
```

The draft file states `Copyright (C) 2026 SPDX Project` and the same
licence; `v3.1-dev/LICENSE` is a copy of the licence text.

The SPDX Specification, including these files, is provided under the
Community Specification License 1.0 (`v3.0.1/LICENSE`). Portions of the
specification from copyright holders who did not contribute under that
licence are provided under CC-BY-3.0; see the upstream
[LICENSE](https://github.com/spdx/spdx-spec/blob/development/v3.0.1/LICENSE).

The files are excluded from the sdist. This README and `SHA256SUMS` are
Pitloom's own and are CC0-1.0.
