---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 2: the flip (PR 2.3a, PR 2.3b, PR 2.4)

See also: [content-facts.md](content-facts.md)
(the step: shipping rule, writers W1 to W9, questions 1 to 9, the
inventory of limits),
[typed-claims.md](typed-claims.md) (PR 2.2
and the choices ruled before the flip),
[../../implementation/content-facts-sweep.md](../../../implementation/content-facts-sweep.md)
(the sweep),
[flip-rulings.md](flip-rulings.md) (the
rulings as recorded), [basis.md](../basis.md#outcome-of-a-source),
[reason.md](../reason.md).

Status (2026-12-08): PR 2.0 (679), PR 2.1 (680) and PR 2.2 (681) are merged;
PR 2.3a (markers only) is built in this pull request; PR 2.3b and PR 2.4 are
design, not built. This page lists the rulings on
the flip and on the run record; their recorded words are in
[flip-rulings.md](flip-rulings.md).

## In place

Each read in the code on 2026-12-08 (`core/` is `src/pitloom/core/`).

| Name | Module | What it does |
| --- | --- | --- |
| `claim_entry` | `core/legacy_entry.py` | the one writer of a content-fact entry: checks the claim, prints today's string (`LegacyForm` hint) |
| `relabel_entry` | same | puts the real file name back in an entry of either form |
| `claim_text`, `ClaimText` | `core/claim/_text.py` | a claim as its string, typed `ClaimText`; readers pick the parser by the type |
| `claim_record` | `core/claim/_string.py` | a claim as a JSON object |
| `parse_fields_statement_v2` | `core/claim/_fields.py` | reads a `fields/2` statement; no reader calls it yet |
| `_entry_rank` | `core/evidence.py` | ranks an entry; reads the `Basis` of a `ClaimText` |
| `_claim_is_high_signal` | `_provenance_encoders.py` | the `minimal` rule for a `ClaimText` |
| `read_provenance_comment_line` | `_provenance_comment.py` | reads a comment line of either prefix |
| `_at_level` | `_fragments_model_names.py` | the merge drops a superseded `not-measured` entry of either form |
| `SCHEMA_BASE` | `core/claim/_vocab.py` | `https://bact.github.io/pitloom/provenance/`; `FIELDS_SCHEMA_V2` is on it |

## The rulings

All by the owner on 2026-12-08, except O-4, taken from O-3. A phrase in quotes is in
[flip-rulings.md](flip-rulings.md); CF is the step
page (its questions), TC is the PR 2.2 page ("Choices ruled before PR 2.3", by
item), O-1 to O-13 are in [Rulings on the design](#rulings-on-the-design)
below.

| Id | Topic | Ruling | Recorded |
| --- | --- | --- | --- |
| S-1 | shipping | no release in steps 2 to 9; an area goes output-neutral first, then one PR changes it | CF "How steps 2 to 9 ship" |
| R-0 | schema version | a second version of the fields schema; the marker picks the parser; no backward compatibility | CF Q1 |
| R-1 | statement shape | one fields Annotation per element: `fields/2`, maps `fields` (claims) and `legacy` (areas not wired) | "While areas are mixed" |
| R-2 | comment prefix | a new-form line starts `Metadata provenance/2: ` | "The comment form marks" (its "Still open": settled by R-2s, O-3) |
| R-2s | short comment | the comment holds only what `minimal` keeps, at every level; user pages say so; the `/2` line only (O-3) | "comment line stays and is short" |
| R-3 | `minimal` | keeps exactly what it keeps today | "The `minimal` detail keeps" |
| R-3b | `minimal` | each other way of reading gets a technique when its area is wired | "each other such way of reading" |
| P-2 | hash default | a measured hash has no entry; the default is stated once; a declared or not-measured hash, and every size, has one | CF Q2 |
| P-2w | W9 exception | W9's measured entry stays beside the index's: "unless another claim for the same hash is recorded" | TC item 2 |
| P-3 | size from bytes | technique `byte-count`, beside `file-stat` | CF Q3 |
| P-4 | brackets | a bracketed qualifier leaves the location | CF Q4 |
| P-4b | brackets by kind | an address stays (as a path); how read: dropped; a part or fallback: its own key; in 2.3b the content-fact claims only (O-4) | CF Q4 |
| W4 | W4 location | `ZIP archive structure` dropped; `element-count` | TC item 3 |
| W8 | W8 facets | unmeasured size: `file-stat`; directory: `artifact-content`; size over 2**53-1: `not-measured`, `over-size-number-limit` (O-6; TC item 4 said `over-cap`) | TC item 4 |
| Q6 | dependency hashes | change in the dependencies step | CF Q6 |
| Q7 | `Budget` | none on `not-measured`; limits go in the run record | CF Q7 |
| RR-1 | run record | one Annotation on the `SpdxDocument`: `defaults`, `settings` | "from questions 2 and 7" |
| RR-2 | settings rule | listed if and only if a `Reason` can point at it; fixed order, reached or not | "if, and only if" |
| RR-3 | after a merge | the merging run's record plus one per differing fragment record; a field from another run gets its entry | "Merge: the merged document" |
| RR-4 | scope | stated, never read from an id: a checked namespace plus the ids that fail | "the scope of a run record is stated" |
| RR-5 | always | in every SBOM, at every detail level | "every SBOM Pitloom generates" |
| RR-6 | own statement | `kind` `run`, its own marker; not a fields statement | "a statement of its own" |
| RR-7 | names | `<what>-<dimension>` with value and unit; a flag may later follow it | "named for what is limited" |
| RR-8 | content | three settings; sizes exact (`4294967296 B`); `model_readers` `safe-only` or `all`; one default, `verified_using`. Since: four settings after 2.3b and 2.4 (O-6 adds `size_number_limit`); step 3 adds `reader_field_limit` and `reader_model_limit` (`fixed`); the default is a record (O-2) and names its element types (O-13); later steps add `network_access` and three more defaults ([measured](../wiring-steps-3-to-6-measured.md)) | "the run record after PR 2.3 and PR 2.4" |
| RN | reason | `over-<setting>`; `over-cap` goes; only a limit is named so (O-7) | "names the setting that stopped" |
| SO | source outcome | `Source \| Kind \| Outcome \| Reason` in the list `sources` of `fields/2`; every outcome but `used`, and a `used` source no claim cites | "the written form of a source outcome" |
| M-1 | schema address | `https://bact.github.io/pitloom/provenance/<kind>/<version>` | "leave the host" |
| M-2 | term namespace | `.../provenance/terms/<term>`, at the last step | "the namespace of the taxonomy's terms" |
| F-1 | the flip | 2.3a markers only; 2.3b claims, run record, hash default, bracket kinds (claims only, O-4) | "PR 2.3 is two pull requests" |
| F-2 | PR 2.4 | a model over the extract cap; a model reader not allowed | "PR 2.4 records two" (narrows question 5) |
| N-1 | network | W5 and W9 over the real network behind a flag (`--network`: in this branch, not merged) | TC item 5 |
| O-1 | `settings` form | an object, in the alphabetical order of RFC 8785 | O-1 |
| O-2 | default form | a record, as in `fields`; the check lets it have no source | O-2 |
| O-3 | short comment | R-2s shortens the `/2` line only; the old line stays as written | O-3 |
| O-4 | P-4b in 2.3b | the content-fact claims only: taken as (a) from O-3, not ruled on its own | O-4 |
| O-5 | setting off the route | listed all the same, with what was in force | O-5 |
| O-6 | size over 2**53-1 | reason `over-size-number-limit`; setting `size_number_limit`, value `fixed` | O-6 |
| O-7 | `reader-not-run` | stays, paired with `model_readers` in the docs; only a limit is `over-<setting>` | O-7 |
| O-8 | credential scan | after 2.3a, the new host only; an old-marker statement is not read, silently | O-8 |
| O-9 | message code | the setting as variant: `[over-cap/model-extract-size]` | O-9 |
| O-10 | encoder id | `pitloom/2`; `pitloom/1` refused by the existing check | O-10 |
| O-11 | equal run records | equal when their canonical statements are, scope aside; the root's kept | O-11 |
| O-12 | variant of the code | only for a cap with a setting in the run record; every other cap keeps the bare `[over-cap]`; the line's text keeps the flag's name | O-12 |
| O-13 | scope of the hash default | the default names the element types it holds for: a file and a model, not a package | O-13 |
| O-14 | casing | property names snake_case (record keys, field names, setting names); values kebab-case; a reason is `over-` and the setting's name with `_` as `-` | [flip-rulings.md](flip-rulings.md#names-and-words-of-the-run-record) |
| O-15 | names in `defaults` | Pitloom's field names, as in `fields`; never a property name of one SBOM format | same |
| O-16 | words of `applies_to` | a closed list of Pitloom's own (words proposed: `file`, `package`, `ai-model`, `dataset`); never a type name of one format | same |
| O-17 | time limits | a setting like a size limit (`hub_timeout`); reason `over-hub-timeout`; `download-timeout` retired | same |

## Example: one GGUF model

Fixture `tests/fixtures/aimodels/gguf/stories260K.gguf` (W1 parameter count, W3
three array lengths, two hashes with no entry). Commands, in an empty scratch
folder, `PYTHONPATH` set to this tree's `src`:

```shell
printf '[tool.pitloom.provenance]\nformat = "both"\ndetail = "full"\n' > config.toml
SOURCE_DATE_EPOCH=1767225600 python -m pitloom model --config config.toml \
  -o before.json tests/fixtures/aimodels/gguf/stories260K.gguf
```

Exit 0; 11015 bytes; the model's fields statement is 2833 bytes (26 entries),
its comment 2743 bytes.

**(i) Today. Real output**, trimmed to three of 26 entries (`...`). Statement:

```text
{"fields":{..."name":{"location":"general.name","source":"stories260K.gguf"},"parameter_count":{"location":"tensor_infos","method":"tensor_element_sum","source":"stories260K.gguf"},..."properties.tokenizer.ggml.tokens.length":{"location":"tokenizer.ggml.tokens","method":"array_length","source":"stories260K.gguf"},...},"kind":"fields","schema":"https://pitloom.dev/provenance/fields/1"}
```

Comment line (parts of one line):

```text
Metadata provenance: ...; name: Source: stories260K.gguf | Field: general.name; ...; properties.tokenizer.ggml.tokens.length: Source: stories260K.gguf | Field: tokenizer.ggml.tokens | Method: array_length; ...; parameter_count: Source: stories260K.gguf | Field: tensor_infos | Method: tensor_element_sum
```

**(ii) After PR 2.3a.** Only the two markers differ, each 11 bytes longer (11037
bytes): `"schema":"https://bact.github.io/pitloom/provenance/fields/1"`.

**(iii) After PR 2.3b.** Claim parts computed by today's code: the factories
`tensor_sum_claim` and `array_length_claim`
(`extract/ai_model/_content_claims.py`), called as `gguf.py` calls them, then
`claim_record` and `claim_text`. `claim_entry` on the same claims gives today's
strings exactly. `legacy` is today's entries unchanged;
`parse_fields_statement_v2` finds no problem. Statement:

```text
{"fields":{"parameter_count":{"asserter":"sbom-tool","basis":"measured","kind":"artifact-content","location":"tensor_infos","method":"derived","source":"stories260K.gguf","technique":"tensor-element-sum"},..."properties.tokenizer.ggml.tokens.length":{"asserter":"sbom-tool","basis":"measured","kind":"artifact-content","location":"tokenizer.ggml.tokens","method":"derived","source":"stories260K.gguf","technique":"element-count"}},"kind":"fields","legacy":{..."name":{"location":"general.name","source":"stories260K.gguf"},...},"schema":"https://bact.github.io/pitloom/provenance/fields/2"}
```

Comment: the four content facts leave the old line for a second one (computed
strings; the split of the lines is a sketch):

```text
Metadata provenance: ...; name: Source: stories260K.gguf | Field: general.name; ...
Metadata provenance/2: parameter_count: Source: stories260K.gguf | Kind: artifact-content | Location: tensor_infos | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: measured; ...; properties.tokenizer.ggml.tokens.length: Source: stories260K.gguf | Kind: artifact-content | Location: tokenizer.ggml.tokens | Asserter: sbom-tool | Method: derived | Technique: element-count | Basis: measured
```

**(iv) The run record. A sketch**, drawn by hand from RR-1 to RR-8 and O-1,
O-2, O-5, O-6, O-13 to O-16 (the two `applies_to` words are
proposed ones); no builder exists. `settings` is an object in RFC 8785 order
(O-1), with four settings (O-6 adds `size_number_limit`); `all`: on
`loom model` no reader is gated, and the setting is listed all the same (O-5).
The model's two hashes keep no entry, as today; the default now says what that
means. It is a record with no source (O-2), from the RR-8 string; on that
string, as first drawn, `claim_problems` reported `source-missing`.

```text
{"defaults":{"verified_using":{"applies_to":["ai-model","file"],"asserter":"sbom-tool","basis":"measured","method":"derived","technique":"content-hash"}},"kind":"run","schema":"https://bact.github.io/pitloom/provenance/run/1","settings":{"dataset_hash_size":"4294967296 B","model_extract_size":"536870912 B","model_readers":"all","size_number_limit":"fixed"}}
```

Size estimate: 12481 bytes (+1466, +13 %): (i) with the statement of (iii) (3218
bytes, +385), the markers moved, the comment split as in (iii) (new line 845
bytes) and the run record as a fourth Annotation, written as canonical JSON.
The estimate used the first sketch of the run record (statement 292 bytes:
three settings, the default as a string); the sketch above is 326 bytes. The
estimate was not computed again.

**(v) PR 2.4: a model over the cap.** `--max-model-extract-bytes` acts on a
wheel only (`loom model` prints `[option-no-effect]`), so the fixture goes in a
wheel as `sweepdemo/model.gguf` (the sweep's `wheel_bytes`, member renamed).
Real run, same config and time:

```shell
python -m pitloom wheel --config config.toml -o capped.json \
  --trust-model-files --max-model-extract-bytes 1 sweepdemo-0.1.0-py3-none-any.whl
```

Its over-cap line on stderr (real):

```text
WARNING: FORMAT=gguf FILE=sweepdemo/model.gguf: larger than the 1-byte max-model-extract-bytes cap; metadata not read [over-cap]
```

The model's only provenance (real):

```text
{"fields":{"name":{"method":"file_name_stem","source":"Pitloom generator"}},"kind":"fields","schema":"https://pitloom.dev/provenance/fields/1"}
```

Without `--trust-model-files` the run prints `INFO: ... [reader-unsafe]` and the
SBOM is byte-identical (7128 bytes): today the two cases look the same. After PR
2.4 (a sketch: no `Outcome` writer exists; `outcome_problems` refuses
`over-model-extract-size` until it is registered) the statement gains:

```text
"sources":["Source: sweepdemo/model.gguf | Kind: artifact-content | Outcome: refused | Reason: over-model-extract-size"]
```

and the gated case the same with `Reason: reader-not-run`, which
`outcome_problems` accepts today.

## What to build

### PR 2.3a: markers only

- One home for every marker, on `SCHEMA_BASE`. `fields/1` has three copies:
  `FIELDS_SCHEMA_V1` (`core/claim/_fields.py`), `PitloomV1Encoder.schema_url`,
  `PROVENANCE_SCHEMA` (`export/_spdx3_credentials/_fields.py`); the other four
  are `*_SCHEMA_URL` in `assemble/spdx3/provenance.py`.
- `provenance.py` is 506 lines: first move its artifact-metadata part
  (`KeysLeftOut`, `NONE_LEFT_OUT`, `_BUDGET`, `_artifact_metadata_envelope`,
  `_truncate_metadata_for_budget`, `build_source_metadata_annotation`, about 185
  lines; caller `_ai_package.py`) to `_provenance_artifact_metadata.py`, a move
  only.
- The credential scan: `PITLOOM_SCHEMA_PREFIX` (`https://pitloom.dev/`) decides
  which statements are read. If it is not moved with the markers, every Pitloom
  statement goes unscanned, silently. Its test that keeps the markers under the
  prefix must pass. After 2.3a it reads statements under the new host only
  (O-8). Stated limit: a statement with the old marker (a fragment of 0.25.x)
  is not read by it, silently.
- Tests naming the old host: 5 in `tests/assemble/`, and
  `tests/export/test_spdx3_credentials.py`.
- Docs (5 pages, 9 lines): `metadata-provenance.md`,
  `metadata-provenance-artifact-metadata.md`, `metadata-provenance-licences.md`,
  `ai-model-formats-fields.md`, `url-credentials.md`; skill reference
  `skills/sbom-generate/references/pypi-url.md`. CHANGELOG: one bullet.
- Not touched: the SSSOM terms (M-2).

What a merge then does with a statement an earlier release wrote, run by
a reviewer on 2026-12-08 (not checked a second time): it is kept as an
Annotation Pitloom does not read. No case crashed and no property got a
wrong value; what goes stale stays inside the old Annotation.

| Case | Effect |
| --- | --- |
| an old fragment restates a generated value | its comment entry is dropped; its Annotation keeps the claim `generated_from_labels` |
| a `not_measured` entry is superseded | the comment entry is dropped; the old Annotation keeps `not_measured` for a field that now has a value |
| one model in fragments of two releases, equal ids | a `WARNING: ... statement differs [fragment-conflict]` per Annotation; the first fragment's is kept |
| a base with provenance in old Annotations only (library route) | a generated value is not seen as generated: the base's is kept, the fragment's dropped with a warning |
| a credential in an old artifact-metadata statement, `loom merge --refuse-url-credentials` | exit 0, the credential is written, no line; `main` before this pull request refused it (O-8, as ruled) |
| unification, conflict, enrichment statements | nothing reads them; kept |

The id of a merged document is made from the bytes of its inputs, so
inputs with the new markers give another `merged-<uuid>`; the merger is
unchanged.

### PR 2.3b: content facts in the claim form

- `claim_entry` returns `claim_text(claim)`; the `LegacyForm` hints and the
  legacy-row check then have no user.
- `PitloomV1Encoder` (`_provenance_encoders.py`) writes `fields/2`: a
  `ClaimText` as `claim_record` under `fields`, any other entry as today under
  `legacy`, an empty map left out (R-1). Today it passes every entry through
  `parse_provenance_value`, a `ClaimText` too. The encoder id (config
  `provenance.schema`) becomes `pitloom/2`; `pitloom/1` is refused by the
  existing check (O-10).
- The comment writer (`write_provenance_comment`, `build_provenance_comment`):
  `ClaimText` entries on a `Metadata provenance/2: ` line, only those
  `filter_high_signal` keeps (R-2, R-2s); the old line stays as written until
  each area is wired (O-3).
- Readers that know only `fields/1` or the old prefix:
  `annotation_fields_statement` (`provenance.py`; used by
  `_fragments_generated._annotation_methods` and
  `_fragments_model_names._drop_annotation_field`),
  `_fragments_evidence._candidate_annotations` (probes `not_measured` only),
  `_fragments_props._comment_separator` and
  `_fragments_generated._comment_methods` (old prefix only). After the flip
  every model with a content fact has a `fields/2` statement, so a CRFsuite
  model's generated description (in `legacy`) would no longer be seen as
  generated. Each must read both versions. A `fields/2` Annotation is dropped
  only when both maps (and `sources`) are empty; emptying `fields` alone keeps
  it.
- The run record: a builder beside the other statements, called by every
  document builder (`assemble/spdx3/document.py`, `_document_model.py`,
  `_document_deployed.py`, the loom library route) and by the merge
  (`_fragments_envelope.py`, `_fragments_unify.py`) for RR-3 and RR-4. Emitted
  after every other Annotation, so no `Annotation-n` moves. A constant `run/1`
  on `SCHEMA_BASE`. `settings` is an object in RFC 8785 order (O-1); every
  setting is always listed, also one that cannot act on the route, with what
  was in force (RR-2, O-5); a default is a record with no source (O-2). The
  merge writes out the default entry of a hash from a run other than the
  root's (RR-3), and folds records whose canonical statements are equal, scope
  aside, keeping the root's (O-11).
- W8 (`_loom_dataset_keys._size_entry`): a size counted from the bytes read
  writes no entry today; it gets one, `byte-count` (P-2, P-3).
- Reasons: `over-cap` on a claim becomes `over-dataset-hash-size` (W8;
  `core/evidence.py` `OVER_CAP`, `REASON_CODES`; `core/claim/_reasons.py` and
  `CATALOGUE_TO_REASON`). `tests/messages/test_drift_sources.py` holds a reason
  equal to a message code: the pair splits. A size over 2**53-1: reason
  `over-size-number-limit`, setting `size_number_limit` with value `fixed`
  (O-6). The message code takes the setting as its variant,
  `[over-cap/model-extract-size]` (O-9), with a drift test that each variant
  is the name of a setting in the run record.
- Credential scan: read `fields/2` (both maps, `sources`) and the `/2` comment
  line (`_find._statement_values`, `_comment_values`).
- Messages that quote the old text: `messages/_file_unreadable.py` (lines 102,
  306: `Evidence: not_measured | Reason:`), `_fragments_merge.py` (three lines
  say `not_measured`); then `python -m scripts.message_inventory --check`,
  regenerate `docs/message-codes*.md` and the skills' `messages-*.md`.
- Probes of the old text: `scripts/manual_cli_checks/_checks_loom.py` (357-359),
  the golden file `tests/fixtures/aimodels/provenance-golden.json` (regenerated
  by its test script), `scripts/content_sweep` (reads the `fields` map only, by
  old words: it must read claim records and `legacy` first; not checked against
  the parallel work there).
- Docs (recount by grep, 2026-12-08). Old evidence or method words: 9 pages
  (`fragments.md`, `pypi-urls.md`, `metadata-provenance.md`,
  `metadata-provenance-artifact-metadata.md`, `ai-model-formats.md`,
  `ai-model-formats-fields.md`, `ai-model-scan-limits.md`,
  `ai-model-scan-limits-caps.md`, `git-urls-behaviour.md`) plus 2 generated
  (`message-codes-files.md`, `-fragments.md`); skill references `pypi-url.md`,
  `pypi-url-base.md`, `known-limitations-ai-models.md` plus 4 generated
  `messages-*.md`. The prefix `Metadata provenance`: `README.md`, 17 `docs/`
  pages, 3 skill files (`sbom-validate/SKILL.md`; `examples.md`,
  `pypi-url-base.md` of `sbom-enrich`), 3 source, 2 script, 23 test files; a
  page changes where it shows a content fact, and says the comment alone holds
  less (R-2s). Format-gap ledger: run record, `sources`. CHANGELOG: one bullet.

### PR 2.4: two source outcomes

- `extract/scanner.py`, `read_model_candidate`: the gate branch
  (`candidate.gate`) and `ModelOverCap` return `_stub(...)`; the stub carries a
  `SourceOutcome` (`refused`, `reader-not-run` or `over-model-extract-size`),
  set by every constructor of the field through one helper. The scan-budget
  branch stays silent (not ruled).
- `AiModelMetadata` gains the field; `_ai_package.py` writes `sources`.
- An `Outcome` writer and reader in `core/claim/_string.py` (no `Outcome` key in
  `KEY_ORDER` today); the reason registered for `refused`.
- Both routes with the gate: wheel and Git URL (`reader-unsafe/remote`).
- `reader-not-run` stays; the docs pair it with the setting `model_readers`
  (O-7).
- Docs: `ai-model-scan-limits-caps.md`, `cli-flags.md`
  (`--max-model-extract-bytes`, `--trust-model-files`), the skills'
  `known-limitations-ai-models.md`. CHANGELOG: one bullet.

## Proof per pull request

| Check | 2.3a | 2.3b | 2.4 |
| --- | --- | --- | --- |
| content sweep vs `main`, `--expect-diff` | no record changes; bytes differ by the markers only | every change classed; 0 records lost | `sources` added on the capped and gated cases only |
| the sweep with `--network` | no | once (W5, W9) | no |
| `scripts/manual_cli_checks` | `--only` provenance | full (`-j 8`) | `--only` wheel, Git |
| message checks | ratchet | inventory, reference, `tests/messages` | same |
| schema and SHACL (`loom fragment validate`) | changed SBOMs | new Annotations; a merged SBOM | capped SBOM |
| merge across the flip | `main` fragment, new base | before and after, both orders | no |
| id check: element ids and `Annotation-n` counters unchanged | yes | yes (the run record comes last) | yes, the capped and the gated case |

For 2.3b the report must show: every content-fact record of the base has one in
the head (the only allowed loss is the entry of a measured hash, and the corpus
has none: W8 writes none, W9 is excepted); `--expect-shape-loss` only for shapes
keyed on old words; values, ids, relationships and `verifiedUsing` unchanged;
document sizes before and after for one run and one merge, which the owner sees
before the pull request. None of these shows Windows (dry-run the labels; the
run record holds no path), a consumer outside Pitloom, or what the offline
corpus does not reach.

The plan before the flip page said for PR 2.4: one pull request per case (a
measured size, a model over its cap), each with its own sweep and an id check.
Since then the measured size (W8, `byte-count`) moved to 2.3b (P-2, P-3), and
F-2 names one PR 2.4 for its two cases; the id check is the row above, for
each pull request.

## Rulings on the design

These were the open points of this page; all are now ruled (O-4 is taken
from O-3). Each keeps its wording.

- **O-1.** Ruled (owner, 2026-12-08): `settings` is an object; its order is
  the alphabetical one of RFC 8785. Not chosen: a list of `{name, value}`.
- **O-2.** Ruled (owner, 2026-12-08): a default is a record, as in `fields`
  ((iv) above is drawn so); the check lets it have no source.
- **O-3.** Ruled (owner, 2026-12-08): R-2s shortens the `/2` line only; the
  old line stays as written until each area is wired.
- **O-4.** P-4b in 2.3b: the content-fact claims already have clean
  locations; the other bracketed shapes are `legacy` entries. (a) claims only
  (no work); (b) rewrite `legacy` too. Taken as (a), from ruling O-3; not
  ruled on its own.
- **O-5.** Ruled (owner, 2026-12-08): a setting that cannot act on the route
  (`model_readers` on `loom model`; `dataset_hash_size` outside the loom
  library) is listed all the same, with what was in force (`all` on
  `loom model`).
- **O-6.** Ruled (owner, 2026-12-08): a size over 2**53-1 (W8, TC item 4) has
  the reason `over-size-number-limit`, and the run record lists the setting
  `size_number_limit` with the value `fixed`, as for a reader's limit.
- **O-7.** Ruled (owner, 2026-12-08): `reader-not-run` stays; its pair with
  `model_readers` is documented. Only a limit is named `over-<setting>`.
- **O-8.** Ruled (owner, 2026-12-08): after 2.3a the credential scan reads
  statements under the new host only. Stated limit: a statement with the old
  marker (a fragment of 0.25.x) is not read by it, silently.
- **O-9.** Ruled (owner, 2026-12-08): the message code takes the setting as
  its variant: `[over-cap/model-extract-size]`.
- **O-10.** Ruled (owner, 2026-12-08): the encoder id (setting
  `provenance.schema`) becomes `pitloom/2`; `pitloom/1` is refused by the
  existing check.
- **O-11.** Ruled (owner, 2026-12-08): run records are equal (RR-3 folds them)
  when their canonical statements are, scope aside; the root's is kept.

- **O-12.** Ruled (owner, 2026-12-08), completing O-9: the code has a
  variant only where the cap has a setting in the run record
  (`[over-cap/model-extract-size]`), so a variant on stderr means a
  reason of the same name in the SBOM. Every other cap keeps the bare `[over-cap]`: each caller
  names its cap by a purpose word (`Cap.purpose`,
  `messages/_over_cap.py`; a reviewer's count over `src`, run once: 60
  calls, 45 distinct literal purposes, such as licence detection, a lock
  file, the usage scan). The text of the
  line keeps the name of the flag the user gave.
- **O-13.** Ruled (owner, 2026-12-08): the hash default carries the
  element types it holds for (key `applies_to`: a file and an AI model,
  in the words of O-16). Measured the same day (29 offline runs, one sub-agent, not
  checked twice): 184 of 184 package hashes have no entry; those a lock
  file or the index states are not measured by Pitloom, and a Merkle
  root is computed from other hashes, not from the package's bytes.
  A package's hash gets its entry in the dependencies step (Q6); until
  then it has neither an entry nor a default. The build list above
  predates this and names the default without the key. Not chosen: the entries in
  2.3b; the default as ruled, false until that step.

Never open: the owner's answer "A1+" for the source outcome is ruling SO (one
string per source in `sources`, and a `used` source no claim cites is listed
too). The other form offered then stays possible later.
