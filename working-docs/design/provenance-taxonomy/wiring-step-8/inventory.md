---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: the inventory of conflict records and other statement kinds

See also: [conflicts.md](conflicts.md) (the step plan),
[pull-requests.md](pull-requests.md), [questions.md](questions.md)
and [questions-7-to-12.md](questions-7-to-12.md) (the rulings of
2026-12-09: this page stays the measurement of the forms before them),
[wiring-steps-7-to-9-measured.md](../wiring-steps-7-to-9-measured.md)
(the first measurement, 2026-12-08: 61 SBOMs),
[writers.md](../wiring-step-7/writers.md#the-conflict-writers) (C1 to C3).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). What follows about those forms is
> history.

## How it was measured

Run on 2026-12-09 by this session, one run each, not repeated, on
`main` at 6aa8df83: `python -m pitloom` with
`PYTHONPATH=<worktree>/src`, the repository's `.venv` (Python 3.10.19,
LicenseID 0.10.1, macOS), `SOURCE_DATE_EPOCH=1767225600`, default
configuration (format `comment`, detail `minimal`) unless named, every
project run with `--offline`, nothing built or installed, no network.

- **The corpus**: 81 runs; 79 SBOMs (the 2 that end with an error are
  the known shapes `sampleproject-hatchling-dynver` and
  `requests-html-0.10.0`). Named sources: the 21 folders of
  `tests/fixtures/projects`, the 22 of `real-world-locks`, the 9 of
  `real-world-extras` (each copied first), the 21 sdists of
  `real-world-projects`, and 8 model files with `--offline` (no
  `--enrich`): `gguf/stories260K.gguf`, `gguf/ggml-vocab-phi-3.gguf`,
  `onnx/squeezenet1.1-7.onnx`, `onnx/gpt2-tiny-decoder.onnx`,
  `safetensors/phi-tiny-random.safetensors`, `keras/example-model.keras`,
  `numpy/example-model-bundle.npz`, `crfsuite/complete.crfsuite`.
  A dependency's licence comes from the installed distributions of the
  `.venv`, so those counts depend on the environment.
- **Scratch cases** built here, each named where used: the conflict
  fixture in four configurations and twice for byte identity; a hostile
  `PKG-INFO`; a `setup.py` against a `setup.cfg`; a pin and two ranges
  against a hand-written `pylock.toml`; a GGUF file with a `README.md`
  front matter, with `loom model --enrich` and `loom enrich`; five
  merges.
- **Read**: the writers and readers found by `grep` for every
  `SCHEMA_BASE + `, every `build_*_annotation` and every `"candidates"`
  over `src/pitloom` and `scripts/`, and over `docs/` and `skills/` for
  the markers; then read.

Merged since: #702 (the display escape of a conflict record) and #703
(`unification/2`). The line numbers and the hostile case below are of
the tree before them and were not read again.

## The statement kinds

Counted over the 79 SBOMs of the corpus (measured):

| Kind | Records | SBOMs |
| --- | ---: | ---: |
| `fields/2` | 1120 | 70 |
| `run/1` | 79 | 79 |
| `conflict/1` | 23 | 17 |
| `artifact-metadata/2` | 8 | 8 (every model run) |
| `enrichment/1` | 0 | 0 |
| `unification/1` (`unification/2` since #703) | 0 | 0 |

The earlier page counted 21 `conflict/1` in 16 of 61 SBOMs; the corpus
differs (it had 61 SBOMs; the models there ran with `--enrich`).

## The sites

A site is one branch that makes a record. "Corpus" is the 79 SBOMs,
"scratch" a case built here.

| Id | Producer (read) | Writer (read) | Field | Corpus | Scratch | Area owning the values |
| --- | --- | --- | --- | ---: | ---: | --- |
| C1-root | `deps_license.py:278`, `build_license_elements`, from `attach_main_package_license` | `build_conflict_annotation`, `provenance.py:146` | `license` | 1 (numpydoc: `declared` + `detected`) | - | 7 |
| C1-dep | the same function, the two-declared mode (`_apply_license`) | the same | `license` | 18 (all `declared` + `declared`) | - | 7 (5 for the package) |
| C2-installed | `_installed_reconcile.py:90`, `_reconcile_conflict_checked_field` | `_document_conflicts.py:48` | `version`, `requires_python`, `license` | 4 (`version` 3, `requires_python` 1) | 1 (`license`, the hostile case) | 4 (`license` 7) |
| C2-setuptools | `_setuptools_conflicts.py:57`, `_record` | the same | `version`, `license` (and the other keys `record_setuptools_conflicts` compares) | 0 | 2 | 4 (`license` 7) |
| C3-pin | `deps_installed.py:172`, `build_dependency_version_conflict`, a pin | `deps.py:477` | `dependency_version` | 0 | 1 (`six`) | 5 |
| C3-range | the same, a range; joined by `merge_conflict_candidates` (`deps_installed.py:274`) | the same | `dependency_version` | 0 | 1 (`idna`, 3 candidates) | 5 |
| T1 | `_license_claims.py:411`, `_conflict` (typed) | none | `license` | called only by `conclusion_claims` (`_license_claims.py:481`), which nothing in `src` calls | - | 7 |
| E1 | `enrich/readme.py:344`, a card's licence | `provenance.py:175`, through `creation_info.py:309` (`build_enrichment_elements`); called at `ai.py:394`, `_document_model.py:281`, `_document_model.py:403` | `license` | 0 | 2 | 3 (W17) |
| E2 | `enrich/readme.py:284`, a card's dataset | the same | `datasets:<name>` | 0 | 2 | 3 |
| U1 | `_fragments_unify.py:408`, criterion `sha256` | `provenance.py:122`, from `fragments.py:313` | - | 0 | 2 | merge |
| U2 | the same, criterion `license` | the same | - | 0 | 1 | merge |
| A1 | `_ai_package.py` | `_provenance_artifact_metadata.py` (`build_source_metadata_annotation`) | - | 8 | - | 3 |
| R1 | `add_run_record`, 4 callers | `_run_record.py` | - | 79 | - | 2 |

Reached by the corpus: 5 of 13 (C1-root, C1-dep, C2-installed, A1,
R1). Reached only by a scratch case: 7 (C2-setuptools, C3-pin,
C3-range, E1, E2, U1, U2). Not reached: T1 (its one caller, `conclusion_claims`, has no caller in `src`). Which of the
three enrichment call sites each scratch run went through was not
traced. The criteria `id` and `structural` of a unification are not
recorded (read: `_fragments_unify.py:408`, only `license` and
`sha256`).

Selections with no record (conflict.md, "Sites of rules 9 and 10", 7;
the measured page, 6 more): reached here only `fragment-conflict`
(scratch merge of three sdist SBOMs: 2 `WARNING:` lines, `name differs;
kept ..., dropped ...`) and the `WARNING:` lines that go with C2 and
C3. The others were not run.

## Today's records, real

`proj-installed-metadata-conflict` (C2-installed, measured); with
`format = "comment"`, `detail = "minimal"`, `both` or `annotation`, the
same two records are written as Annotations (measured), the comment
line holds no conflict:

```json
{"candidates": [{"role": "declared", "source": "Source: pyproject.toml | Field: project.version", "value": "1.0.0"}, {"role": "declared", "source": "Source: sampleproject_installed_conflict.egg-info | File: PKG-INFO", "value": "1.0.1"}], "field": "version", "kind": "conflict", "schema": "https://bact.github.io/pitloom/provenance/conflict/1"}
```

C1-dep (measured, `proj-sampleproject-poetry`, a dependency `mpmath`
of the environment; `ref` shortened):

```json
{"candidates": [{"ref": ".../License-2", "role": "declared", "source": "Source: installed metadata | Package: mpmath", "value": "BSD"}, {"ref": ".../License-3", "role": "declared", "source": "Source: installed metadata | Package: mpmath | File: mpmath-1.3.0.dist-info/LICENSE | Method: licenseid_detection | Rule: single-text | Tool: licenseid==0.10.1", "value": "BSD-3-Clause"}], "field": "license", ...}
```

C2-setuptools (scratch: `setup.cfg` `version = 1.0.0`, `license =
MIT`; `setup.py` `version="2.0.0"`, `license="Apache-2.0"`): two
records, the winner first, each with a `WARNING: ... setup.py and
setup.cfg disagree; kept setup.py's '2.0.0', dropped setup.cfg's
'1.0.0' [metadata-conflict]`:

```json
{"candidates": [{"role": "declared", "source": "Source: setup.py | Field: setup(version=...)", "value": "2.0.0"}, {"role": "declared", "source": "Source: setup.cfg | Field: metadata.version", "value": "1.0.0"}], "field": "version", ...}
```

C3 (scratch: `dependencies = ["six==1.15.0", "idna>=4", "idna[x]>=5"]`,
a `pylock.toml` with `six 1.16.0`, `idna 3.6`; three `WARNING: ...
[dependency-pin-conflict]`; the pin is kept for `six`, the lock for
`idna`, and the record does not say so):

```json
{"candidates": [{"role": "declared", "source": "Source: pyproject.toml | Field: project.dependencies", "value": ">=4"}, {"role": "declared", "source": "Source: pylock.toml | Method: resolved_lockfile", "value": "3.6"}, {"role": "declared", "source": "Source: pyproject.toml | Field: project.dependencies", "value": ">=5"}], "field": "dependency_version", ...}
```

E1 and E2 (scratch: a copy of `gguf/stories260K.gguf` beside a
`README.md` with `license: mit` and `datasets: [roneneldan/TinyStories]`;
the same record from `loom model --offline --enrich` and from
`loom enrich`, which takes no `--offline`):

```json
{"changes": [{"after": "mit", "before": null, "field": "license", "role": "declared", "source": "Source: README.md | Method: yaml_frontmatter"}, {"after": "roneneldan/TinyStories", "before": null, "field": "datasets:roneneldan/TinyStories", "role": "detected", "source": "Source: README.md | Method: yaml_frontmatter"}], "kind": "enrichment", "schema": "https://bact.github.io/pitloom/provenance/enrichment/1"}
```

The same run writes the licence's field entry on the comment line too
(`license: Source: README.md | Method: yaml_frontmatter |
Normalized-From: mit | Tool: licenseid==0.10.1`), so the enrichment
record repeats the source of an entry the element already has.

U1 and U2 (scratch: `loom merge` of the SBOMs of the sdists tomli,
cachetools and numpydoc):

```json
{"criterion": "license", "fragments": ["b.json", "c.json"], "kind": "unification", "schema": "https://bact.github.io/pitloom/provenance/unification/1", "unified": [".../cachetools-...#License-1", ".../numpydoc-...#License-4"]}
```

That is the form as measured, before #703: the record is now
`unification/2` and its key `fragments` is `fragment` (not measured
again on these inputs).

The hostile case (scratch: the conflict fixture with `license =
"Apache-2.0"` in `pyproject.toml` and `License: MIT` + U+202E + BEL +
`evil` in `PKG-INFO`): a third record on `license` (site C2-installed), its value written
with U+202E raw and BEL as `\u0007`; no display escape (read:
`provenance.py:154-161`).

Merges (measured): the `fragments` fixtures (3 files) give no conflict,
enrichment or unification record; two different conflict SBOMs keep
each record; one SBOM merged with a copy of itself keeps each record
once; a merged SBOM merged again with one of its inputs keeps each
record once. Byte identity: two runs of the conflict fixture are
identical (measured).

## Readers

| Reader (read) | Reads | Changes with |
| --- | --- | --- |
| `export/_spdx3_credentials/_find.py:127-150` | every string of any statement under `SCHEMA_BASE`; splits notes only of `fields/1` and `fields/2` `legacy` (`_fields.py`, `NOTE_MAPS`) | nothing for `conflict/2` (flat strings); a test names the `/1` marker |
| `assemble/spdx3/_fragments_flip.py`, `_fragments_evidence.py`, `_run_record_merge.py`, `_run_record_write_out.py` | `fields` and `run` statements only | none |
| `scripts/licence_sweep/_sweep_sbom.py:96-135` | `conflict` on `license`: `role`, `value`, `source` of each candidate | 8.2: the list key becomes `candidate`; `status`, `slot` (ruled words, since 2026-12-24: `license_declared`, `license_concluded`), the facets |
| `scripts/manual_cli_checks/_checks_setuptools.py:60-68` | `conflict` records whose candidate `source` names `setup.py` | 8.2: the list key becomes `candidate` (else it counts 0, silently); the `source` key now holds the label |
| the `sbom-enrich` skill (`SKILL.md` step 6 and step e, about lines 180-186 and 276-278; `references/provenance-roles.md` step 6) | no conflict record. Step 6 overrides a deterministic value only with `Overrides: <value> \| Reason: <why>` in the entry's provenance comment; step e, non-interactive, keeps the base value and records the candidate in the provenance comment | 8.2 (ruled: Q11): the skill reads `conflict/2` before it proposes a value for a field that has one |
| `scripts/content_sweep` | no statement other than `fields` and `run` (read: no marker of the four kinds in it) | 8.0 adds them |

No code in `src` reads a conflict, enrichment or unification record
(read; flip.md says the same: "nothing reads them; kept").

## Tests that pin today's forms

Found by `grep` over `tests/*.py` and the named subfolders
(`assemble`, `cli`, `conformance`, `core`, `export`, `extract`,
`id_registry`, `logging`, `messages`, `scripts`), never over
`tests/fixtures`:

| Kind | Test files |
| --- | --- |
| `conflict/1` (marker, builder, kind) | `test_schema_markers.py`, `assemble/test_annotation_provenance_annotations.py`, `assemble/test_setuptools_licence_surfaces.py`, `assemble/test_deps_license_files.py`, `core/generator/test_generator_project_enrichment.py`, `extract/project/test_installed_integration.py`, `export/test_spdx3_credentials_statements.py`, `scripts/test_licence_sweep_records.py` |
| the candidate lists (`field_conflicts`, `ConflictCandidate`, `build_dependency_version_conflict`, `merge_conflict_candidates`) | `assemble/test_deps_version_conflict.py`, `core/test_project_metadata.py`, `core/test_config_key_probe.py`, `extract/project/test_field_agreement.py`, `test_installed_integration.py`, `test_setuptools_merge.py`, `test_setuptools_merge_license.py`, `test_setuptools_license_classifiers.py`, `test_installed_reconcile.py`, `test_installed_reconcile_license.py` (all under `extract/project/` but the first three) |
| the typed record | `core/claim/test_check_conflict.py`, `core/claim/test_records.py`, `core/claim/test_problems.py`, `extract/test_license_claims_seam.py`, `extract/test_license_claims_conflict.py` |
| `enrichment/1` | `test_schema_markers.py`, `assemble/test_annotation_provenance_annotations.py`, `assemble/test_annotation_statement_display.py`, `assemble/test_provenance_integration.py`, `assemble/test_scan_model_usage_wheel.py`, `core/test_loom_content_entries.py`, `core/generator/test_generator_model_enrichment.py`, `test_generator_model_fragments.py`, `test_generator_misc.py`, `export/test_spdx3_credentials_statements.py` (`core/claim/test_check.py` matched `changes` as a parameter of `BAD_CLAIMS`: not a reader) |
| `unification/1` (`unification/2` since #703) | `assemble/test_annotation_provenance_annotations.py`, `core/test_fragments_merge.py`, `export/test_spdx3_credentials_statements.py` (its own sample statement; it passes with either key). Listed here before and found not to pin the form in #703: `test_schema_markers.py` (it names the constant, not its value) and `core/test_fragments_merge_licenses.py` (reads `criterion` and `unified`). Since #703 also `core/test_fragments_unification_record.py` |
| `artifact-metadata/2` | `test_schema_markers.py`, `assemble/test_annotation_metadata_truncation.py`, `assemble/test_annotation_provenance_annotations.py`, `assemble/test_budget_and_model_lines.py`, `core/generator/test_generator_model_metadata_cap.py`, `export/test_spdx3_credentials_statements.py` |

Which assertion in each file holds which key was not read.

## Docs and skills that show the old forms

Found by `grep` over `docs/` and `skills/` (not edited):

| Form | `docs/` | `skills/` |
| --- | --- | --- |
| `conflict/1`, `"role"`, `candidates` | `metadata-provenance.md` (about line 432), `metadata-provenance-licences.md` (about 46 to 86, 274), `dependency-sources.md` (about 215 to 232), `message-codes-metadata.md` (`metadata-conflict`) | none names the record; `sbom-enrich/SKILL.md` step e ("record the candidate in the provenance comment") is about the skill's own fragment |
| `unification` | `fragments.md:45` (names `unification/2` and its keys since #703) | `sbom-enrich/references/examples.md:169` (names no key or version: not changed) |
| `artifact-metadata/2` and its keys | `metadata-provenance-artifact-metadata.md`, `metadata-reading-back.md`, `ai-model-formats-fields.md:278`, and the pages on limits and caps that name the marker | `sbom-generate/references/known-limitations-ai-models.md`, `cli-flags.md`, the two `messages-files.md`, `messages-text.md` |
| `enrichment/1` | none shows the record (read: the grep found no `"kind": "enrichment"`) | none |
