---
Created: 2026-09-13
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Performance optimisations

Status: open; each entry is a known cost that is not fixed unless it says so.

Known, non-blocking optimisation opportunities — analysed and deferred,
not rejected. Each entry records the bottleneck, expected impact, what
blocks a fix, and where the relevant code lives.

See also: [roadmap.md](roadmap.md) (feature-oriented plan).

---

## A merge is quadratic in the elements that take a later id

**Identified:** review of #876 (2026-12-24); measured 2026-12-25 for the
pre-release review. Not a regression: 0.25.2 takes the same time.

**Which merges:** a file, package or dataset of an earlier input is the same
(by SHA-256) as one of a later input, and the later id is the one to keep
(`_MergeIndex.outranks`: more inputs use its namespace). Typically three
inputs: one with ids of its own, then two that share ids through the ID
registry. Two are enough when the first also has an id of the second's
namespace. Any other merge measured is linear.

Seconds for `generate_merged_sbom()`, *n* files in each of three inputs, one
run each, Python 3.13 on a 4-core Linux machine busy with other work (so read
the growth, not the last digit):

| Merge | n = 125 | 250 | 500 | 1,000 | 2,000 |
| --- | -: | -: | -: | -: | -: |
| Shared ids first | 0.18 | 0.46 | 0.93 | - | - |
| Shared ids later, index rebuilt | 1.1 | 7.1 | 28 | 124 | - |
| The same, 0.25.2 | 1.1 | 7.5 | 30 | - | - |
| The same, a relationship to each file | 2.8 | 11 | 43 | - | - |
| Shared ids later, index entry moved | 0.32 | 1.2 | 3.8 | 13 | 51 |
| The same, a relationship to each file | 0.66 | 2.1 | 6.6 | 23 | - |

Two inputs with no such id, *n* = 1,000: 0.7 to 1.5 s, and 2.7 s with a relationship to each
file of both.

**Where the time went** (`cProfile`, *n* = 250): 93% in
`_MergeIndex.promote`, called once per element that takes the later id. It
rebuilt the whole index of the document (`create_index()`, 77%) and rewrote
the references of every element (`rewrite_references`, 16%).

**Done:** `promote` moves the one index entry
(`_fragments_rewrite.move_id`): seven to nine times faster at 500 and 1,000
files. 5,500 random merges, with 4,718 such moves, gave the same SBOMs and
lines before and after. They can differ only when an object held inline has
the id of an element: the rebuild indexed it, so the clash was then seen.

**Fixed by #1105:** linear. While one fragment's elements are matched, the
references of the document change only by a promotion. So the first one of a
fragment rewrites every reference, as before, and notes which elements name each
id (`_fragments_later_id.Referrers`); each later one rewrites those that name its
id. The roots and the ids dropped earlier are found the same way. CPU seconds of
`loom merge`, shared ids later, *n* files in each of three inputs:

| *n* | 250 | 500 | 1,000 | 2,000 | 4,000 |
| --- | -: | -: | -: | -: | -: |
| Before | 1.9 | 2.7 | 7.5 | 24.2 | 96.0 |
| After | 1.0 | 1.9 | 2.2 | 3.1 | 5.1 |

Left: one relationship that lists every file is rewritten whole for each of them,
8.5 s for 4,000 files in each input, before 80.5 s (review of #1105).

Rejected: collecting the renames and rewriting once after the fragment. An id
given up can be taken by another element of the same fragment, and a rename can
follow a rename; rewritten at once, each later step reads what it read before.

---

## Eager PyPI prefetch ignores locally-filled fields

**Done** in #0000 (identified in the review of #212, 2026-09-13). PyPI is not asked
about a package whose lock gives the hash and whose installed copy, of the same
version, states an author and a licence (`_dep_local_fields.py`). It is a look
ahead at what is stated: a package left with a gap after all is looked up when it is
built, in the same run of lookups, so the SBOM is the same.

**Measured** 2027-01-02 with a stand-in for PyPI, 100 installed packages and a
`poetry.lock` with hashes: 2 requests, before 100; `loom project` takes 2.1 s, before
3.0 s, at 50 ms an answer, and 2.4 s, before 4.8 s, at 200 ms. With 80 of the 100
installed: 22 requests.

**No change** without a lock that has hashes, or with nothing installed: the hash, or
the author and the licence, is then only on PyPI.

---

## Rust backend / parallel hashing

**Identified:** roadmap review (moved from [roadmap.md](roadmap.md))

**Bottleneck:** For large projects, two CPU-bound operations dominate
wall-clock time: build log parsing and per-file SHA-256 hashing for
Merkle root computation. Both are embarrassingly parallel and
byte-processing-intensive — good candidates for a compiled backend.

**Expected impact:** Significant for projects with thousands of files
or large build logs. Not blocking any current use case at the private
alpha scale.

**What blocks it:** Requires introducing a Rust build dependency
(via PyO3/maturin) into a pure-Python project. Worth deferring until
profiling shows these are the real bottlenecks at production scale.
