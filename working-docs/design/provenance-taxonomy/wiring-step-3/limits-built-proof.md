---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the proof of PR 3.4 (limits and failures)

See also: [limits-built.md](limits-built.md) (what was measured and
built, the open questions), [pull-requests.md](pull-requests.md) (the
proof the plan asks for), `scripts/content_sweep/_cs_outcome_*.py` (the
outcome sweep), `tests/scripts/test_content_sweep_outcome*.py` (its
tests), [content-facts-sweep.md](../../../implementation/content-facts-sweep.md).

Everything below was run once, on 2026-12-09, Linux, Python 3.13, one
session; base: `main` 1a8691d6 (its `src` as `git archive` gives it),
head: the tree of the pull request after merging that `main`.

## The outcome sweep

`python scripts/content_sweep --outcome --base MAIN --head TREE --out OUT`:
45 cases (8 M, 16 F, 11 E, 3 other failures, 7 controls), each as `loom
model FILE` in a child process under each tree, in both provenance forms
(`annotation`, `comment`), `detail` `full`. A limit case lowers the limit
in the child (the same patch on both trees) and reads a small fixture; a
failure case reads a file written by hand or breaks `zipfile` in the
child. A run leaves records: the run record's settings, each source
outcome (both forms), each provenance entry, each stderr line with its
code, the exit status. Each record that differs between the trees is put
in a class that cites its ruling, else `unexplained`.

Result: 90 runs on each tree, 316 records differ, 0 unexplained, 0 inputs
lost every record.

| Class | Records | Runs | Ruling |
| --- | --- | --- | --- |
| `setting-added` | 180 | 90 | item 1: the run record lists `reader_field_limit` and `reader_model_limit`, `fixed` |
| `outcome-refused` | 16 | 16 | item 2 (M1 to M8) |
| `outcome-partial` | 32 | 32 | item 3 (F1 to F10), one record per model file |
| `outcome-failed` | 28 | 28 | item 4 (E1 to E11, other failures) |
| `code-variant` | 46 | 46 | item 5: the code takes the setting as its variant |
| `change-cut` | 4 | 4 | item 3: `Change: cut` on a kept value cut short (F6, F8) |
| `count-not-measured` | 10 | 10 | item 3 (F7, F10): the count a `not-measured` claim |
| `unexplained` | 0 | 0 | |

| Group | Runs | Records that differ | Unexplained |
| --- | --- | --- | --- |
| M | 16 | 64 | 0 |
| F | 32 | 140 | 0 |
| E | 22 | 66 | 0 |
| other | 6 | 18 | 0 |
| control | 14 | 28 | 0 |

A control (a model read whole) differs in the two settings only: 14 runs,
28 records, all `setting-added`. The sweep fails (exit 2) when a class
has no difference in a whole run, so a class that stopped matching is
not read as "nothing changed". Each class has a counter-example in
`test_content_sweep_outcome.py` that must stay `unexplained` (a wrong
reason for the group, a `Note` missing, a second record, a claim that
changed more than its `Change`, a line whose words changed with its
code).

## The standard sweep

`python scripts/content_sweep --base MAIN --head TREE --out OUT
--expect-diff`, then `_cs_entries.py OUT`: 14 cases, real limits, nothing
lowered. 149 SBOMs differ in bytes (each holds the run record); 8 records
added, 0 changed, 0 lost; 6 entries added, 0 changed, 0 lost; 0 inputs
lost every record. All 14 additions are the one limit case of that
corpus, `model-gguf-array-over-bound` (a GGUF file over the real bound
of 4194304 skipped elements), in its four configurations:

```text
Outcome: partial | Reason: over-reader-field-limit | Note: GGUF skipped element, limit 4194304 elements
Source: big.gguf | Kind: artifact-content | Location: tensor_infos | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: not-measured | Reason: over-reader-field-limit
```

## What the sweeps do not prove

- A limit at its real value, but for the one case above and the real
  Safetensors header limit (a unit test writes a header of exactly the
  limit and one byte more).
- The limits and failures with no case: the two decimal limits of M7,
  the nesting bound of F10, a missing or unusable library, an I/O error
  during the read (unit tests of `failure_of` hold the last three).
- The routes that are not `loom model` on one local file: the wheel scan
  and the project scan are held by unit tests and manual checks 17 and
  22; a Git URL and the hook by the shared code path only.
- Windows and macOS: Linux only. Read as Windows would run them: the new
  tests name a model by a shown name where a message is compared (no
  drive colon), write bytes, and build no POSIX path; nothing was run.
- A record of a field no case reaches.

## The other gates

- Tests: every top-level `tests/test_*.py` and `tests/assemble`,
  `tests/extract`, `tests/core`, `tests/cli`, `tests/export`,
  `tests/messages`, `tests/scripts`, `-n 2`, `-m "not network"`, the six
  files that hold a `network` test left out by name: 34651 passed, 164
  skipped, 86 failed. 77 of the failures are `tests/scripts/action`
  (`rm: command not found`: this sandbox wraps `rm`, and the tests give
  the shell a `PATH` of links); the other 9 were expectations of the old
  code or of no outcome, updated since and passing.
- Branch and line coverage of every changed `src` file and of the six
  `_cs_outcome_*` modules: 100% (that run).
- On `main`'s `src`, the new and changed tests: 68 fail, 3 files do not
  import (names that do not exist there).
- `python -m scripts.message_inventory --check`, `python
  scripts/generate_message_reference.py --check`: exit 0.
- Manual CLI checks 7, 15, 17, 19, 22, 23, S6, `M/merge/*`, `M/model/*`
  without the `--trust-model-files` cell and the two network cells
  (`M/model/target/hf`, `hf-over-cap`): 94 pass, 0 fail.
- Determinism: three changed SBOMs (a header over the limit, 1001
  metadata keys, a truncated file) written twice, byte-identical.
- `loom fragment validate` on them could not run here: it fetches the
  SPDX JSON-LD context, and this sandbox has no route to it.
