---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 2: content facts (plan, not built)

See also: [README.md](README.md) (the claim model),
[handover-0-25-2.md](handover-0-25-2.md) (what is built as shadow code),
[basis.md](basis.md), [reason.md](reason.md), [method.md](method.md),
[../evidence-levels.md](../evidence-levels.md).

Status: a plan from a read-only inventory of the code on 2026-12-08.
Nothing here is built. Line numbers and counts are as read on that day
on the branch of the shadow package; check them again before use. The
open questions at the end are the owner's.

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
each area is likely to correct a few names. Step 2 starts after the
shadow package and the typed licence modules are merged.

## Who writes a content fact today

Sites that write provenance for a content fact:

| Id | Where | Field | Today (one real line) | In the claim model |
| --- | --- | --- | --- | --- |
| W1 | `extract/ai_model/parameter_count.py` (`derived_parameter_count`; Safetensors, GGUF, ONNX, PT2) | `parameter_count` | `Source: <file> \| Field: tensor shapes (header only) \| Method: tensor_element_sum` | `sbom-tool`, `derived`, `tensor-element-sum`, `measured`, kind `artifact-content` |
| W2 | `extract/ai_model/crfsuite.py` | `parameter_count` | `... \| Field: FEAT.num \| Method: one_weight_per_feature` | `derived`, `element-count`, `measured` |
| W3 | `extract/ai_model/gguf.py` (`_categorize_gguf_fields`) | `properties.<key>.length` | `... \| Method: array_length`, with `\| Evidence: declared` when the header budget stops the read | `derived`, `element-count`, `measured`; the budget case is `originator`, `read`, `declared` |
| W4 | `extract/ai_model/archive_member.py` | `properties.archive_member_count` | `... \| Field: ZIP archive structure \| Method: member_count` | `derived`, `element-count`, `measured` |
| W5 | `extract/remote/huggingface_field.py` (`hub_producer_and_count`) | `parameter_count` | `Source: Hugging Face Hub \| Field: model_info safetensors.total \| Method: tensor_element_sum` | `other-party`, `read`, `detected`, kind `registry` |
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
inventory: no row for `array_length` with `Evidence: declared` (W3); the
`declared` evidence row gives `other-party`/`declared` where the PyPI
digest is ruled `detected` (W9); the `measured_read` row has no technique
(a size counted from the bytes read); no family for the hash comment
texts; a location with a qualifier in brackets has no row.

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

The read side does not know the new keys, so new strings written today
would be misread:

- `parse_provenance_value` takes `Kind`, `Asserter`, `Technique` and
  `Basis` as notes.
- The entry ranking reads only `Evidence`, so a `not-measured` entry in
  the new form ranks as `declared` and would block a later declared fact.
- The fragment merge matches the text `not_measured`, so a superseded
  `not-measured` entry would no longer be dropped.
- The `minimal` detail filter must keep an entry whose asserter is not
  `originator` or whose basis is not `declared`; else the Hub's count is
  dropped.

Proposals for what the shadow package lacks:

- Written form of a source outcome: one string, `Source: <label> | Kind:
  <kind> | Outcome: <outcome> | Reason: <reason>`, with a new key
  `Outcome`, kept per source and not per field. A content fact keeps its
  `not-measured` claim instead.
- One problem record for the checker and the string parser (code, rule,
  place). The "unmapped" records of the licence adapter and of the legacy
  mapping are not problems and merge later.
- Where the checker runs: in one writer, `record_claim`, in
  `core/evidence.py`; a problem there is a programming error
  (`InternalError`), because every facet checked is a constant in code
  and text from a file is only escaped, never judged. In tests, every
  entry written is parsed and checked.
- The legacy builders `provenance_source` and `provenance_segment` stay
  for the areas not yet wired. While both exist, a guard holds the two
  parsers equal on source, location, reason and basis for every wired
  claim, and a down-converter built from the legacy mapping must give
  back today's string byte for byte.

## Pull requests, in order

| PR | Content | Output |
| --- | --- | --- |
| 2.0 | the problem record; the read side learns the new keys; the gaps of the legacy mapping; a test that `minimal` keeps the same entries | none |
| 2.1 | a sweep script on the machinery of `scripts/licence_sweep`, with a baseline note | none |
| 2.2 | typed claims at W1 to W9 through `record_claim`, rendered by the down-converter; sweep with no difference, golden file unchanged | none |
| 2.3 | content facts written in the new form; docs (`docs/metadata-provenance.md` and the pages that quote these strings), the skills' reference pages, the message catalogue lines that quote `not_measured`, the golden file, the manual CLI checks, one CHANGELOG bullet, the format-gap ledger | changes |
| 2.4 | one PR per case: records for the facts written nowhere today (a measured size, a model over its cap), each with its own sweep and an id check | changes |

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

1. Which schema name holds the new strings: the present fields schema
   with both vocabularies during the steps, or a second version of it.
   Proposed: a second version, so a reader knows which parser to use.
2. Measured values with no entry: a project file's hash has none today.
   Proposed: no entry for any hash Pitloom measures (the hash is its own
   record); a size always has one (it does not say whether it came from
   a file status or from a read).
3. A size counted from the bytes read: a new technique (`byte-count`),
   or reuse `content-hash` or `file-stat`. Proposed: `byte-count`.
4. A location with a qualifier in brackets (`tensor shapes (header
   only)`): drop the qualifier or move it to `Note`. Proposed: drop it;
   the technique says how the value was read.
5. Records for the facts written nowhere today: in step 2 or later.
   Proposed: step 2, as PR 2.4.
6. Dependency hashes from PyPI and lock files: now, or in the
   dependencies step. Proposed: the dependencies step.
7. `Budget` on an over-cap `not-measured` claim. Proposed: not written;
   the model asks for it only on `lower-bound`.
8. A conflict record when a measured value differs from a stated one: in
   step 2 or in the conflict step. Proposed: the conflict step; step 2
   keeps today's silent replacement and says so.
9. One problem record now for the checker and the string parser only.
   Proposed: yes.

Not verified by the inventory: whether the Hub route also sums the file,
so that its count and the Hub's sit on one element; which surfaces reach
W7 and W8 besides the loom library and the `id` command.
