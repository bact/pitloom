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
| a duplicate key is gone before validation | the last value wins | none for a record: `_sbom_format.py` refuses it in the JSON of a given SBOM file, not in the record inside `statement` |
| `NaN`, not JSON, is a `number` | passes after `json.loads` | the same: the SBOM's own JSON only |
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
- **The 3.1 draft has rules.** Its model (vendored, a draft) has 71
  `sh:sparql` rules on `Relationship`; 44 of them are for types 3.0.1 has.
  Wrong ends still pass for `trainedOn`, `hasDataFile`, `availableFrom`,
  `contains`, `descendantOf` and `generates` (no rule), for a scoped
  `dependsOn` (a rule on its class only), and at the `from` of a licence
  relationship. A test tool
  applies them, never a gate on users:
  [below](#the-31-drafts-relationship-end-rules). No shapes of our own are
  written.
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

## The 3.1 draft's relationship-end rules

`tests/_spdx31_relationship_ends.py` expands a 3.0.1 SBOM, renames
`rdf/3.0.1/terms/` to `rdf/3/terms/` and runs the rules with `pyshacl`, the
model's `rdfs:subClassOf` triples as the ontology graph. A rule reads only
the classes and `relationshipType` of a relationship and its ends, so each
distinct combination is checked once: `pyshacl` over a whole 3.5 MB SBOM
did not finish in 300 s, the reduced graph of a 0.9 MB one took seconds.

Of the 71 rules, 27 are for relationship types the 3.0.1 vocabulary does
not have, so 44 apply to a valid 3.0.1 SBOM. The two `createdBy` rules (two
of the 27) cannot fire at all: the 3.0.1 context reads the value
`createdBy` as the property `Core/createdBy`, not as a relationship type.

Measured 2026-12-25 with `pyshacl` 0.25.0, 0.30.0 and 0.40.2
(`tests/test_spdx31_relationship_ends.py`):

| SBOM | Finding |
| --- | --- |
| `loom wheel`, no extras | none |
| `loom wheel` with an extra, `loom project` with an extra | plain `hasOptionalDependency` needs class `LifecycleScopedRelationship` |
| `loom env` | plain `dependsOn` needs that class |
| model folder with a card | none (`trainedOn` has no rule) |
| one model file | no relationship to check |
| `loom.run` with datasets | `hasInput` from a `DatasetPackage` (needs `Build`, `DefinedProcess` or `Action`); `publishedBy` from a `DatasetPackage` (needs `Vulnerability`) |

The two class findings go when those relationships get that class (a
change under way elsewhere); the test reads the class from the SBOM and
passes either way. The `hasInput` and `publishedBy` findings are about
`from`, not the class. Both are also departures from the released 3.0.1
prose, where the `from` of `publishedBy` is a `Vulnerability` and that of
`hasInput` a `Build`
([FG-49, FG-50](../design/sbom-format-gaps-provenance.md)). A relationship
with no `from` or no `to` is reported too.

Read a finding with the draft in mind:

- The class rules ask for that exact class, not a subclass of it.
- A licence only imported (`https://spdx.org/licenses/MIT` in
  `SpdxDocument.import`) has no type in the graph and is refused.
- The draft's `hasInput` prose is widened to "`from` Element", but its rule
  still asks for a `Build`, `DefinedProcess` or `Action`: one of the two may
  change. Not checked with upstream.

## Kinds written and not validated

Measured 2026-12-25 by recording every `spdx3-validate` call made in the
test process during the whole suite (without `tests/scripts/action`;
runs in a subprocess are not seen): the element types, relationship types
and record kinds of the files checked.

- One kind `src/pitloom` writes was in no checked file: a
  `hasOptionalDependency` relationship. Its tests
  (`test_dep_scope.py`, `test_deps_extras_edges.py`,
  `test_deps_enrichment_purl_license.py`, `lock/test_extra_pins.py`,
  `test_author_surfaces.py`, `test_requirements_file_surfaces.py`,
  `test_dependency_spelling_surfaces.py`, `test_joined_extra_surfaces.py`)
  did not call `assert_spdx3_valid`; the last now does, on each route.
- Every other relationship type, element type and record kind written was
  in at least one checked file.
- Not measured: a nested object (`Hash`, `ExternalRef`,
  `ExternalIdentifier`, `DictionaryEntry`) kind by kind, and a property
  on a kind already seen.
