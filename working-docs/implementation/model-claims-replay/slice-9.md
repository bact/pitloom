---
Created: 2026-12-18
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 9: the TensorFlow Lite reader

See also: [README.md](README.md) (the decision log this page is part of),
[slice-3.md](slice-3.md) (formats with no reader, which TensorFlow Lite
leaves here), [slice-7.md](slice-7.md) (model variants, which it joins),
[model-format-mapping-parity.md](../model-format-mapping-parity.md) (its
row), [sbom-format-gaps-ai-models.md](../../design/sbom-format-gaps-ai-models.md)
(FG-37), and the user pages `docs/ai-model-formats.md`,
`docs/ai-model-formats-fields.md` and `docs/ai-model-scan-limits-caps.md`.

Pull request 620 (branch `tflite-reader`) read TensorFlow Lite on the old
provenance strings. This slice replays it on `main`'s claim model, on
`model-variants` (slice 7). The reader itself, a bounded FlatBuffers walk
in Pitloom's own code, is carried over almost unchanged; what changed is
what it records and how a failure is said.

## What was built

- `formats/flatbuffers.py` (a bounded, non-recursive FlatBuffers reader:
  a work budget, every offset checked against the file, a table opened
  costs 16 units), `formats/tflite.py` (the walk), `formats/tflite_model.py`
  (what it returns) and `formats/tflite_tables.py` (the schema's 210
  built-in operator and 23 tensor type names, pinned to a schema commit),
  from the old branch. Standard library only; the file is memory-mapped
  and no weight byte is read.
- `ai_model/tflite.py` (the adapter, `read_tflite`) and
  `ai_model/_tflite_properties.py` (the properties and their claims), new
  on the claim model.
- The registry row reads it; `AiModelFormat.TFLITE` has the suffix
  `.tflite`, which admits a file only with the identifier `TFL3` at
  offset 4 (`reader._EXTENSION_ADMITS`, `unread_formats.has_tflite_identifier`);
  under any other name the recogniser still finds it by the identifier.
- `format_roles`: TensorFlow Lite leaves the sets of reading, anchoring,
  serialisation, the probe said aloud and the late batch; it stays in
  `DIRECTORY_FILE_FORMATS` and `NON_DEMOTING_FORMATS`.
- `model_target`: a folder target asks `demotes_container` of its read
  files before taking the folder as a model directory, as the scan plan
  does (a SavedModel holding a `.tflite` export stays the SavedModel).
- `_model_variants`: TensorFlow Lite is a variant format, `model.tflite`
  a conventional weight name.
- Ten `Limits` fields `max_tflite_*`.
- Tests: five new files (162 tests), a compact FlatBuffers builder
  (`tests/fixtures/tflite_build.py`, which also writes the one fixture,
  `tflite/tiny.tflite`), and the existing tests that used TensorFlow Lite
  as their "format with no reader" moved to Core ML, OpenVINO IR or
  `rust_model.ot`.

## Mapping

| Fact | Where | Claim |
| - | - | - |
| name, description, version, licence, author | TFLite Model Metadata (`TFLITE_METADATA` buffer, an `M001` FlatBuffer) | originator, declared, `Location: TFLITE_METADATA#/<key>`; the licence in today's legacy form (`Field: TFLITE_METADATA#/license`, wiring step 7) |
| description, when the metadata has none | `Model.description`, unless a converter's note (`MLIR Converted.`, `TOCO Converted.`) or a subgraph's name | originator, declared, `Location: /description` |
| inputs, outputs | the first subgraph | originator, declared, `/subgraphs/0/inputs`, `/subgraphs/0/outputs` |
| parameter count | `subgraphs.tensors, buffers` | `derived_parameter_count`: `tensor-element-sum`, `Basis: declared`; past the weights bound `not-measured`, `over-reader-field-limit` |
| `schema_version`, `min_runtime_version`, `custom_operators`, `metadata_names`, `signature_defs`, `description`, `TFLITE_METADATA.<key>` | as named | originator, declared |
| `subgraph_count`, `tensor_count`, `weight_buffer_count` | counted by the walk | `element-count`, measured |
| `buffer_count` | the length of `buffers` | `stated-count`, declared |
| `operators`, `tensor_types` | codes looked up in the schema's tables | `code-lookup`, declared |
| format version, framework | `Model.version`, the identifier | kept in `format_info`, no claim (mapping d5) |

A list property keeps its first 1,000 entries (`MAX_MODEL_ENTRIES`), its
claim gaining `Change: cut`, and one `over-cap` line names every list cut
(`property.signature_defs.inputs`, ...).

## Decisions

1. **Parser**: the old branch's own bounded walk, no `flatbuffers` or
   `tflite` package. *Alternative*: the `tflite` package (a runtime
   dependency, generated code that trusts offsets).
2. **The count's basis is `declared`**, not `measured` as the brief
   planned: `main` ruled on 2026-12-17 that a count summed from stated
   shapes rests on them (mapping d3), as Safetensors, GGUF, ONNX and PT2
   do. *Alternative*: `measured` for TensorFlow Lite alone.
3. **No claim for recognition** (`format-signature`): `main` gives none
   for the format, its version or its framework (d5).
4. **Count rule**: each buffer that holds data once, by the shape of the
   first tensor that uses it (tied weights count once); buffer 0 and an
   empty buffer are no weight; a sparse tensor by its dense shape; an
   external buffer (`external_buffer`) by its tensor's shape, once per
   index; quantisation is not read. *Alternatives*: per tensor (counts a
   shared buffer twice); the stored bytes over the type's size (wrong for
   packed int4 and sparse data).
5. **Weights bound** (65,536): past it the model is read and only the
   count is `not-measured` (`partial`, `over-reader-field-limit`, one
   `over-cap/reader-field-limit` line). The old reader refused the whole
   model. *Alternative*: refuse, as the old branch.
6. **Every other bound refuses the model** (`ModelOverCap`:
   `refused`, `over-reader-model-limit`): the 32 MiB work budget, 4096
   subgraphs, 1 Mi tensors and buffers, 65,536 operator codes, 4096
   metadata entries and signatures, rank 64, 1 MiB per string (a
   `min_runtime_version` buffer is bounded as a string).
7. **A malformed file** (an offset past the end, a buffer that runs past
   it, a vtable cut short, a declared length beyond the file) is a
   `ValueError`: `failed`, `source-malformed`, the existing
   `metadata-unreadable` line. A schema version other than 3 is
   `format-unsupported`. The old branch had closed `LIMIT_TFLITE_*`
   reasons for some of these. *Alternative*: a reason per defect (new
   vocabulary; none was needed).
8. **No `weights-undecoded` case**: no TensorFlow Lite file reaches one
   (shapes are always stated). Recorded, not built.
9. **Operators and signatures are properties** (artifact-metadata), with
   FG-37 for the runtime requirement SPDX cannot hold. *Alternative*:
   leave them out (a fact not recorded is lost).
10. **The operator code** is the greater of `deprecated_builtin_code` and
    `builtin_code` (the schema's rule for files before and after 3a).
11. **`.tflite` is a read format's suffix** (new against the old branch,
    which left it in the recogniser's candidate suffixes): without it a
    folder target counted a `model.tflite` as a format with no reader
    and named it "not listed". Its admit needs the identifier, so a
    `.tflite` without one says `header is not tflite`, as any read
    format's suffix does.
12. **Variants**: TensorFlow Lite joins `NETWORK_FORMATS`, and
    `model.tflite` (Optimum's TFLite export) the conventional names.
13. **Ungated in wheels, downloads and Git clones** (`_READ_UNGATED` in
    the format-roles test): the reader hands the file to no library.
14. **Role sets** as the old branch's B8 and B9: a `.tflite` in a model
    directory is a file of it and does not demote it, in a scan and,
    now, in a folder target.
15. **Not ported**: the old `SINGLE_MODEL_SERIALISATION_FORMATS` and
    `FALLBACK_ENTRY_FORMATS`. `main`'s rule applies: `loom model FOLDER`
    with `model.safetensors` and `model.tflite` is `model-ambiguous`
    (two read files), and a project scan relates them by `hasVariant`.
16. **Fixtures**: one generated file (`tflite/tiny.tflite`, 1,366
    bytes, rebuilt by `tests/fixtures/tflite_build.py --fixture`); the
    old branch's five vendored binaries are not copied (used for the
    parity sweep only).
17. **Lists of tensors read to one past the cap**: the main subgraph's
    inputs and outputs are built to their first 1,001 entries (`LISTED`,
    `MAX_MODEL_ENTRIES` + 1); only the main subgraph's are built at all.
    The signatures are read to 1,001 too, and their input and output
    names to 1,001 of them all together: one total, not one per list,
    since one signature table (and one name vector) can be reached from
    any number of offsets. The shared cut (`cap_and_warn`, and
    `_Lists.first` with one total of 1,000 names for the signature
    properties) then sees the list was longer and says so as for every
    format. A review found a 2.3 MB file listing one tensor 290,000 times
    in each list read for 4.4 s at some 300 MB, and a 4.7 KB file of
    aliased signatures (each of 2 x 1,001 aliased names) giving a 28.7 MB
    SBOM in 11.6 s. Re-measured on 2026-12-21 (adapter, in process): a
    3.5 MB file of one tensor listed 290,000 times in each list, also a
    signature's, reads in 0.03 s; a 4.7 KB file of 110 aliased signatures
    in 0.02 s (1.2 s and an 886 KB property before the total), and a
    20 KB one of 4,096 in 0.06 s (refused at the 32 MiB work cap after
    4.1 s before), the SBOM 21 KB and 83 KB. The warning names the cut
    lists, not their lengths, as it does for every format (the shared
    outcome text). Alternative: build every entry and cut after (the old
    shape); a total per signature (still 4,096 x 2,002 names).

## The parity sweep

Inputs: the old branch's five real fixtures (`hello_world_float`,
`micro_speech_quantized`, `multi_signatures`, `sparse_tensor`,
`test_model`), its 32-byte `tiny.tflite`, and the four built models
(`rich`, `shared_buffers`, `offset_buffer`, `with_metadata`), read by the
old tip (`c8545346`) and by this branch.

- **Values: no difference** on any of the ten: name, description,
  version, licence, originators, parameter count (321, 16656, 2, 16, 1,
  7844, 10, 8, 8), inputs, outputs, format version and every property
  are equal. The 32-byte file fails alike (`vtable of the table at 28 has
  size 0`).
- **Provenance**: every entry is in the claim form; the keys follow
  `main` (`inputs`/`outputs`/`originators` become `input`/`output`/
  `originator`, `properties.<k>` becomes `property.<k>`); `format_version`
  and `framework` have no entry (d5). A malformed file (cut, a buffer past
  the end) gives no `parameter_count` entry and a `failed` /
  `source-malformed` outcome where the old gave `Evidence: not_measured |
  Reason: model-unreadable`.
- **Weights over the bound**: old refused the model (`metadata not
  read`); new keeps every field, count `not-measured`, outcome `partial`.
- **The content sweep** (base `model-variants`, head this branch, every
  case): `model-tflite-tiny.tflite` loses its `no-reader` outcome and
  gains its count records (W1: 4 added); its element id changes with its
  name (`Keyword spotter`), so 8 digest records show as lost and added.
  No other change. The sweep's `model-openvino-openvino_model.bin` runs
  exit 1 on base and head alike (a case of the corpus, not this slice).

## Known minor points

- A file truncated by another process while it is memory-mapped can raise
  `SIGBUS` on POSIX; the GGUF reader maps the same way
  (`_gguf_bounds.py`, `load_gguf_header`), so this is not new.
- `[#000]` in the CHANGELOG is a placeholder; the coordinator fills it with
  the PR number.

## Checks

- Tests: the full suite (`-n 4`); failures are the known ones only
  (`tests/scripts/action`, needing `rm`; the Hub live tests, rate-limited
  here). 100% branch coverage of `tflite.py`, `_tflite_properties.py`,
  `formats/tflite.py`, `formats/_tflite_reader.py`, `formats/flatbuffers.py`,
  `formats/tflite_model.py`, `formats/_limits.py`, `format_roles.py`,
  `_model_variants.py`.
- Mutation: each rule's mutant killed (the operator rule, buffer 0, a
  shared buffer once, an external index 0, the weights bound at and over,
  no shape read past it, the converter and subgraph-name descriptions,
  the metadata description's precedence, the unmeasured count, the
  omitted `weight_buffer_count`, the variant format and name, the
  `.tflite` admit, the folder target's container rule, the list bound
  in the reader and in signatures, the main subgraph only, `LISTED`).
- Linters as CI runs them; the three generators' `--check`.

## Awaiting the owner

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-15 to R-18
([formats and readers](open-rulings/formats-and-readers.md)); R-84 ([output
shape](open-rulings/output-shape.md)).

1. **Weights bound** (decision 5): count `not-measured`, model kept.
   Alternative: refuse the model, as the old branch.
2. **Malformed files** (decision 7): `source-malformed`. Alternative:
   closed reasons per defect (`buffer-beyond-file`, ...).
3. **`.tflite` as a read suffix** (decision 11). Alternative: keep it a
   candidate suffix of the recogniser and teach the folder target
   `format_roles` instead.
4. **A folder of several serialisations** (decision 15): ambiguous, as
   for any two read files. Alternative: the old branch's single-model
   rule for a folder whose files are one model's serialisations.
5. **Operators and signatures as properties** (decision 9, FG-37).
   Alternative: leave them out until SPDX has a property.
