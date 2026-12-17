---
Created: 2026-12-17
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 8: the review fix round

See also: [slice-8.md](slice-8.md) (the slice's decisions, the open points
16 to 21 this round added) and the user page `docs/model-provenance-kit.md`.

An independent review of the slice's tip (`85523bf7`) attacked the
runner with a fake kit and hostile reports. The process-safety core held;
what follows did not, and what was done for each.

## Blockers

- **B1, a small hostile report ended the command.** `text_safe()` and
  `json_text()` recurse, and ran outside the guarded block: a report 600
  levels deep (2.4 KB), or `config_inconsistent[0].declared` as 900 nested
  lists, gave `ERROR: ... maximum recursion depth exceeded`, exit 1, no
  SBOM. Now `read_report()` counts the nesting on the text before the
  parse (`_extract_utils.json_nests_over`, no recursion), refuses past
  `_shape.REPORT_DEPTH_MAX` (16; kit 1.2.0's reports nest 4) as
  `provenance-report-malformed` (`output nests objects and lists deeper
  than 16 levels`), and the run's outcome is `failed`. Every walk is inside
  the guarded block, so a `RecursionError` there is the same warning.
  Tests: `test_report_bounds.py` (600 and 900 deep, lists and objects, the
  depth allowed, one level over).
- **B2, one folder scan was a claim on every model file of the folder.**
  The kit is given a folder and its report names no file. Its loader
  (kit 1.2.0, `services/model_loader.py`, read from the installed wheel)
  tries `model.safetensors`, the shards of `model.safetensors.index.json`,
  `pytorch_model.bin` or its shard index, then `transformers`' own
  `AutoModel` lookup; it falls through silently when one fails to load.
  `main`'s grouping makes each file Pitloom reads a model of its own, so
  "the folder as one model" never holds for two weight files. Built
  (`_kit_folder.kit_folder`, provisional, open point 16): the run is of
  the one named file when exactly one of the two names is there and no
  index; of the model's own file when no name tells and it is the only
  weight file; else of no file, the kit not run, one
  `provenance-scan-no-effect` per model saying why. Tests:
  `test_kit_folder.py` (one file; the primary with an unrelated
  safetensors file and an ONNX file, one run and the claim on the primary
  only; two unrelated files, no run, a warning each).

## Should-fix

- **S1, a match named as the model itself** was dropped at `DEBUG` and
  the outcome written was `no-match`. Now an `INFO:`
  (`base-model-ambiguous`: `matches <kit-model> of the kit's reference
  set, the name it has itself; match not recorded`), and no `no-match`
  outcome when a confirmed match was left unrecorded, by this rule or for
  a name that is no Hub id (open point 18). Tests:
  `test_enricher_unrecorded.py`.
- **S2, SIGTERM or SIGHUP** left the kit running and its directory
  behind. `_kit_start.held_run` holds a `TerminationGuard` around each
  start (the probe too); the bounded wait calls its `raise_if_pending`,
  so the group is killed, the directory removed, then Pitloom ends by
  the signal. Test: `test_runner_signals.py` (a real signal to a child
  process in a run, each of SIGTERM and SIGHUP).
- **S3, a relative `PROVENANCEKIT_DB_ROOT`** named, in `Reference`, a
  database the kit (run in another working directory) did not use. It is
  passed as an absolute path, a blank one not at all
  (`_kit_reference.db_root`, used by both). The marker and manifest reads
  open a regular file only (`path_confine.open_regular_file`, moved out
  of `extract/_beside.py`): a FIFO is never waited on. Tests:
  `test_runner_env.py`, `test_kit_reference.py` (a marker or a manifest
  that is a FIFO).
- **S4, mutation gaps.** The fake kit records its standard input
  (`test_the_kit_gets_no_standard_input`: the descriptor swapped for a
  pipe holding text); `test_kit_stderr.py` asserts no `\x1b` in a relayed
  line and masks a credential spread over two lines. The sleepers of the
  time-limit tests sleep 20 seconds, not 600, under an elapsed bound in
  `test_bounded_run.py` and `test_runner.py`; none outlives its test.
- **S5, three copies of "kill a process tree".** `core/process_kill.py`
  is the one kill of the bounded run and of the Git runner
  (`_git_run.py` imports it; `test_process_kill.py` asserts both hold
  that one function). The `--allow-build` build's kill
  (`core/_models_wheel_build_kill.py`) stays apart on purpose: SIGTERM and
  a grace period first, a reported wait for the group, a `bool` result;
  sharing it would change that path's behaviour, so no drift guard binds
  the two. `taskkill_path()` now looks only below `%SystemRoot%`
  (`C:\Windows` when unset): `shutil.which` on Windows tries the current
  folder first.
- **S6, a kit that exited while a child of its group held the pipe**
  cost the full time limit and lost its report. `_await_end` now acts on
  the exit: kills the group (POSIX), gives the readers
  `AFTER_EXIT_SECONDS` (5) and keeps what was read
  (`core/_bounded_read.py` holds the readers). Tests: `test_bounded_run.py`
  (in-group and outside holders), `test_runner_signals.py` (the runner,
  the held child killed before its sleep ends).

## Smaller

- `NaN`, `Infinity`, `-Infinity` make the output no JSON; a number no
  float holds is of the wrong type. No range is enforced (open point 21).
- A scan's matches are capped at `SCAN_MATCHES_MAX` (10; the kit's
  `scan_top_k` is 3), the first ones in report order, with one
  `over-cap`.
- A bare `--provenance-kit-command` name is looked up on `PATH`
  (`_kit_executable.path_lookup`: the directories `PATH` names, never the
  current one, `PATHEXT` on Windows); a path needs a separator.
- `--provenance-scan-timeout`'s help says the run is recorded as a source
  that failed; the generated flag pages followed.
- Each claim's `Note` holds its own technique's scores
  (`_enricher.TECHNIQUE_SCORES`).
- `# nosec B603` and `# nosec B105` carry no trailing words (bandit read
  them as test names); the reason is on the line above.
- Files split before 400 lines: `_kit_stderr.py`, `_kit_folder.py`,
  `_bounded_read.py`, `process_kill.py`; tests likewise
  (`test_report_bounds.py`, `test_runner_env.py`, `test_kit_stderr.py`,
  `test_enricher_unrecorded.py`, helpers in `tests/_kit_enrich.py`).

## Mutants

In a scratch copy, each against the tests named: standard input not the
null device; `terminal_text()` out of the relay; `masked_lines()` out of
the relay; the time limit not applied (in `test_bounded_run.py` and in
`test_runner.py`); no group kill after the exit; no `TerminationGuard`
hold. Each was killed, the slowest in 24 seconds. One survives as
equivalent on POSIX: an unbounded wait for the readers after the exit,
since the group kill closes the pipe first (the bound matters on Windows
and after a refused kill only).

Each new regression test was run on the tip before this round
(`85523bf7`) and fails there, but for the controls and boundary cases
that pass on both on purpose (a report at the allowed depth, a finite
score, a list at its cap, a folder with one file).

## Second review (`1fabe1b5`)

No blockers; B2 fixed only in part, two should-fix, nits. What was done:

- **SF1, a run recorded of a file the kit never loads.** (a) The run is
  now of a file only when it is the one of the kit's four names the
  folder lists (as `os.listdir` spells it), or the one file the index of
  that name lists in its `weight_map` (read bounded, 8 MiB, shape
  checked); `weights.safetensors` alone, `Model.safetensors`, a folder
  whose index lists a shard elsewhere (`w/part1.safetensors`,
  `part-1.data`) give no run for that file, said per model. (b) A report
  whose `has_weight_signals` is `false` gives no claim and no
  `no-match`: outcome `failed` (`loaded no weights`), a coded `WARNING:`,
  no compare (slice-8.md open point 22). `model-config-conflict` is said
  only of the file a run is of. Tests: `test_kit_folder.py` (the rule,
  each reviewer folder, an index of exactly the file, over and at the
  cap, malformed indexes), `test_kit_folder_runs.py` (the same through
  the enricher and a fake kit).
- **SF2, a FIFO as the kit's `METADATA` hung the start.** The version
  reads go through `open_regular_file`; no other plain `open()` of a
  path the kit's installation controls was found. Test: a FIFO in each
  read place (`test_kit_version.py`).
- **N1** a folder path ending in white space is not scanned (open point
  24); **N2** a helper still holding the output at the bound is said,
  `provenance-scan-unsafe` (open point 23); **N3** `terminal_text` runs
  before the masking; **N4** an unset `PATH` looks in no directory;
  **N5** names compared as listed; **N7** one CHANGELOG bullet.
