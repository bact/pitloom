---
Created: 2026-12-16
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# AI model formats, recognised with no reader

See also: [AI model formats](ai-model-formats.md) for the formats Pitloom
reads, [source outcomes](metadata-provenance-source-outcomes.md) for the
record a model not read leaves, and
[AI model scan limits](ai-model-scan-limits.md).

Use this when a model is in the SBOM with its files and hashes and no
metadata, and you want to know why, or which files Pitloom lists as one
model.

## Formats with no reader

Pitloom recognises these formats and has no reader for them: the model is
listed by its file, its format and its hashes, and no fact is taken from
its content. The check is bounded (the leading 4 KiB of the file, never an
XML parser or a model library) and needs no extra. A file that fails its
second check is not of the format and is treated as any other file.

| Format | File | Recognised by |
| :----- | :--- | :------------ |
| Flax | `flax_model.msgpack` | exactly that name, and a first byte that opens a MessagePack map (`0x80`-`0x8f`, `0xde`, `0xdf`) |
| OpenVINO IR | `.xml` and a same-stem `.bin` | the `.xml` root element is `net` with a whole-number `version`, a `layers` element follows within the first 4 KiB, and the `.bin` is beside it |
| `rust_model.ot` | `rust_model.ot` | exactly that name, and the ZIP signature |

A file whose suffix names one format Pitloom reads (`x.onnx`, `x.pt`,
`x.safetensors`, `x.gguf`) is never one of these, whatever its bytes.
TensorFlow Lite and Core ML `.mlmodel` files are read, and a Core ML
`.mlpackage` directory ([below](#a-core-ml-package-is-read)): see
[AI model formats](ai-model-formats.md).

What the SBOM holds for such a model:

- **The model**: an `ai_AIPackage` named from the file's name, with the
  file's SHA-256 and SHA-512. For an OpenVINO IR the `.xml` is the model
  file, and the `.bin` is a file the package `contains` (relationship
  comment `Weights file of the model`), with its hashes.
- **Why it has no metadata**: one
  [source outcome](metadata-provenance-source-outcomes.md)
  in its provenance, `Outcome: failed | Reason: no-reader | Reason-Class: unable`. No install and
  no option changes it.
- **Nothing else of its content**: no parameter count, no tensor types,
  no format metadata, and no entry for any of them. A fact Pitloom did not
  take has no claim. Its format is a line of its `comment` (`Model file
  format: <format>`), with a claim of how Pitloom told it: by its bytes
  (TensorFlow Lite, OpenVINO IR, `Technique: format-signature`), or by the
  name the format gives its file (`flax_model.msgpack`, `rust_model.ot`;
  `Technique: conventional-file-name`, `Kind: artifact-name`, with a `Note`
  on the container its bytes open). The config and tokenizer files beside
  the model are read as for any other format
  ([files beside a model](ai-model-formats-companion-files.md)): what they
  state is all its entry holds beyond its name, format and hashes.

On stderr, one `INFO:` line per model says so
([`no-reader`](message-codes-model-formats.md#no-reader)).

A project or wheel scan, and `loom model` on a folder, find these models
by the names above (`flax_model.msgpack` and `rust_model.ot` exactly,
and an `.xml` only beside its same-stem `.bin`), and by the suffixes of
the formats Pitloom reads (`.tflite` and `.mlmodel` among them). The rule is
the same on each of them: an `.xml` with no same-stem `.bin` beside it is
not looked at.

`loom enrich FILE` writes a fragment that holds no file of the model, so
it lists none: it hashes no weights file of an OpenVINO IR, and its
`no-reader` line says `no fact taken from its content`.

## Beside a model Pitloom reads

A model folder often holds one model in several serialisations
(`model.safetensors` beside `flax_model.msgpack`, `rust_model.ot` and an
OpenVINO IR export). Files are one model when all of these hold:

- they are in the same directory;
- that directory's `config.json` is a Hugging Face model config: a JSON
  object with a `model_type` that is a string, or an `architectures` that
  is a list holding one, not empty (an application's `config.json` is not,
  nor `"model_type": ""` or `"architectures": []`, nor one that does not
  parse). It is read up to 4 MiB (the largest on the Hugging Face Hub,
  those of ImageNet-22k classifiers, are about 1.7 MB) and may open
  100,000 arrays and objects; a larger one is no evidence, said in one
  [`over-cap`](message-codes-files.md#over-cap) `WARNING:`
  (`not taken as evidence that the model files beside it are one model`);
- they are of different formats: two files of one format (a detector and
  a classifier, both `.mlmodel`) are two models.

Without that evidence each file is its own model. A project answers "is it
beside the model" from its build's file list, as the wheel built from it
does from its members. The grouping asks only that one question of
`config.json`; what the file states of the model is read apart
([files beside a model](ai-model-formats-companion-files.md)).

- **A file of a format with no reader, beside a model file Pitloom
  reads**, is not a second model. It is a file the model's package
  `contains` (relationship comment `Other serialisations of the model, not
  read`), with its SHA-256 and SHA-512, and its own `comment` names its
  format. The `.bin` of an OpenVINO IR is listed with it. No
  `no-reader` line is said for it. One `INFO:` per model says how
  many were listed
  ([`serialization-ambiguous`](message-codes-model-formats.md#serialization-ambiguous)).
- **That these files are one model is a judgement Pitloom makes**, and it
  can be wrong. The model's provenance says so in one entry,
  `other_serialization`, with `Method: synthesized | Technique:
  same-folder-grouping | Basis: inferred`
  ([what a model reader records](metadata-provenance-model-claims.md#files-judged-to-be-one-model)).
- **The model file that takes them** (the folder's primary) is the first
  by format, then by path: Safetensors, GGUF, ONNX, PyTorch, then the
  other formats by name. A GGUF file describes itself, not the folder's
  `config.json`, so it takes none. A second model file Pitloom reads is
  its own model, which a scan may relate to the first as a variant
  ([several serialisations](ai-model-formats.md#several-serialisations-of-one-model)).
- **Several formats with no reader and no model file Pitloom reads** are
  one model: the first by format name (Flax, OpenVINO IR,
  `rust_model.ot`), then by path, is its package and
  lists the others.
- **Naming one of them** (`loom model flax_model.msgpack`) makes it the
  model, as named: it is listed on its own, and one `INFO:` names the
  folder's model it is otherwise a file of.
- **`loom model FOLDER`**: a folder whose one model file is of a format
  Pitloom reads has that file as its target; the model
  directories and the files with no reader beside it are listed with it when grouped,
  else named in one
  [`target-ambiguous`](message-codes-targets.md#target-ambiguous) `INFO:`
  as not part of its model and not listed. A folder with no model file
  Pitloom reads counts its other models once: one is the target, two or
  more are ambiguous.

SPDX 3.0.1 has no relationship for "another serialisation of this model"
and no property for a file's model format, so the file is a plain
`contains` and its format is in its `comment`.

## Directory formats

Some formats are a directory, not a file. The directory is the model: its
package is named after it and `contains` every regular file in it, each
with its SHA-256 and SHA-512 (relationship comment `Files of the model
directory`). But for a Core ML package, no file in it is read for facts,
and its provenance holds one source outcome that names the directory, `Outcome: failed | Reason:
no-reader | Reason-Class: unable`, and the claim of its format, told by its marker file
(`Technique: format-signature`, `Location: Manifest.json`). One `INFO:`
per model says so ([`no-reader`](message-codes-model-formats.md#no-reader)).

| Format | Directory | Recognised by |
| :----- | :-------- | :------------ |
| Core ML package | named `*.mlpackage` | its `Manifest.json`: a JSON object with a string `fileFormatVersion`, an object `itemInfoEntries` and a string `rootModelIdentifier` |
| Compiled Core ML | named `*.mlmodelc` | its `metadata.json`: a JSON array whose first item has a string `metadataOutputVersion` |
| TensorFlow SavedModel | any | a `saved_model.pb` opening with the bytes `08 01 12`, or a `saved_model.pbtxt` opening with `saved_model_schema_version` or `meta_graphs` |
| Orbax checkpoint | any (a `CheckpointManager` step) | its `_CHECKPOINT_METADATA`: a JSON object with an `item_handlers` key |

### A Core ML package is read

`Manifest.json` names the package's model specification
(`rootModelIdentifier`, an entry of `itemInfoEntries` with a `path` under
`Data/`), and Pitloom reads it as it reads a `.mlmodel` file: the same
[fields](ai-model-formats-fields.md), the parameter count of an ML Program
among them. The facts are the package's: each claim's `Source` is the
directory, and its `Location` the specification's path in it, `#` and the
place in it (`Data/com.apple.CoreML/model.mlmodel#/specificationVersion`).
The manifest's `fileFormatVersion` is the property `package_format_version`.
The weight file is listed and hashed, never opened for facts: Pitloom does
not check that it holds the weights the specification names.

The path in the manifest is text a package's author wrote, so it is never
opened as written. One that is absolute, has a `..`, `.` or empty part, a
backslash, a colon or a NUL, or more than 15 parts is refused; each part of
any other must be an entry, spelt exactly so, of the directory before it,
and no linked directory is entered. The specification must be one of the
package's listed files. Where the specification cannot be read, the package keeps
its files and hashes, one `WARNING:`
([`model-unreadable`](message-codes-models.md#model-unreadable)) says why,
and the source outcome is `failed` (over a built-in limit it is `refused`,
with [`over-cap`](message-codes-files.md#over-cap)):

| The manifest's model file | Reason |
| :------------------------ | :----- |
| is no file of the package, or the path is refused | `source-malformed` |
| is a link out of the package (any link, in a Git URL's clone) | `file-unreadable` |
| is not one of its listed files (a project leaves it out of its distribution; past the walk's cap) | `file-unreadable` |
| cannot be opened, or a directory it is in cannot be listed | `file-unreadable` |
| is a Git LFS pointer (as in a Git URL's clone of a Hugging Face repository) | `lfs-pointer` |
| does not open as a Core ML specification, or does not parse | `source-malformed` |

A package is read where it is one directory on disk: named on its own
(`loom model`, `loom enrich`), in a folder, a project, the Hatchling hook
and a Git URL. One in a **wheel**, or that a build puts together from
several directories (Hatchling's `force-include`), is not: it is listed
with the source outcome `no-reader`, and its `INFO:` line says so.

A `.mlmodel` file in a package, named on its own, is read as its own model,
without the weight file; one `INFO:`
([`serialization-ambiguous/in-directory`](message-codes-model-formats.md#serialization-ambiguousin-directory))
names the package to use instead.

### Which files are the directory's

**The outermost model directory owns its files.** Once a directory is a
model directory, Pitloom looks for no other model inside it: every file
in it is one of its files only, with one comment. A model file inside it
(the `model.mlmodel` of an `.mlpackage`, an `.onnx`) is never a model of
its own, nor is a model directory inside it (a SavedModel in an
`.mlpackage`, an `.mlmodelc` in another): its files are the outer
directory's, and no read model file lists them. Each inner model directory
is named in one
[`serialization-ambiguous/nested`](message-codes-model-formats.md#serialization-ambiguousnested)
`INFO:`. Every route lists the same files: `loom model DIR`, `loom model
FOLDER`, a project, the Hatchling hook, the library and a wheel. To have
an inner directory or file as a model, name it on its own (`loom model
x.mlpackage/inner.mlmodelc`); named so, a SavedModel or Orbax directory is
a model directory only by the rule below.

A bundle (`.mlpackage`, `.mlmodelc`) is always a model directory. A
SavedModel or Orbax marker, in a directory of any name, makes it one only
when no model file Pitloom reads lies directly in it and it is no Python
package or project (`__init__.py`, `pyproject.toml`, `setup.py`,
`setup.cfg`). Otherwise the model file is read, and the marker's own files
(`saved_model.pb`, `fingerprint.pb`, `keras_metadata.pb`, `variables/`,
`assets/`; an Orbax step's `_CHECKPOINT_METADATA`, `_METADATA`,
`manifest.ocdbt`, `commit_success.txt`, `d/`, `ocdbt.process_N/` and its
item directories) are files of that model's package when its folder's
`config.json` is a Hugging Face model config (and the model file is not
GGUF), else left as they are, said in one
[`serialization-ambiguous/marker`](message-codes-model-formats.md#serialization-ambiguousmarker)
`INFO:` naming why.

- **The marker** is read bounded (256 KiB for a JSON one; over it the
  directory is not a model, said in one
  [`over-cap`](message-codes-files.md#over-cap) line), spelt exactly, and
  only as a regular file.
- **Its files**: `loom model DIR` lists at most 10,000 files and 16 levels
  down; past either, the files read are listed and one `WARNING:`
  ([`over-cap`](message-codes-files.md#over-cap)) names what was not. A
  link to a directory, or a Windows junction, is not followed. A version
  control directory (`.git`, `.hg`, `.svn`) directly in the model
  directory is not listed; one deeper in it (`sub/.git`) is, as any other
  directory. A link to a file is hashed only where its file is inside the
  model directory, or in the `blobs/` of the Hugging Face hub cache whose
  `snapshots/` the directory is in (`models--org--name/snapshots/<rev>/`
  linking into `models--org--name/blobs/`); never in a Git URL's clone.
  That exception holds only where the repository folder and its `blobs/`
  are the cache's own: when `models--org--name` or its `blobs/` is itself
  a link, its snapshot links are links out, said in one
  [`file-unreadable/linked-hub-repo`](message-codes-files.md#file-unreadablelinked-hub-repo)
  `WARNING:` per model (scan the model by its real path; a linked
  `~/.cache` or `HF_HOME` above the repository folder is fine). A
  link out of the directory is listed with no hash, its `comment` saying
  `not measured: link out of the model's directory, not followed`, and
  said in one
  [`file-unreadable/outside-model`](message-codes-files.md#file-unreadableoutside-model)
  `WARNING:`: hashing the file it leads to would let a directory confirm
  the content of any file you can read. So is a marker that links out:
  the directory is then not recognised by it. The same rule holds for the files
  beside a model (`config.json`, the tokenizer's files, another
  serialisation), with the model file's folder in place of the directory:
  nothing is read from such a link. Any other link, a dangling one
  included (one that loops counts as dangling, here and everywhere), a file that cannot be read and a Git LFS pointer are listed
  with no hash, and the element's `comment` says why. A project or
  wheel lists the files its own file list holds under the directory, and
  reads the marker that list places in it; a file its list reaches through
  a link out of the directory (a link to a file, or to a directory
  elsewhere) is no file of the model, said in the same `WARNING:`, once
  per link (the project's own file element of the path is kept, as its
  build ships it): a directory a Hatchling
  `force-include` assembles from several source directories is the model
  its wheel holds; a path the list holds twice under it (a list no build
  writes) is taken from the last, said in one
  [`file-discovery-conflict`](message-codes-file-discovery.md#file-discovery-conflict)
  `WARNING:`. `loom enrich DIR` lists none of them and reads and
  hashes none (its `no-reader` line says `the files in it not read`); of a
  Core ML package it reads the manifest and the specification.
- **Its name** is its own, however it is named: `loom model .`, by name or
  by absolute path give one SBOM. A Git URL whose repository root is the
  model names it by the repository (`.../x.mlpackage.git` is the bundle
  `x.mlpackage`); a URL that names none (`https://host/proj/.git`,
  `https://host/`) by the fixed name `model-directory`, never by the
  temporary clone's.
- **Beside a model file Pitloom reads**, with a Hugging Face
  `config.json`, the directory is another serialisation of that model: its
  files are files of that model's package, each `comment` naming the
  directory and its format. Beside no such model file it is its own model,
  also beside other directories (the encoder and decoder `.mlmodelc` of
  one pipeline are two models). Listed this way a directory is walked as
  on its own: the files read are listed, and a file that cannot be read,
  or more files or levels than a walk lists, is said in the same
  `WARNING:`.
- **Found**: `loom model DIR` on the directory, `loom model FOLDER` on the
  folder holding it (one model among its files and subdirectories, when no
  model file Pitloom reads is in the folder), a project, the Hatchling
  hook, a wheel (members under the directory) and a Git URL's folder. A
  scan does not look inside a model directory for more models.
- **Not recognised**: an Orbax checkpoint directory that is not a
  `CheckpointManager` step (no `_CHECKPOINT_METADATA`).

SPDX 3.0.1 cannot say that a directory is the model, so the package
`contains` each file, named by its path from the directory's parent
(`tiny.mlpackage/Manifest.json`).
