---
Created: 2026-09-13
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Performance optimisations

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
(`_MergeIndex.outranks`: more inputs use its namespace). That needs three
inputs or more: one with ids of its own, then two that share ids through the
ID registry. Any other merge measured is linear, two inputs included.

Seconds for `generate_merged_sbom()`, *n* files in each input, one run each,
Python 3.13 on a 4-core Linux machine busy with other work (so
read the growth, not the last digit):

| Merge | n = 125 | 250 | 500 | 1,000 | 2,000 |
| --- | -: | -: | -: | -: | -: |
| 3 inputs, the shared ids come first | 0.18 | 0.46 | 0.93 | - | - |
| 3 inputs, the shared ids come later | 1.1 | 7.1 | 28 | 124 | - |
| The same, 0.25.2 | 1.1 | 7.5 | 30 | - | - |
| The same, a relationship to each file | 2.8 | 11 | 43 | - | - |
| Shared ids later, with the cheap fix below | 0.32 | 1.2 | 3.8 | 13 | 51 |
| The same, a relationship to each file, cheap fix | 0.67 | 2.1 | 6.7 | - | - |

Two inputs, *n* = 1,000: 0.7 to 1.5 s, and 2.7 s with a relationship to each
file of both.

**Where the time goes** (`cProfile`, *n* = 250): 93% is in
`_MergeIndex.promote`, called once per element that takes the later id. It
rebuilds the whole index of the document (`create_index()`, 77%) and rewrites
the references of every element (`rewrite_references`, 16%).

**Cheap fix (S, not applied):** `promote` moves the one entry of
`obj_by_id` from the old id to the new instead of `create_index()`. Seven to
nine times faster at 500 and 1,000 files. In a trial the merges above and
1,500 random merges gave the same SBOMs and lines, and 1,220 fragment tests
pass. Still quadratic, through the rewriting.

**Full fix (S-M):** collect the renames of a fragment and rewrite the
references once after it. Not tried. To check first: which later steps of
the same fragment read a reference that is rewritten at once today.

**Until then:** the inputs that share ids first, by file name. The order also
decides which value a conflict keeps.

---

## Eager PyPI prefetch ignores locally-filled fields

**Identified:** PR #212 code review (2026-09-13)

**Bottleneck:** `_prefetch_combined_release_info()` in
`_document_locked_deps.py` eagerly fetches PyPI release JSON for *every*
dependency before any per-package enrichment runs. Even when installed
metadata + a lock-file hash fully satisfy a dependency's `originator`,
`license`, and `hash` fields, the PyPI network call for that package was
already made and wasted.

The per-package short-circuit (`if {"originator", "license",
"hash"}.issubset(already_filled): return set()`) in `_enrich_from_pypi()`
prevents wasted *parsing* of the prefetched response, but not the
network call itself.

**Expected impact:** Fewer HTTP requests in online mode for projects
whose installed metadata is already rich (common for well-maintained
packages). The prefetch is concurrent, so wall-clock savings depend on
how many packages can be skipped vs total batch size.

**What blocks it:** The prefetch runs before `_enrich_from_installed()`,
which is what discovers which fields are already filled. Fixing this
requires restructuring the enrichment pipeline to:

1. Run `_enrich_from_installed()` for all dependencies first (collecting
   `filled` sets).
2. Apply lock hashes for all dependencies (updating `filled` sets).
3. Filter out dependencies where all three fields are already covered.
4. Batch-prefetch only the remaining dependencies.

This touches the core assembly loop in `deps.py` and
`_document_locked_deps.py` and changes the execution order of side
effects (provenance writes, package mutations), so it needs careful
design to avoid regressions.

**Where:**

- `_document_locked_deps.py:_prefetch_combined_release_info()`
- `deps.py:_finish_dependency_enrichment()`
- `deps.py:_enrich_from_pypi()`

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
