---
Created: 2026-12-18
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 10: the Core ML reader

See also: [README.md](README.md) (the decision log this page is part of),
[slice-9.md](slice-9.md) (the TensorFlow Lite reader, whose shape this
slice follows), [slice-3.md](slice-3.md) (formats with no reader, which
Core ML `.mlmodel` leaves here), [slice-7.md](slice-7.md) (model variants,
which it joins),
[model-format-mapping-parity.md](../model-format-mapping-parity.md) (its
rows), [sbom-format-gaps-ai-models.md](../../design/sbom-format-gaps-ai-models.md)
(FG-38), and the user pages `docs/ai-model-formats.md`,
`docs/ai-model-formats-fields.md`, `docs/ai-model-scan-limits-caps.md` and
`docs/metadata-provenance-model-claims.md#weights-not-counted`.

Pull request 621 (branch `coreml-reader`) read Core ML on the old
provenance strings. This slice replays it on `main`'s claim model, on
`tflite-model-reader` (slice 9), and fixes what its review found: a
recursive walk, the compressed-weights rule, repeated fields, a blob
stated by two shapes, and a memory test that measured the allocator.

## What was built

- `formats/protobuf_wire.py`: a schema-less, bounded protobuf reader in
  Pitloom's own code (no `protobuf`, no `coremltools`). Varints of at most
  10 bytes; wire types 0, 1, 2 and 5 (groups and 6, 7 are `Malformed`);
  field number 0 or over 2^29 - 1 `Malformed`; every length checked
  against its own region; a `Budget` charged one unit per field and per
  packed element. A message is a tuple of regions, so a singular message
  given more than once is merged without copying (`Parts`, bounded).
- `formats/coreml.py`, `coreml_features.py`, `coreml_tables.py`: the
  `Model` message (version, `Type` oneof, description, features,
  metadata, functions) from the pinned schema's field numbers.
- `formats/coreml_program.py` and `coreml_tensor.py`: the ML Program walk
  for the parameter count, a stack of generator frames (no recursion),
  each message read once.
- `ai_model/coreml.py` (the adapter, `read_coreml`) and
  `ai_model/_coreml_properties.py` (the properties and their claims);
  `ai_model/_mapped_file.py` (the memory map, now shared with
  `tflite.py`).
- `AiModelFormat.COREML` has the suffix `.mlmodel`, admitting a file only
  with the bytes `08 <0x80 12` (`reader._EXTENSION_ADMITS`,
  `unread_formats.has_coreml_prefix`); the recogniser has no Core ML rule
  left. The registry row reads it.
- `format_roles`: Core ML leaves the sets of reading, anchoring,
  serialisation, the probe said aloud and the late batch; it stays in
  `DIRECTORY_FILE_FORMATS` and `NON_DEMOTING_FORMATS`.
- `_model_variants`: Core ML is a variant format, with no conventional
  name.
- `_source_outcomes.record_uncounted` (called by the scanner): a
  `not-measured` count with `format-unsupported` or `weights-undecoded`
  becomes a `partial` outcome with the same `Reason` and `Note`;
  `not_measured_count_claim` takes a reason and a note.
- Thirteen `Limits` fields `max_coreml_*`.
- Tests: five new files, a compact protobuf builder
  (`tests/fixtures/coreml_build.py`, which also writes the one new
  fixture, `coreml/rich.mlmodel`, 357 bytes); the tests that used Core ML
  as their "format with no reader" moved to OpenVINO IR, Flax or
  `rust_model.ot`.

## Mapping

| Fact | Where | Claim |
| - | - | - |
| description, version, author | `description.metadata`: `shortDescription`, `versionString`, `author` | originator, declared, `Location: /description/metadata/<field>` |
| licence | `description.metadata.license` | the legacy form (`Field: /description/metadata/license`), as every reader's today |
| inputs, outputs | `description.input`, `.output`; a multi-function model's default function's when the top level lists none | originator, declared, `/description/input` or `/description/functions/<i>/input` |
| type of model | the `Type` member: `glm*` `linear model`, `supportVector*` `support vector machine`, `treeEnsemble*` `tree ensemble`; every other member none | `code-lookup`, declared, `Location: /<member>` |
| property `model_type` | the `Type` member's name | `code-lookup`, declared, `/<member>` |
| parameter count | an ML Program's `const` tensors | `derived_parameter_count`: `tensor-element-sum`, declared, `Location: /mlProgram/functions` |
| no count | see decision 4 | `not-measured` with its reason and `Note`; none for a weightless type |
| `specification_version`, `is_updatable`, `states`, `training_inputs`, `functions`, `default_function_name`, predicted feature names, `user_defined.<key>` | as named | originator, declared, at the field |
| `type_members`, `undeclared_fields`, `model_type_field` | several or unknown `Type` fields | originator, declared; the first two with no `Location` (several fields) |
| writing tool | `userDefined['com.github.apple.coremltools.version']` | `coremltools`: `format-implied`; its version: originator, declared |
| format version | `specificationVersion` (0 is unset) | kept in `format_info`, no claim (d5) |

## Decisions

1. **Parser**: Pitloom's own wire reader, no dependency. *Alternatives*:
   `protobuf` with generated `Model.proto` classes (a runtime dependency,
   whole-message parsing of a file that can hold a 482 MB neural network
   member); `coremltools` (heavy, macOS-centred, runs no bounded read).
2. **Repeated fields, as protobuf defines them**: a scalar keeps its last
   value, a singular message is the merge of every occurrence (`Parts`,
   at most 256: `max_coreml_message_parts`), a oneof keeps its last member
   (the same member merges), a map's last key wins, and an entry with the
   wrong wire type is dropped as upb drops it. #621's review asked for
   this rule. *Alternative*: refuse a file with a repeated
   singular field (writers never emit one; protobuf accepts it).
3. **The walk is bounded and not recursive**: generator frames on a list,
   each message read once; work (750,000 units, about 3 s of CPU at worst), operations
   (1,000,000), functions and specializations (4096), nesting (16), names
   (4096 bytes), strings (1 MiB each, 16 MiB in all), weights (65,536).
   #621's review asked for a walk with no recursion. *Alternative*: a recursion
   limit (a Python stack frame per level; a crafted file still costs the
   frames).
4. **Which types count, and how** (owner rulings R2b and the compressed
   rule):
   - An ML Program counts each `const` tensor by its stated shape; a blob
     (`fileName`, `offset`) once; immediate values summed. Since then,
     constants that are settings are left out:
     [coreml-count.md](coreml-count.md).
   - A `constexpr_*` operation, or a blob anywhere but a `const` tensor
     `val`, is compressed: `not-measured`, `weights-undecoded`, `Note:
     mlProgram: compressed weights`, outcome `partial`.
   - Any other type that stores weights (neural network, pipeline, tree
     ensemble, GLM, SVM, ...): `not-measured`, `format-unsupported`, the
     member's name in `Note`, outcome `partial`.
   - A weightless type (identity, array feature extractor, feature
     vectorizer, normalizer, non-maximum suppression, sound analysis
     preprocessing) or no type: no claim, no outcome.
   - A walk a bound stopped: `not-measured`, `over-reader-field-limit`,
     one `over-cap` line.
   *Alternative*: #621's `weight-reader-missing` reason and its own
   `INFO:` line (`main` has no such word; the outcome says it).
5. **One blob, two shapes** (a review finding): one element count stated
   under two shapes (a second layout of the same data) counts once; two
   different element counts give no count, `source-malformed`, `Note:
   mlProgram: a weight blob stated with two element counts`, no outcome,
   and one `parameter-count-invalid` warning per file (`FORMAT=coreml
   FILE=<file>: an ML Program weight blob is stated with two element
   counts; parameter count not recorded`); every other field is kept.
   #621's review raised the case. *Ruled 2026-12-21* (was question 2,
   see "Ruled by the owner"). *Alternative not taken*: fail the whole
   read.
6. **The count's basis is `declared`** (ruling d3): the shapes are
   stated, the weight file is never opened.
7. **`.mlmodel` is a read format's suffix** (as slice 9's decision 11 for
   `.tflite`): without it, `loom model FOLDER` named a `model.mlmodel`
   beside `model.safetensors` "of formats with no reader" and did not list
   it. Now that folder is `model-ambiguous`, and a `.mlmodel` without the
   leading bytes says `header is not coreml`. The format has no magic, so
   a Core ML file under another name is not recognised (as #621).
8. **`.mlpackage` and `.mlmodelc` stay model directories with no
   reader**: the bundle is listed by its files, and its `model.mlmodel`
   is a file of it (`DIRECTORY_FILE_FORMATS`), not read. Reading the inner
   file into the directory's package would need the weight file's
   evidence too; left for a later slice. *Alternative*: read
   `Data/com.apple.CoreML/model.mlmodel` as the directory's model: built
   since for `.mlpackage` ([coreml-package.md](coreml-package.md)).
9. **Core ML joins `NETWORK_FORMATS`** with no conventional name: a
   `model.mlmodel` beside `model.safetensors` (same stem) is a variant;
   `float32_model.mlmodel` beside it is not. *Alternative*: leave Core
   ML out (exporters write `.mlpackage` far more often than `.mlmodel`).
10. **Type of model from coined words only**: GLM, SVM and tree
    ensembles have a word; a neural network, an ML Program, a pipeline
    and the rest give none, their member kept as `model_type`. #621 wrote
    its own labels (`neural network classifier`, `pipeline`). *Alternative*:
    coin `neural network` (a word the vocabulary has not ruled on).
11. **No claim for recognition** (d5), and the specification version is
    a property with its own claim plus `format_info`.
12. **Writing tool** `coremltools` is `format-implied`: the key names the
    tool, the file does not state it as a value.
13. **Ungated in wheels, downloads and Git clones**: the reader is
    Pitloom's own and hands the file to no library.
14. **A bound before the ML Program walk refuses the model**
    (`ModelOverCap`: work, message parts); a bound inside a list keeps the
    model (`partial`, `over-reader-field-limit`).
15. **Work counter, not `tracemalloc`**: the adversarial test patches
    `Budget.spend` and asserts the work is linear in the input and at most
    its byte count. #621's memory test measured the allocator's noise.
16. **Fixtures**: one generated file; #621's twelve vendored binaries are
    not copied (the parity sweep reads them from its branch).

17. **A file can carry two `partial` outcomes**: one for a count not
    made (`format-unsupported`, `weights-undecoded`) and one for a field
    cut at a limit (`over-reader-field-limit`). A source outcome holds one
    reason and its `Note` belongs to that reason, so each reason is its
    own record. *Alternative*: one record per file, its reasons merged
    into one `Note` (the outcome shape has no list of reasons; the second
    reason would be lost or hidden in free text).

## The parity sweep

Inputs: #621's twelve fixtures (`glm-classifier`, `jina-embeddings-v2-small-en-ml-program`,
`linear-ml-program`, its palettised and iOS 18 quantised forms,
`nn-classifier`, `pipeline-scaler-glm`, `silero-vad-ml-program`,
`stateful-ml-program`, `tiny`, `tree-regressor`, `updatable-nn`), read
by the old tip (`4a2a9ce4`) and by this branch, through `read_coreml` and
`loom model`.

- **Values: equal** on all twelve for description, version, licence,
  originators, inputs, outputs, every property, format version, writing
  tool and parameter count (8320, 309221 and 32890617 for the three
  counted ML Programs; none for the rest, both sides).
- **Type of model**: `linear model` for `glm-classifier` (old
  `generalised linear classifier`), `tree ensemble` for `tree-regressor`
  (old `tree ensemble regressor`), none for the other ten (old `neural
  network`, `neural network classifier`, `pipeline`).
- **Elements**: the same per file but one more `Annotation` on every
  SBOM (`main`'s `fields/2` statement); `ai_informationAboutApplication`
  keys `input`/`output` (`main`'s singular keys).
- **Provenance**: every entry in the claim form, the keys `main`'s
  (`originator`, `input`, `property.<k>`); locations JSON Pointers
  (`/description/metadata/author`); `format_version` has no entry (d5).
  A count not made: `Basis: not-measured | Reason: format-unsupported |
  Note: <member>` or `weights-undecoded` where the old had `Evidence:
  not_measured | Reason: weight-reader-missing`.
- **stderr**: the old `weight-reader-missing` `INFO:` lines (7 of 12)
  are gone; the source outcome `partial` says it.
- **The content sweep** (base `tflite-model-reader`, head this branch,
  `model-coreml-*`): the two cases lose their `no-reader` outcome; `rich`
  gains count records (W1: 4); no input lost every record. The base has
  no Core ML count to compare (it had no reader), so the sweep proves
  only that nothing was lost.

## Checks

- Full suite (`-n 4`, without the live-network sweep and `tests/scripts/action`):
  40110 passed, 177 skipped.
- Branch coverage of every changed or new module under `src/`: 100%
  (1956 statements, 640 branches).
- Mutation: 23 mutants of the new rules, each killed: the `constexpr_`
  prefix, a blob outside a `const`'s tensor, a blob in a non-tensor
  `const`, two counts for one blob, a blob met again (at the weights
  bound), the `opset`'s block, the last `val`, a binding by name, the
  last blob offset, a blob name of another wire type, the rank rule, the
  last oneof member, the work budget, the weightless types (both legs),
  the compressed reason, the three bytes of the `.mlmodel` admit and the
  admit itself, both legs of `record_uncounted`, and Core ML as a
  variant format.
- Linters as CI runs them (ruff, flake8, pylint with `tests/*/`, mypy,
  pyright, pyrefly, bandit): clean. The three generator `--check`s pass.
- `manual_cli_checks -j 4` for `M/model/*` and `M/enrich/*`: 138 pass,
  2 skipped (network).

## Known minor points

- `[#000]` in the CHANGELOG is a placeholder for the PR number.
- `type_members` and `undeclared_fields` claims have no `Location`: they
  name several fields of the `Type` oneof.
- A varint's tenth byte: the reader refuses one over `0x01` (a value
  past 64 bits); C++ protobuf accepts and truncates it. Stricter, never
  looser.
- The count includes small constants that are not weights (an axis, a
  scalar), as #621 did and as ruled: they are `const` tensors too.
- A file shrunk while it is memory-mapped raises `SIGBUS`, as for every
  reader that maps its file (the shared pattern).
- The shared `derived_parameter_count` warns `tensor dimension None` for
  an unknown dimension and records no `not-measured` claim (pre-existing;
  the sibling readers too): a follow-up.

## Awaiting the owner

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-26 to R-28,
R-34 to R-35 ([formats and readers](open-rulings/formats-and-readers.md)).

1. **No type of model for a neural network or an ML Program**
   (decision 10). Alternative: coin `neural network`.
2. Ruled; see below.
3. **`.mlmodel` as a read suffix** (decision 7), and so no recognition
   of a Core ML file under another name.
4. **Core ML in `NETWORK_FORMATS` with no conventional name** (decision
   9).
5. **`.mlpackage` and `.mlmodelc` still unread** (decision 8).
6. **`writing_tool` as `format-implied`** (decision 12).

## Ruled by the owner (2026-12-21)

- **Was 2** (decision 5): one blob, two element counts. Ruled: a coded
  `WARNING:` (`parameter-count-invalid`, a third line of the existing
  code), no parameter count (never a partial or a guessed one), the
  model kept with every other field. The `not-measured` claim
  (`source-malformed`) stays.
