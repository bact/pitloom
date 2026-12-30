---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The next model formats: Core ML and OpenVINO

See also: [model-readers-plan.md](model-readers-plan.md) (the readers'
library), [coreml-mlpackage-reader.md](coreml-mlpackage-reader.md) (its slices
2 to 4), [support-tiers-and-demo-scope.md](support-tiers-and-demo-scope.md),
[model-format-mapping-parity.md](../implementation/model-format-mapping-parity.md),
[evidence-levels.md](evidence-levels.md).

**Ruled (owner, 2026-12-30): Core ML and OpenVINO are the next formats to
support**, before SavedModel, Flax and others. 0.26.1 and 0.26.2 come first.
For Core ML, class labels, precision and training settings come first (owner,
same day). Everything else below is a proposal.

Both name an inference target (Apple devices; Intel hardware), and both are
mostly converted from another model. So the facts that matter most are: from
what, by which tool and version, and with what loss of precision.

## Core ML: read today, with gaps

Compared on 2026-12-30: the reader on `main` against the `.proto` files of
apple/coremltools (`Model`, `FeatureTypes`, `MIL`, `NeuralNetwork`,
`CustomModel`, `LinkedModel`). What is read today is in
`docs/ai-model-formats-fields.md`, notes 33 to 36.

| Order | Not read | Where |
| :-- | :-- | :-- |
| 1 | Class labels | `stringClassLabels`, `int64ClassLabels` of a classifier; for an ML Program, to be found in a probe |
| 1 | Precision and compression of the weights | MIL constants' data types and compression operations; `QuantizationParams` of a neural network |
| 1 | Settings for training on the device: epochs, optimiser, learning rate, batch size, shuffle, seed, loss | `NetworkUpdateParameters` |
| 2 | Parameter count of a neural network (today `not_measured`) | `WeightParams` of each layer |
| 2 | The models inside a pipeline | `Pipeline.models`, `names` |
| 2 | A class the app must supply; another model file | `CustomModel.className`, `LinkedModelFile` |
| 3 | Operator set; the count of each operation or layer type | `Function.opset`, `Operation.type` |
| 3 | Flexible shapes, default values | `ShapeFlexibility`, `defaultOptionalValue` |
| 3 | Inputs and outputs of a function that is not the default | `FunctionDescription` |

Stored, but not mapped: the framework converted from
(`com.github.apple.coremltools.source`, such as `torch==2.5.0`), today one of
the `user_defined` properties. The oldest system that runs the model can be
looked up from the specification version; that is `derived`, never `declared`.

The training limits: the settings are for a later update on the device. They
are not how the model was trained, and the claim must say so.

The format has no field for training data or a base model.

## OpenVINO IR: recognised, not read

An IR is an `.xml` (the graph) and a `.bin` (the weights). Today both are
listed and hashed, with the outcome `no-reader`. The `.xml` states a lot, so
no weights need to be opened.

Measured on two models of the `OpenVINO` organisation on the Hugging Face Hub
(read 2026-12-30 with the standard library's XML parser):

| | TinyLlama 1.1B Chat, int4 | Phi-3-mini 4k, int4 |
| :-- | :-- | :-- |
| `.xml` | 1.8 MB, 3,770 layers | 2.7 MB, 5,384 layers |
| Time to parse | 0.05 s | 0.07 s |
| IR version; model name | 11; `Model0` | 11; `Model0` |
| Runtime | 2025.4.0 | 2024.5.0 |
| Framework | `pytorch` | `pytorch` |
| Constants, by element type | `i4` 968,884,224; `u8` 131,136,000; `f16` 7,633,408 | `u4` 3,680,501,760; `u8` 197,065,344; `f16` 56,687,232 |

Facts to read, first those found in these two files:

- `net`: the IR version. The name is `Model0` in both, so it is a placeholder
  and never the model's name.
- `rt_info` (the last element): the runtime's version, the framework converted
  from, and the versions of Optimum, Optimum Intel, NNCF, PyTorch and
  Transformers.
- `rt_info/nncf/weight_compression`: mode (`int4_sym`, `int4_asym`), group size,
  ratio, backup mode, AWQ or GPTQ or not.
- `Parameter` and `Result` layers: inputs and outputs, with names, types and
  shapes (`-1` is a free dimension).
- Operator sets and the count of each operation type; `extension` operations
  need a library beside the runtime.
- Element types and shapes of the constants: precision, and a parameter count.

Author, licence and base model are not in either file. The model card beside
them has them (`base_model_relation: quantized` in both), and
`openvino_config.json` was in one repository.

### Traps

- **A sum of all constants is no parameter count.** The scales and zero points
  of the compressed weights are constants too. `i4` and `u8` of TinyLlama
  together are 1,100,020,224. Which constants are weights needs a rule, proved
  on models of known size, else the count is `not_measured`.
- **An older file has `meta_data` with `MO_version` and `cli_parameters`** (seen
  in OpenVINO's documentation, not yet in a file). The parameters can hold a
  path of the person who converted it: do not record a path.
- **The `.xml` is a stranger's.** No DTD, entity or external reference; a cap on
  size, depth, elements and text, checked while reading; read as a stream.
- **One folder holds several IRs.** The tokeniser and the detokeniser are IRs of
  their own beside the model. They are no second and third model of the package.
- **An offset past the end of the `.bin`** shows a truncated file.

## Order and size

Each step keeps the SBOM of every other format the same.

| Step | What | Size |
| :-- | :-- | :-- |
| 1 | Core ML, rows of order 1, and the framework converted from | M |
| 2 | OpenVINO: a bounded reader in `formats/`; versions, conversion, compression, inputs and outputs | M |
| 3 | OpenVINO: precision, operations; the count if a rule holds | M |
| 4 | Core ML, rows of order 2 | M |
| 5 | An `.mlpackage` or an IR in a wheel and in a Hub repository; Core ML rows of order 3 | M |

Each step has the tests that every format has (a hostile file, time and memory
bounds, each surface), fixtures made without the vendor's package, a comparison
with the vendor's own tool on real files, and the user pages. No new dependency:
both readers need only the standard library.

One shared question comes first, for ONNX and TensorFlow Lite as well: how an
SBOM names "converted from framework X by tool Y" and "weights compressed to N
bits". Decide it once, and put what SPDX 3.0.1 cannot say in
[sbom-format-gaps.md](sbom-format-gaps.md).

## Open for the owner

1. Which release: 0.26.3 with the other reader work (proposed), or one of its
   own after it?
2. Tier: both stay in tier 2 until step 5 is done, then tier 1? (Proposed: yes.)
