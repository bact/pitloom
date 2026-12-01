---
Created: 2026-10-23
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# TensorFlow Lite and SavedModel support (TF Lite built; SavedModel a design note)

See also: [model-metadata-extraction.md](model-metadata-extraction.md) (the
planned-format table this splits out of),
[jax-orbax-support.md](jax-orbax-support.md) (the other planned framework
format; Flax msgpack is there),
[model-metadata-readers.md](model-metadata-readers.md) (the stdlib-only
bounded-reader plan a new reader should follow),
[implementation/model-metadata-extraction.md](../implementation/model-metadata-extraction.md)
(the shipped readers), [roadmap-backlog.md](roadmap-backlog.md#backlog-designed-not-scheduled).

Status: TensorFlow Lite is read since 2026-11-30 (decision U4 of
[issue-79-follow-up-decisions.md](../implementation/issue-79-follow-up-decisions.md),
choices B1-B7); SavedModel is recognised as a directory, not read. The
sections after "Built" are the 2026-10-23 notes, kept for their sources;
where they and "Built" disagree, "Built" is the measured state.

## Today (verified against the tree, 2026-11-30)

- `AiModelFormat.TFLITE` is recognised by `TFL3` at byte offset 4
  (`sidecar_only.recognise`) and has no `extensions` (choice B3): a scan
  sniffs a `.tflite` by `CANDIDATE_SUFFIXES`, never by
  `model_file_suffixes()`.
- It is read by `extract/ai_model/tflite.py` over the stdlib reader
  `extract/ai_model/formats/tflite.py` (and `flatbuffers.py`,
  `tflite_tables.py`), memory mapped; no library, no wheel gate.
- `AiModelFormat.TF_SAVEDMODEL` is a recognised directory
  (`directory_formats`); no reader. A `.tflite` inside one stays a file of
  it (`format_roles.DIRECTORY_FILE_FORMATS`, `NON_DEMOTING_FORMATS`).
- A Keras `tf_model.h5` is HDF5, read by the HDF5 reader.

## Built (2026-11-30)

Schema pin: `tensorflow/compiler/mlir/lite/schema/schema.fbs` at TF
`fa4d0f894d1be725150a541f7b5525778f8173e5` (SHA-256 `daaef02b...0129`;
identical to TF v2.21.0 and LiteRT main but for fields added after
v2.21.0), and `metadata_schema.fbs` at tflite-support `5b56ec4d`. The enum
tables are generated from it into `formats/tflite_tables.py`.

The measured facts the reader relies on (measurement of 17 real files and
two LLM prefixes, 2026-11-30, with the `tflite` 2.18.0 bindings and a
stdlib walk agreeing):

1. **Operator codes.** The operator is `max(builtin_code,
   deprecated_builtin_code)` (TF `schema_utils.cc` `GetBuiltinCode`);
   TOCO and MediaPipe files store only `deprecated_builtin_code`. The
   bindings' `OperatorCode.BuiltinCode()` returns `deprecated_builtin_code`
   when under 127: not the stored field (the drift test leaves it out).
2. **No prefix read.** FlatBuffers are built back to front: in a 544 MB
   file the description is at byte 500,967,264. The reader memory-maps
   and checks every offset; over 2 GB the weights follow the FlatBuffer,
   reached by 64-bit `Buffer.offset`/`size` ("only valid if > 1"),
   checked against the file size.
3. **Shared buffers.** A LiteRT LLM shares one buffer among up to 64
   tensors of 65 subgraphs: the parameter count is one per buffer holding
   data, by the shape of its first tensor (7,590,382,247 per tensor,
   3,837,660,391 per buffer for Phi-4-mini). Buffer 0 is the sentinel;
   metadata strings are buffers too, so the count goes from tensors to
   buffers. Sparse tensors count by `shape` (dense).
4. **Converter descriptions.** `MLIR Converted.`, `TOCO Converted.` and a
   copy of the subgraph's name (BlazeFace) are the converter's: no
   description, the text kept as `properties.description` (open question
   2, answered).
5. **Model Metadata exists on real files**: the `TFLITE_METADATA` entry's
   buffer holds a FlatBuffer `M001` (MediaPipe: name, description,
   version, author `MediaPipe`, a free-text licence on one of three). It
   gives the model's name, description, version, originator and licence.
   Its associated files, a ZIP appended after the FlatBuffer, are not read.
6. **Version.** `Model.version` is the schema version (3 in every file),
   recorded as `format_version`, never the model's version; another value
   is refused, as the runtime refuses it (open question 3: `min_runtime_version`
   is a property; no SPDX field).
7. `force_align: 16` is not honoured in small files: reads are unaligned-safe.

Bounds: count caps and a work budget of 32 MiB of bytes looked at
(`formats/_limits.py`, `docs/ai-model-scan-limits-caps.md`); a file whose
subgraph offsets all lead to one large subgraph stops at the budget.
A file that is recognised and does not parse keeps the entry it had before
the reader (B3, `format_roles.FALLBACK_ENTRY_FORMATS`).

Not built: `external_buffers`/`external_buffer_groups` (schema 3d; a tensor
naming one is counted once per external buffer by its shape, the data not
looked at), `CONVERSION_METADATA` (no schema fetched), per-tensor
quantisation (B5).

## TensorFlow Lite (`.tflite`)

### Verified on real files (2026-10-23)

Read with the `tflite` 2.18.0 bindings (Apache-2.0; they need `flatbuffers`
and `numpy`) on two Hub files: `tflite-hub/conformer-lang-id`
`vad_short_model.tflite` (481,664 bytes) and `nyadla-sys/whisper-tiny.en.tflite`
`dtln_quantized.tflite` (372,664 bytes). Neither file is vendored; their
licences were not checked.

- A FlatBuffer: bytes 0-3 are the root table offset, bytes 4-7 the file
  identifier `TFL3`. The identifier is **not at offset 0**, so the existing
  `AiModelFormat.magic` check (a prefix at byte 0) cannot detect it; detection
  needs an offset-aware branch or a format-specific sniffer.
- `Model.version` (the schema version) was `3` in both.
- `Model.description`: `None` in one file, `"MLIR Converted."` in the other.
  That string is the converter's own note, not a description of the model
  (see open question 2).
- `Model.metadata`: a list of (name, buffer index) pairs. One file had a
  single `min_runtime_version` entry; the other had none.
- `Model.signatureDefs`: 0 in one file, 1 in the other.
- Subgraph input tensors carry a name, a shape and a type enum
  (`input0`, `[1, 528]`, `FLOAT32`; `serving_default_input_5:0`, `[1, 1, 257]`).

### Not verified

- **TFLite Model Metadata** (the `TFLITE_METADATA` metadata entry, a second
  FlatBuffer from `tflite-support` with name, description, version, author and
  licence): neither file had one. It is the only place a `.tflite` file is
  documented to state a name, author or licence; check its layout and how
  often it occurs on real files before mapping it.
- A parameter count from the constant tensors' buffers (sum of element counts
  of tensors whose buffer holds data). Not tried; quantised tensors and
  shared buffers need a rule before a count is written
  ([g7-model-producer-parameter-count.md](../implementation/g7-model-producer-parameter-count.md)
  is the rule for the other formats).
- Behaviour on large files (LLM-sized `.tflite` from `litert-community`) and
  on files with external buffers.

### Comparable readers

- Safetensors and GGUF read a header only; NumPy memory-maps the header. A
  FlatBuffer has no header block: tables are reached through offsets, so a
  bounded reader seeks (or memory-maps) and checks every offset and vector
  length against the file size and a cap, as the CRFsuite reader
  (`extract/ai_model/formats/crfsuite.py`) does with its own offsets.
- ONNX, Keras, HDF5 and PT2 write their input and output signature as JSON
  in `ai_informationAboutApplication`; TFLite signature defs and subgraph
  inputs and outputs fit the same field (with the same weakness: a
  signature is not a modality, FG-3 in
  [sbom-format-gaps.md](sbom-format-gaps.md)).
- [model-metadata-readers.md](model-metadata-readers.md) prefers stdlib-only
  readers in `extract/ai_model/formats/` over a library read. The `tflite`
  package is an alternative with two dependencies; which one to use is open
  question 1.

## TensorFlow SavedModel (directory)

Not verified here (TensorFlow was not installed). From the TensorFlow
documentation: a directory holding `saved_model.pb` (a `SavedModel` protocol
buffer with one or more `MetaGraphDef`s and their signature defs),
`variables/` (`variables.index` plus data shards) and optional `assets/` and
`fingerprint.pb`.

- Like an Orbax checkpoint, it is a directory, so it shares the two gaps
  [jax-orbax-support.md](jax-orbax-support.md) records: `detect_ai_model_format()`
  has no directory branch, and the project scan filters single files by
  suffix (`saved_model.pb` would need a name rule, not a suffix rule). One
  directory-target design should serve both.
- Parsing `saved_model.pb` needs a protobuf reader; Pitloom has none outside
  the `onnx` package. A stdlib protobuf wire-format walker bounded like the
  pickle walker is possible but not designed.

## Open questions

1. Reader: answered (U4): a stdlib-only bounded FlatBuffer walker in
   `formats/`; the bindings only as a drift test.
2. Answered (Built, item 4). Is a converter string such as `"MLIR Converted."` a description? It reads
   like a placeholder about the tool, not the model; by the "a placeholder is
   not a claim" rule it should not become `description`, but a rule needs a
   list of known converter strings or a different field.
3. Answered (Built, item 6). `Model.version` is the schema version, not the model's: it must not fill
   `software_packageVersion`. Where does `min_runtime_version` go (no SPDX
   3.0.1 property; a format-gap ledger entry if it is recorded)?
4. Answered: five small real files are vendored, the other cases built
   by `tests/fixtures/tflite_build.py`. Fixtures: a synthetic `.tflite` needs either the TensorFlow converter or a
   FlatBuffer built by hand from the schema; the second keeps the fixture
   generator free of TensorFlow. Not tried.
5. SavedModel: is there demand beyond TFLite and Keras files? Decide after
   the directory-target design for Orbax.
