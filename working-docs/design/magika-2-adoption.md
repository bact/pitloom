---
Created: 2026-12-29
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Magika 2.0: more model formats told from the content

See also: [roadmap.md](roadmap.md),
[model-metadata-readers.md](model-metadata-readers.md),
[configuration-subtables.md](../../docs/configuration-subtables.md) (the
`content-type` setting).

Status: noted (owner, 2026-12-29); not started, planned for 0.26.3
([releases-after-0-26-0.md](releases-after-0-26-0.md)). Magika 2.0.0rc0
is on PyPI since 2026-11-19; the final release is not out.

Pitloom asks Magika only for a file's `contentType`, and only with
`--content-type` and the `content-type` extra (`magika>=1.0.3`). Its AI model
readers recognise a format by their own signatures.

## What is new

The neural network is the same (`standard_v3_3`). New is a stage of format
resolvers, which read a file's structure. Output types of the Python package:
216 in 1.0.3, 401 in 2.0.0rc0. The
[list of types](https://securityresearch.google/magika/content-types/main/) of
the development branch counts 430 for the native programs.

| Formats | Magika 1.0.3 | 2.0.0rc0 |
| :--- | :--- | :--- |
| `onnx`, `pytorch`, `pickle`, `npy`, `npz`, `h5` | yes | yes |
| `gguf`, `safetensors`, `keras`, `tflite` | no | yes |
| `ggml`, `catboost`, `skops`, `tensorflowjs`, `torchscript`, `pytorch_export` | no | yes |
| Core ML, `joblib`, TFRecord, XGBoost, LightGBM | no | no |

## Measured on `tests/fixtures/aimodels`

82 files, 19 with another answer. The model files that changed:

| File | 1.0.3 | 2.0.0rc0 |
| :--- | :--- | :--- |
| GGUF (4) | `unknown` (2), `txt`, `pytorch` | `gguf` |
| Safetensors (5) | `unknown` (2), `txt` (3) | `safetensors` |
| TensorFlow Lite | `unknown` | `tflite` |
| Keras v3 archive | `zip` | `keras` |
| Keras HDF5 (3) | `h5`, `application/x-hdf5` | `keras`, `application/octet-stream` |
| PT2 (`.pt2`) | `pytorch` | `zip`, not `pytorch_export` |
| MessagePack (Flax) | `unknown` | `msgpack`, `application/vnd.msgpack` |
| `rust_model.ot` | `unknown` | `pytorch` |

Not better: two Core ML files are called `onnx` by both; a SavedModel's
`saved_model.pb` is `txt` by both.

Pitloom's tests that use Magika (311) pass with either version. In a wheel
SBOM with `--content-type`, 2.0.0rc0 changes the `contentType` of a Safetensors
file from `text/plain` (wrong) to `application/octet-stream`, gives GGUF and
TensorFlow Lite one, and makes a Keras archive `application/octet-stream` and a
`.pt2` `application/zip`. Pitloom's own HDF5 type is unaffected.

## What it can give Pitloom

1. **A right `contentType`** for GGUF, Safetensors and TensorFlow Lite. The
   media type is only `application/octet-stream`, so the gain is the end of a
   wrong one, not a more exact one.
2. **Model formats Pitloom does not read** (`catboost`, `skops`, `ggml`,
   `tensorflowjs`): the label can say that a file is a model with no reader,
   instead of saying nothing.
3. **A pickle, TorchScript and PyTorch archive told apart** without loading
   any. To check: a `.bin` or `.pkl`, whose suffix says little.
4. **A second opinion, never the first**: Pitloom's own signatures stay the
   source of a model's format. The table shows why (`onnx` for Core ML, `zip`
   for PT2). A disagreement could be a line, once measured on real models.

It gives a label, not metadata: no architecture, licence or tensor count.

## Before the final release is used

- `magika>=1.0.3` has no upper limit, so an environment gets 2.0 when it is
  final. Run the tests above and this comparison on that release.
- The label is lost today: only the media type is kept. Points 2 to 4 need the
  label recorded (`Technique: content-type`, the label as the claim's `Value`).
- Measure time and memory on large models: Pitloom gives Magika bytes, not a
  path.
- Try a plain HDF5 file that is no Keras model: is it still `h5`?
