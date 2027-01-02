---
Created: 2026-12-03
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom known limitations: AI models

See also: [known-limitations.md](known-limitations.md) (the general
cases and the index of these pages) and `../SKILL.md` ("Known limitations",
which holds the rule for each case: say so plainly, do not paper over it).

## Contents

- [AI model formats](#ai-model-formats)
  - [Models not read, or read in part](#models-not-read-or-read-in-part)
  - [Files that are not models](#files-that-are-not-models)
  - [Files beside the model](#files-beside-the-model)
  - [What each reader records](#what-each-reader-records)
  - [Git URLs and Hugging Face models](#git-urls-and-hugging-face-models)
  - [Producer and parameter count](#producer-and-parameter-count)
  - [Names, labels and escaped text](#names-labels-and-escaped-text)
  - [Model type and reading values back](#model-type-and-reading-values-back)
  - [Scan settings and limits](#scan-settings-and-limits)

## AI model formats

Formats, suffixes and header checks:
<https://bact.github.io/pitloom/ai-model-formats/>; what counts as a model:
<https://bact.github.io/pitloom/ai-model-scan-limits/#what-is-a-model>. A
`.bin` or `.model` file without a format's magic (or text that only opens
with `GGUF` or `lCRF`), and a Python path-configuration `.pth`, are silently
not models (other tools use those suffixes).

### Models not read, or read in part

A **stub** is an `ai_AIPackage` whose
provenance has a source outcome of the model file itself
(`Source outcome/1: Source: <the model file> | Kind: artifact-content | ...`)
with `Outcome: refused` or `Outcome: failed`, whatever the reason, unless its `Note` names
`cisco-ai-provenance-kit` (a Model Provenance Kit run, not the read). It has no `ai_*`
property but those the config files beside it give (their entries name
`config.json` or `generation_config.json`), and can have a `model_format` entry
of `Kind: artifact-content` (`Technique: format-signature`: the file's first
bytes, not a read); its `name` is the file's stem
(`Technique: file-name-stem`). A `comment` citing the README (`--enrich`,
`Source: README.md | Kind: card`) does not make it read. The stderr line says why
and ends in its code, which `messages.md` indexes (the page it links says what it means, what
Pitloom did, what to tell the user):

- A stub: `[reader-unsafe]` (the wheel gate, one `INFO: AI models in a wheel
  in these formats are listed without metadata ...: onnx; pass
  --trust-model-files ...` per scan; `[reader-unsafe/remote]` for a model or
  project from a Git URL or a wheel from a PyPI URL, one per SBOM),
  `[library-missing]`, `[library-unusable]`,
  `[model-unreadable]`, `[file-unreadable]`, `[no-reader]` (a format Pitloom
  recognises and does not read, such as Flax or OpenVINO: no install and no
  flag changes it) or an `[over-cap]` variant (`... max-model-extract-bytes cap;
  metadata not read [over-cap/model-extract-size]` is the 512 MiB ceiling of a wheel scan,
  `... metadata not read [over-cap/reader-model-limit]` a built-in limit of the
  format's reader, `WARNING: ... model-scan budget cap; ...` the per-wheel
  budget). A stub's provenance says the same in a source outcome
  (`Source outcome/1: Source: <path in the wheel> | Kind: artifact-content |
  Container: <wheel file name> | Outcome: refused | Reason: reader-not-run | Reason-Class: policy`,
  or `over-model-extract-size`, or `over-reader-model-limit | Note: <limit>`;
  a failed read: `Outcome: failed | Reason: source-malformed | Reason-Class: fault`,
  `format-unsupported`, `file-unreadable`, `lfs-pointer`, `no-reader`,
  `tool-missing` or `tool-incompatible`; a Model Provenance Kit run that did not finish:
  `tool-failed`; a kit report of no weight signals: `Outcome:
  inconclusive | Reason: no-weight-signals | Reason-Class: inconclusive`, and a scan
  with no weight fingerprints installed, and no compare run: `Reason: no-reference`; a compare whose base model is
  not cached: `Outcome:
  refused | Reason: not-cached | Reason-Class: policy`; a kit run that cannot be of the model or a
  base model: `refused | Reason: tool-not-applicable | Reason-Class: unable`; a Git URL's file: its path in the repository,
  `Container` the repository's URL); a stub after the per-wheel budget has
  none.
- A model that was read with a part left out or cut at a built-in limit
  (lists past 1000 entries, a long name, a GGUF header over a bound): one
  `WARNING:` per limit ending in `[over-cap/reader-field-limit]`, and one
  source outcome for the file (`Outcome: partial | Reason:
  over-reader-field-limit | Reason-Class: limit | Note: per field, entry limit 1000`, each limit
  reached in the `Note`). It is no stub: its other fields are as read.
- A model that was read whose weights Pitloom does not count (a Core ML
  neural network, pipeline or classical model; an ML Program with
  compressed weights) has no parameter count, with no line on stderr: its
  source outcome is `Outcome: partial | Reason: format-unsupported | Reason-Class: unable` (the
  model type in `Note`) or `Reason: weights-undecoded`. Say the count is
  not recorded, never that the model has no weights.
- With `--scan-model-usage`, a source outcome whose `Source` is a `.py` file and
  whose `Note` starts `usage scan` is of that script, not of the model, which is
  no stub for it: the script was not read, or not in full, so whether it uses
  the model is not known. Say so, never that nothing uses the model; the 10th
  of one cause ends in the number of the others (`; 990 more files`).
- A Core ML `.mlpackage` is read on disk only: in a wheel it is listed by its
  files (`[no-reader]`). Its count comes from the specification: Pitloom does
  not check that the weight file is whole.
- A GGUF header over a bound is read in part, with one `WARNING: ... cap;
  fields from <key> on and the tensor shapes not read [over-cap/reader-field-limit]` (`pair
  <N>`, counted from 1, when the key is over a bound or empty; `pair <N>
  length as declared` for an array of an empty key): the fields before it
  are recorded, no parameter count, and the artifact-metadata annotation
  is `truncated` when pairs are left unread. An array cut there
  keeps its length as declared (`Asserter: originator | Technique:
  stated-count | Basis: declared`, as the length of every array of
  numbers or booleans: the count the array states, no element counted).

A model whose read fails is a stub, never dropped, with the same `WARNING:`
from a scan and from `loom model FILE` (exit 0).

You explain and relay the advice; you never run the fix, install an extra,
add `--trust-model-files` or raise a cap.

### Files that are not models

- No `ai_AIPackage`, the file is no model: `[model-wrong-format]` (not for a
  format with no signature, such as ONNX: `[model-unreadable]` and a stub), or a Git
  LFS pointer (`[lfs-pointer]`, `[lfs-pointer/shipped]`,
  `[lfs-pointer-malformed]`). A Git LFS pointer is a small placeholder file
  that stands in for the real content in a repository: Pitloom lists it by
  the SHA-256 the placeholder states (no SHA-512, no content type) and never
  reads or downloads the content.

### Files beside the model

- A model on disk (not GGUF or NumPy, not a trainer's `optimizer.pt`,
  `scheduler.pt`, `scaler.pt` or `rng_state[_<n>].pth` in any letter case,
  not a member of a wheel or sdist, not one whose own read failed or went
  over a limit) takes what
  its file does not state from the Hugging Face files of its own directory
  (all of it when its library is missing, `[library-missing]`, or its reader
  is not run on a Git URL's file, `[reader-unsafe/remote]`):
  type, architecture and hyperparameters from `config.json` and
  `generation_config.json`, the properties `tokenizer_class`,
  `tokenizer_max_length` and `tokenizer_vocabulary_size` from `tokenizer_config.json` and
  `tokenizer.json`. Those files and the other tokenizer files are files the
  package `contains` (`Configuration and tokenizer files of the model`);
  `config.json` and `generation_config.json` are also its `hasMetadata`.
  `loom enrich` reads none of them.
  One that gave nothing says one `WARNING:` (`[json-malformed]`,
  `[file-unreadable]`, `[file-unreadable/not-utf8]`, or
  `[over-cap/reader-model-limit]` above 4 MiB,
  64 MiB for `tokenizer.json`) and leaves a source outcome on the model (`Source:
  config.json | Kind: companion-file | Container: <folder> | Outcome:
  failed | Reason: source-malformed | Reason-Class: fault`; over a limit: `refused |
  Reason: over-reader-model-limit | Reason-Class: limit`). The model is kept as its own file
  states it: tell the user which file gave nothing; do not edit it.

### What each reader records

- A file-named entry with other properties was read: NumPy, fastText,
  CRFsuite and classic PyTorch carry no model name, nor does an ONNX file
  whose `graph.name` is a tool's default (`main_graph`, `merged`, ...) or
  its writing tool's name (`spox_graph` from `spox`).
- Keras v3 (`.keras`) gives the class (`ai_typeOfModel`), name,
  scalar config entries (`ai_hyperparameter`), input shape, the Keras version
  (provenance only) and, as properties in the artifact-metadata annotation,
  `date_saved` (no time zone, so no release time), `layer_count`, `optimizer`,
  `loss`, `metrics` and the archive member list. A `config.json` `metadata`
  object (description, author, version, licence) is a convention of some
  exporters, not a Keras field: it is not read, so no description, version or
  licence comes from it, and the weights are not opened (no parameter count).
  A member that does not parse is one `WARNING: ... [model-field-unreadable]`
  and the other member is still read; an absent, `null` or `{}`
  `compile_config` is a model not compiled, silently.

### Git URLs and Hugging Face models

- A model from a Git URL, named or in a Git project's build file list, in a
  format whose reader is not run on a download (fastText, GGUF, HDF5, ONNX,
  PyTorch `.pt`/`.pth`) has a name, format and hash, and what the config and
  tokenizer files beside it state (not GGUF, not a trainer's state file)
  (`[reader-unsafe/remote]`); a local project directory reads such models in
  place, ungated. Only the folder a URL names is searched, not its
  subfolders; a copy of an ONNX, Keras, PyTorch, PT2 or NumPy `.npz` model renamed to
  `x.dat`, or a Keras archive named `.zip`, or a `pytorch_model.bin`, is not
  recognised as a model by its content.
- A Hugging Face model is read from its card, configuration files and Hub
  information: no model file is opened, so a repository whose weights are a
  `.keras` file has no Keras-derived field, no format and no hash. Download
  the file and run `loom model <file>` for those, or give the file's Git URL
  when the repository is on a Git host. A model id or URL the Hub does not
  know (or a private one read without a token) is an `ERROR:`, no SBOM, exit
  1 (`[input-not-found/hub]`: relay its `HF_TOKEN`/`hf auth login` advice;
  never sign in for the user); a gated model is read. The same code with `gave
  no usable answer about a model of that id` means nobody knows whether there is
  such a model, and the target reads as a path: ask whether it was mistyped, or
  give the URL the line names. Any other failed Hub
  information request (a dataset the card lists included) is one `WARNING:` that
  names what is lost (`[access-denied]`, `[download-network-failed]`,
  `[download-timeout]`, `[offline-unusable]` or `[hub-response-invalid]`); a
  model read with no revision says `the Hub stated no revision`
  (`[hub-revision-unpinned]`) once per read, and a later run can read other files.
  A URL naming a revision other than `main` (`/tree/<rev>`, `/blob/<rev>/...`)
  is read at the default branch, said by `[hub-revision-unpinned/url]`: tell
  the user the SBOM is not of that revision. An id breaking the Hub's rule
  (`a/b--c`) is refused in a URL (`[hf-url-invalid]`) and is a local path bare.
  Also refused: a site page's URL (`huggingface.co/docs/hub`) and a bare id on a
  reserved first part (`docs/hub`, `kernels/gemm`) with no such local path
  (to `loom project`, `[input-not-found]`): ask whether a local path was
  mistyped; a Space, dataset or kernel needs its full URL. An `owner/name` id
  typed in another letter case is named as the Hub spells it
  (`[url-moved/hub-id-case]`); `https://hf.co/gpt2` (no owner) is refused. A
  moved model keeps the id given (`[url-moved/hub-id]`): tell
  the user the new id, which they then give in every run and registry entry.
  When the Hub does not answer (no commit, no version), its document id,
  PURL commit and every spdxId no ID registry pins differ from an answered
  run's (a registry can pin the model's).

### Producer and parameter count

- Producer and parameter count (`ai_AIPackage`): `originatedBy` holds one
  generic `Agent` (name only) per name a structured field states (ONNX
  `model_author`, split on commas, so `Doe, Jane` becomes two; PT2
  `extra/author`; GGUF `general.author`, `general.organization`; Safetensors
  `modelspec.author`; the TensorFlow Lite and Core ML `author`; the Hub
  repository owner, provenance
  `Location: #/author | Asserter: other-party`: the Hub's record, not a
  claim of authorship).
  `suppliedBy` is set only on the Hub route, to the same repository owner
  (the distribution source); no model file format sets it, and a model never
  inherits the main package's. A GGUF `general.organization` is
  often guessed by the llama.cpp converter from the base model's
  `_name_or_path` (a fine-tune can name the base model's organisation):
  Pitloom reads it as stated, and the Hub route names the repository owner
  instead, so one model can show two producers by route. The count is the
  `ai_hyperparameter` entry `parameters`, a decimal integer, with a `comment`
  line saying it is not a hyperparameter (SPDX 3.0.1 has no model-size
  property): the sum of the elements of the tensors
  (`Technique: tensor-element-sum | Basis: declared`: summed from the shapes
  the file states, no tensor read) for GGUF, Safetensors, ONNX, TensorFlow
  Lite, a Core ML ML Program and PT2 (the
  sizes its weights config states), or the Hub's own sum
  (`safetensors.total`, else `gguf.total`; its provenance says `Asserter:
  other-party | Basis: detected`); for CRFsuite, its
  feature count (`Asserter: originator | Technique: stated-count |
  Basis: declared`: the count the file states, taken as it is). It counts
  all stored tensors, so buffers (attention masks, shape constants) and tied
  weights stored twice are in it (PT2 stores and counts a tied weight once;
  a Core ML ML Program's strides, axes, masks and other settings are left out),
  and packed or quantised weights (GPTQ, AWQ,
  bitsandbytes, ONNX `MatMulNBits`) under-count: not the "trainable
  parameters" of a model-size figure, and a Hub total may cover only part of
  a multi-component repository. No count is normal for a GGUF split
  over files (`split.count` above 1) and an empty model (a split GGUF keeps
  its producer); neither value is read from PyTorch classic, Keras, HDF5,
  NumPy and fastText (CRFsuite has a count, no producer); a Safetensors file
  with no `modelspec.author` has no producer; a Safetensors shard counts its
  own file only. In a wheel or a Git URL's repository, a GGUF or ONNX
  model gets neither without `--trust-model-files` (the gate leaves it a stub); PT2 and Safetensors are
  read. Stderr, one `WARNING: FORMAT=<fmt> FILE=<path>:` line each: a
  hostile or malformed shape, or a count over 10^15, gives no count
  (`... parameter count not recorded`, `[parameter-count-invalid]` or
  `[over-cap/reader-field-limit]`, the count then a `Basis: not-measured |
  Reason: over-reader-field-limit | Reason-Class: limit` claim); an ONNX `model_author` is cut at
  1000 distinct names (`larger than the 1000-entry per-field cap; the first
  1000 kept in originators`) and read to at most 16016 non-empty parts,
  repeats included (`larger than the 16016-part model-author cap; rest of
  model_author not read`); a model's own
  `parameters` hyperparameter gives way to the count (`hyperparameter
  parameters replaced by the parameter count`, `[hyperparameter-conflict]`:
  nothing to do). Detail:
  <https://bact.github.io/pitloom/ai-model-formats/#producer-and-parameter-count>
  and <https://bact.github.io/pitloom/ai-model-formats/#what-the-count-counts>.

### Names, labels and escaped text

- A name ending `...~` and 8 hex digits was cut at 1024 characters (code
  points), the digest of the whole name keeping two long names apart: the
  model's own name, or its file name stem, whichever is shown, and its
  base model, dataset and dataset creator names, and the model originator
  names. A dataset's registry key, and a base model's or dataset's `spdxId`,
  use the same cut name (a model with a file is keyed by its path instead; a
  base-model stub is never in the registry); a generic `Agent`
  (originator, supplier, dataset creator) has an id carrying its name,
  `Agent-<name>-1` (`--update-id-registry` records it by name, but nothing
  looks it up).
  `WARNING: FORMAT=<fmt> FILE=<path>: larger than the 1024-character name
  cap; model name cut` (or `base model name`, `dataset name`, `dataset
  creator name`, `model originator name`, the last one warning once per
  model however many names are cut).
- A `\udXXX` in a name or value was a lone surrogate in the file (a JSON
  or YAML `"\ud800"`), which UTF-8 cannot hold: `WARNING: FORMAT=<fmt>
  FILE=<path>: lone surrogates written as \uXXXX [text-malformed]`
  (`messages.md` links the page that says what to tell the user).
- A CRFsuite or fastText model with no `label` but a `num_labels` (or a
  shape in the `output` of `ai_informationAboutApplication`) had a label
  over 4 KiB: then none is recorded, and a CRFsuite model gets no
  generated description. `WARNING: FORMAT=<fmt>
  FILE=<path>: larger than the 4096-byte label cap; no label recorded`. A
  CRFsuite description shows at most 20 labels of 64 characters each, by design.
- `\u202e`, `\ufeff` and the like in a name, description, type,
  hyperparameter, `ai_informationAboutApplication`, a reference, a
  licence, a Hugging Face base model or dataset, or a model's provenance
  `comment` or Annotation `statement` (a key or file name it records;
  for enrichment, text from a README or model card) are escaped
  invisible, bidi or control characters, a URL percent-encoded (U+202E
  can make `txt.exe` read `exe.txt`):
  `WARNING: FORMAT=<fmt> FILE=<path>: invisible or bidi control characters
  written as \uXXXX in <properties> [text-unsafe]`. The escape is not reversible on its own:
  a `\u202e` the file held as text looks the same, so check the
  `artifact-metadata` annotation's `metadata` (kept as read; not every
  field, e.g. an ONNX graph name) or the model file, and for an
  enrichment `statement` the README or model card. Which fields are escaped:
  <https://bact.github.io/pitloom/metadata-reading-back/>. Every other
  agent, tool, licence, relationship and creation comment of the document is
  escaped the same way, one line per element: `WARNING: ELEMENT=<spdx-id>:
  invisible or bidi control characters written as \uXXXX in <properties>
  [text-unsafe]`; a fragment merge escapes each fragment as it loads it:
  `WARNING: Merge: ELEMENT=<spdx-id> FILE=<file>: invisible or bidi control
  characters written as \uXXXX in <properties> [text-unsafe]`.

### Model type and reading values back

- `INFO: FORMAT=<fmt> FILE=<path>: no SPDX 3.0.1 property: model-architecture
  (written in ai_typeOfModel) [field-not-recordable]`, once per model: the
  architecture has no property of its own, so it is recorded beside the model
  type. Expected, not a problem; mention it when the user asks where the
  architecture is.
- No `ai_typeOfModel` on an ONNX or NumPy model: neither format has a
  type-of-model field, and a type is written only when it is observed in
  the file, so it is left unset, silently. An ONNX graph gets one only when
  it is one ONNX-ML (`ai.onnx.ml`) model and nothing else: its model
  operators all give one word, `linear model` (`LinearClassifier`,
  `LinearRegressor`), `support vector machine` (`SVMClassifier`,
  `SVMRegressor`) or `tree ensemble` (`TreeEnsemble`,
  `TreeEnsembleClassifier`, `TreeEnsembleRegressor`), and every other node
  only prepares data (another ONNX-ML operator such as `Scaler` or
  `ZipMap`, or `Identity`, `Cast`, `Reshape`, `Flatten`, `Squeeze`,
  `Unsqueeze`, `Concat`, `ArgMax`). A neural network ending in an ONNX-ML
  head, or two kinds in one graph, gets no type. Its provenance names the
  first model node (`Location: /graph/node/<i>/op_type`, `Technique:
  code-lookup`, `Basis: declared`). No architecture is guessed from other operators, and the
  ONNX-ML opset import alone does not count. To record a type the file
  does not state, see `sbom-enrich`.
- Reading values back from the `artifact-metadata` annotation (`/1`):
  collections (`label`, shapes) are JSON arrays, scalars are text, and
  `value_type` names the type of each (`integer`, `float`, `boolean`).
  fastText `label` is a JSON array too, so parse it, do not split on
  commas. A `truncated` key means entries were left out;
  `truncated_key_count` says how many. How to decode: <https://bact.github.io/pitloom/metadata-reading-back/>.

### Scan settings and limits

- `--provenance-scan` on Windows: for a folder holding several of the
  weight files the kit loads, on another drive than Pitloom's temporary
  directory, the kit writes no record of which it loaded (the record's
  name keeps the drive letter), so such a run is never recorded
  (`base-model-ambiguous`, nothing of that run). The same drive or a
  network share is not affected; to have such a run recorded, put the folder
  on the temporary directory's drive.
- After the per-wheel budget is spent, later models are stubbed without a
  further line, except one over the ceiling or missing its library, which
  adds its own.
- The same input gives the same SBOM for the same settings;
  `--trust-model-files`, `--max-model-extract-bytes`, `--scan-model-usage`,
  `--allow-build` and (for `loom.Run` and `loom id generate` with `-e`)
  `max-dataset-hash-bytes` each change
  what is recorded, so do not compare SBOMs made with different ones. The
  last drops a dataset's hash, with a `WARNING:`, when its bytes pass the
  cap; the hash's provenance says `Basis: not-measured | Reason:
  over-dataset-hash-size | Reason-Class: limit` (the `WARNING:` ends `[over-cap/dataset-hash-size]`) and a
  single-file dataset keeps its size, from `stat()`.

Every cap and its value (the single source of truth):
<https://bact.github.io/pitloom/ai-model-scan-limits-caps/#size-and-count-caps>.
