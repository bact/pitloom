---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 2: the flip (PR 2.3a, PR 2.3b, PR 2.4)

See also: [flip-example.md](flip-example.md) (one GGUF model through
the flip), [content-facts.md](content-facts.md)
(the step: shipping rule, writers W1 to W9, questions 1 to 9, the
inventory of limits),
[typed-claims.md](typed-claims.md) (PR 2.2
and the choices ruled before the flip),
[../../implementation/content-facts-sweep.md](../../../implementation/content-facts-sweep.md)
(the sweep),
[flip-rulings.md](flip-rulings.md) (the
rulings as recorded), [basis.md](../basis.md#outcome-of-a-source),
[reason.md](../reason.md).

Status (2026-12-09): PR 2.0 (679), PR 2.1 (680), PR 2.2 (681), PR 2.3a
(683) and PR 2.3b (694) are merged; PR 2.4 is built in its pull request (not
merged; what it did and leaves: "Built in PR 2.4" below). This page lists
the rulings on the flip and on the run record; their recorded words are in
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
| R-1 | statement shape | one fields Annotation per element: `fields/2`, maps `field` (claims) and `legacy` (areas not wired) | "While areas are mixed" |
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
| RR-1 | run record | one Annotation on the `SpdxDocument`: `default`, `setting` (ruled 2026-12-09: singular) | "from questions 2 and 7" |
| RR-2 | settings rule | listed if and only if a `Reason` can point at it; fixed order, reached or not | "if, and only if" |
| RR-3 | after a merge | the merging run's record plus one per differing fragment record; a field from another run gets its entry | "Merge: the merged document" |
| RR-4 | scope | stated, never read from an id: a checked namespace plus the ids that fail | "the scope of a run record is stated" |
| RR-5 | always | in every SBOM, at every detail level | "every SBOM Pitloom generates" |
| RR-6 | own statement | `kind` `run`, its own marker; not a fields statement | "a statement of its own" |
| RR-7 | names | `<what>-<dimension>` with value and unit; a flag may later follow it | "named for what is limited" |
| RR-8 | content | three settings; sizes exact (`4294967296 B`); `model_reader` `safe-only` or `all`; one default, `verified_using`. Since: four settings after 2.3b and 2.4 (O-6 adds `size_number_limit`); step 3 adds `reader_field_limit` and `reader_model_limit` (`fixed`); the default is a record (O-2) and names its element types (O-13); later steps add `network_access` and three more defaults ([measured](../wiring-steps-3-to-6-measured.md)) | "the run record after PR 2.3 and PR 2.4" |
| RN | reason | `over-<setting>`; `over-cap` goes; only a limit is named so (O-7) | "names the setting that stopped" |
| SO | source outcome | `Source \| Kind \| Outcome \| Reason` in the list `source_outcome` of `fields/2`; every outcome but `used`, and a `used` source no claim cites | "the written form of a source outcome" |
| M-1 | schema address | `https://bact.github.io/pitloom/provenance/<kind>/<version>` | "leave the host" |
| M-2 | term namespace | `.../provenance/terms/<term>`, at the last step | "the namespace of the taxonomy's terms" |
| F-1 | the flip | 2.3a markers only; 2.3b claims, run record, hash default, bracket kinds (claims only, O-4) | "PR 2.3 is two pull requests" |
| F-2 | PR 2.4 | a model over the extract cap; a model reader not allowed | "PR 2.4 records two" (narrows question 5) |
| N-1 | network | W5 and W9 over the real network behind a flag (`--network`: in this branch, not merged) | TC item 5 |
| O-1 | `setting` form | an object, in the alphabetical order of RFC 8785 | O-1 |
| O-2 | default form | a record, as in `field`; the check lets it have no source | O-2 |
| O-3 | short comment | R-2s shortens the `/2` line only; the old line stays as written | O-3 |
| O-4 | P-4b in 2.3b | the content-fact claims only: taken as (a) from O-3, not ruled on its own | O-4 |
| O-5 | setting off the route | listed all the same, with what was in force | O-5 |
| O-6 | size over 2**53-1 | reason `over-size-number-limit`; setting `size_number_limit`, value `fixed` | O-6 |
| O-7 | `reader-not-run` | stays, paired with `model_reader` in the docs; only a limit is `over-<setting>` | O-7 |
| O-8 | credential scan | after 2.3a, the new host only; an old-marker statement is not read, silently | O-8 |
| O-9 | message code | the setting as variant: `[over-cap/model-extract-size]` | O-9 |
| O-10 | encoder id | `pitloom/2`; `pitloom/1` refused by the existing check | O-10 |
| O-11 | equal run records | equal when their canonical statements are, scope aside; the root's kept | O-11 |
| O-12 | variant of the code | only for a cap with a setting in the run record; every other cap keeps the bare `[over-cap]`; the line's text keeps the flag's name | O-12 |
| O-13 | scope of the hash default | the default names the element types it holds for: a file and a model, not a package | O-13 |
| O-14 | casing | property names snake_case (record keys, field names, setting names); values kebab-case; a reason is `over-` and the setting's name with `_` as `-` | [flip-rulings.md](flip-rulings.md#names-and-words-of-the-run-record) |
| O-15 | names in `default` | Pitloom's field names, as in `field`; never a property name of one SBOM format | same |
| O-16 | words of `applies_to` | the ID registry's element-kind words plus what it lacks: `file`, `model`, `dataset`, `package`; a word added only when a default needs it; never a type name of one format (ruled 2026-12-09) | same |
| O-17 | time limits | a setting like a size limit (`hub_timeout`); reason `over-hub-timeout`; `download-timeout` retired | same |
| O-18 | scope of a run record | every record carries its scope, the elements of the run that wrote it; an element of a fragment with no record is in no scope and gets no default (ruled 2026-12-09) | same |

## Example: one GGUF model

Moved to [flip-example.md](flip-example.md): the model's statement and
comment today, after PR 2.3a, after PR 2.3b, its run record, and PR 2.4's
capped case.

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
  `ClaimText` as `claim_record` under `field`, any other entry as today under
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
  only when both maps (and `source_outcome`) are empty; emptying `field` alone keeps
  it.
- The run record: a builder beside the other statements, called by every
  document builder (`assemble/spdx3/document.py`, `_document_model.py`,
  `_document_deployed.py`, the loom library route) and by the merge
  (`_fragments_envelope.py`, `_fragments_unify.py`) for RR-3 and RR-4. Emitted
  after every other Annotation, so no `Annotation-n` moves. A constant `run/1`
  on `SCHEMA_BASE`. `setting` is an object in RFC 8785 order (O-1); every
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
- Credential scan: read `fields/2` (both maps, `source_outcome`) and the `/2` comment
  line (`_find._statement_values`, `_comment_values`).
- Messages that quote the old text: `messages/_file_unreadable.py` (lines 102,
  306: `Evidence: not_measured | Reason:`), `_fragments_merge.py` (three lines
  say `not_measured`); then `python -m scripts.message_inventory --check`,
  regenerate `docs/message-codes*.md` and the skills' `messages-*.md`.
- Probes of the old text: `scripts/manual_cli_checks/_checks_loom.py` (357-359),
  the golden file `tests/fixtures/aimodels/provenance-golden.json` (regenerated
  by its test script), `scripts/content_sweep` (reads the `field` map only, by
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
  less (R-2s). Format-gap ledger: run record, `source_outcome`. CHANGELOG: one bullet.

Built in PR 2.3b (2026-12-09):

- Two printers in `core/legacy_entry.py`: `claim_entry(claim)` gives the
  claim string (`ClaimText`) of an area flipped (the content facts);
  `legacy_claim_entry(claim, form)`, the printer of PR 2.2 renamed, gives
  today's string with `LegacyForm`, `NO_FIELD` and the legacy-row check,
  for an area made output-neutral first (step 4's PR 4.1, the first PR of
  steps 3, 5, 6). An area moves from the second to the first when it
  flips.
- `applies_to` is `["file", "model"]` (O-16 as ruled). Every run record
  carries its scope (O-18): `scope` with `namespace`, the document's id,
  and `element`, the run's ids outside it (a registry's), each left out
  when empty. A merge folds records equal scope aside into one (the
  merged document's own when equal to it) whose scope reaches each run's
  elements; a differing record stays with its own scope.
- A merge across the flip keeps one form per element without loss
  (`assemble/spdx3/_fragments_flip.py`): of two statements of one
  Annotation, the `fields/2` one when it names every field of the
  `fields/1` one and its `legacy` entries equal them; in the merged
  comment a claim's field leaves today's line, and an entry given twice
  is kept once. Either order of the fragments.
- RR-3's second half, as built: a default reaches a hash only if its run
  wrote it; an element a fold gave other hashes leaves every scope, and
  what a default stood for is written out (the rule and its limits:
  [flip-rulings.md](flip-rulings.md), "RR-3, as built"). A fragment's
  record moves onto the merged document under an id made from its
  statement, so a merged SBOM merges again and two runs of one document
  id keep two records (`assemble/spdx3/_run_record_merge.py`).

## Open for the owner

Facts from the build of PR 2.3b, not ruled; each needs the owner's word.

- O-12 and a stated count. A size or count over 2**53-1 that a source
  states (a dataset card's) prints `[over-cap/size-number-limit]`, as a
  measured one does, but writes no entry: the variant on stderr does not
  always mean a reason of that name in the SBOM.
- Closed by PR 2.4 (built): O-12 and the model extract cap.
  `[over-cap/model-extract-size]` is printed since PR 2.3b; since PR 2.4 the
  reason `over-model-extract-size` is registered and written, on the
  model's source outcome, whenever the line is (the scanner writes the
  outcome from the same `Cap` whose setting names the variant).
- No run record from the loom library. Its fragment has no
  `SpdxDocument`, the record's subject (RR-1), so it carries none; its
  measured dataset hash has neither an entry nor a default (O-13 names
  no dataset). After a merge its elements are in no scope (O-18).
- A merge's own run record lists the default settings although a merge
  reads no file or model: its settings say what was in force, not what was
  read.
- Two run records in one fragment with conflicting settings are both
  accepted, with no message.
- No bound on a scope's `element` list. A reviewer measured 5,000 ids as about
  420 KB, 50,000 as about 4.2 MB, and about 2 s more.

### PR 2.4: two source outcomes

- `extract/scanner.py`, `read_model_candidate`: the gate branch
  (`candidate.gate`) and `ModelOverCap` return `_stub(...)`; the stub carries a
  `SourceOutcome` (`refused`, `reader-not-run` or `over-model-extract-size`),
  set by every constructor of the field through one helper. The scan-budget
  branch stays silent (not ruled).
- `AiModelMetadata` gains the field; `_ai_package.py` writes `source_outcome`.
- An `Outcome` writer and reader in `core/claim/_string.py` (no `Outcome` key in
  `KEY_ORDER` today); the reason registered for `refused`.
- Both routes with the gate: wheel and Git URL (`reader-unsafe/remote`).
- `reader-not-run` stays; the docs pair it with the setting `model_reader`
  (O-7).
- Docs: `ai-model-scan-limits-caps.md`, `cli-flags.md`
  (`--max-model-extract-bytes`, `--trust-model-files`), the skills'
  `known-limitations-ai-models.md`. CHANGELOG: one bullet.

Built in PR 2.4 (2026-12-09; real records in
[flip-example.md](flip-example.md), (v)):

- The record: `Source: <file> | Kind: artifact-content | Outcome: refused |
  Reason: over-model-extract-size` (or `reader-not-run`), one string in the
  list `source_outcome` of the model's `fields/2` statement (the key
  proposed, not ruled), and one entry `source_outcome: <string>` of its
  `Metadata provenance/2:` comment line (taken, not ruled: the page does not
  say how the comment form carries an outcome; without it a run with
  `format = "comment"` would lose it). Kept at every `detail` (the page is
  silent; `minimal` drops no outcome); a merge and a re-merge keep it.
- `Source` is the file's base name, the label a reader's claims give the
  same file (taken, not ruled: the sketch in (v) had the path in the
  wheel), so an outcome and the claims of its source meet by label.
- `Note`: in the grammar (written and read, `SourceOutcome.note`), written
  by no case of PR 2.4; step 3's PR 3.4 needs it for the limit of a reader
  ([../wiring-step-3/limits.md](../wiring-step-3/limits.md)).
- The scanner tells the extract cap from a reader's own cap by the `Cap`
  the `ModelOverCap` carries: an outcome only for a cap with a run-record
  setting (`over-` and its name, `setting_reason`), so a reader's fixed cap
  (M1 to M8 of step 3) records none yet, rather than the extract cap's
  reason. The scan budget and a failed read record none either.
- Code: `core/claim/_outcome.py` (writer, parser, `OUTCOME_KEY_ORDER`; a
  claim string with `Outcome` reports `unknown-key`), the reason in
  `_vocab.py` (class `limit`) and `CATALOGUE_TO_REASON`;
  `AiModelMetadata.source_outcome`, built only by `refused_source`
  (`core/ai_metadata.py`); `emit_provenance(..., source_outcome=)`; the
  readers: `parse_fields_statement_v2` (`FieldsStatement.outcomes`), the
  credential scan (per key, statement and comment alike), the content
  sweep (records of kind `outcome`, a gated wheel case added). The model
  name cap moved to `core/model_name_cap.py` (a move, to keep
  `ai_metadata.py` under its size baseline).
- Routes: a local wheel, `wheel --embed`, `embed-wheel`, `generate` and the
  library calls on a wheel (both cases); a wheel from a PyPI URL and a Git
  URL's model or project (the gate). Not reached: `loom model` and
  `generate_model_sbom` on a local file and the Hatchling hook (a project
  scan): no gate and no extract cap there.

Left by PR 2.4: O-12 and a stated count (the first item above); the key
`source_outcome` and the comment entry to rule; a `used` source no claim
cites (SO) is not listed; every other unread or failed source (step 3 and
later steps) records nothing yet.

## Proof per pull request

| Check | 2.3a | 2.3b | 2.4 |
| --- | --- | --- | --- |
| content sweep vs `main`, `--expect-diff` | no record changes; bytes differ by the markers only | every change classed; 0 records lost | `source_outcome` added on the capped and gated cases only |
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
  Since: `setting` (singular, ruled 2026-12-09), likewise `default`.
- **O-2.** Ruled (owner, 2026-12-08): a default is a record, as in `fields`
  ((iv) of [flip-example.md](flip-example.md) is drawn so); the check lets it have no source.
- **O-3.** Ruled (owner, 2026-12-08): R-2s shortens the `/2` line only; the
  old line stays as written until each area is wired.
- **O-4.** P-4b in 2.3b: the content-fact claims already have clean
  locations; the other bracketed shapes are `legacy` entries. (a) claims only
  (no work); (b) rewrite `legacy` too. Taken as (a), from ruling O-3; not
  ruled on its own.
- **O-5.** Ruled (owner, 2026-12-08): a setting that cannot act on the route
  (`model_readers` on `loom model`, `model_reader` since 2026-12-09; `dataset_hash_size` outside the loom
  library) is listed all the same, with what was in force (`all` on
  `loom model`).
- **O-6.** Ruled (owner, 2026-12-08): a size over 2**53-1 (W8, TC item 4) has
  the reason `over-size-number-limit`, and the run record lists the setting
  `size_number_limit` with the value `fixed`, as for a reader's limit.
- **O-7.** Ruled (owner, 2026-12-08): `reader-not-run` stays; its pair with
  `model_readers` (now `model_reader`) is documented. Only a limit is named `over-<setting>`.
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
string per source in `source_outcome` (proposed to the owner, not ruled; the claim key `source` means another thing), and a `used` source no claim cites is listed
too). The other form offered then stays possible later.
