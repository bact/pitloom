---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Combined review 2026-12-09: one input through the local routes (A)

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [README.md](README.md) (method, triage, counts),
[owner-questions.md](owner-questions.md) (A3's options),
[whole-sbom-findings.md](whole-sbom-findings.md) (C, the same outputs read
as a consumer).

Reviewer A put the same content through the local routes of `main`
c6f17f99 and compared the facts and their provenance. Evidence levels as
the reviewer gave them: RAN, READ, INFERRED. Where the refuter (R) tested
a finding, its verdict follows the finding.

## Inputs and routes

Hand-written inputs, read by Pitloom and never built: a project
`demo_routes` 1.2.3 (MIT in `pyproject.toml` and a `LICENSE` file, a
README, `requests>=2.31`, `numpy==1.26.4`, one module, three model files
from the safe fixture folders: `stories260K.gguf`,
`linear-classifier-ml.onnx`, `phi-tiny-random.safetensors`); the same
with `[tool.pitloom.provenance] detail = "full"`, `format = "both"`; an
sdist and a wheel of the same content (fixed times); a conflict project
(`license = "Apache-2.0"` against an MIT `LICENSE`, `numpy==1.26.4`
against a `uv.lock` 2.0.0 and a `requirements.txt` 1.25.0); a GGUF and a
Safetensors file cut to half; a project with a non-extension
`libfoo.so`.

Routes: `project DIR`, `project SDIST`, `wheel WHL` (with and without a
full-detail config, with `--project-dir`), the library
`generate_project_sbom(DIR)`, `generate` per target kind,
`embed-wheel --project-dir`, `wheel --embed`, `model FILE` per model;
`--max-model-extract-bytes 1` as a flag and as a config key. Every CLI
run `--offline --creation-datetime 2026-01-01T00:00:00Z`; every run
twice, `PYTHONHASHSEED=1` and `2`.

Summary of the fact x route comparison (RAN, offline): name, version,
description, PURL, author, declared licence and dependency edges agree
on the four routes of A's table (project directory, library, sdist,
wheel; model facts also against `model FILE`); the network routes, the
hook and `loom env` were not run; the concluded licence is absent on the wheel route
(stated in the docs); the sdist lists archive paths with the same
hashes; the package hash is absent on the sdist route (A5); models are
read on the directory and library routes, gated on the wheel route
(Safetensors read; GGUF and ONNX refused `reader-not-run`, stated) and
not scanned on the sdist route (A3); only the directory and library
routes add a second `software_Sbom` (A1). CLI and library outputs are
byte-equal but for `CreationInfo.comment` (documented). `generate` on
each target kind is byte-identical to its subcommand; the SBOM embedded
by `wheel --embed` is byte-identical to `wheel`'s.

## Findings

### A1 SHOULD-FIX (output-change): a `build` Sbom rooted at one arbitrary model on the directory route only

- Where: `src/pitloom/assemble/spdx3/fragments.py:324-347`
  (`_add_model_sbom`, `root_pkg = min(ai_packages, key=require_spdx_id)`),
  called at `:477` from `merge_fragments`, which
  `src/pitloom/assemble/_generators.py:415-416` runs for every directory
  target, fragments configured or not (also the hook,
  `plugins/hatch.py:321`, and `embed-wheel --project-dir`).
- Evidence RAN: `loom project` of the project (no fragments) writes a
  second Sbom with `software_sbomType: ["build"]` whose `rootElement` is
  one of the three models; `loom wheel` and `loom project SDIST` of the
  same content write none. `embed-wheel --project-dir` has it, `wheel
  --embed` does not, so the two routes of manual check 3 differ here too.
- Doc: `docs/fragments.md:125-130` ties the second Sbom to "the merged
  `ai_AIPackage`" of a fragment merge.
- Pre-existing (call added in bcb7e19f, 2026-07-09).
- Smallest fix: add the model Sbom only when a merged fragment brought an
  `ai_AIPackage` (or root it at every model: the owner to say which).
- Refuter: CONFIRMED (two GGUF models, no fragments: the `build` Sbom's
  root is the smaller `spdxId` of the two; same on 0.25.2). Adds that a
  `build` Sbom in a Source-route document is a mislabel. Test: two models,
  no fragments, assert one `software_Sbom`.

### A2 SHOULD-FIX (small-behaviour): the run record's `model_extract_size` depends on where the value was set

- Where: `src/pitloom/core/_config_types.py:370-380` (`run_settings`
  takes `max_model_extract_bytes` from the config as is); the flag is
  dropped by `settle_inert` with `[option-no-effect]`.
- Evidence RAN: `loom project` of the cut Safetensors project with
  `--max-model-extract-bytes 1`: `WARNING: ... has no effect for this
  target [option-no-effect]`, run record `"model_extract_size":
  "536870912 B"`. The same with the value in a config file: no warning,
  run record `"1 B"`. Neither acts (the project route has no ceiling).
  The run-record doc says the setting is listed "with what was in force".
- Smallest fix: build `RunSettings` from the settled options (after
  `settle_inert`) on every route, or record the value from both flag and
  key; one rule. New beside owner question 13 of
  [limits-questions.md](../../design/provenance-taxonomy/wiring-step-3/limits-questions.md)
  ("every run writes the keys"; this is the value written).
- Refuter: CONFIRMED; the silent config key is plausibly by design (one
  config file serves every route; INFERRED, not found written); the
  record mismatch is real. Fold into Q13.

### A3 SHOULD-FIX / OWNER: an sdist's model files are dropped with no record and no stderr line

- Where: `src/pitloom/assemble/_generators.py:376-384`
  (`scan_project_for_ai_models` only `if target_path.is_dir()`).
- Evidence RAN: `loom project` of the sdist: the three model files are
  `software_File`s with hashes; no `ai_AIPackage`, no source outcome,
  empty stderr. Same for the cut GGUF and Safetensors. The wheel route of
  the same content writes a stub `ai_AIPackage` with `Outcome: refused |
  Reason: reader-not-run` and one `INFO: ... [reader-unsafe]`.
- Stated: "Models are not scanned" (`docs/ai-model-scan-limits.md:72`).
  But `docs/metadata-provenance-source-outcomes.md:17-18` says an AI model
  file Pitloom did not read "says why in the model's provenance".
- Options: in [owner-questions.md](owner-questions.md#step-3-model-readers).
- Refuter: NARROWED. RAN a hand-made sdist with a GGUF: the same, and the
  same on 0.25.2 (the behaviour is older). The fault is the new
  sentence of the source-outcomes page over-claiming: SHOULD-FIX docs;
  whether to add a stub is OWNER.

### A4 SHOULD-FIX (docs): the source-outcomes page says a read model's claims name the file alone

- Where: `docs/metadata-provenance-source-outcomes.md:126-128` ("The
  claims of a file that was read still name it by its file name alone;
  they take the path and `Container` in a later release").
- Evidence RAN: on the wheel route the read Safetensors model's claims
  carry `Source: demo_routes/models/phi-tiny-random.safetensors | ... |
  Container: demo_routes-1.2.3-py3-none-any.whl`. Only the directory
  route names the file alone (the open point OP9, not reported again).
- Fix: scope the sentence to the routes where it holds (project
  directory; the Git URL route not run, no network).

### A5 SHOULD-FIX (docs): an sdist's package has no hash at all, undocumented

- Where: `src/pitloom/assemble/_generators.py:339` (`merkle_root = None`
  for an archive target); `docs/wheel-sbom.md:317-323` lists the Analyzed
  and Source roots and says nothing of an sdist target.
- Evidence RAN: the sdist's main `software_Package` has no
  `verifiedUsing`; the directory and the wheel give the same root.
- Fix: say it in `docs/wheel-sbom.md` "Package hash" (and
  `docs/g7-sbom-for-ai.md:115`), or compute the root over the archive's
  members (the owner may prefer the output change).

### A6 SHOULD-FIX (output-change): `loom project` and the library leave out bundled libraries that the hook, `wheel` and `embed-wheel` record

- Where: `find_phantom_dependencies` is called in
  `plugins/_hatch_document.py:131`, `assemble/_generators_wheel.py:332`,
  `_embed_generate.py:458`, `_embed_build_sbom.py:438`; not in
  `generate_project_sbom` (`assemble/_generators.py:389-399`).
- Evidence RAN: `loom project` of the `libfoo.so` project lists the file,
  no `libfoo` package. READ: the hook, building from the same directory,
  adds it. Manual check 2 compares the hook only on name, version, PURL.
- Fix: call it on the directory route too, or document the difference.
- Refuter: NARROWED to a NOTE (docs). 0.25.2 has no such call on that
  route either; `docs/cli.md:85-86` and
  `metadata-provenance-dependencies.md:91` document it as a wheel
  feature. Left: one docs sentence that the hook's Build SBOM of the same
  tree adds it.

### A7 SHOULD-FIX (small-behaviour): a version conflict candidate names its source unlike the claim of the same source

- Evidence RAN: in the conflict project the numpy candidates read
  `Source: uv.lock | Kind: lock-file | Asserter: originator | Basis:
  declared` and `Source: pyproject.toml | Kind: manifest | Location:
  project.dependencies | Asserter: originator | Basis: declared`; the
  claims in the same document read `version: Source: uv.lock | Kind:
  lock-file | Location: version | Package: requests | ...` and, for
  numpy, `... | Method: parsed | ... | Rule: explicit-pin`. The docs
  (`metadata-provenance-dependencies.md:51-53`) give the lock's claim
  `Location: version`, `Package: <name>`. A reader cannot match a
  candidate to its claim by string. (The licence candidates are in the
  legacy form, stated.)
- Fix: build candidate strings with the claim builder of the version
  claim; fold into the `conflict/2` change of step 8.2.

### A8 SHOULD-FIX (test-harness): manual check 3's model comparison sees the comment only

- Where: `scripts/manual_cli_checks/_model_routes.py:28-52, 91-114`.
- It compares the `ai_AIPackage` properties (ids aside, originators by
  name) and the `Metadata provenance` comment lines, Source and Container
  aside. It leaves out the `fields/2` Annotation statements, the
  `artifact-metadata` Annotation, the model's `software_File` and
  `contains` edge, the run record and the second Sbom (A1). A `Source
  outcome/1:` line is not a provenance line (RAN:
  `read_provenance_comment_line` returns `None`), so it is compared as
  text: a refused or failed model would fail on the Container text, not
  be checked outcome to outcome.
- In these runs the Annotation statements differ between routes exactly
  as the comment lines do; the second Sbom differs between the check's
  two routes (A1); `artifact-metadata` appears only on `loom model FILE`
  (stated).
- Fix: also compare the model's statements (parsed) and outcome lines,
  Source and Container aside; compare the Sbom list.

## Notes (no action)

- N1 Determinism RAN: 42 run pairs and their stderr byte-identical
  between the two hash seeds. The `generate` and embed runs were run once
  (they equal the paired outputs byte for byte).
- N2 Model facts RAN equal across `model FILE`, directory and wheel
  (Safetensors), and `model FILE` against the directory (GGUF, ONNX).
  Gated GGUF and ONNX in a wheel get file-stem names instead of the
  names the file states: different element names for one file, by the
  stated gate.
- N3 Limits RAN: cut GGUF and Safetensors give `Outcome: failed | Reason:
  source-malformed` and `WARNING: ... [model-unreadable]` on `model FILE`,
  the project directory, the library and (Safetensors) the wheel; `--max-model-extract-bytes 1` on the wheel gives
  `refused`/`over-model-extract-size` with `[over-cap/model-extract-size]`,
  run record `1 B`. No route but the sdist (A3) wrote a model without a
  record.
- N4 Run record RAN: the same six `setting` keys in the same order on
  every route A ran; on `model FILE` and the sdist route it says `model_reader:
  all`, `model_extract_size: 536870912 B` where neither applies (under
  Q13).
- N5 `detail` makes no difference on `model FILE` (every model claim is
  `artifact-content`, which `minimal` keeps; stated).
- N6 Every installed dependency of A's inputs carries two `fields/2` statements and two
  `Metadata provenance/2:` lines (author apart from dependency and
  version), on every route A ran. Not documented either way (see C5).
- N7 Hook READ: reads `[tool.pitloom]` and passes the assemble options to
  the same `document.build()` as the CLI; not passed on: `pretty`,
  `describe-relationship`, `update-id-registry` (documented), lock files
  (the stage rule), `--creation-datetime`. Adds bundled libraries (A6).
- N8 Schemas RAN (Draft 2020-12): 236 `fields/2` and 42 `run/1`
  statements valid; 26 `source_outcome` strings match. `conflict/1` and
  `artifact-metadata/2` have no schema (stated).
- N9 SPDX validation RAN through the `spdx3_validate` library with an
  offline model snapshot, sockets blocked: 12 outputs, one or more per
  route, valid.

## Not checked by A

`loom fragment validate` itself (not confirmed offline); the Git URL,
PyPI URL and Hub routes (network); the hook (read, not run);
`--trust-model-files` (GGUF and ONNX inside a wheel never read); the
reader field and model limits; `format = "comment"` or `"annotation"`
alone; ID registries; Windows and Linux (macOS only).
