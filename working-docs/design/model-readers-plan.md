---
Created: 2026-12-29
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model readers: plan and order

Status: planned (owner, 2026-12-29). The direction: decouple the model readers
from the main code in 0.26.3, and maybe release them later as a package of their
own.

See also: [model-metadata-readers.md](model-metadata-readers.md) (why own
readers, what each must read, parity tests),
[releases-after-0-26-0.md](releases-after-0-26-0.md),
[hub-model-file-range-read.md](hub-model-file-range-read.md),
[model-metadata-extraction.md](model-metadata-extraction.md) (formats to add).

## Goal

A library that tells what a model file says about itself, from its header
only: no weights loaded, no code of the file run, no dependency outside the
standard library, a limit on every read. Pitloom is its first user; the SBOM
part (claims, provenance, messages) stays in Pitloom.

## Where we are

`pitloom.extract.ai_model.formats` is that library's start: 22 files, 5,300
lines, no import from the rest of Pitloom (tested).

| Format | Read by | Own reader in `formats/` | Left to do |
| :--- | :--- | :--- | :--- |
| Core ML, CRFsuite, TensorFlow Lite | own reader | yes | nothing for the move |
| GGUF | own reader | yes | the `gguf` package is still used for three tables: file type names, tensor type sizes, versions read |
| fastText | `fasttext` (native, loads the model) | layout check only | keep the arguments and labels the walk passes over |
| ONNX | `onnx` (whole protobuf) | no; the protobuf walker exists, from Core ML | the reader |
| Safetensors | `safetensors` | no | the reader; the header is JSON |
| PyTorch `.pt`, `.pth` | `fickling` | the opcode walker | the class name |
| Keras v3, PT2 | `zipfile` and JSON, in Pitloom modules | no | move; one bounded ZIP directory reader |
| NumPy | `numpy` | no | the reader; the header is a short Python literal |
| HDF5, Keras `.h5` | `h5py` (native) | no | decide last |

The libraries to drop take about 114 MB on disk (Python 3.13, Linux,
`h5py` 17 MB and `numpy` 56 MB of it), against 5,300 lines of ours.

## Order

Each step is one pull request or a few, keeps the SBOM the same on every
fixture, and is useful even if the next one is never done.

| Step | What | Release | Why here |
| :--- | :--- | :--- | :--- |
| 0 | Test ground: a parity helper (old library against new reader, field by field) and one hostile-file helper (time and memory bound) | 0.26.3 | every later step needs both |
| 1 | ONNX | 0.27.0 | closes the known bug that the whole protobuf goes into memory; the walker is there |
| 2 | fastText | 0.27.0 | closes the memory item (3.8 GB measured for a hostile file) by dropping the native load, rather than by tuning a cap |
| 3 | Safetensors | 0.26.3 | smallest; settles the shape of a reader's result |
| 4 | GGUF tables, NumPy | 0.26.3 | small; `gguf` goes, and `numpy` as far as HDF5 allows |
| 5 | PyTorch `.pt` | 0.26.3 | `fickling` goes; "top-level class" must match it on every fixture |
| 6 | ZIP directory reader, then Keras v3 and PT2 | 0.26.3 | one bounded reader in place of an object per entry |
| 7 | One public call | 0.26.3 | see below; only now are there enough formats to shape it well |
| 8 | HDF5: decide | after 0.26.3 | own reader, `pyfive`, a subprocess, or stay as it is |
| 9 | A package of its own: decide | after a release with step 7 in it | see below |
| 10 | New formats, one at a time | 0.27.0, then one by one | Core ML and OpenVINO first (owner, 2026-12-30: [next-formats-coreml-openvino.md](next-formats-coreml-openvino.md)), then SavedModel, Flax; each starts in `formats/` |
| 11 | Changing a file | last | another kind of risk; rules in [model-metadata-readers.md](model-metadata-readers.md#its-own-package-owner-2026-12-29) |

Steps 1 and 2 come with Core ML and OpenVINO in 0.27.0 (owner, 2027-01-02),
after steps 3 to 7.

A library leaves the `ai` extra and its own extra in the step that replaces
it, and stays in a test group for the parity test. That changes what users
install, so each such step says so in the CHANGELOG.

### Step 7: the public call

- `read(file, limits)` takes a path or a seekable binary file object and gives
  one frozen result: the format, how it was recognised, the format's own
  fields as they are, and what could not be read and why.
- A small common part beside the raw fields, only where formats truly agree:
  format version, producer, names, licence text as written, tensor count,
  parameter count, inputs and outputs. Never a guess to fill a gap.
- No SPDX, no claims, no log lines. Pitloom's adapters add those.
- A source is a file object, so a remote reader can be added outside the
  library, with its own rules on hosts and redirects.
- The same shape serves other finders (Magika, the Model Provenance Kit), so
  design it with the 0.26.3 item on one way to add findings.

### Step 9: when to make it a package

All of these:

1. step 7 has stood for one release with no change to its API;
2. two users outside the SBOM path are known;
3. no library listed below has closed the gap meanwhile.

Then decide the name, the repository, the licence (Apache-2.0 as now), and
whether Pitloom depends on it. Until then it costs nothing to stay a
subpackage: the isolation test keeps it ready to lift out.

## What exists already

From the owner's preliminary research, checked on 2026-12-29 at the projects'
pages, on PyPI and, where marked (code), in the installed package.

| Library | What it gives | For us |
| :--- | :--- | :--- |
| `onnx` 1.24.0, `onnxruntime` 1.32.0 | every field; parse the whole model or start a session | parity test only |
| `gguf` 0.19.0 (MIT) | key-value pairs and tensors; needs `numpy` | parity test only |
| `gguf-parser` 0.1.1 (Apache-2.0) | version, metadata, tensor infos; no dependency in use | last release 2024-05; reads a string of whatever length the file states (code), so not for unknown files |
| `safetensors` 0.8.0 | header, tensors | parity test only |
| `huggingface_hub` 2.8.0 (Apache-2.0) | the Hub's record of a repository; also reads a Safetensors header, local, or remote by range request up to 25 MB (code) | closest for Safetensors; no GGUF reader found (code) |
| `@huggingface/gguf` (JavaScript) | `metadata` and `tensorInfos` of a remote or local GGUF file | not Python; a good model of a small API |
| `gguf-parser-go` (MIT) | GGUF metadata, local or remote in chunks | not Python; compare its fields |
| Netron 9.4.2 (MIT) | the widest format list; JAX, GGUF, scikit-learn and others experimental | a viewer in JavaScript: its Python package starts and stops it and has no call that gives metadata (code); its parsers are a reference |
| AIMMX (Apache-2.0) | metadata inferred from a GitHub repository, not from a model file's header | archived 2026-10-12, not on PyPI |
| `model-card-toolkit` 2.0.0 (Apache-2.0) | writes model cards; does not read model files | archived 2024-09; not a reader |
| `modelscan` 0.8.8 (Apache-2.0), `fickling` 0.1.13 (LGPL) | findings on unsafe content, not metadata | another job; `fickling` for parity |
| Model Provenance Kit (Apache-2.0) | how alike two models are; its weight signals load the weights | another job; already an optional tool of Pitloom |

So, among these, none is a Python library that reads the metadata of many
formats from the header alone, with limits for hostile files. That is the gap,
and the reason to build it. The list is not a full survey: before step 9,
search again (PyPI, crates.io, Go, npm), also for ONNX and PyTorch readers that
avoid the whole parse.

Three points of that research are design rules here already:

- Embedded metadata is what a producer wrote, not proof: Pitloom records it as
  declared, with its source.
- No eager deserialisation: a pickle is walked, never loaded.
- Reading a remote file by ranges is cheap for Safetensors, whose first 8
  bytes give the header's length. It is a policy question first (which hosts,
  which credentials): [hub-model-file-range-read.md](hub-model-file-range-read.md).

## Risks

| Risk | Answer |
| :--- | :--- |
| Our reader misreads a specification | parity with the library on every fixture; fuzzing; the version accepted is stated |
| A format changes and we do not notice | an unknown version is refused with a message, never half read; the parity test in CI takes the library's newest release |
| Upkeep of many formats by one developer | only formats Pitloom needs; header fields only |
| The API is fixed too early | no package before step 7 has stood for a release |

## Ruled by the owner (2026-12-29)

1. ONNX and fastText (steps 1 and 2) go into 0.27.0, together with Core ML and
   OpenVINO (2027-01-02; 0.26.2 before).
2. Users outside the SBOM path: not sure yet, probably scanners and
   researchers. A paper may come of it:
   [model-metadata-mining-paper.md](model-metadata-mining-paper.md).
3. Remote files stay out of the library: the caller's part.
