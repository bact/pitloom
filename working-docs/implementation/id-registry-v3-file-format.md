---
Created: 2026-11-30
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Loom ID registry v3: sections 6-7, file format and lookup table

See also: [id-registry-v3.md](id-registry-v3.md) (the design; this
file is its sections 6 and 7, split out for size, numbering kept),
[id-registry-v3-model-and-api.md](id-registry-v3-model-and-api.md) (sections 4-5),
[id-registry-v3-build-notes.md](id-registry-v3-build-notes.md),
[id-registry-v3-rollout.md](id-registry-v3-rollout.md).

## 6. File format, version 3 (4 since #407)

As `save()` writes it (keys sorted at every level):

```json
{
  "elements": {
    "ai_AIPackage": {"tiny": {"sha256": "...", "spdxId": "...#AIPackage-4"}},
    "dataset_DatasetPackage": {"data/train": {"spdxId": "...#DatasetPackage-5"}},
    "software_File": {
      "src/demo": {"spdxId": "...#File-1"},
      "src/demo/x.py": {"sha256": "...", "spdxId": "...#File-6"}
    },
    "software_Package": {"requests": {"spdxId": "...#Package-3"}}
  },
  "id_counters": {"AIPackage": 4, "DatasetPackage": 5, "File": 6, "Package": 3},
  "namespace": "https://spdx.org/spdxdocs/demo-<uuid>",
  "project_root": ".",
  "version": 3
}
```

- Nested by type, as v2's `entities` was. Top-level keys are exactly
  `elements`, `id_counters`, `namespace`, `project_root`, `version`; any
  other is rejected.
- `id_counters` (I8) is required, `{}` in a registry that never minted or
  read an id of its namespace. A key is an id prefix as a mint writes it
  (`iri_segment` output: `File`, `Package`, ...; any prefix, since the
  library's `register()` takes any type); a value is a whole number from 1
  to 2^53 - 1 (the largest integer RFC 8785 writes as a number). A
  non-object, a key no mint could write, a boolean, zero, a negative, a
  float, a string or a larger number is rejected. A counter below a held
  id's number is read as that number, not rejected. In the example above
  `File-2` to `File-5` were issued once and have left the table. A mint
  past 2^53 - 1 is a `ValueError`; a harvested id with a larger number, a
  leading zero or non-ASCII digits is not a mint's shape and reserves
  nothing.
- `project_root` (D9) is required: a POSIX path relative to the registry
  file's directory (`..` allowed, e.g. a registry in `build/`). A
  non-string, `""`, a backslash, an absolute POSIX path or a Windows
  drive/UNC form raises `registry_file_error`. It is written with
  realpath on both sides and `.as_posix()`.
- `sha256` is omitted when absent, never written as `null`. `load()`
  rejects `null`, `""` or a non-string value, and any entry key other
  than `spdxId`/`sha256`.
- `load()` keeps every existing failure path unchanged: not found,
  unreadable, bad JSON (parsed from bytes, so a UTF-8 BOM still works),
  not an object, namespace, version, malformed entry, and a duplicate,
  which here means the same key after `_element_key` canonicalisation.
- Version error (D10), one `ERROR:` on every surface (version 4 and later
  wording; a v2 file says `version 2`):

  ```text
  ID registry file <path>: version 3, expected 4 (no migration support -- delete it and re-run `loom id generate` or `loom id import`)
  ```

### 6.1 Package keys (Q-D, version 4)

Built in #407. Version 4 differs from 3 only in the `software_Package` key:
`<PEP 503 name>[@<canonical PEP 440 version>]` (`package_key` in
`id_registry/_types.py`, re-exported from `keys.py`). Rulings (user,
2026-10-30):

- D1: a range dependency is keyed by the version the SBOM states (resolved
  from the lock file or the environment), not by its range.
- D2: no migration; a v3 file is the D10 `ERROR:` (above), never rewritten.
- D3: a `project` run of a dynamic-version project states `unknown` and keys
  its own package bare; a wheel or hook run states the version: two ids,
  documented in `docs/id-registry-keys.md`.
- D4: local and dev versions are distinct releases (`1.0+cu121` is not `1.0`).
- D5: old releases are never pruned.
- D6: the version part is `canonicalize_version` of
  `pitloom.core.pep440.parse_version` (bounded), the text as given when it
  does not parse, NFC; the bare key only for no stated version (`unknown`,
  `NOASSERTION`, blank). A bare key never matches a versioned one, with no
  fallback and no table scan. `@` and `%` in a non-PEP 508 name are written
  `%40`, `%25`, so the first `@` separates. Rejected: purl as the key (a
  second spelling of the same two facts), exact pins only (ranges would
  share ids), stripping local or dev labels.

`_element_key` rebuilds a package key from what it states
(`split_package_key`), so a load, `-e`, `get` and `register` normalise one
key to one fixed point (v3 stored `-e Requests@2.31.0` as `requests@2-31-0`).
The lookup (`IdRegistrySession.lookup_package`) records the key it used, and
harvest, `id import` and a merged fragment derive the same key from the
element's name and `software_packageVersion` (`_ambiguous._element_key_of`);
a drift test holds the two equal. `document.build` resolves and groups the
dependency strings once (`_dep_groups.group_dependencies`), before the
lookups, and both the pre-resolution and `add_dependencies` use those
groups: resolving twice repeated the conflict `WARNING:` lines and could let
two identity rules drift. Two versions of one dependency in one document are
two keys now, no longer an ambiguous name.

## 7. Lookup table after v3 (every caller)

| Caller (v2 anchor) | Type | Candidate names, in order | Gate |
| --- | --- | --- | --- |
| Project file (`_document_files.py`) | `software_File` | `keys.file_lookup_key` (path key, layout alias) | sha256 |
| Directory (`_document_files.py`) | `software_File` | directory path | none |
| Own, dependency, phantom package (`_package_ids.py`); deployed package (`_document_deployed.py`) | `software_Package` | `package_key(name, version)` (6.1) | none |
| AI model in a project or wheel (`ai.py`) | `ai_AIPackage` | its own `software_File`'s key | sha256 |
| `loom model` / `enrich` (`assemble/_model_generator.py`) | `ai_AIPackage` | `artifact_key(path=, name=stem)` | sha256 |
| loom model (`_loom_active_run.py`, `set_model`; 8.4) | `ai_AIPackage` | path key of `path=` (else name), at `finalize()` | sha256 of the `path=` file if it is a regular file, else none |
| loom script (`_loom_active_run.py`) | `software_File` | D9 key (8.3) | sha256 |
| loom dataset package (new) | `dataset_DatasetPackage` | path key if it exists, else the caller's string | digest (file sha256 / Merkle root); hash-less pin hits any content |
| loom dataset file (new, single-file dataset) | `software_File` | D9 key (8.3) | sha256 |

**Who writes the registry.** `id generate`/`id import`; the auto-harvest
in `_sync_registry` (`assemble/_generators_shared.py`), which excludes unhashed
`ai_AIPackage` and every `dataset_DatasetPackage` (D15); and, new, loom's
`finalize()`, which writes only `(ai_AIPackage, name, sha256)` on a gated
miss (D13). Loom never writes dataset, file or script entries.
