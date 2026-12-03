---
Created: 2026-12-03
Last-Modified: 2026-12-03
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pre-release review for 0.25.2

See also: [testing-and-review-policy.md](testing-and-review-policy.md#pre-release-review)
(the procedure), [release-checklist.md](release-checklist.md),
[pre-release-review-0.25.0.md](pre-release-review-0.25.0.md) (the previous
review).

The review over `v0.25.1..0.25.2`: the PRs numbered #577 to #654 (#577 to
#588 have no CHANGELOG entry), of which the frozen #589 and
#618 to #621 are not in this release.

## Gate results (main a0b0c794; docs head 66df4c2e)

After `66df4c2e`, #654 (merged as `72ad86bd`) changed docs, skills and the
reference text of three messages (a rule comment, two advice paragraphs);
no message a run prints and no SBOM changed.

Local: Linux, the shared `.venv` (CPython 3.14), `PYTHONPATH` on the
worktree, LicenseID 0.10.1 (database v11).

| Check | Result |
| --- | --- |
| Post-merge gates (`tests/test_changelog.py`, `tests/test_file_size_limits.py`, `tests/messages`, `tests/test_message_ratchet.py`) | 5,906 passed, 14 skipped |
| `python -m scripts.message_inventory --check`, `python scripts/generate_message_reference.py --check` | pass |
| `scripts/manual_cli_checks -j 4` | 634 pass, 0 fail, 22 known, 44 skip |
| `scripts/manual_cli_checks --network` on the 44 skipped | 30 pass, 0 fail, 14 skip (root ignores a read-only registry; a case-sensitive file system; POSIX permission bits as root) |
| Parity/determinism (manual checks 1, 2 and the `M/*/parity` cells) | pass |
| CI per PR (#641, #645, #647, #649, #650, #651, #652, #653) | `test-all-os`; full suite on every leg (about 33,200 Linux, 33,200 macOS, 32,400 Windows) |

## Output diff against v0.25.1

`v0.25.1` and `66df4c2e` sources run by the same interpreter and the same
LicenseID (0.10.1) on 86 commands: `project` on every
`tests/fixtures/projects/*`, `model` and `enrich` on up to four files per
`tests/fixtures/aimodels/*` format, `merge` and `fragment validate` on the
fragments, and refusals (missing path, bad date, unknown command). Pinned
`--creation-datetime` and `SOURCE_DATE_EPOCH`, `--offline`, scratch paths
normalised. 84 are byte-identical; 2 differ:

| Change | Cases | CHANGELOG |
| --- | --- | --- |
| A fastText model records `quantization` and `qout` | `model` on `lid.176.ftz`, `sentimentdemo.bin` | Fixed: model readers (#614) |

Licence decisions, `loom project` on a temporary project per
`tests/fixtures/license-texts/*` (nothing stated), the pylint GPL-2.0
text with `GPLv2` and `GPLv2+` stated, and an Apache-2.0 notice with
nothing, `Apache-2.0` or `Apache License 2.0` stated: 19 of 23 unchanged.

| Change | Cases | CHANGELOG |
| --- | --- | --- |
| A notice gives no licence without a stated licence that agrees; `license-ambiguous/notice` | Apache notice, nothing stated (0.25.1: declared `Apache-2.0`) | Changed: LicenseID 0.10.1 (#651, #652) |
| A file of several licences says `license-ambiguous/several-texts`; a notice beside another licence's whole text is several (python-dateutil; 0.25.1: declared `Apache-2.0`) | numpy, types-setuptools, python-dateutil | Changed: LicenseID 0.10.1 (#651, #652) |

No finding: every difference traces to the CHANGELOG.
