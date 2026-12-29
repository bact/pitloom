---
Created: 2026-12-08
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 2: content facts (plan; PR 2.0 to 2.4 merged)

See also: [README.md](../README.md) (the claim model),
[handover-0-25-2.md](../handover-0-25-2.md) (the claim model as built),
[typed-claims.md](typed-claims.md) (PR 2.2),
[flip.md](flip.md) (PR 2.3a, 2.3b, 2.4 and the
run record),
[flip-rulings.md](flip-rulings.md) (the rulings
on the flip, as recorded),
[basis.md](../basis.md), [reason.md](../reason.md), [method.md](../method.md),
[../evidence-levels.md](../../evidence-levels.md).

Status (2026-12-09): a plan from a read-only inventory of the code. PR 2.0
(679), PR 2.1 (680), PR 2.2 (681,
[typed-claims.md](typed-claims.md)), PR 2.3a (683), PR 2.3b (694) and PR 2.4
(705) are merged; see [flip.md](flip.md) for what each built and left.
Where every step stands on `main`: [summary.md](../summary.md#status).
Line numbers and counts are as read on the day of the inventory; check them
again before use.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). What follows about those forms is
> history.

## Scope

Content facts are what Pitloom gets from the bytes of a file itself:
digests, sizes, counts (a model's parameter count, the members of an
archive), with the basis of each (`measured`, `declared`, `lower-bound`,
`not-measured` with a reason), and the cases where a fact is not
measured and why.

## How steps 2 to 9 ship (owner, 2026-12-08)

Each area is switched directly to the new form; there is no opt-in
schema flag. Two guards:

1. No release is cut from `main` between step 2 and step 9. A release
   needed in between is cut from the last tag plus its fixes.
2. Each area is first made output-neutral (typed claims rendered back to
   today's strings, proved by a sweep with no difference), then one pull
   request changes that area's output.

The reason: a name is frozen at the first release that writes it, and
each area is likely to correct a few names. Step 2 started after the
claim model and the typed licence modules were merged (676 to 678).

The steps (owner, 2026-12-08). The counts come from
[steps 3 to 6](../wiring-steps-3-to-6-measured.md) and
[steps 7 to 9](../wiring-steps-7-to-9-measured.md), not checked twice. Steps 3,
4, 5, 7 and 8 were measured by running Pitloom offline; the count of step 6
was read from the code, not run.

| Step | Area | Measured |
| --- | --- | --- |
| 2 | content facts: hash, size, count | this page |
| 3 | model readers ([plan](../wiring-step-3/model-readers.md): 84 writing sites, 26 entries dropped as no value in the SBOM; [rulings](../wiring-step-3/rulings.md)) | 297 entries |
| 4 | project metadata ([plan](../wiring-step-4/project-metadata.md): 580 entries on 71 main packages counted as the 215 were, licence and lock entries included; 430 of them project metadata) | 215 entries |
| 5 | dependencies and lock files ([plan](../wiring-step-5/dependencies.md): 1946 entries on 774 dependency packages of the corpus run of step 4, 350 on 174 of an environment) | 368 entries |
| 6 | Hub, Git and PyPI ([plan](../wiring-step-6/remote-routes.md): 20 Hub sites and 8 acquisition entries, run with the network stood in for; the Git route writes none) | 20 Hub sites (the first reading said about 19) |
| 7 | licences: the typed modules wired, a record when there is no conclusion (plan: [licences.md](../wiring-step-7/licences.md)) | 204 entries |
| 8 | the conflict record (`conflict/2`, with who won and by which rule); enrichment, unification and artifact metadata in the new form | 21 conflict records |
| 9 | clean-up: the `legacy` map and the old comment line go, the labels that belong to no one area, the term namespace, the schema files published, the release (plan: [final-switch.md](../wiring-step-9/final-switch.md)) | none |

Licences come before the conflict record because 17 of the 21 conflict
records measured are about a licence, and the typed licence modules
already build a conflict record.

## Who writes a content fact today

Sites that write provenance for a content fact:

| Id | Where | Field | Today (one real line) | In the claim model |
| --- | --- | --- | --- | --- |
| W1 | `extract/ai_model/parameter_count.py` (`derived_parameter_count`; Safetensors, GGUF, ONNX, PT2) | `parameter_count` | `Source: <file> \| Field: tensor shapes (header only) \| Method: tensor_element_sum` | `sbom-tool`, `derived`, `tensor-element-sum`, `measured`, kind `artifact-content` |
| W2 | `extract/ai_model/crfsuite.py` | `parameter_count` | `... \| Field: FEAT.num \| Method: one_weight_per_feature` | `derived`, `element-count`, `measured` |
| W3 | `extract/ai_model/gguf.py` (`_categorize_gguf_fields`) | `properties.<key>.length` | `... \| Method: array_length`, with `\| Evidence: declared` when the header budget stops the read | `derived`, `element-count`, `measured`; the budget case is `originator`, `read`, `declared` |
| W4 | `extract/ai_model/archive_member.py` | `properties.archive_member_count` | `... \| Field: ZIP archive structure \| Method: member_count` | `derived`, `element-count`, `measured` |
| W5 | `extract/remote/huggingface_field.py` (`hub_producer_and_count`) | `parameter_count` | `Source: Hugging Face Hub \| Field: model_info safetensors.total \| Method: tensor_element_sum` | `other-party`, `detected`, kind `registry`, location `model_info safetensors.total` (`gguf.total` when the Hub gives that) |
| W6 | `assemble/spdx3/_document_files.py` (`_emit_file_header_metadata`) | `verified_using` | `Source: <file> \| Method: lfs_pointer` | `originator`, `read`, `declared`, kind `pointer`, location `oid` |
| W7 | `_loom_caller.py` (`hash_provenance`) | `verified_using` | as W6 | as W6 |
| W8 | `_loom_dataset_keys.py` (`digest_evidence`, `record_size`) | `verified_using`, `byte_size` | `Source: data.bin \| Evidence: not_measured \| Reason: over-cap`; `Source: data.csv \| Evidence: measured_stat` | `sbom-tool`, `derived`, `content-hash` or `file-stat`, `not-measured` or `measured` |
| W9 | `assemble/spdx3/provenance_acquisition.py` (`_digest`, PyPI URL) | `sha256`, `sha256_declared` | `Source: downloaded file \| File: <name> \| Value: <hex> \| Evidence: measured_read` | `measured`, `content-hash`; the registry's digest is `other-party`, `detected` |

Also found:

- Hash comments that are not provenance (3): the Git LFS pointer comment
  of `export/spdx3_json.py`, and the Merkle root comments of a loom
  dataset directory and of the main package.
- Values written with no provenance (7): project file hashes, the model
  package hash, dependency hashes from PyPI and from lock files, phantom
  dependency hashes, loom model and dataset hashes, and a dataset's size
  when the bytes were hashed.
- Facts not measured with nothing written (4): a wheel model past the
  scan budget and a model reader over its cap (stderr only), a project
  file that is unreadable or over the cap (the file is left out), and a
  dataset directory's size (no `lower-bound` claim has a writer).

Gaps of the legacy mapping (`core/claim/_legacy*.py`) against this
inventory. Closed: the `array_length` row for `Evidence: declared` (W3;
technique `stated-length`), the `declared` row for the registry's digest
(`other-party`, `detected`, W9) and the `measured_read` rows (a digest:
`content-hash`; a size: `byte-count`). Remaining: no family for the hash
comment texts; a location with a qualifier in brackets has no row.

## What changes in the output

Only the strings of content-fact entries: the fields annotation's
statement, and the comment form where that format is chosen.

A Safetensors parameter count:

```text
before  Source: phi-tiny-random.safetensors | Field: tensor shapes (header only) | Method: tensor_element_sum
after   Source: phi-tiny-random.safetensors | Kind: artifact-content | Location: tensor shapes | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: measured
```

A loom dataset file over the hash ceiling:

```text
before  Source: data.bin | Evidence: not_measured | Reason: over-cap
after   Source: data.bin | Kind: artifact-content | Asserter: sbom-tool | Method: derived | Technique: content-hash | Basis: not-measured | Reason: over-dataset-hash-size
```

Must not change: element ids (the `Annotation-n` counters too: a new
annotation on an element that had none renumbers those after it),
relationships, element order, hash values, `verifiedUsing`, the values of
size and count properties, the document id, byte-identical output across
two runs and two listing orders, and which entries the `minimal` detail
keeps.

## What must be built first

The read side did not know the new keys, so new strings written would
have been misread. Built in PR 2.0 (679): the readers pick the parser by
the `ClaimText` type or the `/2` marker, never by notes in
`parse_provenance_value`.

- The entry ranking (`_entry_rank` in `core/evidence.py`) reads the
  `Basis` of a claim string, so a `not-measured` entry in the new form
  does not rank as `declared`.
- The fragment merge (`_fragments_evidence.py`) knows a superseded
  `not-measured` claim entry.
- The `minimal` filter (`_claim_is_high_signal` in
  `_provenance_encoders.py`) keeps an entry whose asserter is not
  `originator` or whose basis is not `declared`; the Hub's count stays.
- One problem record (`_problems.py`; with `_text.py` and `_fields.py`
  for the string and the fields map) serves the checker and the string
  parser.

Built in PR 2.2: the check runs in one writer, `claim_entry` in
`core/legacy_entry.py` (`record_claim` is there too); a problem is a
programming error (`InternalError`), because every facet checked is a
constant in code and text from a file is only escaped, never judged.
The legacy builders `provenance_source` and `provenance_segment` stay for
the areas not yet wired. Facets alone cannot rebuild today's string, so
`claim_entry` takes a `LegacyForm` hint and checks the claim against the
legacy mapping's rows.

The written form of a source outcome is ruled: see
[flip.md](flip.md) (SO). A content fact keeps
its `not-measured` claim ([basis.md](../basis.md#outcome-of-a-source)).

## Pull requests, in order

| PR | Content | Output | Status |
| --- | --- | --- | --- |
| 2.0 | the problem record; the read side learns the new keys; the gaps of the legacy mapping; a test that `minimal` keeps the same entries | none | merged (679) |
| 2.1 | a sweep script on the machinery of `scripts/licence_sweep` (`scripts/content_sweep`), with a baseline note | none | merged (680) |
| 2.2 | typed claims at W1 to W9 through `claim_entry`, rendered in today's strings; sweep with no difference, golden file unchanged | none | merged (681) |
| 2.3a | the schema markers written today move to `https://bact.github.io/pitloom/provenance/`; nothing else | markers | merged (683) |
| 2.3b | content facts in the claim form, the run record, no entry for a measured hash, bracketed locations by kind; docs, skill references, message lines, golden file, manual CLI checks, CHANGELOG, format-gap ledger | changes | merged (694) ([flip](flip.md)) |
| 2.4 | two source outcomes: a model over the extract cap, a model reader not allowed | changes | merged (705) ([flip](flip.md)) |

## The sweep

- Corpus: the project fixtures, each model format folder except the
  hostile one, the LFS pointer and Croissant fixtures, the repository
  itself, the example project, a wheel built from a sample project, the
  PyPI and Hub routes through the loopback fakes, and cap probes (a
  ceiling of one byte, an unreadable file, an unlistable directory); each
  with both detail levels and both formats, under a pinned time.
- Compared: SBOM bytes; records keyed by input, element id and field,
  read by both parsers; hash lists and size and count values; stderr
  lines with their codes; stdout lines.
- A lost record: every key of the base has one in the head; the sweep
  lists every input that lost every content-fact record, and every lost
  key.
- Pass: for a PR with no output change, byte-identical in two runs. For
  one that changes output, every difference is in an expected class,
  nothing is lost, no claim has a problem, values, ids and relationships
  are identical, and the counts are in the pull request for the owner.

## Open questions (owner)

1. Ruled (owner, 2026-12-08): the new strings live under a second
   version of the fields schema; a reader picks the parser by the schema
   marker, never by the keys of an entry. No backward compatibility is
   kept: once every area is wired, the first version is neither written
   nor read.
2. Ruled (owner, 2026-12-08): a hash Pitloom measures itself has no
   entry of its own; the document states the default once (a hash with
   no entry: `sbom-tool`, `derived`, `content-hash`, `measured`), so the
   default is written and not only documented. A hash that is declared
   or not measured has its own entry. A size always has one (it does not
   say whether it came from a file status or from a read). To design:
   the record of a default (the claim model has claims about one value
   only), where it sits and its key. Not taken now: an entry for every
   hash; it may come later as a further detail level.
3. Ruled (owner, 2026-12-08): a size counted from the bytes read has
   the technique `byte-count` (class `derived`), beside `file-stat` for
   a size asked of the file system.
4. Ruled (owner, 2026-12-08): a qualifier in brackets is dropped from
   the location (`tensor shapes (header only)` becomes `tensor shapes`);
   the technique says how the value was read. The inventory (about 16
   shapes, most in the model readers, most with round brackets) found
   three kinds; ruled (owner, 2026-12-08) by kind:
   - an address inside the source (`layers[InputLayer].config`,
     `(bytes 6-7)`, `model card YAML (license)`) stays in
     the location: a path in square brackets as written, a round one
     rewritten as a path;
   - how the value was read (`(header only)`, `(fickling)`, `(count)`)
     is dropped, as above;
   - a part or a fallback of the value
     (`keras_version attribute (major version)`,
     `version (archive_version fallback)`, `(unparsed)`) moves to its own
     key: a fallback to the rule or technique, a part to `Change`, a read
     status to `Note`. (Since: the one entry that named a part is
     dropped with its field,
     [../wiring-step-3/rulings.md](../wiring-step-3/rulings.md).)
   Not run in the inventory: the Hub, wheel, sdist and environment
   routes; each is listed when its area is wired.
5. Ruled (owner, 2026-12-08): the records for the facts written nowhere
   today are built in step 2, as PR 2.4. Narrowed since to two gaps
   ([flip.md](flip.md), F-2).
6. Ruled (owner, 2026-12-08): dependency hashes from PyPI and lock
   files change form in the dependencies step, not in step 2.
7. Ruled (owner, 2026-12-08): no `Budget` on a `not-measured` claim;
   `Budget` stays the amount read for a `lower-bound`. The limits of
   the run are written once, in the run record
   ([flip.md](flip.md)).
8. Ruled (owner, 2026-12-08): a conflict record when a measured value
   differs from a stated one waits for the conflict step; step 2 keeps
   today's silent replacement (a known gap until then).
9. Ruled (owner, 2026-12-08): one problem record (code, rule, place)
   for the checker and the string parser, built in PR 2.0.

The rulings on the flip, the read side (statement shape, comment prefix,
`minimal`), the run record, the reason `over-<setting>`, the source
outcome and the schema address are in
[flip-rulings.md](flip-rulings.md), listed by
id in [flip.md](flip.md#the-rulings).

Not verified by the inventory: whether the Hub route also sums the file,
so that its count and the Hub's sit on one element; which surfaces reach
W7 and W8 besides the loom library and the `id` command.

## Measured

Measured (2026-12-08, by running `merge` on made fragments): no
Annotation has the `SpdxDocument` as its subject today (0 in 33 SBOMs),
and one validates (schema and SHACL). An Annotation of a fragment whose
subject is the fragment's own document survives the merge unchanged; its
subject stays the fragment's document id, which the merged document
lists under `import` with the file name. So a record per run can stay
with its own document id as its scope. What is missing: an element is
tied to its run only by the namespace of its id, nothing is recorded per
field, and equal `CreationInfo`, tool and agent of two runs fold into
one. Where two sources give one field, the first in the graph wins (the
base, then the fragments in the order of their file names), with a
`WARNING:`.

Measured (2026-12-08, by reading the code and running; a sub-agent's
inventory; two points checked again by a run, below):

- One limit leaves a reason in the SBOM today: the dataset hash cap
  (`--max-dataset-hash-bytes`, 4 GiB), as `Reason: over-cap` on the hash
  and the size. `file-unreadable` and `dir-unlistable` are faults, not
  limits. `--max-source-metadata-bytes` leaves `truncated` keys in the
  Annotation and no reason.
- Every other limit records nothing; most warn. The model extract cap
  (512 MiB; metadata not read) prints `WARNING ... [over-cap]` (checked
  by a run); the licence file and usage-scan caps, the Hub timeout and
  the fixed caps of the model readers warn too (the code of each line
  not checked). A PyPI lookup for a dependency that fails or times out
  prints nothing (a later run over the network). `--offline` skips lookups and, by the
  later measurement for dependencies, prints no line.
  `--trust-model-files` off (reader not run) prints
  `INFO ... [reader-unsafe]` (checked by a run, below) and records
  nothing. Others end the run with an error and no SBOM (download size,
  build timeout, Git).
- No code writes a lower bound: `lower-bound` and `Budget` are in the
  model and have no writer.
- A downloaded PyPI file whose hash differs from the index's ends the
  run (`digest-invalid`), so no SBOM holds a measured and a stated hash
  that differ on that route. The Hub's stated hash is never read; a
  pointer file and its content are never both held.
- Merge of two SBOMs with ids from an ID registry: 2 of 19 elements of
  each run (the pinned files) lie outside the run's document namespace;
  without a registry, none. So a run's scope is its namespace plus a
  short list of ids, as ruled.

So the run record's settings, by the rule "listed only if a reason can
point at it", would hold one entry today. Which of the limits that only
warn become recorded facts is ruled as the scope of PR 2.4
([flip.md](flip.md), F-2).

Checked by a run (2026-12-08, GGUF fixture in a wheel): a model reader
not allowed prints `INFO: ... [reader-unsafe]`, not a `WARNING`; and
`--max-model-extract-bytes` acts on a wheel only (`loom model` prints
`[option-no-effect]`). The capped SBOM and the gated one are
byte-identical.
