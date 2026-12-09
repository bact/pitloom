---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: what changed since 0.25.2

See also: [Metadata provenance](metadata-provenance.md) for the statements
and the claim form, [source outcomes](metadata-provenance-source-outcomes.md)
and [the run record](metadata-provenance-run-record.md).

The provenance annotations and comment lines of the next release differ from
those of Pitloom 0.25.2. No backward compatibility is kept: Pitloom writes
only the new form, and a consumer that reads the 0.25.2 form must change.
`loom merge` keeps a statement of the old form from an older fragment as it
is: it is carried into the merged SBOM, neither read nor converted, and no
line says so.

## Statements, comment lines and settings

| What | 0.25.2 | Now |
| --- | --- | --- |
| Schema address | `https://pitloom.dev/provenance/fields/1` | `https://bact.github.io/pitloom/provenance/fields/2` (`conflict/1`, `artifact-metadata/2` at the new address too) |
| `[tool.pitloom.provenance] schema` | `"pitloom/1"` | `"pitloom/2"`; `"pitloom/1"` stops the run with `ERROR: ... [config-invalid]` |
| `fields` statement | one map, `fields`, of entries `source`, `location`, `method`, `note` | `field` (claim records: `source`, `kind`, `location`, `container`, `asserter`, `method`, `technique`, `basis`, ...), `legacy` (entries of the 0.25.2 form, such as a licence), `stand_in`, `source_outcome` |
| Run record | none | one statement of kind `run` per SBOM |
| Comment line | `Metadata provenance:` | `Metadata provenance/2:` for claims; `Metadata provenance:` for `legacy` entries only; a model not read in full adds `Source outcome/1:` lines |
| Conflict candidate `source` (name, version, dependency version) | `Source: setup.py \| Field: setup(name=...)` | `Source: setup.py \| Kind: manifest \| Location: name \| Asserter: originator \| Method: parsed \| Technique: call-keyword \| Basis: declared`; a licence candidate keeps the 0.25.2 form |
| Unification record | `unification/1`, key `fragments` | `unification/2`, key `fragment` |
| `Method:` words | `resolved_lockfile`, `pinned_requirements`, ... | a `Kind` or `Technique`: see [what the `method` values mean](metadata-provenance.md#what-the-method-values-mean) |

## Keys

| Element | 0.25.2 key | Now |
| --- | --- | --- |
| Main package | `authors` | `author` |
| Main package | `urls` | `project_url.<label>`, one per URL label |
| Main package | `dependencies`, `locked_dependencies` | `dependency`, `locked_dependency` |
| Dependency | `originatedBy` | `author` |
| Dependency | `software_attributionText` | `attribution_text`, under `legacy` |
| Dependency | `dependencies` | `dependency` |
| Dependency | `declared_constraint` | none: no element holds the requirement text |
| Dependency | `version` (a `note`) | `version`, a claim (`Kind: environment`, `lock-file` or `pin-file`) |
| AI model | `hyperparameters.<key>`, `properties.<key>` | `hyperparameter.<key>`, `property.<key>` |
| AI model | `inputs`, `outputs`, `datasets`, `originators` | `input`, `output`, `dataset`, `originator` |
| AI model | `format_version`, `framework` | none |
| Artefact metadata | `labels`, `archive_contents` | `label`, `archive_content` |

## Example

A dependency's authors, read from the installed environment. 0.25.2:

```json
{
  "fields": {
    "originatedBy": {
      "package": "requests",
      "source": "installed metadata"
    }
  },
  "kind": "fields",
  "schema": "https://pitloom.dev/provenance/fields/1"
}
```

```text
Metadata provenance: originatedBy: Source: installed metadata | Package: requests
```

Now:

```json
{
  "field": {
    "author": {
      "asserter": "originator",
      "basis": "declared",
      "kind": "environment",
      "package": "requests",
      "source": "installed metadata"
    }
  },
  "kind": "fields",
  "schema": "https://bact.github.io/pitloom/provenance/fields/2"
}
```

```text
Metadata provenance/2: author: Source: installed metadata | Kind: environment | Package: requests | Asserter: originator | Basis: declared
```

## Options and message codes

| What | 0.25.2 | Now |
| --- | --- | --- |
| Flag | `--content-type-method` | `--content-type-detector`; the old flag exits 2 (`unrecognized arguments`) |
| Config key | `[tool.pitloom.content-type] method` | `detector`; the old key is not read, and its `[config-unknown-key]` warning names the new one |
| Fragment entry key | `role` | `describes`; as for `method` |
| Message code of a cap the run record names | `[over-cap]` | `[over-cap/<setting>]`: `dataset-hash-size`, `model-extract-size`, `size-number-limit`, `reader-model-limit`, `reader-field-limit` ([files](message-codes-files.md)); a filter on the bare `[over-cap]` misses them |
