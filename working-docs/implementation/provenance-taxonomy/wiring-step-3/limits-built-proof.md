---
Created: 2026-12-09
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the proof of row 3.4, #728 (limits and failures)

See also: [limits-built.md](limits-built.md) (what was measured and
built), [limits-questions.md](../../../design/provenance-taxonomy/wiring-step-3/limits-questions.md) (the open questions),
[pull-requests.md](../../../design/provenance-taxonomy/wiring-step-3/pull-requests.md) (the
proof the plan asks for), `scripts/content_sweep/_cs_outcome_*.py` (the
outcome sweep), `tests/scripts/test_content_sweep_outcome*.py` (its
tests), [content-facts-sweep.md](../../content-facts-sweep.md).

The two sweeps below were run twice on 2026-12-09: first on Linux,
Python 3.13, base `main` 1a8691d6; then, after the merge of `main`
58205a29 (the dependency claims, whose `partial` this pull request
shares) and the fix round (an I/O error wrapped by a reader, the `Note`
form), on macOS, Python 3.10, base `main` 58205a29 (its `src` as `git
archive` gives it), head: this tree. A third run, on macOS, base `main`
6e81ce3d (after #715, the Hub route's claims, its run settings and
reasons merged here), and a fourth against `main` 859c922e (after #723,
the claim schema generator) and a fifth of the outcome sweep against
`main` 2cda4bf2 (after #726, no constant ONNX or NumPy type, and #731)
gave the same counts. Every run gave the counts
below; the `Note` quoted is the last run's. The other gates are the
first run's unless they say otherwise.

## The outcome sweep

`python scripts/content_sweep --outcome --base MAIN --head TREE --out OUT`:
45 cases (8 M, 16 F, 11 E, 3 other failures, 7 models read whole), each as `loom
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
| control (whole model, `main` against this tree) | 14 | 28 | 0 |

The group the code names `control` is no control: it is a model read
whole, no limit reached, compared `main` against this tree, and it
differs in the two settings only (14 runs, 28 records, all
`setting-added`). The true controls, run on 2026-12-09 after the fix
round with `--same-tree`: `main` 51f218ee, then 6e81ce3d, 859c922e and 2cda4bf2, against itself on the seven
whole-model cases (14 runs, 0 records differ), and this tree against
itself on every case (90 runs, 0 records differ; exit 2 only because
the guard below finds no difference of any class). The sweep fails (exit 2) when a class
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
Outcome: partial | Reason: over-reader-field-limit | Note: GGUF skipped element, element limit 4194304
Source: big.gguf | Kind: artifact-content | Location: tensor_infos | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: not-measured | Reason: over-reader-field-limit
```

## The remote sweep

The Hub route's limit notes changed form with this pull request (one
writer, `Cap.note`), so the remote sweep was run too: `python
scripts/content_sweep --remote --base MAIN --head TREE --out OUT`, base
`main` 6e81ce3d, then 859c922e, loopback servers only (macOS, Python
3.10, once each, the second after the classes were tightened: both
reader settings new in a run, the unit kept). Each: 144
runs on each tree, 264 differences, 0 unexplained, 0 inputs lost:
`reader-settings` 256 (the two settings in the 128 runs that write a run
record) and `limit-note-form` 8 (a Hub file over its cap and a dataset
past the 20 lookups, four configurations each: `limit 1048576 bytes` is
`model card, byte limit 1048576`, `limit 20 dataset lookups` is `Hub
dataset lookup, dataset limit 20`). Control, this tree against itself:
0 differences. The counter-examples (a number changed, a unit changed, a
reason that is no limit, another segment changed, a setting not `fixed`,
one reader setting alone) stay
unexplained in `test_content_sweep_remote_classify_rest.py`.

## What the sweeps do not prove

- A limit at its real value, but for the one case above and the real
  Safetensors header limit (a unit test writes a header of exactly the
  limit and one byte more).
- The limits and failures with no case: the two decimal limits of M7,
  the nesting bound of F10, a missing or unusable library, an I/O error
  during the read (unit tests of `failure_of` hold the last three; the
  I/O error also through the real GGUF and Safetensors readers, their
  loader patched to raise `PermissionError`).
- The routes that are not `loom model` on one local file: the wheel scan
  and the project scan are held by unit tests and manual checks 17 and
  22; a Git URL and the hook by the shared code path only.
- Windows: not run (the sweeps ran on Linux, then macOS). Read as Windows would run them: the new
  tests name a model by a shown name where a message is compared (no
  drive colon), write bytes, and build no POSIX path; nothing was run.
- A record of a field no case reaches.

## The other gates

After the merge of `main` 6e81ce3d (macOS, Python 3.10, one run each):
35196 passed, 97 skipped, 0 failed (the same selection as below); the
29 `src` files changed against `main` 100% line and branch; every CI
linter and both message checks exit 0. A model run that asks no Hub
writes the two reader settings and neither Hub setting.

After the merge of `main` 58205a29 and the fix round (macOS, Python
3.10, one run each):

- Tests: the same folders and top-level files, the four top-level and six
  folder files that hold a `network` test left out by name, `-n 2`, `-m
  "not network"`: 35033 passed, 97 skipped, 0 failed.
- Branch and line coverage of the 27 `src` files changed against `main`:
  100%.
- Every CI linter with CI's command (ruff format and check, flake8,
  pylint with `tests/*/`, mypy, pyright, pyrefly, bandit on
  `src/pitloom`): exit 0; the message inventory and reference checks:
  exit 0.
- The new regression tests (an I/O error wrapped by a reader, the two
  `partial` writers) fail on the tree before the fix.

The first run (Linux, Python 3.13, base `main` 1a8691d6):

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
