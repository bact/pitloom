---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pre-release review for 0.26.0

See also: [testing-and-review-policy.md](testing-and-review-policy.md#pre-release-review)
(the procedure), [release-checklist.md](release-checklist.md),
[release-0-26-0-sweep.md](release-0-26-0-sweep.md) (every difference from
0.25.2), [pre-release-review-0.25.2.md](pre-release-review-0.25.2.md) (the
previous review).

The review over `v0.25.2..0.26.0`: the PRs numbered #655 to #1006.

## Gate results (#1006)

CI is of 149ca1c6, its head; the local runs are of a001c118. The commit between
them changes three test files only.

| Check | Result |
| --- | --- |
| CI of #1006, full suite on every leg | pass: Linux 3.10 56,170 and 3.14 56,169, macOS 3.13 56,145, Windows 3.11 55,195 passed |
| Full suite, local | 56,070 passed, 177 skipped; 79 fail in that container only (its `rm` guard), with or without the change, and pass in CI |
| Tests that reach real hosts, strict | pass |
| `Fuzz` workflow, three targets | pass |
| Message review (`scripts/message_review`) | 194 scenarios, 371 runs, no new finding |
| `scripts/manual_cli_checks`, full run | 701 pass, 0 fail, 22 known, 44 skip |
| Release sweep, 0.25.2 to a001c118 | 198 inputs, 360 runs a side; 408 kinds of difference, each with a rule |
| Wheel built from the release tree: `verify-wheel`, `validate-wheel`, SBOM extraction, licence check | pass |
| `check_version_consistency.py`, plugin and marketplace validation | pass |
| `flake8` on `scripts/` (not in CI) | 2 functions over the complexity ceiling; `mypy` there is not clean; both left |

## Speed against 0.25.2

a001c118 against v0.25.2 on Linux, seconds; a time ratio is good to about 0.1, as
the machine's own speed moved. Nothing grows faster than its input.

| Case | 0.25.2 | 0.26.0 | Ratio |
| --- | --: | --: | --: |
| The GitHub Action's usual run | 2.41 | 3.26 | 1.35 |
| Import of the package | 0.52 | 0.75 | 1.44 |
| `loom env`, 200 packages | 1.67 | 2.65 | 1.59 |
| `loom env`, 800 packages | 3.31 | 5.88 | 1.78 |
| `loom merge`, 200 fragments that disagree | 2.04 | 3.41 | 1.67 |
| 200 dependencies, PyPI (a local server) | 1.30 | 1.74 | 1.34 |
| 4,000 locked dependencies | 6.66 | 8.94 | 1.34 |
| 8,000 files with a licence header | 14.78 | 17.08 | 1.16 |
| PDM, setuptools, Poetry; 2,000 files in Git | 2.1-2.8 | 2.2-2.7 | 0.98-1.03 |
| A real build, `--allow-build`, not isolated | 3.11 | 3.09 | 0.99 |

`loom env` and a merge of many fragments are for 0.26.2. Not timed: an isolated
build, Windows, macOS.

## Dependencies

Every range allows the newest release (NumPy on Python 3.10 excepted, by
design), and CI installs it. Two floors had a published advisory and were
raised: `setuptools>=84.1.0` and, for development, `pylint>=4.0.9`. `pip-audit`
finds nothing in the environment.

## Docs and skills read against the code

- Docs: one wrong statement, on a Hatchling `code` version source
  (`docs/allow-build.md`), corrected; README and `docs/cli.md` now say that a
  file only the project's own build code adds needs `--allow-build`.
- Skills: nothing wrong; two passages named 0.24.0 as the minimum and one a
  second, lower minimum; `sbom-generate` says what a file list can miss.
- Not run: the examples that need the network, installed build plugins.

## Coverage of the minimum elements

ONNX and NumPy models meet 3 and 4 fewer G7 elements, as a file format is no
longer given as a model type (ruled); the tracking library meets 2 more. See
[g7-conformance-tests.md](g7-conformance-tests.md#history-files-and-the-checker-commit).

## Findings left for 0.26.1

Both are in 0.25.2 too, in
[surfaces-hook-and-wheel.md](../design/known-bugs/surfaces-hook-and-wheel.md):
a listing that finds no file is not said, and code run while the files are
listed can write to stdout before the SBOM.
