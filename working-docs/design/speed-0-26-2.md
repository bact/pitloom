---
Created: 2026-12-29
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Speed: what 0.26.0 leaves for 0.26.2

The GitHub Action runs Pitloom in a user's job, so a slow run risks a cancelled
job. Two pull requests made 0.26.0 faster
([#1003](https://github.com/bact/pitloom/pull/1003),
[#1004](https://github.com/bact/pitloom/pull/1004)). This page has what they
leave, with its number and how to measure it again.

See also: [releases-after-0-26-0.md](releases-after-0-26-0.md) (the other items
of 0.26.2), [performance-optimizations.md](performance-optimizations.md) (the
quadratic rewriting of a merge, the PyPI prefetch).

## Slower than 0.25.2

CPU seconds (user and system), the least of several runs taken in turn, on a
shared Linux machine with 4 CPUs, each version with its own dependencies.
"Main" is `25169a7d4`, before #1003 and #1004; "#1004" is that branch alone.
To repeat on the final 0.26.0.

| Input | 0.25.2 | Main | #1004 |
| --- | -: | -: | -: |
| `loom env`, 200 packages | 1.84 | 3.32 | 2.86 |
| `loom project`, 1,000 files with a header | 2.95 | 4.02 | 3.61 |
| `loom project`, 100 files | 0.88 | 1.20 | 1.15 |
| `loom merge`, 50 fragments | 1.15 | 1.65 | 1.68 |
| Import only | 0.48 | 0.69 | not measured |

- [ ] **Import**: 425 more modules, none large alone, so every command starts
  0.2 s later. Join small modules, or import later what a command does not use.
- [ ] **Merge**: about 10 ms more for each fragment, spread over many small new
  checks. No single one to remove was found.
- [ ] **Environment**: what is left is spread in the same way.
- [ ] **A model with hundreds of metadata keys** (minor): each key has a claim
  string, read about nine times. `parse_claim_string` remembers 256 strings
  (`core/claim/_string.py`), and each pass reads all of them in order, so with
  more keys it finds none again. With 1,000 keys: 1.64 s, and 1.51 s if it
  remembers 4,096. No clear gain for `loom env` or 4,000 files. The limit bounds
  memory, about 15 MB for hostile strings: raise it only with a bound on that.

## Grows faster than its input

Both were so in 0.25.2.

- [ ] A merge of authors who all have one name but differ otherwise: each is
  compared with every other of that name. 600 on each side: 15.7 million calls.
  Authors with different names are fast since #1004.
- [ ] `loom id generate` with `-e` given hundreds of times. No time was
  recorded.

## Waits for a host

Read from the code, not measured. The PyPI lookups have a limit for the run
since #1003 (`core/bounded_calls.py`), and AUTHORS files since #1005; the open
items do not. The same helper may serve.

- [x] **AUTHORS files that get no answer** (`extract/remote/authors_file.py`):
  since #1005 a fetch has 10 s in all, and after 3 in a row, or 10 in all,
  without an answer, the host is asked no more.
- [ ] **AUTHORS files that come slowly**: a host that answers starts the count
  again, by design, and there is no limit for the run. 300 files at 8.5 s each
  take about 42 min. A total for one host and run would bound it.
- [ ] **Hub datasets** (`extract/remote/huggingface_dataset.py`): at most 20
  for a model, one at a time. `dataset_info()` has 30 s for each socket
  operation and no limit for the whole request, so a slow enough answer has no
  bound. The dataset's card then has 120 s. With 30 s and 120 s used in full,
  20 datasets take 50 min.

## Slow tests

Seconds on GitHub's Linux runners, as seen on #1001, where a leg took 43 and
47 min on code that took 33 min before. The test job's limit is 75 min since
#1004.

| Test | Seconds |
| --- | -: |
| `tests/test_import_order.py::test_every_module_imports_first` | 123-182 |
| `tests/assemble/test_fragments_licences_kept.py::test_a_licence_folded_then_dropped_leaves_no_event` | 104-157 |
| `tests/messages/test_drift_sources.py::test_every_call_saying_a_family_text_carries_its_code` | 101-157 |
| `tests/scripts/test_published_schemas_corpus.py`, the shared corpus | 89-114 |

- [ ] Make each faster with no check lost.

## How to measure again

- **CPU, not elapsed time**: `resource.getrusage(RUSAGE_CHILDREN)` before and
  after a subprocess, user plus system. Take the versions in turn, not one after
  the other, and keep the least of the runs. Set `SOURCE_DATE_EPOCH`, use
  `--offline`, and compare stdout, stderr and the exit code of the two trees.
- **Each version in its own virtual environment**: 0.25.2 and 0.26.0 need
  different versions of LicenseID, and each needs its database built.
- **Growth**: `python -m cProfile -o FILE -m pitloom ...` at 1, 2 and 4 times
  the size, then compare `pstats.Stats(FILE).total_calls`: other work on the
  machine does not change it. It misses a slow single C call, so also time 1 to
  8 times the size.
- **Inputs**: a Hatchling project of *n* small modules with
  `SPDX-FileCopyrightText` and `SPDX-License-Identifier` lines; *n* `.dist-info`
  folders on `PYTHONPATH` for `loom env`; *n* SBOMs of small projects in one
  folder for `loom merge`; for authors, two such projects of *n* authors.
- **Import**: `python -X importtime -c "import pitloom.__main__"`, and
  `len(sys.modules)` after it.
- **A host that does not answer**: a local HTTP server that accepts and sleeps,
  or sends one byte every 2 s, with the fetch function's URL changed to it.
  Several dead addresses need a stand-in for `socket.getaddrinfo`.
- **Tests**: the CI log ends with the 20 slowest (`--durations=20`).
- **A fix that could come back** gets a test that counts calls, not seconds:
  `tests/test_work_growth.py`.
