---
Created: 2026-11-30
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Core ML `.mlmodel` reader

See also: [issue-79-follow-up-decisions.md](../implementation/issue-79-follow-up-decisions.md)
(U4, B0-B7), [model-metadata-readers.md](model-metadata-readers.md) (the
stdlib readers; step 5, ONNX, reuses the wire reader),
[model-sidecar-only-tier-format-roles.md](model-sidecar-only-tier-format-roles.md)
(the sets the registration changes),
[model-format-mapping-parity.md](../implementation/model-format-mapping-parity.md),
[evidence-levels.md](evidence-levels.md).

Status: the parser, its adapter and their tests are built (branch
`coreml-reader`, 2026-11-30); the reader is **not registered**. A `.mlmodel`
is still "recognised, not read" until the registration step below, which
comes after the TensorFlow Lite branch (it brings the shared "recognised
but unreadable keeps its old entry" mechanism, choice B3). Moves to
`implementation/` when registered.

## Schema pin

apple/coremltools tag `9.0`, commit `428d4b2658dfc44194f27f4f36870751be402ff7`,
`mlmodel/format/`: `Model.proto` (SHA-256 `c731d020...`),
`FeatureTypes.proto` (`01f12c12...`), `MIL.proto` (`eba3c581...`); the
four files a header reader needs are byte-identical on coremltools `main`
(a207b1a). The field-number tables (`formats/coreml_tables.py`) were
generated from the `.proto` text, checked equal to the coremltools 9.0
descriptors for every message used, and a test
(`formats/test_coreml_bindings.py`) compares them with the descriptors
again wherever coremltools is installed.

## Modules

| Module | What |
| :-- | :-- |
| `formats/protobuf_wire.py` | Generic bounded wire reader: fields of a region with payload spans unread, varints (10 bytes, 64 bits), wire types 0/1/2/5 only, field numbers 1 to 2^29-1, every length checked against its message, string (UTF-8, capped), packed varints, map entries, two's complement, zig-zag, a work `Budget`, a `WireSource` over a buffer or a file object read through a 64 KiB window. No schema: reusable for ONNX. |
| `formats/coreml_tables.py` | The field numbers and enum values read, the schema commit. |
| `formats/coreml_features.py` | `FeatureDescription` and `FeatureType`; the read's state (`Reader`: budget, string caps, the bounds reached). |
| `formats/coreml.py` | `read_coreml(source, limits) -> CoremlModel`: `Model`, `ModelDescription`, `Metadata`, multi-function descriptions. |
| `formats/coreml_program.py` | The ML Program walk for the parameter count. |
| `extract/ai_model/coreml.py` | The adapter `read_coreml(path) -> AiModelMetadata` (memory map, closed before return). |
| `extract/ai_model/_coreml_fields.py` | The mapping tables: type labels, feature specs, properties, the `coremltools` version rule. |

Only `FormatError` subclasses leave the parser (`Malformed`,
`LimitExceeded`); the adapter turns `Malformed` into `ValueError("not a
readable Core ML model: <reason>")` (as CRFsuite's), `LimitExceeded` of the
work budget into `ModelOverCap(Cap(4000000, "unit", "Core-ML-read"))`, and
an `OSError` into `ValueError("Failed to read Core ML file '<path>': ...")`.
No `ModelLimitExceeded` reason of the closed table was needed: protobuf has
no count that declares more than a file holds; every length is checked
against its message (`Malformed`).

## Field mapping as built

| `AiModelMetadata` | From | Rule |
| :-- | :-- | :-- |
| `format_info.model_format` | -- | `coreml` |
| `format_info.format_version` | `specificationVersion` (int32) | stored fact; absent when 0 (proto3) or negative |
| `format_info.writing_tool`, `writing_tool_version` | `userDefined` `com.github.apple.coremltools.version` | `coremltools` and the stripped value, the rule `compiled_metadata_facts` applies to a `.mlmodelc` (`coremltools_version()`; a drift test holds them equal). `.source` (`torch==2.7.0`, the converted-from framework) stays a property |
| `name` | -- | none: the format has no name field (the file-name fallback happens elsewhere) |
| `description` | `metadata.shortDescription` | stripped, blank absent |
| `version` | `metadata.versionString` | same |
| `license` | `metadata.license` | free text, set as read (no `warn_unless_expression`, as for ModelSpec's free-text key) |
| `originators` | `metadata.author` | `originator_names()`, one name (no list syntax in the format) |
| `type_of_model` | the `Type` member | a fixed table (`MODEL_TYPE_LABELS`), `Method: coreml_model_type`; an ML Program is `neural network` (as ONNX's graph); no label for `customModel`, `linkedModel`, `serializedModel` or a member the schema does not know |
| `inputs`, `outputs` | `description.input`/`output`, else the default function's (spec 9+) | `name`, `description` (`shortDescription`), `feature_type` (the member name, or `feature_type_field` by number), then what the member states: a multi-array's or a state's `dtype` (NumPy names, as ONNX: `float32`, `float64`, `float16`, `int32`, `int8`) and `shape` as stored (0 marks a flexible dimension in kraken), a scalar's `dtype` (`int64`, `float64`, `string`), an image's `width`, `height`, `color_space` (enum name), a dictionary's `key_dtype`, a sequence's `element_dtype`, `optional`. An image or a dictionary is not forced into a tensor |
| `parameter_count` | ML Program only | see below; every other type `not_measured`, reason `weight-reader-missing`, one `INFO:` line |
| `quantization` | -- | absent |
| `properties`, `raw_metadata` | `source_metadata()` | `specification_version` (typed integer), `model_type` (member name) or `model_type_field` (an unknown member's number), `type_members` (JSON list, only when the file sets several), `is_updatable` (`true`, when set), `predicted_feature_name`, `predicted_probabilities_name`, `functions` (JSON list), `default_function_name`, and `user_defined.<key>` for each entry, sorted by key |
| provenance | `provenance_source`/`provenance_segment` only | `Field:` is the message path (`description.metadata.author`, `Type`, `description.functions.input`, `description.metadata.userDefined.<key>`); no `format` entry (a parsed file is not "declared by name") |

## Parameter count

For an ML Program (`mlProgram`, 502) only: the element count of each
`const` operation's `val` tensor, from its `TensorType.dimensions`, summed
by `derived_parameter_count()` (`Method: tensor_element_sum`, field
`mlProgram const operations (val: blobFileValue, immediateValue)`).

- Walk: `Program.functions` -> each function's active block (the
  specialization `Function.opset` names; every one when `opset` names
  none) -> `Block.operations` -> `Operation.attributes["val"]`, and the
  blocks nested in operations (control flow), with an explicit stack.
- A `blobFileValue` is counted once per `(fileName, offset)` (shared weights
  of a multi-function model); an `immediateValue` tensor as stored. Both
  are stored tensors, counted as ONNX counts every initializer, never
  dtype-filtered: jina is 32,890,368 (68 blobs, REPORT's figure) + 249 (101
  immediates: axes, epsilons, flags) = 32,890,617; silero 309,120 + 101 =
  309,221. The weight file is never opened.
- A value that is no tensor (list, tuple, dictionary, state), holds no
  value, or has no type is not counted. An `unknown` dimension, or a
  `rank` that differs from the dimensions listed, gives `None` in the shape,
  which `tensor_element_sum` rejects with its one `parameter-count-invalid`
  warning: no count.
- A bound reached in the walk (work, operations, nesting, shape rank, a
  string) stops it: no count, `not_measured` reason `over-cap`, and one
  `over-cap` warning naming the cap (honest: a read cap stopped it).
- Not counted: inline `Argument.Binding.value` constants in an operation's
  `inputs` (coremltools emits constants as `const` operations), and
  `Program`/`Function`/`Block` attributes.

Every other type gets no count: a neural network's weights are nested
`WeightParams` in each layer (two levels deep for LSTMs; `rawValue` and
`int8RawValue` need the quantisation parameters), a pipeline's are in its
nested models, a Create ML model's (`audioFeaturePrint`,
`visionFeaturePrint`) in the operating system. Reading them needs the whole
type member (482 MB of distilgpt2's 482 MB), which the reader passes over by
one seek.

## Bounds

| `Limits` field | Default | Why | Reached |
| :-- | --: | :-- | :-- |
| `max_coreml_features` | 4,096 | real models have a few; the scanner keeps 1,000 anyway | the rest of the list unread; `over-cap` "Core-ML-feature" |
| `max_coreml_user_defined` | 4,096 | real models have up to about ten | the rest unread; "Core-ML-userDefined" |
| `max_coreml_string_bytes` | 1 MiB | kraken's `codec` is 4,377 characters | that string unread; "Core-ML-string" (in the walk: no count) |
| `max_coreml_total_string_bytes` | 16 MiB | all strings decoded in one file | later strings unread; "Core-ML-strings" |
| `max_coreml_shape_rank` | 64 | Core ML ranks reach 5 | that shape unread (`None`); "Core-ML-shape" (in the walk: no count) |
| `max_coreml_operations` | 1,000,000 | operations an ML Program walk visits | no count; "ML-Program-operation" |
| `max_coreml_nesting` | 16 | block levels (control flow) | no count; "ML-Program-nesting" |
| `max_coreml_work` | 4,000,000 | one unit per field or packed element, about 2 us each: jina (48,702 bytes) costs 4,132, so the default covers a `model.mlmodel` of some 45 MB, in about 8 s at worst | in the walk: no count; before it: the file refused (`ModelOverCap`) |

The walk cannot amplify: protobuf is a tree, every region is entered at
most once, so the work is linear in the bytes, and a skipped payload costs
a seek. Nesting is bounded without recursion.

## Measured facts relied on (readers-measure REPORT, matrix.md)

- Map order is not stable (surprise 12): `userDefined` is sorted by key.
- An ML Program's count needs no `weight.bin` (surprise 13).
- Multi-function models put their I/O in `FunctionDescription` (15; no
  real file seen: tested on hand-encoded files).
- Recognition (16): the reader reads `specificationVersion` 0 (field 1
  omitted), a two-byte version (200) and a file without a description,
  although today's recognition rejects all three and never routes them here.
- Proto3 presence (2.5): a zero-length member (`identity {}`,
  `Int64FeatureType {}`) is present; a scalar 0 or `""` is absent.
- A Create ML pipeline is not countable from the file (14).

## Deliberately not read

Neural-network, pipeline and classical-model weights; an `.mlpackage`'s
weight files and `Manifest.json`; compiled `.mlmodelc` models (their
directory entry stays); `state` and `trainingInput` features; shape and
size flexibility (`enumeratedShapes`, `shapeRange`, image size ranges) and
optional default values; a pipeline's nested models; the Hugging Face
exporters' `userDefined` keys as fields (`co.huggingface.exporters.name`,
`.architecture`): kept as properties only.

## Decisions not covered by the decision log

| Id | Decision | Alternative |
| :-- | :-- | :-- |
| C-1 | The new reason (and its message) is `weight-reader-missing`, condition `missing`, an `INFO` line once per model on the "Model formats not read" page: the catalogue names a family `[subject-]condition` from a closed condition list, which has no `not-read` | `weights-not-read` (second opinion's suggestion), which breaks the naming rule |
| C-2 | An ML Program counts immediate constants too (never dtype-filtered); jina's count is 32,890,617, not REPORT's blob-only 32,890,368 | blob constants only |
| C-3 | A walk stopped by a bound is `not_measured`, reason `over-cap` (no second new reason) | a reason of its own |
| C-4 | `type_of_model` labels: `mlProgram` is `neural network`; `customModel`, `linkedModel`, `serializedModel` have none | the member name as the type |
| C-5 | `com.github.apple.coremltools.source` is not `format_info.framework` (it is `hand-built` in our fixtures, a converter's input in real ones) | map it |
| C-6 | The function's active block is the one `opset` names; all when it names none | always all |
| C-7 | The fixtures wait in `tests/fixtures/aimodels/details/coreml-reader-files/`: in `coreml/` the provenance golden test lists every recognised fixture and would fail until regenerated, which is the registration step's | regenerate the golden now |
| C-8 | Not wheel-gated (stdlib, bounded, as CRFsuite) | gate it |

## Registration (the next step), file by file

After the TensorFlow Lite branch is merged in:

1. `src/pitloom/extract/ai_model/reader.py`: `REGISTRY` row of
   `AiModelFormat.COREML` becomes `read_coreml` (from
   `pitloom.extract.ai_model.coreml`), wrapped by the TF Lite branch's
   "recognised but unreadable keeps its old entry" mechanism (B3); no
   `_EXTENSION_ADMITS` entry and no `extensions` (B3).
2. `src/pitloom/extract/ai_model/format_roles.py`: take `COREML` out of
   `UNREAD_FORMATS` (it has a reader), `NON_ANCHOR_FORMATS` and
   `SERIALISATION_FORMATS` (B4: a variant, listed under a primary by
   `_model_variants`, not as an unread serialisation), and
   `LATE_BATCH_FORMATS` (B7: built with the read models; ids renumber);
   keep it in `DIRECTORY_FILE_FORMATS` (B2: the `model.mlmodel` inside an
   `.mlpackage`/`.mlmodelc` stays a file of that directory),
   `NON_DEMOTING_FORMATS` (no choice changes ruling 2 for Core ML) and
   `PROBED_ALOUD_FORMATS` (ruling 1b: it was not read before the tier).
   The directory formats stay unread in every set. Update
   `tests/extract/ai_model/test_format_roles.py` (its rows per format) and
   the table of `model-sidecar-only-tier-format-roles.md`.
3. `src/pitloom/extract/_model_variants.py`: add `AiModelFormat.COREML` to
   `VARIANT_FORMATS` (B4); the sweep must show `mobilebert.mlmodel` beside a
   `model.safetensors` and a config becomes a variant.
4. `src/pitloom/extract/directory_formats.py`: make
   `compiled_metadata_facts` take its version through
   `_coreml_fields.coremltools_version` and `COREMLTOOLS_VERSION_KEY`
   (today a copy of the rule; the drift test in
   `tests/extract/ai_model/test_coreml.py` holds them equal until then).
5. Fixtures: `git mv tests/fixtures/aimodels/details/coreml-reader-files/*
   tests/fixtures/aimodels/coreml/`, point `COREML_FIXTURES` in
   `tests/extract/ai_model/formats/protobuf_builders.py` at `coreml/`, add
   the six files to `tests/fixtures/aimodels/README.md` (summary table,
   with a "Core ML reader" link to `details/coreml-reader.md`, whose first
   paragraph then loses the "until registered" text) and to
   `tests/fixtures/README.md`. `coreml/tiny.mlmodel` (`08 04 12 00`) parses
   once read (specification 4, an empty description, no `Type`): every test
   using it as the unread exemplar must be re-pointed, not relaxed:
   `tests/_model_fixtures.py` (`UNREAD_FIXTURES`),
   `tests/extract/ai_model/test_sidecar_only.py`,
   `tests/extract/scanner/test_scanner_sidecar_only.py`,
   `tests/extract/test_sidecar_only_surfaces.py`,
   `tests/extract/model_grouping/` (`_grouping_fixtures.py`,
   `test_model_grouping.py`), `tests/extract/model_directory/`
   (`test_model_directory_surfaces.py`, `test_directory_formats.py`),
   `tests/extract/remote/test_git_fetch_models.py`,
   `tests/extract/test_model_target.py`,
   `tests/assemble/test_source_metadata_annotation.py` (its `coreml`
   folder cases gain raw metadata), and
   `tests/fixtures/aimodels/details/sidecar-only.md`. Then regenerate
   `tests/fixtures/aimodels/provenance-golden.json`
   (`python tests/extract/ai_model/test_provenance_golden.py`; its
   `_SKIPPED_NAMES` already skips `generate_fixtures.py`). The sdist exclude
   `tests/fixtures/aimodels/coreml/*.mlmodel` covers the moved files;
   `generate_fixtures.py` ships as CRFsuite's does. While staged, the files
   in `details/coreml-reader-files/` are **not** excluded from the sdist
   (about 72 KB).
6. Docs: `docs/ai-model-formats.md` (recognition table: the `format`
   provenance of a read file; "Not read" prose at lines ~399-401),
   `docs/ai-model-formats-fields.md` ("What each format holds" row,
   "Filled by" cells), `docs/metadata-provenance.md` (the
   `tensor_element_sum` row: add "Core ML ML Program `const` tensors"),
   the parity document row below, the `reader-missing` summary (drop
   "Core ML" `.mlmodel`; keep the directories) in
   `src/pitloom/messages/_model_stub.py`, then
   `python scripts/generate_message_reference.py --write`;
   `skills/sbom-generate/SKILL.md` description (the list of local model
   files: add Core ML) and the skills' references that quote the Core ML
   `reader-missing` case; `CHANGELOG.md` (one entry, the PR link); the
   roadmap bullet.
7. Checks: the before/after sweep of B0 and B7 (documents without Core ML
   byte-identical; with it the same entity set plus facts), the manual CLI
   checks' model set, `pytest -m platform` on Windows and macOS.

### The parity document row (to add to "The record, per format")

| Format | Versions the code knows | Stored in the file | Not stored (do not read), or stored and deliberately not read | Version-dependent |
| - | - | - | - | - |
| Core ML `.mlmodel` | `specificationVersion` (int32; 1 to 10 seen in the schema, 0 absent), recorded as `format_version` | protobuf `Model` (coremltools 9.0 schema, 428d4b2): the `Type` member, `description.input`/`output` (name, short description, feature type and its shape, data type, image size, key type), predicted feature names, `metadata` (`shortDescription`, `versionString`, `author`, `license`, `userDefined` map), an ML Program's `const` tensor types (the parameter count, each blob once) | Stored, not read: neural-network, pipeline and classical weights (no count: `weight-reader-missing`), a pipeline's nested models, `state`, `trainingInput`, shape flexibility, default values; an unset proto3 scalar reads as `0`/`""` and is treated as absent; `userDefined` map order is not stable (sorted) | from 9, `description.functions` and `defaultFunctionName`: a multi-function model's I/O is its default function's (`formats/coreml.py`) |

And to "Current gaps": `Core ML | parameter count (every type but ML
Program) | weights in nested layer messages, other models or the OS; the
whole type member would be read`.
