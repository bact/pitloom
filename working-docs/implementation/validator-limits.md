---
Created: 2026-12-25
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# What the validators do not see

See also: [claim-schema-generator.md](claim-schema-generator.md).

Measured 2026-12-25 with `jsonschema` 4.26.0 (also the tests at 4.21.1,
the least `spdx3-validate` accepts) and `spdx3-validate` 0.0.7 on the
SPDX 3.0.1 files of `tests/fixtures/spdx-model/`. Each gap below is a
test of `tests/test_validator_limits.py` unless it says otherwise.

An SPDX 3 serialisation takes two checks: structure (SPDX 3 JSON Schema)
and meaning (SHACL shapes of the OWL ontology). A claim record is a third
thing, JSON text in `statement` or `comment`: only its own schema
(`docs/provenance/`, checked with `jsonschema`) and Pitloom's readers
see it.

## `jsonschema` (claim records)

| Gap | Measured | Pitloom's own check |
| --- | --- | --- |
| `format` is not checked without a format checker | `"nonsense"` passes `format: ipv4` | none needed: the generated schemas use no `format` |
| a keyword the draft does not know is ignored, also by `check_schema` | `requried` passes `{}` | the tests' `_json_schema_subset.py` raises on an unknown keyword |
| a `$ref` to another document is fetched by default (deprecated behaviour) | with an empty `referencing.Registry`, unresolvable | a test holds the published schemas to `#/` references |
| `1.0` is an `integer` (draft 2020-12) | passes | none |
| a duplicate key is gone before validation | the last value wins | an SBOM file the user gives (`_sbom_format.py`) refuses it; a fragment merge reads with plain `json.loads` |
| `NaN`, not JSON, is a `number` | passes after `json.loads` | the same file refuses it |
| a number too large or too precise is changed before validation | `1e400` is infinity; `9007199254740993.0` loses 1 | none; canonical JSON writes counts only up to the safe range |

What a schema cannot say about our records (rules across keys, order,
counts) is listed on [the generator's
page](claim-schema-generator.md#checks-the-schemas-cannot-express).

## `spdx3-validate` (the SBOM)

Types are checked in general: `suppliedBy` a Tool, `originatedBy` a
Package, a `to` naming a `CreationInfo`, and an id nothing has are refused
(SHACL, `sh:class`). The gaps:

- **No relationship end is checked by type, for any relationship type.**
  The 3.0.1 shape of `Relationship` asks for an `Element` at both ends;
  what a `relationshipType` requires is prose. Accepted:
  `hasDeclaredLicense` to a `SimpleLicensingText`, a Package or a Tool, or
  from a Tool; `hasConcludedLicense` to a Package; `publishedBy` to a
  Package from a Package; `hasInput` from a Package; `hasDataFile` to a
  Person; `availableFrom` a Package; `trainedOn` Package to Package (the
  3.0.1 text of `trainedOn` names only `Element`).
  Pitloom's check: a fragment merge refuses wrong ends of the two licence
  relationships (`_fragments_license_ranges.py`) and wrong types of
  reference properties (`_fragments_reference_types.py`). No other
  relationship type is checked anywhere.
- **The 3.1 draft has rules.** Its
  [model](https://spdx.github.io/spdx-spec/v3.1-dev/rdf/spdx-model.ttl)
  (read 2026-12-25) has `sh:sparql` rules on `Relationship` for many
  types, not for `trainedOn`, `hasDataFile` or `availableFrom`. Planned:
  a later change applies them in a test with `pyshacl`, as a test tool,
  never a gate on users. No shapes of our own are written.
- **An imported id has no type**: listed in `SpdxDocument.import`, it
  passes anywhere.
- **A record in `statement` or `comment` is opaque.** `loom fragment
  validate` adds a check of claim strings; a merge reads the records and
  warns.
- **The merged check can fail two valid SBOMs** (blank nodes join by
  label; [fragments](../../docs/fragments.md)).

Each half misses what the other finds:

| Case | JSON Schema | SHACL |
| --- | --- | --- |
| `suppliedBy` a Tool | accepts (an id is a string) | refuses |
| an unknown property on an element | refuses | accepts (the context gives the key no meaning) |

`pyshacl` is not a direct dependency: no test imports it.

## Which SBOM tests run `assert_spdx3_valid`

See [the list below](#kinds-written-and-not-validated).

## Kinds written and not validated

