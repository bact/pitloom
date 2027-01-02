---
Created: 2026-12-29
Last-Modified: 2027-01-02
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

CPU seconds (user and system) of 0.25.2 and of the last code of 0.26.0
(`a001c1183`), the two run in turn on one Linux machine, Python 3.13, each with
its own dependencies. "Calls" is the ratio of function calls, free of noise. A
row with `*` has the median of 8 to 20 runs, any other the least of 3. Read a
ratio to about 0.1: the machine's own speed moved by a quarter between runs.

| Input | 0.25.2 | 0.26.0 | Time | Calls |
| --- | -: | -: | -: | -: |
| Import only * | 0.52 | 0.75 | 1.44 | |
| `loom project` on Pitloom's own repository * | 2.41 | 3.26 | 1.35 | |
| 200 dependencies, online | 1.30 | 1.74 | 1.34 | |
| 2,000 dependencies, offline | 2.86 | 3.59 | 1.26 | 1.31 |
| 4,000 dependencies in `uv.lock` | 6.66 | 8.94 | 1.34 | 1.43 |
| A wheel with 2,000 dependencies * | 3.06 | 4.14 | 1.35 | 1.52 |
| `loom env`, 200 packages * | 1.67 | 2.65 | 1.59 | 1.66 |
| `loom env`, 800 packages * | 3.31 | 5.88 | 1.78 | 1.77 |
| `loom merge`, 400 fragments * | 4.83 | 7.09 | 1.47 | 1.42 |
| `loom merge`, 200 that disagree * | 2.04 | 3.41 | 1.67 | 1.71 |
| A project with 200 fragments * | 6.25 | 9.36 | 1.50 | 1.44 |
| 8,000 files with a header | 14.78 | 17.08 | 1.16 | 1.16 |
| 16,000 small files | 13.99 | 12.57 | 0.90 | |
| `loom embed-wheel`, 20 wheels | 3.45 | 3.49 | 1.01 | 1.06 |
| PDM, 2,000 files in Git, version from a tag | 2.10 | 2.16 | 1.03 | 1.04 |
| The same with `pdm_build.py`, `--allow-build` | 2.42 | 2.37 | 0.98 | 1.04 |
| setuptools and `setuptools-scm`, 2,000 files in Git | 2.37 | 2.45 | 1.03 | 1.01 |
| The same with `cmdclass`, `--allow-build` | 2.38 | 2.35 | 0.99 | 1.03 |

- [ ] **Environment** (first): 800 packages take 2.6 s more, with no single
  cause. [What 0.26.2 does](#what-0262-does) takes off about a tenth;
  [where the rest goes](#where-the-rest-of-loom-env-goes) has the parts.
- [ ] **Import**: 431 more modules, none large alone, so every command starts
  0.2 s later. See [start-up](#start-up).
- [ ] **Merge**: about 10 ms more for each fragment, spread over many small new
  checks. No single one to remove was found.
- [ ] **A model with hundreds of metadata keys** (minor): each key has a claim
  string, read about nine times. `parse_claim_string` remembers 256 strings
  (`core/claim/_string.py`), and each pass reads all of them in order, so with
  more keys it finds none again. With 1,000 keys: 1.64 s, and 1.51 s if it
  remembers 4,096. No clear gain for `loom env` or 4,000 files. The limit bounds
  memory, about 15 MB for hostile strings: raise it only with a bound on that.

## What 0.26.2 does

The result of the steps marked "done", CPU seconds, the median of 6 runs in turn
with the code before, Python 3.13; the same bytes:

| Input | Before | After |
| --- | -: | -: |
| `loom project`, 1,000 files | 4.04 | 3.68 |
| `loom project`, 500 dependencies | 2.67 | 2.60 |
| `loom env`, 200 packages | 4.95 | 4.73 |
| `loom env`, 800 packages | 8.57 | 7.76 |
| `loom merge`, 400 fragments that disagree | 6.45 | 5.76 |

`loom env` does not get back to the time of 0.25.2:
[where the rest goes](#where-the-rest-of-loom-env-goes).

Whole runs vary by a tenth here, more than any one change gives. So each figure is
of one step: its real arguments recorded in one run, then the old and the new code
timed on them in one process, the least of 7 to 15. `env` is 800 packages (4.13 s
in all), `merge` 400 fragments with 2,793 conflicts (6.06 s).

| Step | env | merge | |
| --- | -: | -: | --- |
| The types of an SPDX object, asked once for each class | 0.17 | 0.40 | done |
| RFC 8785 text, strings written by the standard library in C | 0.16 | 0.11 | done |
| Indented output, by token and not by character | - | 0.12 | done |
| A statement read for display escapes only when it can hold one | 0.05 | - | not yet |
| An installed package looked for once | 0.05 | - | not yet |
| Masking: a text found clean not searched again | 0.00 | 0.21 | not done |
| Credential check: equal strings searched once | 0.08 | 0.02 | not done |
| The graph handed over with no JSON written and read between | 0.05 | 0.07 | not done |

- **Decided: the credential check and the masking stay as they are.** At most
  0.2 s, in a merge with thousands of conflicts, and 0.08 s in a large
  environment, is too little for a change in the code that keeps credentials
  out of an SBOM.
- **Decided: the JSON between the bindings and the exporter stays.** It also joins
  two halves of a surrogate pair and makes a plain `str` of each subclass. A way
  that keeps both saved nothing measurable.
- **Decided: each element is still written once as RFC 8785 text to sort it**,
  though the order needs it for two of one id only. That step also refuses a value
  RFC 8785 cannot write (an integer past 2**53 - 1): without it, indented output
  wrote such a value as a string, with no message.
- **Decided: no fewer `fragment-conflict` lines.** Saying 2,793 of them takes 1.2 s
  of the 6.06, more than any row above, but they are what the user is told.
- Not worth it: settings of the garbage collector (105 collections, 0.09 s in all),
  and reading each `METADATA` once (at most 0.05 s).

## Where the rest of `loom env` goes

0.25.2 and 0.26.2 as above, on the same 800 packages, Python 3.13: the stack
sampled at each millisecond of CPU, 5 and 9 runs of each in turn. 0.26.2 took
about 2 s more (3.3 to 5.5 s, 3.8 to 5.7 s). Shares of that, as the two rounds
gave them:

| Part | Seconds added | Share |
| --- | -: | -: |
| Licence of each package | 0.70-0.77 | 35-37 % |
| Finding and reading each package | 0.35-0.43 | 18-20 % |
| Provenance of each package | 0.31-0.37 | 16-17 % |
| Import of Pitloom | 0.24-0.39 | 13-18 % |
| Finishing the document | 0.12-0.14 | 6-7 % |
| The rest: credential check, writing, authors | 0.10-0.13 | 5-7 % |

What the three largest do that 0.25.2 did not:

1. **Licence.** 0.25.2 took the first licence it found, and read the licence
   files only when the metadata had none. Now each statement and each file is read
   alone, compared, and concluded from by a named rule, with a record of any
   conflict: 848 `hasConcludedLicense` that were not there. The text matching of
   LicenseID costs no more than before (about 0.2 s).
2. **Finding and reading.** 0.25.2 took the first folder named for the package.
   Now the name its metadata states is checked too, so a folder of another package
   is not taken for it, and each fact pipdeptree gives (name, version,
   dependency) gets a claim of its own.
3. **Provenance.** 0.25.2 wrote two short statements for a package, a source each.
   Now there are six or so, each with who asserts it, on what basis, by which method
   and tool, in the comment and again as JSON. The annotations grow from 0.90 to
   1.76 MB, the SBOM from 2.29 to 4.19 MB.

**Conclusion: mostly the price of new facts.** These three are about seven tenths
of the time added, and no step was found that repeats work, but for the metadata
file, read more than once (at most 0.05 s). What could be won back without losing
a fact is the import, and only by loading late, which 0.26.2 does
[not do](#start-up). Folding relationships stated twice, new in the last step,
takes 0.1 s, but it is what keeps an SBOM free of duplicates.
Faster code for the same records is not ruled out; it would be many small gains.

## Start-up

A command imports about 950 Pitloom modules (530 in 0.25.2), 1,400 in all. CPU
seconds, least of 9 to 11 runs on one CPU, small generated inputs; the SBOM and
stderr were the same bytes each time.

| Command | 0.26.0, Python 3.13 | Imports moved by hand, 3.13 | 3.15 beta 4: now, all imports lazy |
| --- | -: | -: | -: |
| `--version` | 0.61 | 0.18 | 0.65, 0.08 |
| `wheel` | 0.70 | 0.43 | 0.67, 0.28 |
| `project` | 0.76 | 0.64 | 0.77, 0.47 |
| `env`, 200 packages | 2.26 | 2.52 | 1.91, 1.61 |
| `merge`, 100 fragments | 1.83 | 1.82 | 2.07, 1.59 |

- "By hand" moved 7,575 imported names into the functions that use them, by a
  script, to see the bound. It is no design: `env` got slower.
- Moving a few does little. 135 names (`import pitloom`, `pitloom.assemble`, the
  commands) gave nothing; 638 (the readers, LicenseID, YAML and enrichment too)
  0.07 to 0.13 s for the first three rows.
- Why all is loaded: `pitloom/__init__.py` imports `pitloom.assemble`;
  `pitloom/extract/__init__.py` imports every reader; each command imports what
  it runs at the top.
- **Done for one process** (#1079): the one that lists a project's files imports
  only what it needs, which takes up to 0.6 s off each `loom project`.
- **Decided: no late loading for users in 0.26.2.** Tried in scratch: `pitloom`,
  `pitloom.assemble` and `pitloom.extract` give their names on first use, and each
  command imports what it needs as it starts. Least of 15 runs: `--version` 0.69 to
  0.28 s and a bare `import pitloom` 0.66 to 0.01, but a small project 0.73 to 0.78
  and a small wheel 0.64 to 0.67, no gain: `pitloom.assemble` still loads nearly
  all on first use. The limit set was 0.15 s for `--version` and a small project.
- Risks of a late import: `_isolated_sys_modules()`
  (`core/_models_wheel_setuptools.py`) takes modules first imported within it out
  of `sys.modules` when they are under the project, which is Pitloom's own code
  when it describes itself (read from the code, not reproduced); a cycle shows in
  the middle of a run, where `tests/test_import_order.py` does not look; 157
  patches in 92 test files name a `pitloom.` path; a module of the scanned project
  could be taken for another once `sys.path` has changed (not tested).
- [ ] **Later, Python 3.15**: a module may name its late imports in
  `__lazy_modules__` (PEP 810), which an older Python ignores: both checked, on
  beta 4 and on 3.13, with one import. It could give most of the last column with
  no import moved, to users of 3.15 only. Once CI runs 3.15.

## Grows faster than its input

Both were so in 0.25.2. No input of the table above does, at 1, 2 and 4 times
the size: by its calls where the table has them, else by its time.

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
- **Git and builds**: Pitloom asks Git only for a PDM version from a tag, a
  setuptools plugin (`setuptools-scm`) or Poetry. `--allow-build` changes
  nothing unless the project has code of its own or its files cannot be listed
  without a build. Check with `strace -f -e trace=execve` that the input does it.
- **Import**: `python -X importtime -c "import pitloom.__main__"`, and
  `len(sys.modules)` after it.
- **A host that does not answer**: a local HTTP server that accepts and sleeps,
  or sends one byte every 2 s, with the fetch function's URL changed to it.
  Several dead addresses need a stand-in for `socket.getaddrinfo`.
- **Tests**: the CI log ends with the 20 slowest (`--durations=20`).
- **A fix that could come back** gets a test that counts calls, not seconds:
  `tests/test_work_growth.py`.
