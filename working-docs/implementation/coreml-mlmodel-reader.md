---
Created: 2026-11-30
Last-Modified: 2026-12-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Core ML `.mlmodel` reader

See also: [issue-79-follow-up-decisions.md](issue-79-follow-up-decisions.md)
(U4, B0-B32), [model-metadata-readers.md](../design/model-metadata-readers.md)
(the stdlib readers; step 5, ONNX, reuses the wire reader),
[model-sidecar-only-tier-format-roles.md](../design/model-sidecar-only-tier-format-roles.md)
(the sets the registration changes),
[model-format-mapping-parity.md](model-format-mapping-parity.md),
[evidence-levels.md](../design/evidence-levels.md).

Status: built, **registered** and documented (branch `coreml-reader`,
2026-11-30): the parser, its adapter, their tests, the registration below, on
the TensorFlow Lite branch's mechanisms, and the user docs pass (listed at the
end).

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
| `extract/ai_model/coreml.py` | The adapter `read_coreml(path) -> AiModelMetadata` (memory map through `_mapped_file.mapped`, shared with TF Lite, closed before return: B29). |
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
| `type_of_model` | the `Type` member | a fixed table (`MODEL_TYPE_LABELS`), `Method: coreml_model_type`; an ML Program is `neural network` (as ONNX's graph); no label for `customModel`, `linkedModel`, `serializedModel` or a member the schema does not know. Only a number the pinned `Model.proto` declares in the oneof is a member: an undeclared field from 200 on never hides one (B26) |
| `inputs`, `outputs` | `description.input`/`output`, else the default function's (spec 9+) | `name`, `description` (`shortDescription`), `feature_type` (the member name, or `feature_type_field` by number), then what the member states: a multi-array's or a state's `dtype` (NumPy names, as ONNX: `float32`, `float64`, `float16`, `int32`, `int8`) and `shape` as stored (0 marks a flexible dimension in kraken), a scalar's `dtype` (`int64`, `float64`, `string`), an image's `width`, `height`, `color_space` (enum name), a dictionary's `key_dtype`, a sequence's `element_dtype`, `optional`. An image or a dictionary is not forced into a tensor |
| `parameter_count` | ML Program only | see below; an ML Program with compressed weights and every other type that may store weights `not_measured`, reason `weight-reader-missing`, one `INFO:` line; a file with no `Type` member, or a type that stores no weights (below), nothing, silently |
| `quantization` | -- | absent |
| `properties`, `raw_metadata` | `source_metadata()` | `specification_version` (typed integer), `model_type` (member name) or `model_type_field` (the last undeclared number, when no declared member is set), `type_members` (JSON list of declared members, only when the file sets several), `undeclared_fields` (JSON list, B26), `is_updatable` (`true`, when set), `states` and `training_inputs` (JSON lists of feature specs, B28; FG-27), `predicted_feature_name`, `predicted_probabilities_name`, `functions` (JSON list), `default_function_name`, and `user_defined.<key>` for each entry, sorted by key |
| provenance | `provenance_source`/`provenance_segment` only | `Field:` is the message path (`description.metadata.author`, `Type`, `description.functions.input`, `description.metadata.userDefined.<key>`); no `format` entry (a parsed file is not "declared by name") |

## Parameter count

For an ML Program (`mlProgram`, 502) only: the element count of each
`const` operation's `val` tensor, from its `TensorType.dimensions`, summed
by `derived_parameter_count()` (`Method: tensor_element_sum`, field
`mlProgram const operations (val), shapes stated in the model file, weight
file not read`). The count is taken from the shapes the model file states;
whether that is measured or declared is left to the owner across formats
(B31).

- Walk: `Program.functions` -> each function's active block (the
  specialization `Function.opset` names; every one when `opset` names
  none) -> `Block.operations` -> `Operation.attributes["val"]`, and the
  blocks nested in operations (control flow), each where the file gives it
  (so the constants are recorded in file order), to `max_coreml_nesting`
  levels.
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
- Compressed weights (B23): an operation whose type starts with
  `constexpr_` (palettised, quantised, sparse weights: their data are the
  operation's attributes up to iOS 17, inline `inputs` bindings from iOS 18),
  or a `blobFileValue` anywhere but in a `const` operation's `val`, stops the
  walk: no count, `not_measured`, reason `weight-reader-missing`, the line
  "no reader for the compressed weights of this ML Program". Looked into:
  `Operation.attributes` (every key but a `const`'s `val`),
  `Operation.inputs` -> `Argument.arguments` -> `Binding.value`, the
  `attributes` of `Block`, `Function` and `Program`, nested blocks, and the
  values nested in an `immediateValue` tuple, list or dictionary (to
  `max_coreml_nesting` levels). Measured on coremltools 9.0 output
  (`generate_fixtures.py`): one linear layer of 8,320 parameters read 128
  (its bias, a plain `const`) palettised for iOS 16 or quantised for iOS
  18 before this rule; now no count. Not looked into: `TensorType.attributes`
  of a value's type.
- A `const` whose `val` is no tensor (a list, tuple or dictionary of values,
  or a value with no type) yet names a blob, itself or in a nested value,
  stops the walk the same way: weights the count would miss. coremltools 9.0
  never writes one (`translate_const` writes one tensor value); without a
  blob such a `val` is not counted, silently, as before.
- Memory: every value is looked into as the walk meets it and nothing of it
  is kept; an operation holds its type and its last `val` only until its
  end, where the type says what `val` is. Kept: the shapes returned, and a
  program's functions and a function's block specializations (the one to
  walk is known only once all are seen: a repeated name's last, the block
  `opset` names), `max_coreml_functions` of each. Measured (`tracemalloc`,
  100,000 empty repeats of one field, about 1 MB of file): 22.3 to 22.4 MB
  before for the attributes of an operation, block, function or program,
  an operation's blocks, inputs or bindings and a tuple's values (224 bytes
  each: 225 MB for 1,000,000 attributes, 450 MB for 2,000,000 blocks in the
  review); 0.01 MB now, the count unchanged. 100,000 functions or
  specializations: 24.5 and 36.7 MB before; now the walk stops at 4,097
  with 0.9 and 1.5 MB.
- Not counted: an `immediateValue` bound inline to an operation's input
  (coremltools emits constants as `const` operations).
- Names (B25): an operation type and an attribute key are compared by their
  length before any byte is read (`const`, `val`, the `constexpr_` prefix);
  a function name, the `opset` (and a block key as long as it) and a blob
  file name are read whole within `max_coreml_name_bytes`. Every byte read
  counts towards `max_coreml_total_string_bytes`.

Types that store no weights (B27), by their message in the pinned
`.proto`: `identity` (an empty message), `arrayFeatureExtractor` (the
indices it extracts), `featureVectorizer` (input column names and sizes),
`normalizer` (the norm, an enum), `nonMaximumSuppression` (the method,
class labels, two thresholds, feature names) and
`soundAnalysisPreprocessing` (its `vggish` member has "no specific
parameter"): no count and no line, as a file with no type (B21). Left out,
in doubt: `scaler`, `imputer`, `oneHotEncoder`, `dictVectorizer`,
`categoricalMapping`, `classConfidenceThresholding` (values fitted to
data), `customModel`, `serializedModel` and the Create ML types (opaque),
`linkedModel` and the pipelines (models elsewhere).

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
| `max_coreml_string_bytes` | 1 MiB | kraken's `codec` is 4,377 characters | that string unread; "Core-ML-string" |
| `max_coreml_total_string_bytes` | 16 MiB | all strings decoded in one file, the walk's names included | later strings unread; "Core-ML-strings" (in the walk: no count) |
| `max_coreml_shape_rank` | 64 | Core ML ranks reach 5 | that shape unread (`None`); "Core-ML-shape" (in the walk: no count) |
| `max_coreml_operations` | 1,000,000 | operations an ML Program walk visits | no count; "ML-Program-operation" |
| `max_coreml_functions` | 4,096 | functions of a program kept, and block specializations of one function (real programs: one function, or a few, of one specialization) | no count; "ML-Program-function" |
| `max_coreml_nesting` | 16 | block levels (control flow), and values nested in a value | no count; "ML-Program-nesting" |
| `max_coreml_name_bytes` | 4,096 | an opset, a block key as long as it, a function name, a blob file name (real ones: tens of bytes) | no count; "ML-Program-name" |
| `max_coreml_type_members` | 16 | `Type` member numbers kept, declared or not, together (real files: one) | later numbers not listed; "Core-ML-Type-member" |
| `max_coreml_work` | 4,000,000 | one unit per field or packed element, about 2 us each: jina (48,702 bytes) costs 6,366 (4,132 before the walk looked into every value for weights outside its constants, B23), so the default covers a `model.mlmodel` of some 30 MB, in about 8 s at worst | in the walk: no count; before it: the file refused (`ModelOverCap`) |

The walk cannot amplify: protobuf is a tree, every region is entered at
most once, so the work is linear in the bytes, and a skipped payload costs
a seek. Nesting is bounded before each level is entered (16 levels of
blocks, 16 of values), so the walk's own calls nest that far at most.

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
directory entry stays); shape and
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
| C-7 | The fixtures waited in `details/coreml-reader-files/` until the registration moved them to `coreml/` and regenerated the provenance golden | regenerate the golden before |
| C-8 | Not wheel-gated (stdlib, bounded, as CRFsuite) | gate it |

## Registration (done 2026-11-30)

What the registration changed, against the list this note held before it:

1. `reader.REGISTRY`: `AiModelFormat.COREML` is read by `read_coreml`; no
   `_EXTENSION_ADMITS` entry and no `extensions` (B3): recognition is
   unchanged (`sidecar_only.recognise`, the `.mlmodel` suffix and the
   leading bytes). Not wheel-gated, no library (C-8; said in
   `docs/ai-model-scan-limits.md` beside TensorFlow Lite, its caps in
   `-caps.md`).
2. `format_roles`: `COREML` left `UNREAD_FORMATS`, `NON_ANCHOR_FORMATS`,
   `SERIALISATION_FORMATS` (B4), `LATE_BATCH_FORMATS` (B7) and, as
   TensorFlow Lite did, `PROBED_ALOUD_FORMATS` (this note had kept it there:
   a read format probes as the others, U4; the owner's brief said to mirror
   TensorFlow Lite). Kept in `DIRECTORY_FILE_FORMATS` (B2: never reached, the
   name gate keeps a `.mlmodel` under a model directory a file of it first),
   `NON_DEMOTING_FORMATS` (B2) and `FALLBACK_ENTRY_FORMATS` (B3: an
   unparseable `.mlmodel` keeps the format-only entry, reason
   `model-unreadable` or `over-cap`, one `WARNING:`). The probe test
   (`test_format_roles.py`) moves Core ML in each set as it moves
   TensorFlow Lite.
3. `_model_variants.VARIANT_FORMATS` gained `COREML` (B4). No conventional
   weight name: `exporters` writes an `.mlpackage`, and distilgpt2's
   `coreml_model.mlmodel` was uploaded by hand from
   `swift-coreml-transformers` (its pull request 6). `model.mlmodel` beside
   `model.safetensors` is a variant (one stem); `coreml_model.mlmodel` or
   `mobilebert.mlmodel` is its own package with no link. As format name
   `coreml` sorts first after `PRIMARY_ORDER`, a `.mlmodel` is a folder's
   primary before an HDF5, Keras or TensorFlow Lite file.
4. `directory_formats.compiled_metadata_facts` takes the version through
   `_coreml_fields.coremltools_version` and `COREMLTOOLS_VERSION_KEY` (the
   drift test stays).
5. Fixtures moved to `coreml/` (`git mv`), `COREML_FIXTURES` points there,
   the READMEs list them; the sdist excludes `coreml/*.mlmodel` (checked
   with hatchling's file list: no `.mlmodel` ships, `generate_fixtures.py`
   does). `coreml/tiny.mlmodel` parses (specification 4, no `Type`): it is
   a read model with almost no facts; it stores no weights, so it has no
   parameter count and no line (choice B21 of the decision log).
   Tests that used it as the unread exemplar were re-pointed at Flax,
   OpenVINO or `rust_model.ot`; the unparseable case is built in the tests
   (`COREML_UNREADABLE`). Provenance golden regenerated.
6. `weight-reader-missing` is said once per model (as `reader-missing`),
   never for a measured ML Program, never with `reader-missing`; a project
   of many such models says one line each.
7. Tests: `test_coreml_surfaces.py`, `test_coreml_directory_surfaces.py`
   (B2 on every surface), `scanner/test_scanner_failed_read_coreml.py`.

The parity rows are in
[model-format-mapping-parity.md](../implementation/model-format-mapping-parity.md).

### The user docs pass (done 2026-11-30)

The pages changed, with the TensorFlow Lite pass's list as the model:

- `docs/ai-model-formats.md` (recognition table row, failed-read paragraph,
  producer and parameter-count rows, "What the count counts", "Not yet
  supported") and its new sibling `docs/ai-model-formats-recognised.md`, which
  took "Recognised, not read", "Beside a model Pitloom reads" and "Directory
  formats" out of it (the first was 29,892 bytes, the hard limit being 30,000).
- `docs/ai-model-formats-fields.md` (a row and note 32; the "Filled by" cells),
  `-hugging-face.md` (sidecar table, links to the moved anchors),
  `ai-model-scan-limits*.md`, `metadata-provenance.md`, `cli.md`,
  `git-urls.md`, `python-api-remote.md`, `README.md`.
- `skills/sbom-generate/SKILL.md` (description: Core ML `.mlmodel` read,
  `.mlpackage` unread), `references/known-limitations.md`, split into it and
  `known-limitations-ai-models.md`, `references/git-url.md`;
  `skills/sbom-enrich/SKILL.md` (step 3 routes `weight-reader-missing`,
  `model-unreadable` and `over-cap` too) and
  `references/model-stub-diagnosis.md`; `CHANGELOG.md`.
