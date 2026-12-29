---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The content-facts sweep: the run of PR 2.3b

> A record of one run. 0.26.0 writes no provenance form of 0.25.2 or
> earlier, and only its credential check reads one (to stop too); the two forms below are those of the trees compared.

See also: [content-facts-sweep.md](content-facts-sweep.md) (the tool, its
corpus and the earlier runs),
[wiring-step-2/flip.md](../design/provenance-taxonomy/wiring-step-2/flip.md)
(the rulings the differences are classed by).

## What the tool learnt for the flip

The tool reads both versions of the fields statement: `fields` holds v1
entries, `field` (v2) holds claim records, and v2's `legacy` map holds today's entries.
It reads both comment lines, `Metadata provenance:` and
`Metadata provenance/2:`, merged by field. The run record (`kind: run`) is
ignored. A claim record is compared as canonical JSON (its claim string, in
the comment form), so v1 against v2 shows as provenance-changed. `writer_of`
and `shape_of` recognise each writer in the claim form from its `technique`,
`basis`, `reason` and `source` words, beside the old `Method` and `Evidence`
rules. `_cs_shapes.CLAIM_NAMES` maps each old shape name to its claim-form
name, and `missing_shapes` and `lost_shapes` accept either, so a renamed
shape is not "lost". New claim shapes: `W8:byte-count` (a size counted from
the bytes read now has an entry), `W3:stated-length`, and
`W8:not-measured/over-dataset-hash-size` or `.../over-size-number-limit`
(replacing `over-cap`).

## The run (2026-12-09)

`main` at `908ca9ea` (an extract of `src` by `git archive`) against the tree
of PR 2.3b, offline, `--jobs 6 --expect-diff`, Python 3.10, macOS. Exit 0;
no `--expect-shape-loss` was needed.

- 147 runs a side; the Git LFS pointer case ends as expected (exit 1, no
  SBOM) under its four settings on both sides.
- Records, each side: digest 688, size 8, count 204. Inputs that lost every
  record: 0. Changes: 145, every one `provenance-changed` (a record whose
  value is equal and whose entry differs, an entry added to a record
  that had none included), none `value-changed`, `record-added` or
  `record-lost`: W1 56, W2 8, W3 48, W4 16, W6 4, W7 4, W8 4 digests and
  5 sizes (the 5 include the size below that gained its entry).
- Bytes: 143 SBOMs differ (every usable one); stderr differs in 6 runs,
  each by the code of one line only: `[over-cap/dataset-hash-size]` (the
  two loom runs) and `[over-cap/model-extract-size]` (the capped wheel,
  four settings). Stdout and exit status: identical.
- Graphs, compared element by element with the head's run record set
  aside (a script of the session, not part of the tool): every element id
  and every `Annotation-n` the same in all 143; no element differs but in
  its `comment` (79) or, for an Annotation, its `statement` (181 fields
  statements, `fields/1` to `fields/2`). Values, relationships and
  `verifiedUsing` unchanged.
- Each `fields/2` statement: its `legacy` map equals the base's entries
  of those fields; its `field` map holds the content facts only (count
  tensor-element-sum 42, element-count 6; array length element-count 45,
  stated-length 3; hash content-hash not-measured 4, pointer-oid 7; size
  file-stat measured 2, not-measured 1). One record gained an entry it
  had none of: the loom file's `byte_size` (`byte-count`, P-3), in both
  loom runs; the tool counts it as `provenance-changed`, since the record
  (the size) was on both sides.
- Run records: one in each of the 141 SBOMs that have an `SpdxDocument`,
  the merge's included, each with its scope (O-18); none in the two loom
  fragments, which have none. The merge of the three fixture fragments
  (none with a record) has one record, scoped to the merged document's
  own namespace: no fragment element is in it.
- Sizes: 1,065,606 to 1,206,161 bytes over 143 SBOMs (+13.2 %); the GGUF
  model `both-full` 11,037 to 12,667; the merge 8,141 to 9,018; the loom
  fragment 15,295 to 16,461. (A first run, before the scope, gave
  1,191,005.)

Not covered: W5 and W9 (`--network` was not run for this tree); Windows;
a merge across the flip with a real `main` fragment (the tests make
one from a new SBOM; a session run with the base tree's GGUF SBOM, both
orders, gave one `fields/2` statement and one line of each form); the content of the `/2` comment line against the minimal rule
on a real transparent source.

## The run of PR 2.4

The tool learnt the source outcome: a string of a `fields/2` statement's
list `source_outcome`, or a `Source outcome/1:` line of the comment, is
a record of the kind `outcome` (not a content fact; not in the default
`--expect-kinds`, so a tree before PR 2.4 passes the guard), one per
(run, element, source), its field `source_outcome.<source>`, its value
the string from `Outcome:` on, its writer `source-outcome`. The corpus
gained `wheel-sweepdemo-gated` (a wheel around the fixture
`pytorch/example-model.pth`, the default readers).

Last run (2026-12-09), offline, `--expect-diff`, base `git archive
c0b35115 src` (the `origin/main` merged into this branch; `main` has moved
since), head this tree after the owner's rulings of that day (path and
`Container` labels, the wheel's canonical name, the comment line of its
own): 151 runs; 143 byte-identical in every file (SBOM, stdout, stderr,
exit); 8 SBOMs differ, the two cases at the four settings; stdout, stderr
and exit equal in every run. Records: digest 716 to 716, size 8 to 8,
count 204 to 204, outcome 0 to 8; 8 changes, all `record-added` of the
kind `outcome` (4 `over-model-extract-size` on
`sweepdemo/model.safetensors`, 4 `reader-not-run` on
`sweepdemo/model.pth`, each with `Container:
sweepdemo-0.1.0-py3-none-any.whl`); 0 lost, 0 lost inputs. In the 8 SBOMs
the element ids, the `Annotation-n` counters and every value but the
model's fields statement and comment are equal (a script over the saved
SBOMs). SBOM bytes 1,235,316 to 1,237,398 (earlier runs of this branch:
1,236,852 with base-name labels, 1,237,524 with the outcome on the `/2`
line).

Not covered: Windows; W5 and W9 (no `--network`); the Git URL and PyPI URL
routes (the tests reach them, the offline corpus does not).
