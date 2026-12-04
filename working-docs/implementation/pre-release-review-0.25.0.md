---
Created: 2026-11-27
Last-Modified: 2026-12-04
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pre-release review for 0.25.0

See also: [testing-and-review-policy.md](testing-and-review-policy.md#pre-release-review)
(the procedure), [release-checklist.md](release-checklist.md),
[pre-release-review-0.25.2.md](pre-release-review-0.25.2.md) (the next
review), [known-bugs.md](../design/known-bugs.md) (the findings still open).

The first pre-release review, over `v0.24.0..ff3960a1` (76 merged PRs,
numbered #481 to #557; 449 files under `src/`). Release candidate: `ff3960a1` (main
after #557). Policy step 3 (the golden-snapshot harness and the seeded hostile-input
generator) was skipped by the user's ruling for 0.25.0; it is a 1.0 roadmap
item.

## Summary

- Gates on the candidate: all green, apart from local-environment noise
  (below). No regression test or manual check fails.
- Every stderr, exit-code and SBOM change against v0.24.0 on 75 fixture
  commands traces to a CHANGELOG entry.
- Nine read-only reviews (CLI, library, hook, catalogue, Action, registry,
  skills, docs, a downstream trial) reported 71 findings after merging
  duplicates. The release blockers and the cheap fixes shipped in 0.25.0
  (#559 to #562 and the bump). The findings deferred to a later release
  are in the known-bugs files, each marked "Found in the 0.25.0
  pre-release review (<id>)"; TRY-1 and TRY-7 were already recorded there.

## Gate results (ff3960a1)

Local: macOS, the shared `.venv` (CPython 3.10), `PYTHONPATH` on the
worktree.

| Check | Result |
| --- | --- |
| `pytest -n 4 -m "not network"` | 31,371 passed, 91 skipped, 0 failed (402 s) |
| `pytest -m network` | 30 passed (91 s) |
| ruff check, ruff format --check, flake8, mypy (1,667 files), pyrefly, bandit | clean |
| pylint `examples/ src/ tests/ tests/*/` | 10.00/10 |
| pyright | 8 errors, all from the local `.venv` lacking the `conformance` group (`ntia_conformance_checker`; the `model_dir` build of spdx3-validate); CI's "Type checking" on ff3960a1 is green |
| `python -m scripts.message_inventory --check` | pass |
| `python scripts/generate_message_reference.py --check` | pass |
| `scripts/check_version_consistency.py` | pass (0.24.0 everywhere) |
| `mkdocs build --strict` | fails in the local `.venv` (pymdown-extensions 12.3 with mkdocstrings 1.0.6: `Highlight.__init__() missing ... 'md'`); passes in a fresh Python 3.14 venv (13.1.2, 1.0.8) and in CI |
| `scripts/manual_cli_checks -j 8 --network` | 650 pass, 0 fail, 29 KNOWN (all one tracked item: "Harvest rewrites per-document entities", order matrix O2/O4/O6) |
| Parity/determinism (manual checks 1, 2 and the `M/*/parity` cells) | pass |
| CI on ff3960a1 (push to main) | Unit tests (all four legs, full suite), Type checking, Lint, Bandit, Build wheels + validate SBOM, Hatch integration, Action self-test, plugin validate, docs: green |

Not run here: mutation testing and a Windows run (per PR, not per release;
each reviewer did a Windows dry run of its area).

## Output diff against v0.24.0

`v0.24.0` and `ff3960a1` sources run by the same interpreter on 75
commands: every subcommand on the manual checks' `demo` project and wheel,
every `tests/fixtures/projects/*`, up to four files per
`tests/fixtures/aimodels/*` format, the fragments, `enrich`, `env` and
refusals (missing path, bad date, unknown command). Pinned
`--creation-datetime` and `SOURCE_DATE_EPOCH`, `--offline`, scratch paths
normalised. 22 cases are byte-identical (`merge` among them), 53 differ;
every difference traces to the CHANGELOG:

| Change | Cases | CHANGELOG |
| --- | --- | --- |
| `ERROR:` lines start `loom <command>:` and end in a `[code]`; wording per the catalogue (`project path not found`, `no SBOM under .dist-info/sboms/`, `not valid [project] metadata`) | missing path, `id generate` without a registry, `verify-wheel`, `validate-wheel`, `enrich`, `model` on a non-model, the dynamic-version project | Changed: missing-input errors reworded (#481/#482); codes (#482-#534) |
| `[option-no-effect]`, `[option-invalid]`, `[license-expression-invalid/resolved]` appended to existing lines | every `model --offline`, `project --trust-model-files`, unknown subcommand, `env` licence lines | Added: messages carry a code |
| `--creation-datetime yesterday`: exit 1 to 2, refused at parse | bad date | Changed: refused at parse, exit 2 (#545) |
| Usage hint drops "or pitloom_config" on the CLI | `wheel`, `embed-wheel` | Changed: advice names the surface's option (#556) |
| Installed-metadata lines reworded: `DIR=`, `[metadata-conflict]`, `[installed-metadata-unusable]` | 5 `installed-metadata-*` projects | Added: codes (#501) |
| Poetry lines: `FILE=poetry.lock PACKAGE=...` `[lock-entry-conflict]`; `Build:` prefix dropped, `[file-discovery-unusable]` | `sampleproject-poetry` | Fixed: discovery lines drop `Build:` (#501) |
| A `[build-system]`-only `pyproject.toml` no longer warns (said at DEBUG) | `sampleproject-setuptools`, `-data` | Fixed: no longer warns of a missing name (#501) |
| `fragment validate` relays each spdx3-validate finding once, framed | the fixture fragments (the merged check fails on both trees: TRY-1) | Changed: each finding once (#515) |
| SBOM: parameter count for CRFsuite and PT2; ONNX `producer_name` as a `Model file written by:` comment line and `writing_tool` provenance; PyTorch `.pt` type `Linear` not `OrderedDict`; Safetensors `framework` provenance names `__metadata__.format`; reworded parameter-count comment | CRFsuite, PT2, ONNX, PyTorch, Safetensors | Added/Changed/Fixed (#509) |

`tests/fixtures/aimodels/hostile/hdf5-hang.h5` times out (120 s) on both
trees: a local model file is trusted and h5py is native, as designed
(model-sbom-from-git.md D1); not a finding.
