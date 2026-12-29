<!--
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
Created: 2026-12-08
Last-Modified: 2026-12-29
-->

# Wiring step 2, PR 2.2: typed claims that still print today's strings

See also: [content-facts.md](content-facts.md)
(the plan of the step and the owner's rulings),
[flip.md](flip.md) (PR 2.3a, 2.3b, 2.4),
[content-facts-sweep.md](../../../implementation/content-facts-sweep.md)
(the sweep: it found no difference on its corpus, for the writers
W1 to W4 and W6 to W8).

Status (2026-12-08): merged (681), output unchanged. Each
writer of a content fact builds a typed `Claim` and turns it straight
back into today's exact string. The content sweep of `scripts/content_sweep`
against `main` on that tree reported
`changes=0 lost_inputs=0 files_different=0` over 147 runs, run again after the review fixes. Its
limit: it reaches W1 to W4 and W6 to W8, not W5 and W9, whose strings are
pinned by unit tests. A reviewer also called all nine writers on both
trees over 15,189 generated inputs and found one difference: an array
whose GGUF key is the empty string lost its empty `Field` segment. It is
fixed and pinned by a test. PR 2.3b then changes the rendering
([flip.md](flip.md)).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). The "today's strings" below are
> gone.

## Design

A claim's facets alone cannot rebuild today's string: the legacy mapping
maps different strings to the same facets (`array_length`,
`member_count` and `one_weight_per_feature` share all five; a measured
hash prints `Evidence: measured_read` at one writer and nothing at
another; the Safetensors qualifier `(header only)` exists only in the
old text). So the writer gives the claim and a small hint of the old
form:

- `LegacyForm(method, field, evidence)`: the old `Method` word, the old
  `Field` text and the old `Evidence` word. `field=None` uses the claim's
  location (no segment when it is `None`; an empty location writes an
  empty `Field` segment, as the old builders did); `NO_FIELD`, the one
  member of the enum `NoField` and so apart from every string, writes no
  `Field` segment whatever the location; `evidence=None` writes no
  `Evidence` segment.
- `claim_entry(claim, form) -> str` composes today's string through the
  provenance builders. Before it does, it checks the claim
  (`claim_problems`) and checks that the claim's facets match a legacy
  mapping row of `form.method` and of `form.evidence` (a row is compared
  on the facets it sets); a mismatch, a `reason` without the legacy
  evidence `not_measured`, or a claim with no source is a programming
  error (`InternalError`). It writes `Value` when the claim has one.
- `record_claim(provenance, claim, form)` (also in
  `core/legacy_entry.py`) writes the entry under `claim.field`.
- `relabel_entry(entry, old, new)` rewrites the source label of an entry
  of either form; the scanner uses it.

What travels from the writers to the encoders stays a plain `str` in
this pull request, so no encoder changes. In PR 2.3b `claim_entry`
returns the claim string (`claim_text`); the encoders, the comment
writer and the readers of a `fields` statement change with it
([flip.md](flip.md), "What to build").

A typed claim carries the source label as read, not the cleaned one: the
claim string escapes a backslash that the old cleaner leaves alone, so a
label cleaned twice would differ after the flip.

Between a writer and the encoders one place rewrites an entry as text:
the scanner puts the real file name back in place of a temporary one
(`extract/scanner.py`), through `relabel_entry`, which also knows a claim
string.

No code outside `core/claim` knows the kind of a source; each writer
passes it as a constant. `element` is not known at a writer (readers run
before ids exist) and stays unset.

## The writers

| Writer | Where | Shape today | Claim |
|---|---|---|---|
| W1 | `extract/ai_model/parameter_count.py` | `Source \| Field \| Method: tensor_element_sum` | `sbom-tool`, `derived`, `tensor-element-sum`, `measured`, kind `artifact-content` |
| W2 | `extract/ai_model/crfsuite.py` | `... \| Method: one_weight_per_feature` | `element-count`, `measured` |
| W3 | `extract/ai_model/gguf.py` | `... \| Method: array_length`, and with `Evidence: declared` when the header bound stopped the walk | whole array: `element-count`, `measured`; bounded: `originator`, `declared`, no method class |
| W4 | `extract/ai_model/archive_member.py` | `... \| Field: ZIP archive structure \| Method: member_count` | `element-count`, `measured` |
| W5 | `extract/remote/huggingface_field.py` | `Source: Hugging Face Hub \| Field \| Method: tensor_element_sum` | `other-party`, `detected`, kind `registry` |
| W6 | `assemble/spdx3/_document_files.py` | `Source: <path> \| Method: lfs_pointer` | `originator`, `declared`, kind `pointer`, location `oid` |
| W7 | `_loom_caller.py` | as W6 | as W6 |
| W8 | `_loom_dataset_keys.py`, through `Fact` | `Evidence: not_measured \| Reason`, `Evidence: measured_stat`, the W7 shape | `content-hash` or `file-stat`, `not-measured` with its reason, or `measured` |
| W9 | `assemble/spdx3/provenance_acquisition.py` | `Source \| File \| Value \| Evidence: measured_read` or `declared` | `content-hash`, `measured`; declared: `other-party`, `detected`, kind `registry` |

A claim with the method class `read` written out is refused by the
checks, so the claims of W3 (bounded), W5, W6, W7 and W9 (declared)
leave the class unset.

## Order of work

Built in three parts; the sweep was run on the whole, not on each part
alone.

1. Shared code, W9 and the scanner: `core/legacy_entry.py` (new),
   `core/claim/_techniques.py`, `extract/scanner.py`,
   `assemble/spdx3/provenance_acquisition.py`, and the two tests that
   list the method words in the source.
2. W1 to W5: the model readers (their claims are in
   `extract/ai_model/_content_claims.py`) and the Hub route;
   `huggingface_field.py` was split (a move; W5 was converted with it):
   `hub_producer_and_count` (W5) is now in
   `extract/remote/huggingface_hub_info.py`.
3. W6 to W8: `_document_files.py`, `_loom_caller.py`,
   `_loom_dataset_keys.py`, `core/lfs_pointer.py`.

W5 and W9 are not reached by the sweep (W5's location is
`model_info safetensors.total`, or `gguf.total`). Their proof here is
the unit test that pins the exact string (`test_huggingface_producer_count.py`,
`test_generate_pypi_provenance.py`, which also pins a measured and a
stated hash that differ). W4's string is pinned in
`test_content_fact_labels.py`.

## Choices ruled before PR 2.3

None of these reaches the output in this pull request. The owner ruled
all five on 2026-12-08; item 3 keeps one point that is still a choice of
the writers.

1. Ruled (owner, 2026-12-08): the technique for reading a pointer
   file's `oid` is `pointer-oid`, and for an array length the header
   states `stated-length`. A technique says how the value was obtained;
   where it was read is the source's part.
2. Ruled (owner, 2026-12-08), for now: W9's entry for a hash Pitloom
   measured of a downloaded file stays beside the entry for the hash the
   index states. The rule for a measured hash is then: no entry of its
   own, unless another claim for the same hash is recorded. Missing, and
   aimed for: the verdict. Neither entry says the two values were
   compared and agree; that is the conflict record's work (two
   candidates, a grade, the rule applied), and recording how a conflict
   was resolved is part of the taxonomy's goal. The two entries become
   its two candidates in the conflict step. To check before the flip:
   what Pitloom does when the two values differ.
3. Ruled (owner, 2026-12-08): W4's `ZIP archive structure` says how the
   value was read, not where, and is dropped at the flip: the claim has
   no location, and the technique stays the general `element-count` (no
   technique of its own for archive members). What was counted is told
   by the field. Still a choice of the writers, not ruled: the PT2
   member path and ONNX's locations stay as addresses.
4. Ruled (owner, 2026-12-08), W8 (`_loom_dataset_keys.py`): a size not
   measured has the technique `file-stat` (on a `not-measured` claim
   the technique names the way that was meant, with the reason saying
   why it did not happen); a directory has the kind
   `artifact-content`, no kind of its own. A size
   above 2**53-1 is written as a `not-measured` claim with the reason
   `over-cap`, as `count_fact` gives it.
5. Ruled (owner, 2026-12-08): before PR 2.3 the sweep gets cases that
   reach W5 and W9 over the real network, behind a flag: a Hub model
   pinned to a commit and a PyPI file by its exact address. The sweep
   blocks the network by default so that a run can be repeated anywhere;
   for a comparison of two trees made minutes apart the remote only has
   to stay the same for those minutes. A failed fetch is a failed run
   (exit 2), to run again. Not chosen: a driver that replaces the fetch
   in process (it would not show the real path).

## Known limits

- The guard on method words (`tests/_provenance_methods.py`) reads a
  literal or a named constant in `LegacyForm(...)` and in
  `provenance_segment(..., "Method", ...)`. It does not see a word built
  by joining strings, a form changed with `dataclasses.replace`, or
  `LegacyForm` called under another name; a file with a variable word is
  listed as unseen once, however many such calls it holds.
- W9 with a hash that is not text (`None`) wrote nothing useful before
  (it raised) and now writes the entry without its `Value`; the callers
  never pass one (the download's hash is checked first).
- Two reviews compared the writers on the base and on this tree by
  calling them directly (15,189 and 15,102 generated cases); neither ran
  on Windows.
