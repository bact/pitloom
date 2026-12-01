---
Created: 2026-11-30
Last-Modified: 2026-12-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# AI model formats, recognised and grouped

See also: [AI model formats](ai-model-formats.md) for the formats Pitloom
reads, [AI model formats, fields read](ai-model-formats-fields.md) for what
each holds, and
[AI model formats, Hugging Face Hub](ai-model-formats-hugging-face.md) for the
config files beside a model file.

Use this when you want to know which formats Pitloom recognises but does not
read, and how the files and directories of one model, kept in several
serialisations in a folder, are grouped under one package.

## Recognised, not read

These formats are recognised, and listed as a model with the facts the files
beside them state, but Pitloom has no reader for them (Core ML `.mlmodel` and
TensorFlow Lite have one, in
[AI model formats](ai-model-formats.md#how-a-file-is-recognised), and are
no longer here): no weight, tensor
type or format metadata is parsed. The check is bounded (the leading 4 KiB of
the file, never an XML parser or a model library), needs no extra, and a file
that fails its second check is not this format and is treated as any other
file. Run on the model, `loom model` says one `INFO:` line per model
([`reader-missing`](message-codes-model-formats.md#reader-missing)).

| Format | File | Recognised by | The name alone is |
| :----- | :--- | :------------ | :---------------- |
| Flax | `flax_model.msgpack` | exactly that name, and a first byte that opens a MessagePack map (`0x80`-`0x8f`, `0xde`, `0xdf`) | declared: the entry says the format was named, not proved |
| OpenVINO IR | `.xml` and a same-stem `.bin` | the `.xml` root element is `net` with a whole-number `version` (IR v10, v11), a `layers` element follows within the first 4 KiB, and the `.bin` is beside it | not enough (an `.xml` without its `.bin` is not a model) |
| `rust_model.ot` | `rust_model.ot` | exactly that name, and the ZIP signature | declared, as above |

What the entry records, and what it does not:

- **Recorded**: the file's name, its format and its measured SHA-256 and
  SHA-512; the model type, architecture, family, hyperparameters and
  tokenizer from `config.json`, `generation_config.json` and the tokenizer
  files in the same folder, and the base models and datasets of a model card
  (with `--enrich`), exactly as for a Safetensors file; for an OpenVINO IR the
  `.xml` is the model file, and the `.bin` weights file is a file the model
  package `contains`, with its digests.
- **Not measured**: the parameter count, the tensor data types (`quantization`)
  and the format's own metadata. Each says `Evidence: not_measured | Reason:
  reader-missing` in the provenance, and none is guessed.
- **Declared by name**: for Flax and `rust_model.ot` the `format`
  provenance entry says `Evidence: declared`: the format comes from the file
  name and a few leading bytes, never from the weights.
- **Not read from a wheel's members**: as for every format, the files beside a
  model inside a wheel are not read, so a wheel entry has no
  [sidecar](ai-model-formats-hugging-face.md#sidecar-files) facts;
  its `.bin` is the one the wheel lists. A `.bin` that is a Git LFS pointer is
  listed with no hash, its `comment` saying so.

A project or wheel scan, and `loom model` on a folder, find them by the names
above (`flax_model.msgpack` and `rust_model.ot` exactly, and an `.xml` only
beside its same-stem `.bin`). These formats only ever add
an entry: a model Pitloom reads is listed and read exactly as before, wherever
they lie.

### Beside a model Pitloom reads

A model folder often holds one model in several serialisations
(`model.safetensors` beside `flax_model.msgpack`, `rust_model.ot`, a
`model.tflite` export and a `model.mlmodel`). Files are one model when they
are in the same directory, that directory's `config.json` is a Hugging Face model config (a JSON object
with a string `model_type` or a list `architectures`; an app's
`config.json` is not, nor one that does not parse), and they are of
different formats: two files of one format (a detector and a classifier,
both `.tflite` or both `.mlmodel`) are two models. Without that evidence each file is its own
model, as above. A project answers "is it beside the model" from its build's
file list, as the wheel built from it does from its members.

- **A file of these formats beside a model file Pitloom reads** (not a
  `.tflite` or `.mlmodel`: next bullet) is not a
  second model: it is a file the model's package `contains` (relationship
  comment `Other serialisations of the model, not read`), with its measured
  SHA-256 and SHA-512, and its own `comment` names its format and how it was
  recognised, declared by name or measured. Its `.bin`, for an OpenVINO IR,
  is listed with it. No `reader-missing` line is said for it: the model's
  facts come from the file that was read. One `INFO:` per model says how many
  were listed
  ([`serialization-ambiguous`](message-codes-model-formats.md#serialization-ambiguous)).
- **A `.tflite` or `.mlmodel` file beside a model file Pitloom reads** (when
  the folder's `config.json` makes them one model), which Pitloom reads too,
  has two modes. A project, wheel or build hook SBOM reads it as its own
  package (variants below). `loom model DIR` and `loom model FILE` list one
  model, so it stays a file of the primary's package with its digests, not
  read, as before Pitloom read the format (its `comment` says it is of a
  format Pitloom reads and how to read it), said in the same
  `serialization-ambiguous` line; one that does not parse says nothing there.
  Name the file itself (`loom model model.tflite`, `loom model model.mlmodel`)
  to read it as the model. Beside a model file of a suffix Pitloom reads, such
  a file is never the folder's primary in `loom model`.
- **The model file that takes them** (the folder's primary) is the first by
  format, then by path: Safetensors, GGUF, ONNX, PyTorch, then the other
  formats by name (so a read `.mlmodel` comes before an HDF5, Keras or
  TensorFlow Lite file). A GGUF file describes itself, not the folder's
  `config.json`, so it takes none. A second model file Pitloom reads stays its
  own model, as before.
- **Two or more model files Pitloom reads** there stay one package each. In
  a project, wheel or build hook SBOM, the primary's package gains one
  `hasVariant` relationship to the package of each other file whose format
  is met once there and whose name is evidence too: the same stem as the
  primary's (`model.safetensors` and `model.onnx`), or both names among the
  Hugging Face conventional weight file names Pitloom reads
  (`model.safetensors`, `tf_model.h5`, `model.onnx`, `model.h5`,
  `model.keras`, `model.pt`, `model.pth`, `model.tflite`). So a trainer's
  `optimizer.pt`, `scheduler.pt` or `rng_state.pth` beside `model.safetensors`
  is no variant. Core ML has no conventional name (`exporters` writes an
  `.mlpackage`): `model.mlmodel` beside `model.safetensors` is a variant (one
  stem), but `coreml_model.mlmodel` is its own package with no link. Its
  `comment` says it is inferred, not measured, and names both formats and the
  basis. Only Safetensors, ONNX, PyTorch, PT2, HDF5, Keras, TensorFlow Lite
  and Core ML `.mlmodel` files count: a GGUF file is no variant (it describes
  itself), nor is a NumPy, fastText or CRFsuite file, nor is anything when the
  primary's own format is met twice (a sharded checkpoint). `loom model` lists
  one model, so it draws none.
- **Several of these formats with no model file of a suffix Pitloom reads**
  are one model. In `loom model`, the first by format name (Core ML
  `.mlmodel`, Flax, OpenVINO IR, `rust_model.ot`, TensorFlow Lite), then by
  path, is its package and lists the others; a `.mlmodel` or `.tflite`
  taking the package is read. In a project, wheel or build hook SBOM, a
  `.mlmodel` or `.tflite` is a model file Pitloom reads and takes the others
  (bullets above), whatever the name order: `flax_model.msgpack` beside
  `model.tflite` is a file of the TensorFlow Lite model there, but
  `loom model DIR` lists `model.tflite` under Flax. A lone file is its own
  model.
- **Naming one of them** (`loom model flax_model.msgpack`) makes it the
  model, as named: it is listed on its own, and one `INFO:` names the
  folder's model it is otherwise a file of. Naming the model file Pitloom
  reads lists it exactly as before, with the files grouped under it.
- **`loom model FOLDER`**: a folder whose one model file is of a format
  Pitloom reads has that file as its target, as before; the files and model
  directories of formats it does not read beside it, and a `.tflite` or
  `.mlmodel` that is not a file of its model, are listed with it when
  grouped, else named in one
  [`target-ambiguous`](message-codes-targets.md#target-ambiguous) `INFO:` as
  not part of its model and not listed. Two or more such files are ambiguous,
  as before. A folder with none counts its unread models once.

### Directory formats

Some formats are a directory, not a file. The directory is the model: its
package is named after it and `contains` every regular file in it, each with
its measured SHA-256 and SHA-512 (relationship comment `Files of the model
directory`); no weight is parsed, and one `INFO:` per model says so
([`reader-missing`](message-codes-model-formats.md#reader-missing)). A model
file inside it of a format Pitloom recognises (the `model.mlmodel` of an
`.mlpackage` or `.mlmodelc`, though Pitloom reads a `.mlmodel` named on its
own) is one of its files, never a model of its own; one of a format with a
suffix of its own that Pitloom reads (an `.onnx`) is read as its own model too,
as before.

| Format | Directory | Recognised by |
| :----- | :-------- | :------------ |
| Core ML package | named `*.mlpackage` | its `Manifest.json`: a JSON object with a string `fileFormatVersion`, an object `itemInfoEntries` and a string `rootModelIdentifier` |
| Compiled Core ML | named `*.mlmodelc` | its `metadata.json`: a JSON array whose first item has a string `metadataOutputVersion` |
| TensorFlow SavedModel | any | a `saved_model.pb` opening with the bytes `08 01 12`, or a `saved_model.pbtxt` opening with `saved_model_schema_version` or `meta_graphs` (declared by name) |
| Orbax checkpoint | any (a `CheckpointManager` step) | its `_CHECKPOINT_METADATA`: a JSON object with an `item_handlers` key |

A bundle (`.mlpackage`, `.mlmodelc`) is always a model directory. A
SavedModel or Orbax marker, in a directory of any name, makes it one only when
no model file Pitloom reads lies directly in it and it is no Python package or
project (`__init__.py`, `pyproject.toml`, `setup.py`, `setup.cfg`). Otherwise
the model file is read as before, and the marker's own files (`saved_model.pb`,
`fingerprint.pb`, `keras_metadata.pb`, `variables/`, `assets/`; an Orbax
step's `_CHECKPOINT_METADATA`, `_METADATA`, `manifest.ocdbt`,
`commit_success.txt`, `d/`, `ocdbt.process_N/` and its item directories) are
files of that model's package when its folder's `config.json` is a Hugging
Face model config (and the model file is not GGUF, which describes itself),
else left as they are, said in one
[`serialization-ambiguous/marker`](message-codes-model-formats.md#serialization-ambiguousmarker)
`INFO:` naming why; so they are, said after the read, when that model file
gives no entry. Listed beside a model file Pitloom reads, a model directory
or a marker's files add no `WARNING:`: when a file cannot be read, or more
files or levels lie there than a walk lists, none of them is listed, and one
`INFO:` says why.

- **The marker** is read bounded (256 KiB for a JSON one; over it the
  directory is not a model, said in one
  [`over-cap`](message-codes-files.md#over-cap) line), spelt exactly, and only
  as a regular file.
- **Its files**: `loom model DIR` lists at most 10,000 files and 16 levels
  down; past either, one `over-cap` line names what was not listed. A link to
  a directory, or a Windows junction, is not followed, nor a version control
  directory (`.git`, `.hg`, `.svn`); a link to a file is hashed wherever its
  file is, as every local read follows it (a Hugging Face cache's
  `snapshots/` link into `blobs/`), and never in a Git URL's clone. Any
  other link, a dangling one included, a file that cannot be read and a Git
  LFS pointer are listed with no hash and their element's `comment` says why.
  A project or wheel lists the files its own file list holds under the
  directory.
- **Its name** is its own, however it is named: `loom model .`, by name or
  absolute give one SBOM; a Git URL whose repository root is the model names
  it by the repository, and reads no sidecar beside the clone.
- **What it states**: the config, tokenizer and card files *beside* the
  directory (in its parent folder), as for a model file. A compiled Core ML
  model's `metadata.json` also gives its Core ML specification version and the
  `coremltools` version that wrote it, declared; its `author`, `license` and
  `version` are not taken (real files put pointers to a model card there).
- **Beside a model file Pitloom reads**, with a Hugging Face `config.json`,
  the directory is another serialisation of that model: its files are files of that
  model's package, each `comment` naming the directory and its format. Beside
  no read model file it is its own model, also beside other directories (the
  encoder and decoder `.mlmodelc` of one pipeline are two models). A Core ML
  bundle beside the folder's Core ML `.mlmodel` is its own model too: files of
  one format family are never serialisations of each other, so a project or
  wheel lists two packages, and `loom model DIR` says two models, refused
  with [`model-ambiguous`](message-codes-models.md#model-ambiguous): name one.
- **Found**: `loom model DIR` on the directory, `loom model FOLDER` on the
  folder holding it (one model among its files and subdirectories, when no
  model file Pitloom reads is in the folder), a project,
  the Hatchling hook, a wheel (members under the directory) and a Git URL's
  folder. A scan does not look inside a model directory for more models.
- **Not read**: the sidecars of an export subfolder (`coreml/fill-mask/` holds
  none) are not looked for higher up, and an Orbax checkpoint directory that
  is not a `CheckpointManager` step (no `_CHECKPOINT_METADATA`) is not
  recognised.
