---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Combined review 2026-12-09: `main` against the last release (D)

See also: [README.md](README.md) (method, triage, counts),
[owner-questions.md](owner-questions.md) (D7),
[renames-and-migration.md](../../design/provenance-taxonomy/renames-and-migration.md)
(the hazards of a rename).

Reviewer D compared `main` c6f17f99 with the tag `v0.25.2` as one change:
facts, provenance, stdout, stderr, exit codes, CLI and config surface,
the CHANGELOG `[Unreleased]` section. Both trees declare the same
`[project] dependencies` (RAN) and both report version 0.25.2 (no bump on
`main` yet). Every run `--offline --creation-datetime
2026-01-01T00:00:00Z`, once each.

## Corpus

24 inputs: 8 hand-written projects (pyproject only; `setup.cfg` only;
static `setup.py`; Poetry with `poetry.lock`; `uv.lock`;
`requirements.txt`; a `src/` layout with an MIT `LICENSE`; conflicting
sources), 3 hand-made wheels (minimal; a licence file, dependencies, an
extra and an `.npy` model; a `License:` field with a classifier and a
`.safetensors` model), 2 hand-made sdists, 4 fixture projects
(`dependency-pin-conflict`, `sampleproject-poetry-src`,
`sampleproject-setuptools-merged`, `setuptools-conflict`) and 7 model
fixtures (GGUF, ONNX, Safetensors, `.npy`, `.npz`, CRFsuite, fastText).
Plus 12 targeted runs: the old config key and fragment key, the old and
new flag on both trees, caps on two wheels, a versionless project,
renamed wheel and sdist files, `schema = "pitloom/1"`, and `loom merge`
of each tree's SBOMs on the other.

## What held (RAN)

- Facts, provenance stripped, every element compared by `spdxId`: 18 of
  24 inputs have no fact difference; no id changed in the corpus. Every fact
  change found has a CHANGELOG bullet: `ai_typeOfModel` only when
  observed (#726: gone for NumPy, `linear model` for the ONNX-ML linear
  fixture); `input`/`output` keys of `ai_informationAboutApplication`
  (#717); an sdist's description and URLs from its `pyproject.toml`
  (#707); no `software_packageVersion` for a versionless project (#707);
  `label` for `labels` in the artifact metadata (#717).
- Lost facts and keys, each announced but one: `ai_typeOfModel = "numpy array"` (#726);
  the version placeholder `unknown` (#707); the declared requirement text
  carried only in `declared_constraint` provenance (#721); the
  `requires_python` conflict record and its warning (#707); the
  `format_version` provenance key (#717); the `framework` key (no bullet,
  see D4; no SPDX fact carried it). No input lost every record.
- Provenance: every main SBOM has one `run` record (24 of 24); counts of
  `fields` statements equal but for one more on four inputs (#707:
  `minimal` keeps Core Metadata and archive claims) and on the fixture
  `setuptools-conflict` (0 to 1); `conflict` equal but one fewer on the
  conflicting-sources project (`requires_python`, announced);
  `artifact-metadata` equal.
- stdout, stderr, exit codes over the corpus: equal but for the output
  path and the announced `requires_python` warning.
- CLI: the only `--help` change is `--content-type-method` renamed
  `--content-type-detector` on six commands, announced, documented, in
  the manual-check matrix, `action.yml` and the skills; no skill names
  the old flag.
- Config: only `content-type.method` to `detector` and
  `fragment.files[].role` to `describes`, both in `RENAMED_KEYS`, not
  read, warned with the new name (no silent deviation).
- New catalogue codes (`fragment-invalid/provenance`, five
  `over-cap/<setting>` variants, `wheel-name-conflict`,
  `wheel-name-conflict/sdist`) and new lines under older codes are all
  `since` 0.26.0; no code removed.
- CHANGELOG: 15 bullets checked against runs, all true as far as the
  corpus reached: #694's run record was missing from a `loom enrich`
  fragment of a model with no card (it had no element at all; a
  non-empty fragment not checked); #715/#717's `dataset` and `originator`
  keys were not reached; sections sorted
  by lowest PR number; no internal-only bullet; none contradicts another.
  Not verified: #703 (`unification/2`), the #715 PyPI and Hub items
  (network), the #721 `partial` outcome of a skipped lock entry and the
  credential in a direct URL, the #702 fixes, the #728 outcomes of reader
  limits.
- Size and time (one run each, a busy machine): no input more than 2x
  slower or larger; the fixed run record (about 880 B) dominates the
  growth of a small SBOM.

## Findings

### D1 SHOULD-FIX (docs): three `over-cap` variants change an existing line's code with no bullet

- Evidence RAN: `loom wheel` of the Safetensors wheel with
  `--max-model-extract-bytes 100`: 0.25.2 ends the warning `[over-cap]`,
  `main` `[over-cap/model-extract-size]`. READ
  `docs/message-codes-files.md:32-36` (five variants, since 0.26.0); the
  #728 bullet names only `reader-model-limit`, `reader-field-limit`.
- Why it matters: the code is the contract with skills and scripts; a
  filter on `[over-cap]` stops matching.
- Smallest fix: widen the bullet to name the setting variants
  `model-extract-size`, `dataset-hash-size`, `size-number-limit`,
  `reader-model-limit`, `reader-field-limit`, with the PR that added the
  first three.

### D2 SHOULD-FIX (small-behaviour): the old flag fails with no hint of the new name

- Evidence RAN: `loom project p1 --content-type-method extension` on
  `main`: exit 2, `ERROR: loom: unrecognized arguments:
  --content-type-method extension [option-invalid]`. The config key
  `method` gets a "renamed to detector" warning.
- Smallest fix: name the new flag in the error for this one old flag, or
  say in the #712 bullet that the old flag is an error. The owner may
  prefer the plain error (no back-compat); then the bullet says it.
- Not checked: the GitHub Action with the old input (INFERRED: the runner
  warns of an unexpected input and the setting falls back to `auto`).

### D3 SHOULD-FIX (docs): `schema = "pitloom/1"` now stops the run, no bullet says so

- Evidence RAN: a project with `[tool.pitloom.provenance] schema =
  "pitloom/1"` (0.25.2's documented default): 0.25.2 exit 0; `main` exit
  1, `... schema: must be one of pitloom/2, got a string 'pitloom/1'
  [config-invalid]`.
- Smallest fix: add to the #694 bullet that `schema = "pitloom/1"` is
  refused.
- Refuter: CONFIRMED, by ruling (`wiring-step-2/flip.md:96`, O-10:
  "`pitloom/1` refused by the existing check"). Intended; only the
  CHANGELOG bullet lacks it.

### D4 SHOULD-FIX (docs): no one place maps the 0.25.2 provenance keys to `main`'s

- Evidence RAN (key inventory over 24 SBOMs): keys only in 0.25.2
  `originatedBy`, `software_attributionText`, `framework`; `main` has
  `author`, `attribution_text` (inside `legacy`). No bullet names them
  (the "Provenance keys are singular: ..., `originator`" bullet is about
  the model originators key). The conflict candidates changed grammar
  (`Field:` to `Kind:`/`Location:`/`Asserter:`/`Basis:`) under an
  unchanged `conflict/1`; #714, #725, #731 have no bullet. The new comment
  lines `Metadata provenance/2:` and `Source outcome/1:` are named in no
  one list.
- Smallest fix: one table in `docs/` "0.25.2 to 0.26.0" (every renamed or
  dropped key, `fields` to `field`/`legacy`, the comment lines, the
  conflict `source` grammar, the schema host) and one CHANGELOG bullet
  linking it; step 9.6 is the natural place. `docs/` cannot link the
  working doc `renames-and-migration.md`.

### D5 SHOULD-FIX (docs): CHANGELOG fold candidates

The #705 and #728 source-outcome bullets say one thing twice; "Provenance
keys are singular" (#715, #717) and "Dependency provenance is written as
claims under singular keys" (#721) are one topic; #728's three limit
bullets.

## Notes

- D6: the new `INFO` codes `wheel-name-conflict` and
  `wheel-name-conflict/sdist` are covered in substance by #707's bullet
  but not named.
- D7 (NOTE / OWNER): `loom merge` on `main` of a 0.25.2 SBOM keeps its
  `pitloom.dev` `fields/1` statements verbatim and says nothing
  ([owner-questions.md](owner-questions.md#step-9-final-switch-and-output-shape)).
- D8: one `main` SBOM mixes 0.25.2-form and claim-form provenance
  (licence `legacy`, the old comment line, licence conflict candidates
  against name and version candidates), documented as transitional;
  planned to end in step 9 (`wiring-step-9/final-switch.md:41,103`).

## Not checked by D

The network routes (PyPI URL, Git URL, Hub), `loom env`, `embed-wheel`,
`generate`, the hook and the library API; `unification/2`, the credential
bullet, the #702 fixes, the reader outcomes of #728, the `partial` lock
outcome; HDF5, Keras and PyTorch fixtures (some need trust); validity of
the `main` SBOMs against the SPDX schema; timings beyond one run.
