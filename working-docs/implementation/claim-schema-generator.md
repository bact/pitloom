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
  `scripts/claim_schemas/` (`parts`, `claim`, `outcome`, `records`,
  `layout`, `checks`, `terms`, `pages`).
- Five schemas: `fields-2`, `run-1`, `conflict-2`, `unification-2`
  (`$id`: the marker plus `/schema.json`) and `source-outcome` (a string
  with a `pattern`, and patterns it must `not` match; no marker of its
  own, so no `$id`).
- Each object is closed (`additionalProperties: false`), but for the
  `setting` map of `run/1`: a name it does not list is a snake_case name
  with a text (step 9 Q19, B). Each closed list is
  [open](#a-word-registered-later); required keys; conditional rules as
  `if`/`then`, `not`, `dependentRequired`, `contains`.
- Simple tables are derived by calling the code (`ALLOWED_PAIRS`,
  `default_basis`, `effective_method`, `TECHNIQUES`, `licence_slot`,
  `outcome_problems`). A rule that is prose in the code is transcribed,
  tagged with its problem codes, and held to the check by a grid test
  (`tests/scripts/test_claim_schemas_rules.py`): schema and check agree
  on every claim, candidate and outcome of the grid, whose words are all
  registered.
- A key the generator does not know, or a problem code it has not
  classed, stops it (exit 2): a new key or code cannot pass unseen. A
  claim key is typed in `claim.py` or listed in its `PLAIN_KEYS` (any
  string); one in neither stops it too.
- Output: sorted keys, ASCII, LF, one final newline, no date; each file
  at most 500 lines and 30,720 bytes (the largest: `conflict-2`, 474
  lines).
- 19 term pages (18 vocabularies and an index), `checks.md`, `README.md`.

Small changes outside `scripts/`: `pitloom.core.claim.conflict` (a
public module naming the conflict statement's writer, reader and key
sets; `core/claim/__init__.py` is at 500 lines), three constants of
`assemble/spdx3/_run_record_check.py` made public (`SETTING_VALUE_SHAPES`,
`DEFAULT_FIELDS`) and named, with the key sets (`ASKED_KEYS` too) and
the check, by the public module `pitloom.assemble.spdx3.run_record_check`,
which the generator imports; and one `.gitattributes` line, so that the
generated folder is checked out with LF on Windows too (the drift-guard
test compares bytes, read with `read_bytes`).

## A word registered later

Step 9 [Q5](../design/provenance-taxonomy/wiring-step-9/questions.md#q5-what-an-addition-does-to-a-markers-version-after-the-release)
(C) and [Q19](../design/provenance-taxonomy/wiring-step-9/questions-12-to-18.md#q19-closed-lists-in-a-published-schema-against-q5)
(B): a closed-list word added after the release keeps the version, so a
schema published before it accepts it. Built (slice 12a):

- **The word.** Each closed list is `{"$ref": "#/$defs/word"}`: a string
  of the one kebab-case pattern (`parts.KEBAB`, held by a test to
  `pitloom.core.claim.is_kebab_case`). The words of this version are in
  the term pages. `$` matches before a final line feed in Python and not
  in ECMA-262, so a line feed is refused by a pattern of its own, and the
  two agree.
- **A known word in the wrong key is still refused** where another key of
  the same name holds it: `read` as a written `method`, a stand-in as a
  claim's `technique`, a reason of no claim as a claim's `reason`, a
  conclusion rule on a candidate: `{"not": {"enum": [...]}}`.
- **A rule names the known words that are wrong, never those that are
  right**: "`ai-agent` with `measured`" is a `not` over the two keys, so a
  later word in either says nothing. `enum` and `const` stand under `if`,
  `not` and a `contains` that only counts, but for the `schema` and `kind`
  that identify a record; a test walks the JSON for it.
- **What an unknown word fell into** (an `else`, or a list of what is
  right) now names the known words it is about:

| Rule | Was, for a later word | Is |
| --- | --- | --- |
| a claim has a `source` but for a `synthesized` one of `sbom-tool` | required | not asked with a later `asserter` or `method`: it may be exempt too |
| `reason` only with `not-measured` | refused | accepted with a later `basis` |
| a `slot` unless `passed-over` | required | not asked with a later `status` |
| `rule` or `reason` only when `passed-over` | refused | accepted with a later `status` |
| a value got by Pitloom's own method is `sbom-tool`'s but from a `fragment` | refused | accepted from a later `kind`; from `originator`, `matched`, also with a later `technique` |
| a `declared` basis of `sbom-tool` has the method `derived` | refused | accepted with a later `method` |
| `reference` only with `matched` | refused | accepted with a later `method` |
| `written` only with a `change` beyond `form` | refused | accepted when a later kind is the only other one |
| a value `selected` and `no_conclusion` exclude each other | refused | a licence `selected` in a later slot only is accepted |
| one `selected` candidate per slot | counted with another slot's | a licence in a later slot is not counted |
| the licence slot of an asserter, but for a `linked-document` | the usual slot only | with a later `kind`, only a slot no known kind gives that asserter is refused |

- **The source outcome** is a grammar (`pattern`) and a `not` over
  patterns: `unavailable`, `used` with a reason, a known outcome with no
  reason, a known outcome with a known reason not its own. No lookahead,
  so an engine without one (RE2) reads it.
- **A licence slot** is open too (`slot`, and the keys of `rule`), though
  it is a key's word and no vocabulary lists it. **Taken, not ruled.**
- **Still closed**: every key set (a new key is a new version), and the
  value of a known setting (`model_reader` is `all` or `safe-only`), which
  is no closed list of the term pages. **Taken, not ruled.**
- **A known word of another list passes**: `"asserter": "manifest"` is
  accepted, although `manifest` is a source kind. A known misplaced word
  is refused only among the words of the key's own lists (above). Each
  key could refuse every word of the other lists too; that would put the
  whole vocabulary in each key. **Taken, not ruled.**

What the schemas no longer refuse: an unregistered kebab-case word; a
known word of another list; the reserved basis `withheld`; a licence slot
that is not one of the two.

Checked by hand, 2026-12-23: `jsonschema` 4.26.0 and the tests' validator
agree on 2,871 statements and strings; Node 22's `RegExp` and the code's
own check on 5,826 strings. Go's `regexp` (RE2) compiles every pattern of
the five schemas: none has a lookahead.

## Checks the schemas cannot express

[generated/checks.md](../design/provenance-taxonomy/generated/checks.md)
is the list, regenerated with the code. At this commit, of 82 problem
codes: 53 said, 16 in part, 13 not. `change-empty` counts as said:
`minItems` 1 refuses `change: []`, the one way a record holds an empty
change (the reader's code for it is `value-not-in-list`).

Not said:

- `grade-pair-repeated`: compares the pairs of two grades.
- `key-in-both-maps`: compares the keys of two maps.
- `key-not-string`, `rule-repeated`: cannot occur in parsed JSON.
- `listed-not-of-source`, `listed-same-as-source`: compare two keys.
- `numbering-gap`: the one-line string of a claim has no schema.
- `rule-slot-not-of-field`: the slots of a licence are open; another
  field's slot is its own name.
- `slot-not-of-field`: compares a candidate's `slot` with the `field`.
- `tool-differs`: a record writes one `tool`.
- `value-in-two-lists`, `value-is-word-of-other`, `vocabulary-not-kebab`:
  rules of the vocabularies, not of a record.

In part:

- `value-not-in-list`, `technique-unregistered`, `rule-unknown`: only a
  misspelt word is refused.
- `reason-unknown`, `no-conclusion-unknown`, `reason-not-of-outcome`,
  `rule-not-selection`, `reason-not-naming`: a misspelt word, or a known
  one that is wrong there, is refused; an unregistered one is not.
- `coexisting-wrong-slot`, `licence-slot-wrong`: a known slot only.
- `bad-separator`, `empty-string`, `no-key`, `repeated-key`: said for a
  source outcome by its `pattern`; the claim string has no schema.
- `grade-pair-invalid`: a place past the last candidate is not said.
- `selected-repeated`: for a licence one `selected` in each known slot, for
  another field one in the record; two in a later slot pass.

With no code:

- The order of an object's keys (RFC 8785) and of a sorted list.
- A `Location` of several keys in a source outcome has two at least.
- The `criterion` of a unification record is any string.
- An entry of `legacy` is any object.
- An `asked` text of a run record is any string of its length; the
  check also refuses one that is not printable.
- The `pattern` of a setting's value and of an id ends in `$`: Python's
  `jsonschema` (4.26.0, measured) lets `$` match before a final line feed,
  so a value ending in LF passes it where the code's `fullmatch` refuses
  it; an ECMA-262 validator refuses it, as JSON Schema asks. A word and a
  source outcome refuse it in both.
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
- `selection-rule` (11): `strength`, `synthesized-yields`, `basis-order`,
  `explicit-pin`, `source-order`, `latest`, `running-environment`,
  `default-branch`, `tie-break`, `no-rule`, `not-comparable`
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
