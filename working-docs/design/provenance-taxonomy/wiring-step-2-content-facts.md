---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 2: content facts (plan; PR 2.0 to 2.2 built)

See also: [README.md](README.md) (the claim model),
[handover-0-25-2.md](handover-0-25-2.md) (the claim model as built),
[wiring-step-2-typed-claims.md](wiring-step-2-typed-claims.md) (PR 2.2),
[basis.md](basis.md), [reason.md](reason.md), [method.md](method.md),
[../evidence-levels.md](../evidence-levels.md).

Status (2026-12-08): a plan from a read-only inventory of the code. PR 2.0
is merged (679) and PR 2.1 is merged (680). PR 2.2 is built in the pull
request that follows 680 ([wiring-step-2-typed-claims.md](wiring-step-2-typed-claims.md)).
PR 2.3 and PR 2.4 are not started. Nothing changes the output yet. Line
numbers and counts are as read on the day of the inventory; check them
again before use. The open questions at the end are the owner's.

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
| W7 | `_loom_caller.py` (`pointer_provenance`) | `verified_using` | as W6 | as W6 |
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
after   Source: data.bin | Kind: artifact-content | Asserter: sbom-tool | Method: derived | Technique: content-hash | Basis: not-measured | Reason: over-cap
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

Not built:

- Written form of a source outcome: one string, `Source: <label> | Kind:
  <kind> | Outcome: <outcome> | Reason: <reason>`, with a new key
  `Outcome`, kept per source and not per field. A content fact keeps its
  `not-measured` claim instead (a proposal).

## Pull requests, in order

| PR | Content | Output | Status |
| --- | --- | --- | --- |
| 2.0 | the problem record; the read side learns the new keys; the gaps of the legacy mapping; a test that `minimal` keeps the same entries | none | merged (679) |
| 2.1 | a sweep script on the machinery of `scripts/licence_sweep` (`scripts/content_sweep`), with a baseline note | none | merged (680) |
| 2.2 | typed claims at W1 to W9 through `claim_entry`, rendered in today's strings; sweep with no difference, golden file unchanged | none | built, not merged |
| 2.3 | content facts written in the new form; docs (`docs/metadata-provenance.md` and the pages that quote these strings), the skills' reference pages, the message catalogue lines that quote `not_measured`, the golden file, the manual CLI checks, one CHANGELOG bullet, the format-gap ledger | changes | not started |
| 2.4 | one PR per case: records for the facts written nowhere today (a measured size, a model over its cap), each with its own sweep and an id check | changes | not started |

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
   - a part or a fallback of the value (`keras_version attribute (major
     version)`, `version (archive_version fallback)`, `(unparsed)`)
     moves to its own key: a fallback to the rule or technique, a part
     to `Change`, a read status to `Note`.
   Not run in the inventory: the Hub, wheel, sdist and environment
   routes; each is listed when its area is wired.
5. Ruled (owner, 2026-12-08): the records for the facts written nowhere
   today are built in step 2, as PR 2.4.
6. Ruled (owner, 2026-12-08): dependency hashes from PyPI and lock
   files change form in the dependencies step, not in step 2.
7. Ruled (owner, 2026-12-08): no `Budget` on a `not-measured` claim;
   `Budget` stays the amount read for a `lower-bound`. The limits of
   the run are written once, in the run record (below).
8. Ruled (owner, 2026-12-08): a conflict record when a measured value
   differs from a stated one waits for the conflict step; step 2 keeps
   today's silent replacement (a known gap until then).
9. Ruled (owner, 2026-12-08): one problem record (code, rule, place)
   for the checker and the string parser, built in PR 2.0.

Ruled for the read side (owner, 2026-12-08):

- While areas are mixed, an element keeps one fields annotation. Its
  statement carries the marker of the second version and two maps:
  `fields`, the entries in the new form, and `legacy`, the entries of
  the areas not yet wired, as the first version writes them. No second
  annotation is added, so no element id shifts. The `legacy` map goes
  when every area is wired.
- The comment form marks a line in the new form by its prefix,
  `Metadata provenance/2: `; a line in the old form keeps
  `Metadata provenance: `. Still open: whether the comment form stays
  after every area is wired, or is documented as the short form with
  the annotation form for full detail.
- The `minimal` detail keeps in the new form exactly what it keeps
  today: an entry is dropped only when its asserter is `originator`, its
  basis is `declared`, it has no method, technique, change step or
  superseded value, its source is one of the transparent sources and it
  is not a classifier entry. Still open, for after every area is wired:
  what "high signal" should mean in the claim model.
- That rule alone does not keep today's set: today an entry with any
  `Method` is kept, and the class `read` is never written in the new
  form. A parity test over the legacy mapping
  (`tests/assemble/test_provenance_minimal_claims.py`, `_DIVERGING_ROWS`)
  pins the six rows that differ on a transparent source:
  `flit_dynamic_metadata`, `pdm_dynamic_version`, `pinned_requirements`,
  `resolved_lockfile`, `yaml_frontmatter` and `hub_dataset_id` (the
  location). `lfs_pointer` and the `array_length` header-budget case
  agree now: each has a technique (`pointer-oid`, `stated-length`), and
  "has a technique" keeps the entry. Ruled (owner, 2026-12-08): each
  other such way of reading gets a technique in the new form (or its
  class is corrected to `parsed` where it is one), named when its area
  is wired, so that "has a technique" keeps the entry and what the old
  `Method` said is not lost. In real output the two of this step have a
  model file or a pointer file as their source, which is not a
  transparent source: to confirm by the sweep before the change of
  output.

Not verified by the inventory: whether the Hub route also sums the file,
so that its count and the Hub's sit on one element; which surfaces reach
W7 and W8 besides the loom library and the `id` command.

## The run record (ruled in outline, not designed)

Ruled (owner, 2026-12-08), from questions 2 and 7: one Annotation on the
`SpdxDocument` element records facts about the run, not about an
artefact. It is common to every field and has two parts:

- defaults: what an entry that is not written means (a hash Pitloom
  measured itself has no entry of its own);
- settings: what was in force during the run, where it explains a claim.

A setting is in the record if, and only if, a `Reason` on a claim or a
source outcome can point at it: a size cap (`over-cap`), a read budget
(`lower-bound`), a time limit of a source, network access, a reader that
was not allowed to run. Each has a stable name; all are listed in a
fixed order, reached or not. A setting that only ends the run with an
error is not listed.

Merge: the merged document keeps the record of the merging run and one
record for each fragment whose record differs, each with the fragment's
root elements as its scope; equal records fold into one. A field of a
unified element that came from a run other than the root's gets its
entry written out.

Before the design: read how `merge` treats a fragment's `SpdxDocument`
element and the Annotations on it today (not measured yet). The sweep
of PR 2.3 reports the document size before and after, for one run and
for a merge; the owner sees real output before that pull request.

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

Ruled (owner, 2026-12-08): the scope of a run record is stated, never
read from the spelling of an id. One record in a document needs no
scope: it covers every element. After a merge that leaves several
records, each record that is not the root's states its scope: a
namespace, written only when the merge has checked that every element of
that run has the prefix and no other element has it; an element that
fails the check is listed by its id (or its entries are written out).
To measure before the design: a merge of two SBOMs whose ids come from
an ID registry (ids outside the document's namespace), to see how often
the list of exceptions appears.

Ruled (owner, 2026-12-08): every SBOM Pitloom generates has its run
record, at every detail level and also when every default applies and no
limit was reached: an entry that is not written is a claim only where
the default is stated.

Ruled (owner, 2026-12-08): the run record is a statement of its own,
with `kind` `run` and its own schema marker; it is not a fields
statement with more maps. A reader picks its parser by the marker.

Ruled (owner, 2026-12-08): the schema markers leave the host
`pitloom.dev`, which does not exist, for an address under
`https://bact.github.io/pitloom/`, where the schema files can be
published once the new schemas are settled. These statements are
Pitloom's own and part of no standard: no backward compatibility is
kept for them. A marker is
`https://bact.github.io/pitloom/provenance/<kind>/<version>`. Of
the markers nothing writes yet, `fields/2` and `conflict/2` have the new
address now (`SCHEMA_BASE` in `core/claim/_vocab.py`); `run/1` gets it
when the run record is designed (no constant exists). The markers
written today (`fields/1`, `artifact-metadata/2`, `conflict/1`,
`enrichment/1`, `unification/1`) change with the flip of PR 2.3, which changes output, with the user
pages, the skill reference and the CHANGELOG.

Ruled (owner, 2026-12-08): the namespace of the taxonomy's terms, which
the SSSOM mapping set declares under `https://pitloom.dev/provenance/terms/`
today, takes the same base:
`https://bact.github.io/pitloom/provenance/terms/<term>`. It is applied
when the terms are settled (the last step), not before: the names still
move.

Ruled (owner, 2026-12-08): a setting in the run record is named for
what is limited, `<what>-<dimension>` in kebab case, with its value and
unit (`file-hash-size: 8 GiB`, `hub-timeout: 30 s`, `network: off`); the
names do not follow the spelling of a command-line flag. The list of
settings is not made yet: it comes from an inventory of every limit in
the code that a reason can point at.
The owner adds: where it makes sense, a command-line flag may later be
renamed to match its setting's name in the SBOM (the direction is flag
follows SBOM, not the reverse); not decided per flag yet.

Ruled (owner, 2026-12-08): PR 2.3 is two pull requests. The first moves
the schema markers written today to the new address and changes nothing
else. The second changes the meaning together: content facts in the
claim form, the run record, no entry of its own for a hash Pitloom
measured, and the bracketed locations by kind. Each has its own sweep
report of before and after.
