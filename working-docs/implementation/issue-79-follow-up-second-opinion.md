---
Created: 2026-11-30
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Issue #79 follow-ups: second opinion on the plan

See also: [issue-79-follow-up-decisions.md](issue-79-follow-up-decisions.md)
(what was decided, and what was done about each point below).

An independent review of the follow-up plan, asked for by the owner before
the work started (2026-11-30). The reviewer read the plan and the code at
`d9aa616`, read-only. Its text is kept as written. The labels (A1 to C) are
the plan's.

**A1. Missing kit fails even with no model**
- **Verdict:** Agree with a change.
- **Reason:** Failing whatever the models is the predictable reading. But the raise sits in `_kit_enricher` (`enrich/__init__.py:51-52`), which runs after extraction and any `--allow-build` build (`assemble/_generators.py:463`). Reports already fail fast before the scan (`_generators.py:386-391`, `_model_generator.py:250-251`). The embed batch catches `(ValueError, OSError)` per wheel and continues (`cli/commands/_embed_wheel_batch.py:271`), so N wheels give N identical ERROR lines and the plan's "one ERROR line" test fails for two wheels. Inert surfaces drop the option before any runner exists (`_model_generator.py:221-233`), so `loom model <hf-id> --provenance-scan` with no kit still exits 0.
- **Change:** Make the early check mandatory, not "where that is a small move". Create the runner beside `load_reports` and pass it down as `reports=` is; create it once per embed batch. Record and test "inert surface with no kit: `no-effect` warning, exit 0".

**A2. `OSError` at start classed as "not available"**
- **Verdict:** Agree with a change.
- **Reason:** `except OSError` at `_runner.py:380` wraps all of `capture()`, including pipe reads and kills after the start (`core/bounded_run.py:344-371`), so a failure mid-run would be reported as "not available". A named command is checked with `isfile` only (`_kit_executable.py:101`), so a non-executable file is found only at the first run. A later run can fail to start (kit removed, fork `EAGAIN`). Raising then is right: nothing is written, so there is no half-enriched SBOM, though earlier wheels of a batch are already embedded.
- **Change:** Tell a start failure from a later one, with only the start fatal. Add an `os.access(X_OK)` check for a named command. Give the fatal case its own all-ERROR variant, since `provenance-scan-unusable` is `effect="thinner"` with advice about a missing report. Document the batch case.

**A3. `==1.2.*`**
- **Verdict:** Agree with a change.
- **Reason:** `==1.2.0` would warn on every patch; anything wider is unmeasured. Three traps:
  - `SpecifierSet.contains` rejects pre-releases unless `prereleases=True`.
  - `_VERSION_RE` (`_kit_version.py:53`) accepts strings that are not PEP 440, so catch `InvalidVersion` and treat it as unknown.
  - A runner per wheel means a warning per wheel.
- **Change:** Use a new code, not a variant of `provenance-scan-unusable`, whose advice would make a skill report a failed scan. Give it two lines and effect `weaker`. No entry in `CONDITIONS` fits honestly (`_types.py:42-70`); add one and flag it for the owner. Wording: "provenancekit 1.3.0 is not a version Pitloom was tested with (==1.2.*); its report is read as that shape" and "version could not be read; tested with ==1.2.*; support unconfirmed". Advice: findings are still recorded; a later `provenance-report-malformed` likely has this cause; do not install or downgrade for the user.

**A4. Paths that still warn and continue**
- **Verdict:** Disagree that the plan is complete.
- **Reason and change:**
  1. `reports_for` returns `[]` when `executable is None` (`_runner.py:299`). Make `executable` a plain `str` and delete the branch.
  2. Windows resolving the kit from the current directory counts as missing (`_kit_executable.py:108`). It must raise too.
  3. `KIT_PATH_REFUSED_LINE` is a WARNING ending "no provenance scan run" (`_provenance_scan.py:112-116`). Re-level and reword it.
  4. A launcher that starts and exits 126/127 because its interpreter is gone stays "exited N". Record that as "ran and failed", deliberately.
  5. The manual matrix expects "any" on every cell (`_matrix_plan.py:291`) and depends on the machine's `PATH`. Pin `PATH`.
  6. The plan names one skill file. `skills/sbom-generate/references/cli-flags.md`, `sbom-generate/SKILL.md:232` and both `messages-provenance-kit.md` also carry this.

**B1. Parameter count**
- **Verdict:** Agree with a change for TF Lite; agree on `not_measured` for Core ML, but not on the reason.
- **Reason:** "Tensors whose buffer holds data" counts a shared buffer once per tensor, while the parity rule counts what is stored. The design doc already says shared buffers need a rule (`tensorflow-lite-savedmodel-support.md:75-77`). No code in `REASON_CODES` fits Core ML (`evidence.py:85-95`): `reader-missing` would be false once a reader exists.
- **Change:** For TF Lite:
  - count each data-holding buffer once, by the lowest-index tensor's `shape`;
  - never use `shape_signature`, and treat `[]` as 1;
  - exclude buffer 0 by index;
  - "holds data" is a non-empty `data`, or `offset`/`size` set (take the exact rule from `schema.fbs`; I did not check it);
  - bounds-check those 64-bit offsets against the file size;
  - cover all subgraphs and sum through `tensor_element_sum`;
  - sparse tensors count dense, as ONNX does; say so.

  For Core ML: add a reason such as `weights-not-read`, with its drift test.

**B2. Inner `model.mlmodel`**
- **Verdict:** Agree with a change. This is the largest defect in the plan.
- **Reason:** Removing COREML from `SIDECAR_ONLY_FORMATS` does not keep today's shape. `_files` skips the inner file only because `_is_read` is false (`_model_scan_plan.py:106-108, 151-153`). After step 4 it becomes a read candidate and a second package. The same set also drives:
  - container demotion: a SavedModel holding a `.tflite` stops being a model directory (`:127`);
  - grouping (`_model_grouping.py:217, 236`);
  - the gate bypass (`scanner.py:255`);
  - `_model_named.py:347`;
  - batch order.
- **Change:** First land a refactor with no behaviour change that splits the set into per-purpose predicates. Then make each ruling explicitly. Taking the directory's facts from the inner file is a later PR.

**B3. Recognition unchanged; failed parse is `model-unreadable`**
- **Verdict:** Agree with a change.
- **Reason:** `tiny.tflite` is 32 bytes whose root table points at a zero-size vtable, so it becomes unreadable. Fourteen test files use it as the unread exemplar. Flax and `rust_model.ot` are exact names, so "two unread files of one format in a folder" keeps only OpenVINO pairs. A failed read falls to `_stub` (`scanner.py:149, 295`), which is thinner than today's entry: no sidecar fill, no `not_measured` facts.
- **Change:**
  - Keep the 32-byte file as the unreadable case and add a valid fixture.
  - List every rulings test that loses its exemplar. Tests must be re-pointed, not relaxed.
  - On parse failure, emit at least HEAD's entry.
  - Keep `extensions` empty in this PR. Adding them widens `model_file_suffixes()` on every scan surface, and TF Lite's magic at offset 4 does not fit `magic` anyway.

**B4. Not joining `VARIANT_FORMATS`**
- **Verdict:** Disagree.
- **Reason:** Today a `model.tflite` beside `model.safetensors` and a model `config.json` is grouped under the primary as an unread file. Once read and not a variant, it becomes its own package. That breaks the one-model ruling (`model-sidecar-only-tier.md:20-26`). Both formats store weights and graph, the stated criterion (`_model_variants.py:28-29`).
- **Change:** Add both. The sweep must show the differently named case (`mobilebert.tflite`).

**B5. `quantization` absent**
- **Verdict:** Agree with a change.
- **Change:** TF Lite stores per-tensor quantisation. List it under "stored, not read" in the parity doc so it is not silent.

**B6. Reader design**
- **Verdict:** Agree with changes.
- **Top risks:**
  1. FlatBuffers aliasing is quadratic: n subgraph offsets pointing at one table with m tensors costs nxm work for 4(n+m) bytes. Count caps do not stop that. Use a total work budget, as `max_gguf_parsed` does.
  2. A `Model.proto` written from memory. "If the network refuses, build from the schema text" has no schema text to build from. Stop the item instead.
  3. Protobuf presence: a zero-length oneof member (`int64Type {}`) is present, so "0 and empty are absent" holds for scalars only. Repeated singular fields merge, last wins. Refuse groups, wire types 6-7, field 0 and varints over 10 bytes.
  4. Memory: read through a seekable handle or mmap, never `read()`. An empty-file mmap raises `ValueError`. Close the map before `materialize()` exits (Windows).
  5. Ceilings (McCabe 14, branches 12, statements 50) force table-driven dispatch.
- **Tests must prove:**
  - only `FormatError` escapes (no `struct.error`, `IndexError`, `UnicodeDecodeError`, `RecursionError`);
  - the work bound holds on the aliasing file;
  - 64-bit offsets are refused when past the end of the file.
- **Fixtures:** Hand-built fixtures alone are self-consistent, not correct. Vendor one small real file per format. Add `importorskip` drift guards against the `tflite` bindings and `coremltools`. Pin the schema commit in each module.

**B7. Id renumbering**
- **Verdict:** Acceptable.
- **Change:** The sweep must show four things:
  - documents without these formats are byte-identical;
  - documents with them keep the same entity set, with only renumbering and new facts (this catches B2 and B4);
  - a registry written at HEAD still hits;
  - every input whose parse failed is listed.

**C. Coverage from `main`**
- **Verdict:** Agree.
- **Reason:** `git diff main...HEAD` is empty for the six source files I checked and for their tests. I did not check `_loom_dataset.py`.
- **Change:** "An unreachable guard is removed" is a source change. Report it; do not remove it unattended.

**Overall**

Order:
1. C.
2. A.
3. B0: the predicate refactor and the measurement doc with real files.
4. B1: TF Lite.
5. B2: Core ML.

B is too large for one PR. A and B both regenerate the catalogue, skill references and CHANGELOG, so run them in sequence and regenerate instead of merging by hand. Point each PR at the #589 branch. Missing from the plan: the HEAD-parity fallback entry, the `platform` mark on process and mmap tests, and the Action docs.

**Top three risks**
1. Removing two members from `SIDECAR_ONLY_FORMATS` silently reverses rulings, and an agent edits the rulings tests until they pass.
2. Parsers and fixtures both come from one remembered schema: green tests, wrong on real files.
3. A's behaviour depends on the machine's `PATH`: an agent fixes red tests by loosening them, or mixes ERROR and WARNING under one code that the skills key on.
