---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The generator of the claim schemas and term pages

See also:
[pull-requests.md](../design/provenance-taxonomy/wiring-step-9/pull-requests.md)
(the plan row this builds),
[generated/README.md](../design/provenance-taxonomy/generated/README.md)
(the output) and
[generated/checks.md](../design/provenance-taxonomy/generated/checks.md)
(each check, said or not, as the code stands).

`scripts/generate_claim_schemas.py` writes, from the public names of
`pitloom.core.claim`, one JSON Schema (draft 2020-12) per record kind and
one Markdown page per vocabulary, under
`working-docs/design/provenance-taxonomy/generated/`. `--check` writes
nothing and exits 1 with one `ERROR:` line per stale, oversize or orphan
file. Nothing is published: the pages move under `docs/` in a later step.

## Which tool: what was weighed

| Candidate | Schemas | Term pages | Verdict |
| --- | --- | --- | --- |
| Hand-written code over the registries | every keyword chosen; the rules are transcribed once and held to the checks by tests | plain Markdown | **built**: no dependency |
| `pydantic` (`TypeAdapter(...).json_schema()`) | measured, below: describes the dataclass, not the written JSON | none | no gain |
| `dataclasses-json`, `marshmallow-dataclass` and alike | not measured; same source (the dataclass), so the same gap: the written keys, their order and the pair rules live in the writers and checks, not in the field types | none | not adopted |
| LinkML as the source of truth | generates JSON Schema, SHACL and pages from one YAML model; closed lists as enums; a conditional rule needs its `rules` block, which its JSON Schema generator covers in part | generates pages | an option with a cost: the registries move out of Python into YAML, and `core/claim` is generated or kept in step by a second check. Not adopted |
| SHACL as the source of truth | fits RDF, and the owner's SPDX model tooling; the statements are JSON strings inside an Annotation, not RDF, so a shape reaches them only after a mapping that does not exist | none | an option for the day the records are RDF. Not adopted |
| A docs plugin for the term pages (`mkdocs-gen-files`, `mkdocs-macros`) | - | renders at site build, so no file to review or to `--check`; a docs-only dependency | not adopted: the pages are 19 small tables |

LinkML and SHACL were not installed or run. Either is a broad choice that
needs the owner's word; the hand-written generator does not close it: the
registries stay the single source.

### Measured: pydantic on the fields statement

One candidate, one schema, in a throwaway environment outside the
repository (pydantic 2.14.4, pydantic-core 2.50.5, Python 3.13.18);
nothing was added to `pyproject.toml`.

| Asked | Found |
| --- | --- |
| The written JSON (snake_case, singular keys)? | No. `TypeAdapter(Claim)` gives the dataclass: `field`, `element`, a nested `source` object with `label`, plural `resolutions` and `expansions`, a nested `change` object. The record writes `source`, `kind`, `location`, `resolution`, `expansion`, `change`, `written` flat |
| The statement? | No. `FieldsStatement` is the parsed shape (`claims`, `claim_lists`, `stand_ins`, `outcomes`, `problems`), not `schema`, `kind`, `field`, `legacy`, `stand_in`, `source_outcome` |
| Closed lists? | Only for a `Literal` field (`asserter`, `basis`, `method`, `kind`). `technique`, `reason` and `rule` are `str` in the dataclass, so plain strings |
| Required keys? | `field` alone; every other key is `anyOf [..., null]` with a `null` default. The record requires `asserter` and `basis` and writes no `null` |
| Conditional rules ("`tool` when the method is `matched`")? | None: no `if`, `then` or `dependentRequired` |
| `additionalProperties: false`? | Absent. `extra="forbid"` gave it only on a class declared again as a pydantic dataclass |
| `$schema`, `$id`, key order? | No `$schema`, no `$id`; the order of the declaration |

A model class written by hand to match the JSON would close the first
four gaps and none of the rest, and would be a second copy of the keys.

## What is built

- `scripts/generate_claim_schemas.py` (the command) and
  `scripts/claim_schemas/` (`parts`, `claim`, `records`, `layout`,
  `checks`, `terms`, `pages`).
- Five schemas: `fields-2`, `run-1`, `conflict-2`, `unification-2`
  (`$id`: the marker plus `/schema.json`) and `source-outcome` (a string
  with a `pattern`; no marker of its own, so no `$id`).
- Each object is closed (`additionalProperties: false`); each closed list
  is the registry's tuple, in the registry's order; required keys;
  conditional rules as `if`/`then`, `dependentRequired`, `contains`.
- Simple tables are derived by calling the code (`ALLOWED_PAIRS`,
  `default_basis`, `effective_method`, `TECHNIQUES`, `licence_slot`,
  `outcome_problems`). A rule that is prose in the code is transcribed,
  tagged with its problem codes, and held to the check by a grid test
  (`tests/scripts/test_claim_schemas_rules.py`): schema and check agree
  on every claim, candidate and outcome of the grid.
- A key the generator does not know, or a problem code it has not
  classed, stops it (exit 2): a new key or code cannot pass unseen. A
  claim key is typed in `claim.py` or listed in its `PLAIN_KEYS` (any
  string); one in neither stops it too.
- Output: sorted keys, ASCII, LF, one final newline, no date; each file
  at most 500 lines and 30,720 bytes (the largest: `conflict-2`, 477
  lines, its lines wrapped at 100 columns since a candidate has every key
  of a claim).
- 20 term pages (19 vocabularies and an index), `checks.md`, `README.md`.

Small changes outside `scripts/`: `pitloom.core.claim.conflict` (a
public module naming the conflict statement's writer, reader and key
sets; `core/claim/__init__.py` is at 500 lines), three constants of
`assemble/spdx3/_run_record_check.py` made public (`SETTING_VALUE_SHAPES`,
`DEFAULT_FIELDS`) and named, with the key sets (`ASKED_KEYS` too) and
the check, by the public module `pitloom.assemble.spdx3.run_record_check`,
which the generator imports; and one `.gitattributes` line, so that the
generated folder is checked out with LF on Windows too (the drift-guard
test compares bytes, read with `read_bytes`).

## Checks the schemas cannot express

[generated/checks.md](../design/provenance-taxonomy/generated/checks.md)
is the list, regenerated with the code. At this commit, of 79 problem
codes: 61 said, 8 in part, 10 not. `change-empty` counts as said:
`minItems` 1 refuses `change: []`, the one way a record holds an empty
change (the reader's code for it is `value-not-in-list`).

Not said:

- `grade-pair-repeated`: compares the pairs of two grades.
- `key-in-both-maps`: compares the keys of two maps.
- `key-not-string`, `rule-repeated`: cannot occur in parsed JSON.
- `numbering-gap`: the one-line string of a claim has no schema.
- `slot-not-of-field`: compares a candidate's `slot` with the `field`.
- `tool-differs`: a record writes one `tool`.
- `value-in-two-lists`, `value-is-word-of-other`, `vocabulary-not-kebab`:
  rules of the vocabularies, not of a record.

In part:

- `technique-not-kebab`: said for a claim's `technique` (an `enum`); the
  `technique` of an `agrees` entry is any string.
- `bad-separator`, `empty-string`, `no-key`, `repeated-key`: said for a
  source outcome by its `pattern`; the claim string has no schema.
- `grade-pair-invalid`: a place past the last candidate is not said.
- `rule-slot-not-of-field`: said for the field `license` only.
- `selected-repeated`: one `selected` in the declared licence slot and one
  elsewhere, not one per slot.

With no code:

- The order of an object's keys (RFC 8785) and of a sorted list.
- A `Location` of several keys in a source outcome has two at least.
- The `criterion` of a unification record is any string.
- An entry of `legacy` is any object.
- An `asked` text of a run record is any string of its length; the
  check also refuses one that is not printable.
- A `pattern` ends in `$`: Python's `jsonschema` (4.26.0, measured) lets
  `$` match before a final line feed, so a source outcome string ending
  in LF passes it where the code's `fullmatch` refuses it; an ECMA-262
  validator refuses it, as JSON Schema asks.
- Stricter than the merge: `run_record_is_valid` accepts a run record
  with no `schema` key (measured); the schema refuses it.
- Neither the model's check nor the schema refuses an `agrees` entry
  whose asserter and basis are no allowed pair (measured: an `ai-agent`
  entry with basis `measured`): a finding for the claim model, listed
  as P13 in
  [deferred.md](../design/provenance-taxonomy/wiring-step-9/deferred.md).
- Narrower than the reader: an empty `resolution` or `expansion` list
  is refused; `1.0` is an integer to JSON Schema.

## Terms without a definition (gate G6)

152 terms in 18 vocabularies; 114 have no definition in the code. Only
the 38 techniques (34 and 4 stand-ins) have one
(`Technique.definition`), copied verbatim. No
registry holds a since-version, so no page has one. No definition was
written here. The 114:

- `asserter` (5): `originator`, `sbom-tool`, `other-party`, `ai-agent`,
  `sbom-author`
- `basis` (6): `declared`, `measured`, `detected`, `inferred`,
  `lower-bound`, `not-measured`
- `basis-reserved` (1): `withheld`
- `candidate-status` (3): `selected`, `coexisting`, `passed-over`
- `change-kind` (6): `form`, `respelled`, `expanded`, `cut`, `escaped`,
  `split`
- `conclusion-rule` (8): `variant-default`, `narrowed`, `text-variant`,
  `stated-twin`, `stated-tie`, `stated-agrees`, `statements-agree`,
  `sole-statement`
- `grade` (2): `compatible`, `incompatible`
- `method-class` (5): `read`, `parsed`, `matched`, `derived`,
  `synthesized`
- `no-claim-reason` (6): `several-texts`, `partial-notice`, `near-miss`,
  `tie-unbroken`, `no-match`, `names-no-license`
- `no-conclusion-reason` (6): `no-statement`, `differs`,
  `relation-unknown`, `notice-not-agreed`, `not-combined`,
  `statement-blocks`
- `outcome` (6): `used`, `unavailable`, `refused`, `failed`,
  `inconclusive`, `partial`
- `reason` (21): `over-dataset-hash-size`, `over-model-extract-size`,
  `over-size-number-limit`, `download-timeout`,
  `download-network-failed`, `lfs-pointer`, `file-unreadable`,
  `dir-unlistable`, `reader-not-run`, `outside-project`, `tool-missing`,
  `access-denied`, `tool-incompatible`, `over-hub-timeout`,
  `over-hub-fetch-limit`, `address-refused`, `over-reader-field-limit`,
  `over-reader-model-limit`, `source-malformed`, `format-unsupported`,
  `entry-unsupported` (the four reader reasons since #728;
  `entry-unsupported` was `entry-unusable` until 2026-12-16;
  `outside-project` left the code on 2026-12-23, R-76)
- `reason-class` (6): `fault`, `limit`, `policy`, `denied`, `reference`,
  `not-able`
- `eligibility-rule` (1): `not-comparable`
- `selection-rule` (10): `strength`, `synthesized-yields`, `basis-order`,
  `explicit-pin`, `source-order`, `latest`, `running-environment`,
  `default-branch`, `tie-break`, `no-rule`
- `source-kind` (18): `manifest`, `build-backend`, `core-metadata`,
  `lock-file`, `pin-file`, `package-file`, `artifact-content`,
  `artifact-name`, `pointer`, `card`, `repository`, `linked-document`,
  `registry`, `environment`, `config`, `caller`, `session`, `fragment`
- `value-strength` (4): `absent`, `placeholder`, `none`, `real`

## Left as found (not ruled here)

- **`not-able` or `unable`**: the code's sixth reason class is
  `not-able`; the owner ruled `unable` (step 9 Q18, 2026-12-09), not
  yet in the code. The page is generated from the code; `_reasons.py` is
  not edited.
- **The six no-claim reasons have no class** in the code
  (`REASON_TO_CLASS`); their page has no class column.
- **A page per vocabulary**, where Q4 (ruled A) names a page per term.
- **Closed schemas and later words**: every closed list is an `enum`,
  and the `setting` map of `run/1` is closed, so a published schema
  refuses a word or a setting added later. Step 9 Q5 is ruled: "After
  the release a new setting or closed-list word keeps the schema
  version: an older reader skips it with one `INFO:`, and the record is
  still used." A reader holding the old schema would so reject a valid
  newer statement of the same version. Not decided here: open as
  [Q19](../design/provenance-taxonomy/wiring-step-9/questions-12-to-18.md#q19-closed-lists-in-a-published-schema-against-q5).
- **Markers with no schema**: real SBOMs carry today `conflict/1`
  (plural `candidates`), `enrichment/1` and `artifact-metadata/2`, none
  of which has a schema. Not planned for these old forms: step 8 replaces
  them before the release (`conflict/2` in 8.2a to 8.2c,
  `artifact-metadata/3` in 8.3b, `enrichment/2` in 8.3c). `conflict-2`
  describes a statement no SBOM holds yet. A schema of
  `artifact-metadata/3` and of `enrichment/2`: no PR row adds one,
  although final-switch.md asks a published schema for each marker of
  the release: not planned, owner to say.
- **The run record and the unification record live outside
  `core/claim`** (`assemble/spdx3`, `core/run_settings`); the generator
  reads them there. The unification record has no key registry: its
  keys are read from one statement the writer makes.
- **`value-strength` and `basis-reserved`** are vocabularies no record
  writes; they have a page.
- **File names carry today's versions**; the markers restart at 1 later
  (Q16), and the files are regenerated then.
- **Generated pages carry no `Created` or `Last-Modified`**: a date
  would make the output depend on the day.

## Moves at 9.6

When the pages move under `docs/` (9.6):

- The generated `README.md` links the generator's page as
  `../../../implementation/claim-schema-generator.md`; the user-facing
  site never links into `working-docs/`, so that link changes (to a PR
  or issue number) in `scripts/claim_schemas/pages.py`.

## The validator of the tests

`jsonschema` is installed only through `spdx3-validate` and is not named
in `pyproject.toml`, so the tests do not import it (gate RG-S2: ask
first). `tests/scripts/_json_schema_subset.py` reads the keywords the
generator writes and raises on any other, with its own tests. Once, by
hand, all five schemas passed `jsonschema` 4.26.0's
`Draft202012Validator.check_schema`; that run is not repeated by a test.
Declaring `jsonschema` in the `test` group would replace the subset
validator: the owner's call.

## Not checked

- No statement of a real SBOM corpus (gate RG-S2): the tests use
  synthetic claims and one offline SBOM of a small project.
- The schemas against a second JSON Schema implementation, in CI.
- `--check` in a workflow step of its own: no workflow runs
  `generate_message_reference.py --check` either; both are held by a
  test (`tests/scripts/test_generate_claim_schemas.py`, marked
  `platform`, so every OS runs it). A step would fit `lint.yml`.
