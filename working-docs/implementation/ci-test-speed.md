---
Created: 2026-10-09
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# CI test speed: measurements and decisions

See also: [ci-install-composite-action.md](ci-install-composite-action.md)
(the uv install switch, its cache and interpreter decisions),
[windows-macos-ci.md](windows-macos-ci.md) (the matrix),
[recurring-bug-patterns-test-harness.md](recurring-bug-patterns-test-harness.md)
(the env leak `worksteal` exposed),
[testing-ci-followups.md](../design/testing-ci-followups.md) (open items).

**Status (2026-10-09):** PR [#295](https://github.com/bact/pitloom/pull/295)
merged; PR [#297](https://github.com/bact/pitloom/pull/297) makes the
Windows temp-drive change and the junit upload permanent.

## What was built

- **#295:** pytest `--dist=worksteal` (was `loadscope`); CI installs with
  `uv pip` instead of pip; Pylint in its own job, the Ruff/flake8 job
  installs no package; `--durations=20` in `test.yml`.
- **#297:** every `test.yml` leg uploads `pytest-junit.xml` (per-test
  times, 14 days, about 0.13 MB zipped per leg); the Windows leg runs with
  `TMP`/`TEMP` on `RUNNER_TEMP` (`D:`, the checkout's drive) instead of
  `C:\Users\RUNNER~1\AppData\Local\Temp`.

## The suite in parts

Built 2027-01-01. By then the suite held 61,000 tests and a leg took 42 to 57
minutes. Each leg of `test.yml` is now several jobs; every job collects all
tests and runs the files of its own part.

- **How many:** `LEGS` in `scripts/ci/suite_parts.py`, the one place. Linux and
  Windows have 4 parts, macOS 3: GitHub runs at most 5 macOS jobs of an account
  at once, and 20 (Free) or 40 (Pro) jobs in all, so more would make pull
  requests wait for each other.
- **Which files:** longest first, each to the part with the least to do, by
  `scripts/ci/suite-times.json` (`tests/_suite_parts.py`). A file that is not
  listed counts by its number of tests. Calculated from the test times of two
  days: parts of 12 to 16 minutes, and at most 2.5 minutes between two parts of
  one leg.
- **The proof:** each job records what it collected and what it ran. The job
  `All tests ran and passed` fails unless the jobs of a leg collected the same
  tests and ran each exactly once; also on a missing record, no tests, or a
  failed, cancelled or skipped job.
- **Re-running only the failed jobs is enough.** Of each part the newest attempt
  counts; the parts must be of one commit (on a pull request, of one merge into
  the base), and the last job prints which part is from which attempt. GitHub
  does not document that the artefacts of an earlier attempt stay after such a
  re-run. They did when one part of a green run was re-run (PR #1072): it took
  10 minutes, with the same counts and coverage. If one is gone, the last job is
  red and says to re-run all jobs.
- **A run that a newer one replaces** ends as cancelled, its last job too: with
  `always()` that job ran and left a failed check on the commit.
- **Read the run, not only the name; a skipped check is not a pass.** An
  unrelated label starts a run whose jobs are all skipped, which GitHub counts as
  passed. Its last job has another name: `Not run for this label`, or the
  expression as written, as GitHub does not evaluate the name of a skipped job
  (actions/runner#1215). The other jobs keep theirs.
- **A green `All tests ran and passed` is of the tests the run was asked for.** On
  a pull request without the label `test-all-os` those are, on Windows and macOS,
  the `platform` tests only; the printed counts show it.
- **Coverage** of the Linux 3.14 parts is combined, then held to the floor of
  `pyproject.toml` and sent to Codecov once.
- **New times**, when the parts drift apart: download the `pytest-junit-*`
  files of three or more Linux 3.14 runs (the newest attempt of each part), then
  `python scripts/ci/suite_parts.py times FILE...`, which takes the median of
  each file. One run is not enough: its parts are on machines of different
  speed, and the same part took 8.7 and 14.2 minutes in two runs.

- **Changed tests first:** on a pull request the job `Changed tests on ...` runs
  the changed `test_*.py` files on each system, up to 600 test-seconds, the
  shortest first; on Windows and macOS all their tests, not only the `platform`
  ones. `All tests ran and passed` does not wait for it, but its failure makes the
  run and the commit red. Of the last 15 failed test
  jobs before 2027-01-01, a changed file held the failing test in 11.

To run a part by hand: `pytest tests/ -m "not network" --shard 2/4`.

## Measurements

Wall-clock is the slowest leg of `test.yml`, then the Windows one (every leg
ran every test). CI times vary about +/-25 % between identical runs (main's
Ubuntu 3.14 pytest step: 97-160 s), so a single run cannot show a pytest change
below that.

| Change | Measured | Where |
|---|---|---|
| uv instead of pip | install step 10-53 s -> 1-15 s (warm cache; Windows tests 40-53 s -> 15 s) | 2 PR runs vs 3 main runs, every leg |
| Pylint job split | lint workflow 107-139 s -> about 95 s; Ruff job 16-26 s | same |
| `worksteal` | local, 4 workers: 100 s -> 63-72 s; 10 workers: 55 s -> 46.5 s | local; on CI within noise |
| Windows `TEMP` on `D:` | -47 test-seconds (-8 %), all in `tmp_path` tests; step 10-15 s faster in 3 of 4 attempts, 32 s slower in 1 | #297, 4 attempts (per-test data: attempt 4 only) |

`worksteal` gave no measurable CI gain: on 4 vCPU runners the per-test cost
dominates, and the local gain does not show through the noise. It stays:
it is never slower, and it exposed a real test leak.

## Where Windows spends its time

From #297's junit files (attempt 4; test-seconds = sum of per-test times,
wall is about a quarter with 4 workers):

- About 19 s before the first test: interpreter start, imports, collection
  of 9,600 tests in every worker (4.2 s locally in one process).
- No straggler: the 4 workers finish within 6 s of each other. macOS (3
  workers) has one: the two 20 s timeout tests start late.
- Every test is about 2x slower than on macOS (median, tests over 20 ms):
  pure compute x1.93, subprocess x2.17, `tmp_path` x2.35, spdx3-validate
  x2.9-3.2. The baseline is the runner and interpreter, not a few tests.
- Share of Windows test-seconds (566 s with `TEMP` on `D:`):
  spdx3-validate tests about 135 s (24 %), licence-corpus tests about 70 s
  (12 %; LicenseID matching takes 0.7-1.4 s per file locally, warm or
  cold), the rest spread at about 2x macOS.

## Decisions

- **Windows `TEMP` on `D:`, kept.** Free, lower variance. Trade-off: CI no
  longer runs under an 8.3 short temp path (`RUNNER~1`); no test depended
  on it (all 9,319 Windows tests passed on both legs), and real users'
  temp paths are rarely short names.
- **junit upload, kept.** The next timing question is a download, not a
  measurement PR. Re-running a workflow replaces the artifacts, so
  download after each attempt to keep more than one sample.
- **`-v` kept.** Output goes through a pipe, not a console; about 1 MB of
  text is not a measurable cost.
- **Parallel Pylint (`-j`), rejected.** 28 s -> 16 s locally, but it
  reported a C1803 that a serial run does not.
- **Shorter build-timeout tests, rejected.** The 20 s is headroom for the
  backend to start on a slow runner; shortening it risks flakes for about
  10 s of wall-clock.
- **`.pyc` compilation at install, not added.** uv does not compile at
  install, pip does; no measured cost.

## How to measure

- Step times per job: `gh run view <id> --json jobs`.
- Per-test times: `gh run download <id> --pattern 'pytest-junit-*'`, then
  sum `testcase/@time` by file or category; compare legs on the tests
  they share, from a run with every test on each system (a pull request with the
  label `test-all-os`; without it, Windows and macOS run only the `platform`
  tests).
- Order dependence: rerun the suite with `-n 2`, `-n 4`, `-n 8`.
