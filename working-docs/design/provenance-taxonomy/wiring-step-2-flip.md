---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 2: the flip (PR 2.3a, PR 2.3b, PR 2.4)

See also: [wiring-step-2-content-facts.md](wiring-step-2-content-facts.md)
(the step: shipping rule, writers W1 to W9, questions 1 to 9, the
inventory of limits),
[wiring-step-2-typed-claims.md](wiring-step-2-typed-claims.md) (PR 2.2
and the choices ruled before the flip),
[../../implementation/content-facts-sweep.md](../../implementation/content-facts-sweep.md)
(the sweep), [basis.md](basis.md#outcome-of-a-source),
[reason.md](reason.md).

Status (2026-12-08): design; not built. PR 2.0 (679), PR 2.1 (680) and PR 2.2
(681) are merged; no output has changed yet. This page is the home of the
rulings on the flip and on the run record.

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

All by the owner on 2026-12-08. A phrase in quotes is in "Rulings as recorded"
below; CF is the step page (its questions), TC is the PR 2.2 page ("Choices
ruled before PR 2.3", by item).

| Id | Topic | Ruling | Recorded |
| --- | --- | --- | --- |
| S-1 | shipping | no release in steps 2 to 9; an area goes output-neutral first, then one PR changes it | CF "How steps 2 to 9 ship" |
| R-0 | schema version | a second version of the fields schema; the marker picks the parser; no backward compatibility | CF Q1 |
| R-1 | statement shape | one fields Annotation per element: `fields/2`, maps `fields` (claims) and `legacy` (areas not wired) | "While areas are mixed" |
| R-2 | comment prefix | a new-form line starts `Metadata provenance/2: ` | "The comment form marks" |
| R-2s | short comment | the comment holds only what `minimal` keeps, at every level; user pages say so | "comment line stays and is short" |
| R-3 | `minimal` | keeps exactly what it keeps today | "The `minimal` detail keeps" |
| R-3b | `minimal` | each other way of reading gets a technique when its area is wired | "each other such way of reading" |
| P-2 | hash default | a measured hash has no entry; the default is stated once; a declared or not-measured hash, and every size, has one | CF Q2 |
| P-2w | W9 exception | W9's measured entry stays beside the index's: "unless another claim for the same hash is recorded" | TC item 2 |
| P-3 | size from bytes | technique `byte-count`, beside `file-stat` | CF Q3 |
| P-4 | brackets | a bracketed qualifier leaves the location | CF Q4 |
| P-4b | brackets by kind | an address stays (as a path); how read: dropped; a part or fallback: its own key (Open 4) | CF Q4 |
| W4 | W4 location | `ZIP archive structure` dropped; `element-count` | TC item 3 |
| W8 | W8 facets | unmeasured size: `file-stat`; directory: `artifact-content`; size over 2**53-1: `not-measured`, `over-cap` (Open 6) | TC item 4 |
| Q6 | dependency hashes | change in the dependencies step | CF Q6 |
| Q7 | `Budget` | none on `not-measured`; limits go in the run record | CF Q7 |
| RR-1 | run record | one Annotation on the `SpdxDocument`: `defaults`, `settings` | "from questions 2 and 7" |
| RR-2 | settings rule | listed if and only if a `Reason` can point at it; fixed order, reached or not | "if, and only if" |
| RR-3 | after a merge | the merging run's record plus one per differing fragment record; a field from another run gets its entry | "Merge: the merged document" |
| RR-4 | scope | stated, never read from an id: a checked namespace plus the ids that fail | "the scope of a run record is stated" |
| RR-5 | always | in every SBOM, at every detail level | "every SBOM Pitloom generates" |
| RR-6 | own statement | `kind` `run`, its own marker; not a fields statement | "a statement of its own" |
| RR-7 | names | `<what>-<dimension>` with value and unit; a flag may later follow it | "named for what is limited" |
| RR-8 | content | three settings; sizes exact (`4294967296 B`); `model-readers` `safe-only` or `all`; one default, `verified_using` | "the run record after PR 2.3 and PR 2.4" |
| RN | reason | `over-<setting>`; `over-cap` goes | "names the setting that stopped" |
| SO | source outcome | `Source \| Kind \| Outcome \| Reason` in the list `sources` of `fields/2`; every outcome but `used`, and a `used` source no claim cites | "the written form of a source outcome" |
| M-1 | schema address | `https://bact.github.io/pitloom/provenance/<kind>/<version>` | "leave the host" |
| M-2 | term namespace | `.../provenance/terms/<term>`, at the last step | "the namespace of the taxonomy's terms" |
| F-1 | the flip | 2.3a markers only; 2.3b claims, run record, hash default, bracket kinds | "PR 2.3 is two pull requests" |
| F-2 | PR 2.4 | a model over the extract cap; a model reader not allowed | "PR 2.4 records two" (narrows question 5) |
| N-1 | network | W5 and W9 over the real network behind a flag (`--network`: in this branch, not merged) | TC item 5 |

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

**(iv) The run record. A sketch** from RR-1 to RR-8 (key order and the default's
form: Open 1, 2; `all`: on `loom model` no reader is gated, Open 5). The model's
two hashes keep no entry, as today; the default now says what that means. Its
string is computed (`claim_string`); `claim_problems` reports `source-missing`
on it.

```text
{"defaults":{"verified_using":"Asserter: sbom-tool | Method: derived | Technique: content-hash | Basis: measured"},"kind":"run","schema":"https://bact.github.io/pitloom/provenance/run/1","settings":{"dataset-hash-size":"4294967296 B","model-extract-size":"536870912 B","model-readers":"all"}}
```

Size estimate: 12481 bytes (+1466, +13 %): (i) with the statement of (iii) (3218
bytes, +385), the markers moved, the comment split as in (iii) (new line 845
bytes) and the run record as a fourth Annotation (statement 292 bytes), written
as canonical JSON.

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
  prefix must pass. Old markers are not read (Open 8).
- Tests naming the old host: 5 in `tests/assemble/`, and
  `tests/export/test_spdx3_credentials.py`.
- Docs (5 pages, 9 lines): `metadata-provenance.md`,
  `metadata-provenance-artifact-metadata.md`, `metadata-provenance-licences.md`,
  `ai-model-formats-fields.md`, `url-credentials.md`; skill reference
  `skills/sbom-generate/references/pypi-url.md`. CHANGELOG: one bullet.
- Not touched: the SSSOM terms (M-2).

### PR 2.3b: content facts in the claim form

- `claim_entry` returns `claim_text(claim)`; the `LegacyForm` hints and the
  legacy-row check then have no user.
- `PitloomV1Encoder` (`_provenance_encoders.py`) writes `fields/2`: a
  `ClaimText` as `claim_record` under `fields`, any other entry as today under
  `legacy`, an empty map left out (R-1). Today it passes every entry through
  `parse_provenance_value`, a `ClaimText` too. The encoder id `pitloom/1`
  (config `provenance.schema`): Open 10.
- The comment writer (`write_provenance_comment`, `build_provenance_comment`):
  `ClaimText` entries on a `Metadata provenance/2: ` line, only those
  `filter_high_signal` keeps (R-2, R-2s); the old line: Open 3.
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
  on `SCHEMA_BASE`. The merge writes out the default entry of a hash from a run
  other than the root's (RR-3).
- W8 (`_loom_dataset_keys._size_entry`): a size counted from the bytes read
  writes no entry today; it gets one, `byte-count` (P-2, P-3).
- Reasons: `over-cap` on a claim becomes `over-dataset-hash-size` (W8;
  `core/evidence.py` `OVER_CAP`, `REASON_CODES`; `core/claim/_reasons.py` and
  `CATALOGUE_TO_REASON`). `tests/messages/test_drift_sources.py` holds a reason
  equal to a message code: the pair splits. Message code: Open 9. Over 2**53-1:
  Open 6.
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

For 2.3b the report must show: every content-fact record of the base has one in
the head (the only allowed loss is the entry of a measured hash, and the corpus
has none: W8 writes none, W9 is excepted); `--expect-shape-loss` only for shapes
keyed on old words; values, ids, relationships and `verifiedUsing` unchanged;
document sizes before and after for one run and one merge, which the owner sees
before the pull request. None of these shows Windows (dry-run the labels; the
run record holds no path), a consumer outside Pitloom, or what the offline
corpus does not reach.

## Open

1. Ruled (owner, 2026-12-08): `settings` is an object; its order is the
   alphabetical one of RFC 8785. Not chosen: a list of `{name, value}`.
2. Ruled (owner, 2026-12-08): a default is a record, as in `fields` (the
   string in (iv) predates this); the check lets it have no source.
3. R-2s and the old line: (a) both lines keep only what `minimal` keeps; (b)
   only the `/2` line. Recommend (b): `legacy` entries stay as written until
   their area is wired.
4. P-4b in 2.3b: the content-fact claims already have clean locations; the other
   bracketed shapes are `legacy` entries. (a) claims only (no work); (b) rewrite
   `legacy` too. Recommend (a); F-1 lists the bracket kinds for 2.3b, so this
   needs the owner's word.
5. A setting that does not act on the route (`model-readers` on `loom model`;
   `dataset-hash-size` outside the loom library). (a) list all, with what was in
   force (`all` on `loom model`); (b) only those of the route. Recommend (a),
   per RR-2.
6. A size over 2**53-1 has `over-cap` (W8, TC item 4), a word RN retires; it is
   no setting. (a) its own reason (`over-number-limit`); (b) a setting.
   Recommend (a).
7. `reader-not-run` does not meet `model-readers` by name, as RN wants. (a) keep
   it (RR-8 names the pair); (b) rename. Recommend (a).
8. Ruled (owner, 2026-12-08): after 2.3a the credential scan reads
   statements under the new host only. Stated limit: a statement with
   the old marker (a fragment of 0.25.x) is not read by it, silently.
9. The message code `[over-cap]`: (a) stays (a code is by cause); (b) a code per
   setting. Recommend (a).
10. Encoder id `pitloom/1` (setting `provenance.schema`) once it writes
    `fields/2`: (a) keep; (b) `pitloom/2`, `pitloom/1` refused by the existing
    check. Recommend (b): naming `pitloom/1` asks for version 1.
11. Equal run records (RR-3 folds them): (a) equal canonical statements, scope
    aside, the root's kept; (b) equal settings only. Recommend (a).
12. Not open: the owner's answer "A1+" for the source outcome is ruling SO
    (one string per source in `sources`, and a `used` source no claim cites
    is listed too). The other form offered then stays possible later.

## Rulings as recorded

Moved here from
[wiring-step-2-content-facts.md](wiring-step-2-content-facts.md), in the order
made; an example name is the one ruled later.

Ruled for the read side (owner, 2026-12-08):

- While areas are mixed, an element keeps one fields annotation. Its statement
  carries the marker of the second version and two maps: `fields`, the entries
  in the new form, and `legacy`, the entries of the areas not yet wired, as the
  first version writes them. No second annotation is added, so no element id
  shifts. The `legacy` map goes when every area is wired.
- The comment form marks a line in the new form by its prefix,
  `Metadata provenance/2: `; a line in the old form keeps
  `Metadata provenance: `. Still open: whether the comment form stays after
  every area is wired, or is documented as the short form with the annotation
  form for full detail.
- The `minimal` detail keeps in the new form exactly what it keeps today: an
  entry is dropped only when its asserter is `originator`, its basis is
  `declared`, it has no method, technique, change step or superseded value, its
  source is one of the transparent sources and it is not a classifier entry.
  Still open, for after every area is wired: what "high signal" should mean in
  the claim model.
- That rule alone does not keep today's set: today an entry with any `Method` is
  kept, and the class `read` is never written in the new form. A parity test
  over the legacy mapping (`tests/assemble/test_provenance_minimal_claims.py`,
  `_DIVERGING_ROWS`) pins the six rows that differ on a transparent source:
  `flit_dynamic_metadata`, `pdm_dynamic_version`, `pinned_requirements`,
  `resolved_lockfile`, `yaml_frontmatter` and `hub_dataset_id` (the location).
  `lfs_pointer` and the `array_length` header-budget case agree now: each has a
  technique (`pointer-oid`, `stated-length`), and "has a technique" keeps the
  entry. Ruled (owner, 2026-12-08): each other such way of reading gets a
  technique in the new form (or its class is corrected to `parsed` where it is
  one), named when its area is wired, so that "has a technique" keeps the entry
  and what the old `Method` said is not lost. In real output the two of this
  step have a model file or a pointer file as their source, which is not a
  transparent source: to confirm by the sweep before the change of output.

Ruled (owner, 2026-12-08), from questions 2 and 7: one Annotation on the
`SpdxDocument` element records facts about the run, not about an artefact. It is
common to every field and has two parts:

- defaults: what an entry that is not written means (a hash Pitloom measured
  itself has no entry of its own);
- settings: what was in force during the run, where it explains a claim.

A setting is in the record if, and only if, a `Reason` on a claim or a source
outcome can point at it: a size cap (`over-cap`), a read budget (`lower-bound`),
a time limit of a source, network access, a reader that was not allowed to run.
Each has a stable name; all are listed in a fixed order, reached or not. A
setting that only ends the run with an error is not listed.

Merge: the merged document keeps the record of the merging run and one record
for each fragment whose record differs, each with the fragment's root elements
as its scope; equal records fold into one. A field of a unified element that
came from a run other than the root's gets its entry written out.

How `merge` treats a fragment's `SpdxDocument` and its Annotations is measured
in the step page ("Measured", by running `merge`).

Ruled (owner, 2026-12-08): the scope of a run record is stated, never read from
the spelling of an id. One record in a document needs no scope: it covers every
element. After a merge that leaves several records, each record that is not the
root's states its scope: a namespace, written only when the merge has checked
that every element of that run has the prefix and no other element has it; an
element that fails the check is listed by its id (or its entries are written
out). Measured since: with ids from an ID registry, 2 of 19 elements of each run
lie outside the run's namespace; without a registry, none
([wiring-step-2-content-facts.md](wiring-step-2-content-facts.md), "Measured").

Ruled (owner, 2026-12-08): every SBOM Pitloom generates has its run record, at
every detail level and also when every default applies and no limit was reached:
an entry that is not written is a claim only where the default is stated.

Ruled (owner, 2026-12-08): the run record is a statement of its own, with `kind`
`run` and its own schema marker; it is not a fields statement with more maps. A
reader picks its parser by the marker.

Ruled (owner, 2026-12-08): the schema markers leave the host `pitloom.dev`,
which does not exist, for an address under `https://bact.github.io/pitloom/`,
where the schema files can be published once the new schemas are settled. These
statements are Pitloom's own and part of no standard: no backward compatibility
is kept for them. A marker is
`https://bact.github.io/pitloom/provenance/<kind>/<version>`. Of the markers
nothing writes yet, `fields/2` and `conflict/2` have the new address now
(`SCHEMA_BASE` in `core/claim/_vocab.py`); `run/1` gets it when the run record
is designed (no constant exists). The markers written today (`fields/1`,
`artifact-metadata/2`, `conflict/1`, `enrichment/1`, `unification/1`) change
with the flip (PR 2.3a), with the user pages, the skill reference and the
CHANGELOG.

Ruled (owner, 2026-12-08): the namespace of the taxonomy's terms, which the
SSSOM mapping set declares under `https://pitloom.dev/provenance/terms/` today,
takes the same base: `https://bact.github.io/pitloom/provenance/terms/<term>`.
It is applied when the terms are settled (the last step), not before: the names
still move.

Ruled (owner, 2026-12-08): a setting in the run record is named for what is
limited, `<what>-<dimension>` in kebab case, with its value and unit
(`dataset-hash-size: 4294967296 B`, `hub-timeout: 30 s`, `network: off`); the
names do not follow the spelling of a command-line flag. The list of settings
comes from an inventory of every limit in the code that a reason can point at
(made: the step page, "Measured"; the list: the last ruling below). The owner
adds: where it makes sense, a command-line flag may later be renamed to match
its setting's name in the SBOM (the direction is flag follows SBOM, not the
reverse); not decided per flag yet.

Ruled (owner, 2026-12-08): PR 2.3 is two pull requests. The first moves the
schema markers written today to the new address and changes nothing else. The
second changes the meaning together: content facts in the claim form, the run
record, no entry of its own for a hash Pitloom measured, and the bracketed
locations by kind. Each has its own sweep report of before and after.

Ruled (owner, 2026-12-08): a claim names the setting that stopped a read in its
reason: `over-` and the setting's name (`Reason: over-dataset-hash-size`), so
the reason and the run record's entry meet by name and the claim needs no key
for it. `over-cap` as one general word goes at the flip; the messages and pages
that say it follow the taxonomy.

Ruled (owner, 2026-12-08): after the flip the comment line stays and is short:
it holds only the entries the `minimal` rule keeps, at every detail level; the
full record is in the Annotation. With the comment form alone a reader gets less
than today at `full`: stated in the user pages at the flip.

Ruled (owner, 2026-12-08): PR 2.4 records two of the gaps that only warn today,
both about a model file: the file is over the extract cap (no metadata read),
and its reader is not allowed to run (`--trust-model-files` off). The others go
with their own area's step: lookups skipped offline (dependencies), a Hub or
PyPI lookup that timed out (remote sources), the fixed caps inside the model
readers (model readers), a licence file or usage scan over its size (licence).
This narrows ruling 5 of the step page, which was made before the inventory.

Ruled (owner, 2026-12-08), the written form of a source outcome: one string in
the grammar of a claim with the key `Outcome`
(`Source: big.gguf | Kind: artifact-content | Outcome: refused | Reason: over-model-extract-size`),
kept per source in a third map, `sources`, of the element's `fields/2`
statement: a list in the order the sources were tried. Listed: every outcome
other than `used`, and a `used` source that no claim of the element cites (it
was read and gave nothing). Listing every source, the `used` ones too, stays
open for later (a detail level, for audit).

Ruled (owner, 2026-12-08), the run record after PR 2.3 and PR 2.4:

- settings: `dataset-hash-size` (flag `--max-dataset-hash-bytes`, reason
  `over-dataset-hash-size`), `model-extract-size` (`--max-model-extract-bytes`,
  `over-model-extract-size`) and `model-readers` (`--trust-model-files`, reason
  `reader-not-run`);
- a size is written exactly, in bytes, with its unit (`4294967296 B`), not
  rounded to a larger unit;
- `model-readers` is `safe-only` or `all`: what ran, not the flag's spelling;
- defaults: one entry by field, `verified_using`:
  `Asserter: sbom-tool | Method: derived | Technique: content-hash | Basis: measured`.
  It applies to a hash that has no entry of its own on its element, and not
  where another claim for the same hash is recorded.
