---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Core ML fixtures

File details for `coreml/`. See also: [AI model fixtures](../README.md)
(summary, licences), the builder,
[`tests/fixtures/coreml_build.py`](../../coreml_build.py), and
[formats with no reader](unread-formats.md) (`coreml/tiny.mlmodel`, and
the `.mlpackage` and `.mlmodelc` directories, which are not read).

No real Core ML file is vendored. `coreml/rich.mlmodel` is the file of the
builder's `rich()`, written by

    python tests/fixtures/coreml_build.py tests/fixtures/aimodels/coreml --fixture

(standard library only, deterministic); the committed file is the
reference. The tests build every other file they read with the same
builder, in memory or under `tmp_path`.

## coreml/rich.mlmodel

| Property | Value |
| :--- | :--- |
| Size | 357 bytes |
| `specificationVersion` | 7 |
| Type | `mlProgram` |
| Input | `x`, `multiArrayType` `FLOAT32` `[1, 4]`, description `features` |
| Output | `y`, `multiArrayType` `FLOAT32` `[1, 2]` |
| Metadata | `shortDescription` `A linear layer`, `versionString` `1.0.0`, `author` `Example Lab`, `license` `Apache-2.0` |
| `userDefined` | `com.github.apple.coremltools.version` `9.0`, `com.github.apple.coremltools.source` `torch==2.5.0` |
| ML Program | one function, `main`; a `const` of `[2, 4]` in a weight blob (`@model_path/weights/weight.bin`, offset 64; the file is not there), a `const` of `[2]` stored in the model file, an operation `linear` |
| Parameter count | 10 (8 + 2) |

## coreml/tiny.mlmodel

`08 04 12 00`, made by
[`generate_unread_format_fixtures.py`](../generate_unread_format_fixtures.py)
from when Core ML had no reader: `specificationVersion` 4 and an empty
description. It is read: the property `specification_version` and no
type, so no parameter count and no claim of one.
