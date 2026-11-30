---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# TensorFlow Lite fixtures

File details for `tflite/`. See also: [AI model fixtures](../README.md)
(summary), [Recognised, not read](sidecar-only.md) (`tflite/tiny.tflite`,
the 32-byte placeholder, now the file that is recognised and does not
parse).

Five small real files, copied byte for byte from the upstream repositories
at a pinned commit (each SHA-256 checked before and after the copy). All
are Apache-2.0 (the repository `LICENSE` of each project, the same licence
as Pitloom's, whose `LICENSE` file is the copy of the licence text the
licence asks for); they carry no `NOTICE` text, and neither repository has a
`NOTICE` file at the pinned commit
([notices](../tflite/third-party-notices.md)). Expected values for the
tests were dumped with the `tflite` 2.18.0 bindings and agreed with a
standard-library walk on every field compared.

| File | Bytes | SHA-256 | Source (pinned commit) |
| :--- | ---: | :--- | :--- |
| `hello_world_float.tflite` | 3164 | `ee939863195ca37ce063b18e14fb82aa0d98db6596ba41095757f6b560da1070` | tensorflow/tflite-micro `8efacb0447638d7a29bae947526d27535a4bd1e2`, `tensorflow/lite/micro/examples/hello_world/models/hello_world_float.tflite` |
| `micro_speech_quantized.tflite` | 18800 | `09e5e2a9dfb2d8ed78802bf18ce297bff54281a66ca18e0c23d69ca14f822a83` | tensorflow/tflite-micro `8efacb0447638d7a29bae947526d27535a4bd1e2`, `tensorflow/lite/micro/examples/micro_speech/models/micro_speech_quantized.tflite` |
| `multi_signatures.tflite` | 1216 | `ab33613b98198cc7bcfa6c64b412c109e5f047374dfdfaab46eaa6b306c7cd9f` | tensorflow/tensorflow `fa4d0f894d1be725150a541f7b5525778f8173e5`, `tensorflow/lite/testdata/multi_signatures.bin` (renamed) |
| `test_model.tflite` | 496 | `f148cddd9b795d3d23adfe75ee1ffb6535764cd595d48cce306314c633437095` | tensorflow/tensorflow `fa4d0f894d1be725150a541f7b5525778f8173e5`, `tensorflow/lite/testdata/test_model.bin` (renamed) |
| `sparse_tensor.tflite` | 592 | `de10c0ba48fdfeded88bb2206ec108f709fa4a9ae44ba2fd832187635f4529c3` | tensorflow/tensorflow `fa4d0f894d1be725150a541f7b5525778f8173e5`, `tensorflow/lite/testdata/sparse_tensor.bin` (renamed) |

Copyright: The TensorFlow Authors (tflite-micro, TensorFlow); each was
downloaded from `https://raw.githubusercontent.com/<owner>/<repo>/<commit>/<path>`.

What each covers:

- `hello_world_float.tflite`: an MLIR-converted file: `description`
  `MLIR Converted.`, `min_runtime_version` `1.5.0` in a 16-byte NUL-padded
  buffer, a `CONVERSION_METADATA` entry, one signature
  (`serving_default`), inputs and outputs with a `shape_signature`
  (`[-1, 1]`); 6 weight buffers, 321 elements.
- `micro_speech_quantized.tflite`: a TOCO file whose operator codes store
  `deprecated_builtin_code` alone (`builtin_code` absent, read as 0: the
  operator is the greater of the two); INT8 weights and INT32 biases;
  16,656 elements; `TOCO Converted.`.
- `multi_signatures.tflite`: two subgraphs (`add`, `sub`) and two
  signatures; 2 elements.
- `test_model.tflite`: hand-written (`flatc`): buffer 0 with an empty `data`
  vector, a custom operator `testing_op`, no description; 1 element.
- `sparse_tensor.tflite`: hand-written: a block-sparse INT8 tensor of shape
  `[4, 4]` stored in 12 bytes, counted dense (16 elements); custom operator
  `FakeOp`.

The cases no small real file has (a buffer shared by tensors of two
subgraphs, a buffer stored by `offset`/`size` after the FlatBuffer, a
`TFLITE_METADATA` FlatBuffer with a name, author and licence, many subgraph
offsets to one subgraph) are built in the tests by
[`tflite_build.py`](../../tflite_build.py), standard library only; none is
committed.
