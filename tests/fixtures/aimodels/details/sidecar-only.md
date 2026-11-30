---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Recognised, not read: fixtures

File details for the files of formats Pitloom recognises but does not read
(`flax/`, `openvino/`, `rust_ot/`), two placeholders made the same way for
formats it reads since (`coreml/tiny.mlmodel`, a typeless Core ML model that
is read; `tflite/tiny.tflite`, a TensorFlow Lite file that does not parse),
and the model directories in `coreml_compiled/`, `coreml_package/`, `orbax/`
and `tf_savedmodel/`.
See also: [AI model fixtures](../README.md) (summary).

None is a loadable model: each holds the leading bytes its recogniser looks at
(`pitloom.extract.ai_model.sidecar_only`) and nothing else, so no weight is
read. All were made by
[`generate_sidecar_only_fixtures.py`](../generate_sidecar_only_fixtures.py)
(standard library only, deterministic: the ZIP's entries are dated
1980-01-01); the committed files are the reference.

| File | Bytes | What the recogniser checks |
| :--- | :--- | :--- |
| `tflite/tiny.tflite` | 32: `1c 00 00 00` `TFL3`, 24 zero bytes | `TFL3` at offset 4; TensorFlow Lite is read since, and this file does not parse (its root table's vtable has size 0): it is the file that keeps the format-only entry with one warning ([real files](tflite.md)) |
| `flax/flax_model.msgpack` | 12: `81 a6` `params` `81 a1` `w` `01` | file name, and a first byte opening a MessagePack map (`0x81`) |
| `coreml/tiny.mlmodel` | 4: `08 04 12 00` | extension, and `0x08`, a byte under `0x80`, `0x12`; Core ML is read since, and this file parses: specification version 4, an empty description, no model type ([the reader's files](coreml-reader.md)) |
| `openvino/openvino_model.xml` | 81: XML declaration, `<net name="tiny" version="11">`, empty `layers` and `edges` | extension, root element `net`, and the `.bin` beside it |
| `openvino/openvino_model.bin` | 16 zero bytes | none: the weights file of the pair, listed with its digests |
| `rust_ot/rust_model.ot` | 244: stored ZIP, entries `archive/data.pkl` and `archive/version` | file name, and the ZIP signature `PK\x03\x04` |

Negative cases (a `.tflite` without `TFL3`, a `flax_model.msgpack` opening
with another byte, a `.xml` whose root is not `net`, an `.xml` without its
`.bin`) are built in the tests with `tmp_path`, from these bytes.

## Model directories

Made by the same script (`_directories()`): the marker each recogniser reads
(`pitloom.extract.ai_model.directory_formats`), shaped as the real ones
measured on the Hub (working-docs/design/model-sidecar-only-tier-measurements.md
section 4 has the repositories), and a few placeholder files the model package lists.

| Directory | Files | What the recogniser checks |
| :--- | :--- | :--- |
| `coreml_package/tiny.mlpackage/` | `Manifest.json` (two items, ids of zeros), `Data/com.apple.CoreML/model.mlmodel` (the 4 bytes of `coreml/tiny.mlmodel`), `Data/com.apple.CoreML/weights/weight.bin` (16 zero bytes) | the suffix, and the manifest's `fileFormatVersion`, `itemInfoEntries`, `rootModelIdentifier` |
| `coreml_compiled/tiny.mlmodelc/` | `metadata.json` (one object: `metadataOutputVersion` `3.0`, `specificationVersion` 7, `coremltools` 7.1), `coremldata.bin` (`f6 01 00 00 05 00 00 00`, 8 zero bytes), `model.mil`, `model.mlmodel` (as above: a file of the directory, never its own model), `weights/weight.bin` | the suffix, and `metadata.json`'s `metadataOutputVersion` |
| `tf_savedmodel/tiny_savedmodel/` | `saved_model.pb` (`08 01 12 00`), `variables/variables.index` (8 zero bytes), `variables/variables.data-00000-of-00001` (16 zero bytes) | `saved_model.pb` opening `08 01 12` |
| `orbax/1/` | `_CHECKPOINT_METADATA` (the keys of a real one, timestamps 0), `default/_METADATA`, `default/manifest.ocdbt` (8 zero bytes) | `_CHECKPOINT_METADATA` with `item_handlers` |

Negative cases (no manifest, a manifest of the wrong shape or over the 256
KiB cap, `saved_model.pb` as a directory, links, the caps) are built in
`tests/extract/model_directory/` with `tmp_path`.
