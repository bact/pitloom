---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Core ML reader fixtures

File details for the fixtures of the Core ML `.mlmodel` reader. See also:
[AI model fixtures](../README.md) (summary, licences),
[Recognised, not read](sidecar-only.md) (`coreml/tiny.mlmodel`, the
directory fixtures).

Until the reader is registered, the six files sit in
`details/coreml-reader-files/`, which no format discovery reads, so no
existing test sees them; the registration step moves them to `coreml/`
(the paths below) and adds rows for them to the summary table of
[the README](../README.md) and to `tests/fixtures/README.md`. Each file is
read by `tests/extract/ai_model/formats/test_coreml*.py` and
`tests/extract/ai_model/test_coreml.py`; the expected values are those the
coremltools 9.0 bindings read (`Model_pb2.Model.ParseFromString`), checked
again by `formats/test_coreml_bindings.py` wherever coremltools is installed.

## Generated: four classical and neural-network models

Made by `generate_fixtures.py` beside them with coremltools 9.0 (its
pure-Python builders and generated protobuf classes; the native library is
not needed), in a throwaway venv that is never a Pitloom dependency. The
bytes are reproducible: no clock, fixed weights, and
`SerializeToString(deterministic=True)`, because coremltools' `save_spec`
writes the `userDefined` map in an order that changes per process (two
orders seen in four runs). Every file has the same metadata:
`shortDescription` `Pitloom test fixture: <kind>`, `versionString` `0.0.1`,
`author` `Pitloom test suite`, `license` `CC0-1.0`, and `userDefined`
`com.github.apple.coremltools.version` `9.0`,
`com.github.apple.coremltools.source` `hand-built`.

| File | Bytes | SHA-256 | Spec. version | `Type` member | Inputs; outputs |
| :--- | ---: | :--- | ---: | :--- | :--- |
| `coreml/nn-classifier.mlmodel` | 409 | `f76892f56e560cda34c08915700fcb1d04e883e800f65cecf65759bd42b6ddfb` | 1 | `neuralNetworkClassifier` (403): inner product 4 -> 3, softmax, labels `a`, `b`, `c` | `x` multi-array DOUBLE `[4]` ("four features"); `probs` dictionary of string keys, `label` string |
| `coreml/glm-classifier.mlmodel` | 301 | `cb20ec853b280846a406639a88a0d0380a59670a621c0f61c89c3d375bd8e6df` | 1 | `glmClassifier` (400), int64 class labels `0`, `1` | `x` multi-array DOUBLE `[2]`; `label` int64, `classProbability` dictionary of int64 keys |
| `coreml/tree-regressor.mlmodel` | 278 | `b66bc1c8e681e48798db3500954cc5ffb83788eafdb9024718e029fe978323e7` | 1 | `treeEnsembleRegressor` (302), one branch, two leaves | `f0`, `f1` double; `y` double |
| `coreml/pipeline-scaler-glm.mlmodel` | 375 | `97c3b03aaa16acc7551115327370b9ac69ca33c25a0124dc58049a6880aa388c` | 4 | `pipeline` (202) of a `scaler` and a `glmRegressor` (each specification 1) | `x` multi-array DOUBLE `[2]`; `y` double |

- License: CC0-1.0 (made for Pitloom's tests).
- Source: generated for testing purposes.
- Covers: the model types whose weights the reader does not read
  (`parameter_count` `not_measured`, reason `weight-reader-missing`), the
  scalar, dictionary and string features, the predicted feature names.

## coreml/silero-vad-ml-program.mlmodel

| Property | Value |
| :--- | :--- |
| Format | Core ML specification 6, `mlProgram` (502), opset `CoreML5` |
| Model | Silero VAD (voice activity detection), STFT + encoder + decoder |
| Inputs | `audio_input` FLOAT32 `[1, 576]`, `hidden_state` and `cell_state` FLOAT32 `[1, 128]` |
| Outputs | `vad_output` FLOAT32 `[1, 1, 1]`, `new_hidden_state` and `new_cell_state` FLOAT32 `[1, 128]` |
| Metadata | `shortDescription` `Silero VAD Unified Model (STFT + Encoder + Decoder)`, `versionString` `6.0.0`, `author` `Fluid Infernece + Silero Team` (sic), no `license`; `userDefined`: coremltools `9.0b1`, source `torch==2.7.0`, dialect `TorchScript`, conversion date `2025-09-15` |
| Constants | 13 `blobFileValue` constants of 309,120 elements (some float16), 76 immediate constants of 101 elements |
| Size | 22,122 bytes |
| SHA-256 | `532a63e7db357d739761635285c295b6d440a07d081951e914351efc1f6fd8d9` |
| License | MIT: the repository's README front matter `license: mit`, its text "**License:** MIT" and the Hub's licence tag; the repository has no LICENSE file and no copyright line |
| Attribution | Silero VAD by the Silero Team; Core ML conversion by FluidInference |
| Source | <https://huggingface.co/FluidInference/silero-vad-coreml/resolve/main/silero-vad-unified-v6.0.0.mlpackage/Data/com.apple.CoreML/model.mlmodel>, repository commit `b419383c55c110e2c9271fa6ee0ea83d03c70d96` |

The `model.mlmodel` of an `.mlpackage`, taken out of its package: its
weights (`weights/weight.bin`, 882,304 bytes) are not vendored and are not
needed, since the parameter count comes from the constants' tensor types.

## coreml/jina-embeddings-v2-small-en-ml-program.mlmodel

| Property | Value |
| :--- | :--- |
| Format | Core ML specification 6, `mlProgram` (502), opset `CoreML5` |
| Model | jina-embeddings-v2-small-en (a JinaBERT text embedding model), float32 |
| Inputs | `input_ids`, `attention_mask` INT32 `[1, 128]`, each with a `shortDescription` |
| Outputs | `last_hidden_state` FLOAT32 `[1, 128, 512]`, `pooler_output` FLOAT32 `[1, 512]` |
| Metadata | `shortDescription` `jina-embeddings-v2-small-en-airgap (feature-extraction)`, no version, author or licence; `userDefined`: Hugging Face exporters keys (`co.huggingface.exporters.name`, `.architecture` `JinaBertForMaskedLM`, `.task`, `.precision`, `.framework`), `transformers_version` `4.26.0`, coremltools `7.0`, source `torch==2.0.0` |
| Constants | 68 `blobFileValue` constants of 32,890,368 elements, 101 immediate constants of 249 elements: `parameter_count` 32,890,617 |
| Size | 48,702 bytes |
| SHA-256 | `df2a5079c31212962c5c3ba5f19e7d07549dd87d2c2a7137988f4afefece9cd6` |
| License | Apache-2.0: the repository's README front matter `license: apache-2.0` and the Hub's licence tag |
| Attribution | Jina AI GmbH, jina-embeddings-v2-small-en |
| Source | <https://huggingface.co/jinaai/jina-embeddings-v2-small-en/resolve/main/coreml/float32_model.mlpackage/Data/com.apple.CoreML/model.mlmodel>, repository commit `44e7d1d6caec8c883c2d4b207588504d519788d0` |

Its weight file on the Hub is 131,565,888 bytes: 32,890,368 x 4 + 68 x 64 +
64, consistent with 4-byte float32 elements, a 64-byte file header and a
64-byte header per blob (inferred; the weight file was not read).

## Not vendored

- `UhmLabel.mlmodel` (desert-ant-labs/uhm, a Create ML pipeline classifier):
  a source-available licence (`desert-ant-labs-source-available`).
- kraken's `german_print.mlmodel` (a 16.4 MB neural network): no licence
  stated, and over 100 KB.
- distilgpt2's `coreml_model.mlmodel` (482 MB): over 100 KB.
