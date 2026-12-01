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

The eleven files are in `coreml/` with `generate_fixtures.py`; the licence
notices of the two third-party files are in
[coreml/third-party-notices.md](../coreml/third-party-notices.md). Each file is
read by `tests/extract/ai_model/formats/test_coreml*.py` and
`tests/extract/ai_model/test_coreml.py`, and on every surface by
`tests/extract/test_coreml_surfaces.py`; the expected values are those the
coremltools 9.0 bindings read (`Model_pb2.Model.ParseFromString`), checked
again by `formats/test_coreml_bindings.py` wherever coremltools is installed.

## Generated: four classical and neural-network models

Made by `generate_fixtures.py` beside them with coremltools 9.0 (its
pure-Python builders and generated protobuf classes; the native library is
not needed), in a throwaway venv that is never a Pitloom dependency. The
script uses no clock, fixed weights, and
`SerializeToString(deterministic=True)`, because coremltools' `save_spec`
writes the `userDefined` map in an order that changes per process (two
orders seen in four runs). Checked on 2026-12-01: two runs with coremltools
9.0, numpy 2.5.5 and protobuf 7.36.2 on Python 3.13 (Linux) gave all nine
generated files with the SHA-256 listed here; other versions and platforms
were not tried (the script's instructions pin `coremltools==9.0` and
`numpy==2.5.5`). Every file has the same metadata:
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

## Generated: ML Programs with plain and compressed weights, state, training

Made by the same script and coremltools 9.0 with its MIL builder
(`ct.convert` with `skip_model_load=True`: the native library is not
needed), then `coremltools.optimize.coreml` for the compressed two. Only
each package's `model.mlmodel` is kept (the count needs no weight file);
coremltools' `conversion_date` is set to `2026-11-30`, and two runs gave
the same bytes. The three linear programs are one linear layer, input
`x` FLOAT32 `[1, 64]`, a 128 x 64 weight of `RandomState(0)` floats and a
128-element zero bias: 8,320 parameters. The reviewer's equivalent outputs
(a clock date, the same structure) read the same.

| File | Bytes | SHA-256 | Spec. version, opset | What |
| :--- | ---: | :--- | :--- | :--- |
| `coreml/linear-ml-program.mlmodel` | 979 | `23e05bcf540ea96c4f59d54919a33b2eef71c47a9e4ee30ea1d08d62a90075da` | 7, `CoreML6` | two `const` blobs: `parameter_count` 8,320 |
| `coreml/linear-ml-program-palettised.mlmodel` | 986 | `25cad3f1cc3a03f8d7c102b1e3f7b431f63ececb2f57f1cb982f0942b6a642c7` | 7, `CoreML6` | 4-bit uniform palettisation: a `constexpr_lut_to_dense` whose `lut` and `indices` are blob attributes, the bias a `const`: no count (`weight-reader-missing`; read 128 before) |
| `coreml/linear-ml-program-quantised-ios18.mlmodel` | 982 | `f21d2cd3ed5bbda6215c664f910837077d69b8a1905c700f2fa7b6d429575b27` | 9, `CoreML8` | linear symmetric quantisation for iOS 18: a `constexpr_blockwise_shift_scale` whose `data` and `scale` are blobs bound to its inputs: no count (read 128 before) |
| `coreml/stateful-ml-program.mlmodel` | 889 | `453b89f3adb795ec287d20d69a9d1f1632de58d537ce02fd18646df3800a81ef` | 9, `CoreML8` | one `state` `acc` FLOAT16 `[1, 4]` (`read_state`, `add`, `coreml_update_state`); no constant: no count |
| `coreml/updatable-nn.mlmodel` | 455 | `d0a7538df8157d7f29978c36f80288fd519440cd2f5ae102cae189f8aa540331` | 4 | `isUpdatable`, a `neuralNetwork` inner product 4 -> 3 trained by SGD on a mean squared error; `trainingInput` `x` and `y_true` |

Each carries the fixtures' metadata texts (`shortDescription`, `author`,
`license`, `versionString`); the ML Programs keep coremltools' own
`userDefined` (`source` `milinternal`), the network `describe()`'s.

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
