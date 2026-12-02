---
Created: 2026-08-17
Last-Modified: 2026-12-01
SPDX-FileCopyrightText: 2026 Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Complexity and file-size roadmap

See also: [cli-test-coverage-roadmap.md](../implementation/cli-test-coverage-roadmap.md)
for the sibling test-suite health effort this doc's structure follows.

**Status:**
- McCabe complexity ratchet: `max-complexity = 13` (`pyproject.toml` ruff
  `C90` and `.flake8`; target 10). Lowered from 14 on 2026-11-30: no
  function was above 13. Blocking 12: `canonical_json.indent_canonical`
  (ruff and flake8), `setuptools_cfg.read_setup_cfg_options` and
  `huggingface_fetch._load_model_info` (flake8's count only).
- Cognitive complexity ratchet: `max-cognitive-complexity = 19` (`.flake8`;
  target 15). Lowered from 20 on 2026-11-30, four functions split; 11
  functions in `src/` sit at 19 and block 18.
- File-size refactoring is **not** complete (see "File-size limits status").
  Since 2026-11-30 `tests/test_file_size_limits.py` ratchets it: a new file
  over 500 lines or 30 KiB fails, and a file in its baseline
  (`tests/fixtures/file-size/baseline.txt`) may not grow.

## Why this exists

Activating McCabe (ruff `C90`) and cognitive-complexity (flake8
`flake8-cognitive-complexity`) linting surfaced real, pre-existing
violations against AGENTS.md's ultimate targets (McCabe $\le$ 10, Cognitive $\le$ 15).
Rather than block the tooling activation on refactoring all of them in a single
step, both were ratcheted downwards progressively.

Current ratchet ceilings (PR #161's decomposition passes set the first):
- **McCabe Complexity Ceiling**: 13 (Target: 10)
- **Cognitive Complexity Ceiling**: 19 (Target: 15)

## File-size limits status (DRIFTED -- needs a follow-up pass)

Snapshot of 2026-11-05 (`wc -l`) for `src/`, 2026-10-22 for `tests/`. Organic
growth keeps crossing the soft limit, none of it individually large enough to
trip review attention:

- **`src/`** (soft limit 400-500, hard cap 800): 50 files exceed 400 lines and
  10 exceed 500 (`extract/_license.py` is 219 since its split in #438 and
  #440). Worst: `extract/_usage_ast.py` (619), `extract/ai_model/pytorch_pt2.py`
  (589), `export/spdx3_json.py` (559), `assemble/spdx3/deps_license.py` (522),
  `extract/remote/huggingface_field.py` (513), `core/ai_metadata.py` (511),
  `id_registry/_registry.py` (510), `assemble/spdx3/provenance.py` (504),
  `assemble/spdx3/_ai_package.py` and `core/_config_parse.py` (502 each).
- **`tests/`** (excluding the `hf_patches/` mock catalogues): files over 500 lines
  are `assemble/test_deps_enrichment_pypi_fallback.py` (691, the worst, near the
  hard cap), `extract/lock/test_common.py` (579), `cli/test_cli_option_reach.py`
  (565), `core/models_wheel/test_models_wheel_setuptools.py` (542),
  `extract/project/test_installed.py` (531) and
  `extract/ai_model/test_pytorch_pt2.py` (531). The `hf_patches/` catalogs run
  to 583 lines.
- **Docs** (same limits, ~30KB): over 500 lines are
  `working-docs/design/mlflow-extractor.md` (602),
  `working-docs/implementation/manual-cli-checks.md` (587) and
  `working-docs/design/canonical-output-followups.md` (535), and `action.yml`
  (621); `CHANGELOG.md` (551) is exempt by nature. The generated message
  reference was split per topic (`pitloom.messages._topics`): the index and
  seven pages per site, each under 30 KB, and the generator refuses a file
  over the limit. The values table has a page of its own (2026-11-19, catalogue
  PR 12a): it was half the index. `scripts/generate_message_reference.py` is
  about 575 lines and not split: a sibling module imports when the script is
  run (`scripts/` is first on `sys.path`) but not in the two tests that load
  it by path (`test_generated_reference.py`, `test_generated_values_page.py`),
  which would first put `scripts/` on `sys.path`.

Noted 2026-11-16 (PR 489, not split there): `id_registry/_registry.py`
(572; 574 after PR 2), `scripts/generate_message_reference.py` (533) and
`extract/remote/_git_run.py` (469) are past or near the soft limit. PR 2
deleted `tests/export/test_spdx3_strip.py` (519) with the strip; its
successors `tests/export/test_spdx3_credentials.py` (467) and
`tests/test_credential_surfaces.py` (470) are near the soft limit.

None of the code files have crossed the 800-line hard cap, so nothing is
currently broken -- but per AGENTS.md, a file should be split *before* crossing
the soft limit.

Complexity has a CI gate (the ruff/flake8 ratchets above); file size had
none, which is how it drifted unnoticed. The file-size ratchet
(`tests/test_file_size_limits.py`) closes that gap: the baseline lists the
files over the limit, and each split deletes or lowers a line.

## Next steps towards target ceilings

The final target floors are:
- `[tool.ruff.lint.mccabe] max-complexity`: 13 -> target 10.
- `.flake8 max-cognitive-complexity`: 19 -> target 15.
- `[tool.pylint.design]`: `max-args` 6 -> target 5, `max-locals` 17 -> target 15.
