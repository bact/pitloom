---
Created: 2026-12-09
Last-Modified: 2026-12-15
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: what an AI model reader records

See also: [Metadata provenance](metadata-provenance.md) (the annotations,
the claim form and its segments, the run record),
[source outcomes](metadata-provenance-source-outcomes.md) (a model whose
metadata was not read), [AI model formats: fields](ai-model-formats-fields.md).

Every value a model reader takes from a model file (GGUF, ONNX,
Safetensors, Keras and HDF5, NumPy, PyTorch, PT2, fastText, CRFsuite) has a
claim: a record under `field` in the model's `fields/2` statement and a
claim string on the `Metadata provenance/2` line of its comment. Real
entries of the fixture `tests/fixtures/aimodels/onnx/squeezenet1.1-7.onnx`:

```text
name: Source: squeezenet1.1-7.onnx | Kind: artifact-content | Location: /graph/name | Asserter: originator | Basis: declared
property.opset.ai.onnx: Source: squeezenet1.1-7.onnx | Kind: artifact-content | Location: /opset_import/0/version | Asserter: originator | Basis: declared
```

Each key is singular, as every key Pitloom writes: `property.<key>`,
`hyperparameter.<key>` (the file's own key, or Pitloom's name of the
property, kept as the property is named), `input`, `output`,
`originator`, `dataset`; the model's own field names (`properties`,
`inputs`, ...) and the warnings that name a field keep their spelling.

A value read as the file states it is `Asserter: originator`, `Basis:
declared`, with no `Method`. A value Pitloom made has `Asserter:
sbom-tool`, a `Method` and a `Technique`:

| `Technique` | `Method` | Meaning |
| --- | --- | --- |
| `code-lookup` | `derived` | The word for a code the file stores: a GGUF `general.file_type`, a fastText model kind, loss and quantisation flag, a CRFsuite header type, the encoding a `.npy` format version implies, the type of model an ONNX-ML operator is, when the graph is one model of one kind (`Location: /graph/node/<i>/op_type`, the first model node; the rule and table: [What each format holds](ai-model-formats-fields.md#what-each-format-holds), note 17). |
| `element-count` | `derived` | A count Pitloom made by counting: a Keras model's layers (`layer_count`), a `.npz` archive's arrays (`array_count`). |
| `packed-version` | `derived` | An ONNX integer `model_version` decoded as bit-packed SemVer. |
| `format-signature` | `derived` | A PyTorch file told to be a raw pickle, not a ZIP, by its first bytes. |
| `list-split` | `parsed` | An ONNX `model_author` split on its commas; with `Change: split`. A name that holds a comma (`Doe, Jane`) is split too. |
| `url-path` | `parsed` | A GGUF training dataset's name, the Hugging Face Hub id in its `repo_url`. |
| `identifier-composition` | `synthesized` | A GGUF training dataset's download location, its Hub page built from the Hub id taken from the model-path URL its `repo_url` holds (`Basis: inferred`; the location is that key). A `repo_url` that is already the page is read as stated. |
| `label-summary` | `synthesized` | A CRFsuite model's description, written from its labels (`Basis: inferred`). |
| `format-implied` | `synthesized` | A value the format fixes and the file does not state: a fastText model's domain and outputs, a CRFsuite model's outputs (`Basis: inferred`). |
| `file-name-stem` | `synthesized` | A model's name made from its file's name (`Kind: artifact-name`): the file names no model. |

A PyTorch model's type is `Method: parsed` with `Tool: fickling <version>`:
the pickle's top-level class, read by fickling, which runs none of it (the
library's name alone when its version cannot be read).

`Change: cut` says the value shown is the start of what the file holds:
the archive listing past 20 names, an HDF5 `model_config` kept raw past 500
characters, a name past 1024 characters.

A file inside a wheel or a Git URL's repository is named as its source
outcome names it: `Source` is its path there, `Container` the wheel's file
name (as its own metadata gives it) or the repository's URL.

## Where in the file: `Location`

| Format | What | Notation | Example |
| --- | --- | --- | --- |
| GGUF | a key/value pair | the key as written | `general.name` |
| GGUF | a field of the fixed header (versions 2 and 3) | `header/<field>[bytes a-b]` | `header/version[bytes 4-7]`, `header/kv_count[bytes 16-23]` |
| ONNX | a field of `ModelProto`; an entry of a repeated field by its index | the `onnx.proto` field names joined by `/` | `/graph/name`, `/metadata_props/2/value` |
| Safetensors | a key of the JSON header | `#` and a JSON Pointer (RFC 6901) | `#/__metadata__/modelspec.author` |
| HDF5 (Keras 2) | a root attribute; a key in the JSON it holds | `/@<name>`; the attribute, `#`, a JSON Pointer | `/@backend`, `/@model_config#/config/name` |
| Keras v3 | a key in `config.json` or `metadata.json` | the member, `#`, a JSON Pointer | `config.json#/config/name` |
| NumPy `.npy` | a header field at fixed bytes; a key of the header dictionary | `header/<field>[bytes a-b]` (counted from 0, both ends included); `header/<key>` | `header/version[bytes 6-7]`, `header/shape` |
| PyTorch ZIP | an archive member | its name as the ZIP lists it | `entire_model/data.pkl` |
| PT2 | a member whose text is the value; a key in a JSON member | its name as the ZIP lists it, root folder included; that, `#`, a JSON Pointer | `rich_model/extra/author`, `rich_model/models/model.json#/graph_module/signature/input_specs` |
| fastText | a field of the `Args` block; the quantisation flag; the dictionary | `args/<name>`; `quant_input`; `dictionary` | `args/model` |
| CRFsuite | a header field; a chunk's field; the labels chunk | `header/<field>[bytes a-b]`; `<chunk>/<field>` (a chunk lies where the header says: no fixed bytes); `labels` | `header/type[bytes 8-11]`, `FEAT/num` |

`[bytes a-b]` counts from 0 and includes both ends. One entry picked from
a list is addressed by the index read; several, by the list, with what
was picked in `Note` (PT2: `Note: kind user_input`). A value read from
several keys of one file (a GGUF model's `originator`, from
`general.author` and `general.organization`; its `dataset` from numbered
keys) is one claim whose location is the keys in the order read: a list
in the record, joined by `, ` on the comment line.

A key read from the file is written as it is, its line ends and its `|`
as escapes (`\u007c`), like every value of a claim string; the claim
record holds it as read (`a|b`).

The step-2 count of a CRFsuite model's parameters reads `FEAT.num` (a
dot), the feature count `FEAT/num`: one field, two spellings, until that
count's location is aligned.

## Words registered, not written yet

Six words are part of the vocabulary and no reader writes them in this
version. Each name is provisional: it can change before a version writes
it.

| Key | Word | Meaning |
| --- | --- | --- |
| `Kind` | `companion-file` | A file that travels beside a model and is not part of it (a `config.json` or `tokenizer.json` in a local model folder): `Source` the file, `Container` the folder that holds both, `Location` a pointer into the file. Read as stated it is `Asserter: originator`, `Basis: declared`. `detail = "minimal"` keeps such an entry: the file is not in the model's hash and has no address to read it again from. The same file read from a Hugging Face Hub repository is `Kind: repository`. |
| `Reason` | `weights-unread` | A model file was read and the bytes of its weights were not (a weight file outside the file read, or weights stored in a compressed form the reader does not decode), so nothing was counted from them: on a [source outcome](metadata-provenance-source-outcomes.md) `partial`, or with `Basis: not-measured`. |
| `Technique` | `relation-implied` | (`Method: synthesized`, `Basis: inferred`) A value set from the kind of relationship another claim states: a dataset's role taken from the base model's relation. |
| `Technique` | `same-folder-grouping` | (`Method: synthesized`, `Basis: inferred`) Several files taken as parts or serialisations of one model, by their names in one folder. |
| `Technique` | `weight-comparison` | (`Method: matched`, `Basis: detected`, with `Tool`) The weights of two models compared by a tool. |
| `Technique` | `architecture-comparison` | (`Method: matched`, `Basis: detected`, with `Tool`) The stated structure or configuration of two models compared by a tool. |

## Entries kept in the older form

A licence (`license`) stays in the older form (`Source: <file> | Field:
<where>`, under `legacy` of the statement and on the `Metadata provenance:`
line): its written form changes with every licence's.

The format version, the framework and the framework version a reader finds
have no entry: the SBOM holds none of these values.
