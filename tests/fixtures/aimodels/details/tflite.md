---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# TensorFlow Lite fixtures

File details for `tflite/`. See also: [AI model fixtures](../README.md)
(summary, licences) and the builder,
[`tests/fixtures/tflite_build.py`](../../tflite_build.py).

No real TensorFlow Lite file is vendored. `tflite/tiny.tflite` is the file
of the builder's `rich()`, written by

    python tests/fixtures/tflite_build.py tests/fixtures/aimodels/tflite --fixture

(standard library only, deterministic); the committed file is the
reference. The tests build every other file they read with the same
builder, in memory or under `tmp_path`.

## tflite/tiny.tflite

| Property | Value |
| :--- | :--- |
| Identifier, schema version | `TFL3`, 3 |
| Subgraphs | 2: `main` (4 tensors; input `features` `[1, 49, 40]`, `shape_signature` `[-1, 49, 40]`; output `scores` `[1, 4]`), `tail` (1 tensor) |
| Buffers | 5: the sentinel, a weight buffer shared by a tensor of each subgraph (`[4, 1960]`), a bias (`[4]`), `min_runtime_version` (`2.3.0`), the Model Metadata |
| Parameter count | 7,844 (7,840 + 4: the shared buffer counted once) |
| Operator codes | `FULLY_CONNECTED` (deprecated field only, version 4), `SOFTMAX` (both fields), `CUSTOM` `AudioSpectrogram` |
| Signatures | `serving_default` (subgraph 0), `tail` (subgraph 1) |
| `Model.description` | `MLIR Converted.` (a converter's note: kept as a property, not the description) |
| Model Metadata (`M001`) | name `Keyword spotter`, description, version `1.2.0`, author `Example Lab`, licence `Apache-2.0`, `min_parser_version` `1.0.0` |
