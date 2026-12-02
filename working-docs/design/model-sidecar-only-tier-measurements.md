---
Created: 2026-11-29
Last-Modified: 2026-11-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Sidecar-only tier: measurements

See also: [model-sidecar-only-tier.md](model-sidecar-only-tier.md) (the ruling,
the tier and the steps; this file holds its sections 3 and 4).

## 3. Probe of real repositories (Hub file listings, 2026-11-28)

Listings only; no file was downloaded or parsed. Repositories:
`google-bert/bert-base-uncased`, `openai-community/gpt2`,
`distilbert/distilgpt2`, `cross-encoder/ms-marco-MiniLM-L6-v2`,
`sentence-transformers/all-MiniLM-L6-v2`,
`mlx-community/parakeet-tdt-0.6b-v3`,
`lmstudio-community/Qwen3.8-27B-MLX-4bit`, `argmaxinc/whisperkit-coreml`,
`Synaptics/MobileNetV2`, `Steenslid/ecg-ptbxl-classification`.

| Seen | Consequence |
|---|---|
| One folder holds the same model in many formats: `model.safetensors`, `pytorch_model.bin`, `flax_model.msgpack`, `tf_model.h5`, `rust_model.ot`, `64.tflite`, `model.onnx`, `coreml_model.mlmodel` | The first set of names is right; add `rust_model.ot`. All share one `config.json`, so the tier fills them at once |
| These are serialisations of **one** model, not several models | Ruled in section 1 |
| Exports in subfolders: `onnx/` carries its own `config.json` and tokenizer files; `coreml/.../*.mlpackage/` and `openvino/` carry none | "Same directory only" is right for `onnx/`. For a subfolder with no sidecars the parent's `config.json` is a weaker source (same repository, export of the same model): record it as such, lower in precedence, with its path in the provenance |
| MLX repositories are `.safetensors` (single or sharded with `model.safetensors.index.json`) plus `config.json`; none of the two used `.npz` | MLX needs no new code. Drop the `.npz` rule: a `.npz` beside a Keras model was normalisation parameters, not weights |
| Tokenizer files beyond the list in 4.4: `tokenizer.model`, `tokenizer.vocab`, `vocab.txt`, `chat_template.jinja` | Add to the tokenizer file list (digest only; `tokenizer.model` is SentencePiece and is not parsed) |
| More sidecars: `preprocessor_config.json`, `processor_config.json`, `config_sentence_transformers.json`, `modules.json`, `model.safetensors.index.json` | Candidate sources for a later pass; list them with digests now |
| Core ML appears three ways: `.mlmodel` file, `.mlpackage` directory (`Manifest.json`), compiled `.mlmodelc` directory (`metadata.json`, `model.mil`) | Three recognisers; `.mlmodelc/metadata.json` is itself a readable metadata source |
| OpenVINO pairs `openvino_model.xml` + `.bin`; `.mlir` beside `.tflite` | Add OpenVINO IR to the format list; `.mlir` is not a model file |
| `base_model:quantized:` tags on MLX and ONNX-export repositories | The lineage work already records this relation |

## 4. Recognition rules, measured (first bytes of real files, 2026-11-29)

Range requests for the first 48 bytes; nothing was parsed.

| Format | Files read | What the bytes show | Rule |
|---|---|---|---|
| TensorFlow Lite | `distilbert/distilgpt2` `64.tflite`; `Synaptics/MobileNetV2` `MobileNetV2_int8.tflite`, `kaggle.tflite` | `TFL3` at offset 4 in all three | Magic `TFL3` at offset 4; the `.tflite` name alone is not enough |
| Flax | `flax_model.msgpack` of `distilbert/distilgpt2`, `google-bert/bert-base-uncased` | No magic: a MessagePack map (`0x81`, `0x82`) whose first key is a module name | Name `flax_model.msgpack`, and a first byte that opens a MessagePack map (`0x80`-`0x8f`, `0xde`, `0xdf`) |
| `rust_model.ot` | `distilbert/distilgpt2`, `sentence-transformers/all-MiniLM-L6-v2` | A ZIP (`PK\x03\x04`), stored entries named `<root>/...` | Name `rust_model.ot` plus the ZIP magic; check what the PyTorch ZIP sniffer makes of it before adding a rule |
| Core ML `.mlmodel` | `distilbert/distilgpt2` `coreml_model.mlmodel`; the `model.mlmodel` inside a `bert-base-uncased` `.mlpackage` | No magic: protobuf, `0x08 <specificationVersion> 0x12` | Extension `.mlmodel`, and bytes `0x08`, a version under 128, `0x12` |
| Core ML `.mlpackage` | `Manifest.json` of `google-bert/bert-base-uncased` | JSON with `fileFormatVersion`, `itemInfoEntries`, `rootModelIdentifier` | Directory with a `Manifest.json` holding those keys (directory step) |
| OpenVINO IR | `sentence-transformers/all-MiniLM-L6-v2` `openvino/openvino_model.xml` | XML declaration, then `<net name=... version=...>` | An `.xml` whose root element is `net`, with a same-named `.bin` beside it (tightened below) |

Directory formats (step 3), measured 2026-11-29 from Hub file listings
(`/api/models/<repo>/tree/main?recursive=true`) and whole reads of the small
marker files only:

| Format | Repositories | Layout seen | Rule built |
|---|---|---|---|
| Core ML `.mlpackage` | `google-bert/bert-base-uncased` `coreml/fill-mask/float32_model.mlpackage` (617-byte `Manifest.json`); `apple/coreml-stable-diffusion-v1-5` `original/packages/` | `Manifest.json`; `Data/com.apple.CoreML/model.mlmodel` (a Core ML protobuf, 165 KB) and `Data/com.apple.CoreML/weights/weight.bin` (532 MB); the manifest's `itemInfoEntries` map ids to `path`s, `rootModelIdentifier` names the model item. The `coreml/fill-mask/` export folder holds no `config.json` | Suffix `.mlpackage` (any case) and a `Manifest.json` that is a JSON object with a string `fileFormatVersion`, an object `itemInfoEntries`, a string `rootModelIdentifier`; measured |
| Compiled Core ML `.mlmodelc` | `argmaxinc/whisperkit-coreml` `openai_whisper-tiny/` (three: `AudioEncoder`, `MelSpectrogram`, `TextDecoder`, beside one `config.json` and `generation_config.json`); `apple/coreml-stable-diffusion-v1-5` `original/compiled/` (seven) | `metadata.json` (1.8-6 KB), `model.mil` (MIL text, `program(1.0)`), `coremldata.bin` (both open `f6 01 00 00 05 00 00 00`), `analytics/coremldata.bin`, `weights/weight.bin`, and in some a `model.mlmodel`. `metadata.json` is a JSON array of one object: `metadataOutputVersion` `"3.0"`, `specificationVersion` 7, `storagePrecision`, `computePrecision`, `inputSchema`/`outputSchema`, `mlProgramOperationTypeHistogram`, `availability`, `userDefinedMetadata` (`com.github.apple.coremltools.version` `7.1`, `...source` `torch==2.2.1`), and in the Stable Diffusion ones `author` (`Please refer to the Model Card available at huggingface.co/runwayml/stable-diffusion-v1-5`), `license` (`OpenRAIL (https://...)`), `version` (a Hub id) and `shortDescription` | Suffix `.mlmodelc` and a `metadata.json` that is a JSON array whose first item is an object with a string `metadataOutputVersion`; measured. Recorded as declared: `specificationVersion` (an int, not a bool, not negative) as `format_version`, and the `coremltools` version as `writing_tool`/`writing_tool_version`. Not taken: `author`, `license`, `version`, `shortDescription` (pointers and ids, not facts), `storagePrecision` (a weights fact: `quantization` stays `not_measured`) |
| TensorFlow SavedModel | `keras-io/timeseries-anomaly-detection`, `keras-io/ocr-for-captcha` (first 16 bytes of `saved_model.pb`) | The repository root is the SavedModel: `saved_model.pb` (224 KB, 4.9 MB), `keras_metadata.pb`, `variables/variables.index`, `variables/variables.data-00000-of-00001`, beside `README.md`, `.gitattributes`, `logs/`. Both `saved_model.pb` open `08 01 12`: field 1 `saved_model_schema_version` = 1, then field 2 `meta_graphs`. `fingerprint.pb` and `assets/` are in TensorFlow's documentation, not seen | A directory holding a regular file spelt `saved_model.pb` opening `08 01 12`, or `saved_model.pbtxt` opening (after white space and `#` comments) with `saved_model_schema_version` or `meta_graphs`; declared (a name and three bytes, as the `.mlmodel` rule). `variables/` is not required |
| Orbax checkpoint | `dffarr/gemma-3-1b-pt-orbax`, `jintanakan/pratchya-1b-base-orbax` (whole `_CHECKPOINT_METADATA`, 262 bytes); `google/gemma-2b-flax` listing only (gated) | A `CheckpointManager` step at the repository root: `_CHECKPOINT_METADATA` (`{"item_handlers": "orbax...StandardCheckpointHandler", "metrics": {}, "performance_metrics": {}, "init_timestamp_nsecs": ..., "commit_timestamp_nsecs": ..., "custom_metadata": {}}`: the key is `custom_metadata` in these, where jax-orbax-support.md saw `custom` with 0.11.5), `_METADATA`, `manifest.ocdbt`, `d/`, `ocdbt.process_0/`, `commit_success.txt`, beside `README.md`, `config.json`, `LICENSE`. Gemma's `2b/` is a bare item directory (`_METADATA`, `checkpoint`, `manifest.ocdbt`) with no `_CHECKPOINT_METADATA` | A directory holding `_CHECKPOINT_METADATA` that is a JSON object with an `item_handlers` key (the design's marker); measured. A bare item directory is not recognised (its `_METADATA` alone is no marker designed yet) |

OpenVINO IR, measured again 2026-11-29 after review (range requests for the
first 4 KiB): IR v11 in `sentence-transformers/all-MiniLM-L6-v2`
`openvino/openvino_model.xml` (`<?xml version="1.0"?>`, `<net
name="Model0" version="11">`, then `<layers>` on the next line), in
`bes-dev/stable-diffusion-v1-4-openvino` `text_encoder.xml`,
`zhuzilin/whisper-openvino-tiny` `encoder.xml`,
`echarlaix/t5-small-openvino` `openvino_decoder_model.xml` and
`OpenVINO/bert-base-uncased-sst2-unstructured80-int8-ov`
`openvino_model.xml` (all `<net name="torch_jit" version="11">` then
`<layers>`); IR v10 in the Open Model Zoo 2021.4 release
(`storage.openvinotoolkit.org`, `age-gender-recognition-retail-0013.xml`:
`<?xml version="1.0" ?>`, `<net name="age_gender" version="10">`, then
`<layers>`). No Hub repository found held IR v10. Rule now: the root start
tag `<net` carries a `version` attribute that is a whole number, and a
`<layers` element opens after it within the 4 KiB prefix; still a text scan,
no XML parser. An `.xml` counts toward a folder's candidate cap only when its
same-stem `.bin` is listed beside it.

A format with no magic is recognised by its conventional name only, and
its entry says so (evidence: declared by name, never measured).
