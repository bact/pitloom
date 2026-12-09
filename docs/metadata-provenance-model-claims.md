---
Created: 2026-12-09
Last-Modified: 2026-12-09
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
properties.opset.ai.onnx: Source: squeezenet1.1-7.onnx | Kind: artifact-content | Location: /opset_import/0/version | Asserter: originator | Basis: declared
```

A value read as the file states it is `Asserter: originator`, `Basis:
declared`, with no `Method`. A value Pitloom made has `Asserter:
sbom-tool`, a `Method` and a `Technique`:

| `Technique` | `Method` | Meaning |
| --- | --- | --- |
| `code-lookup` | `derived` | The word for a code the file stores: a GGUF `general.file_type`, a fastText model kind, loss and quantisation flag, a CRFsuite header type, the encoding a `.npy` format version implies. |
| `element-count` | `derived` | A count Pitloom made by counting: a Keras model's layers (`layer_count`), a `.npz` archive's arrays (`array_count`). |
| `packed-version` | `derived` | An ONNX integer `model_version` decoded as bit-packed SemVer. |
| `format-signature` | `derived` | A PyTorch file told to be a raw pickle, not a ZIP, by its first bytes. |
| `list-split` | `parsed` | An ONNX `model_author` split on its commas; with `Change: split`. A name that holds a comma (`Doe, Jane`) is split too. |
| `url-path` | `parsed` | A GGUF training dataset's name, the Hugging Face Hub id in its `repo_url`. |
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
| GGUF | a field of the fixed header | `header/<field>` | `header/kv_count` |
| ONNX | a field of `ModelProto`; an entry of a repeated field by its index | the `onnx.proto` field names joined by `/` | `/graph/name`, `/metadata_props/2/value` |
| Safetensors | a key of the JSON header | `#` and a JSON Pointer (RFC 6901) | `#/__metadata__/modelspec.author` |
| HDF5 (Keras 2) | a root attribute; a key in the JSON it holds | `/@<name>`; the attribute, `#`, a JSON Pointer | `/@backend`, `/@model_config#/config/name` |
| Keras v3 | a key in `config.json` or `metadata.json` | the member, `#`, a JSON Pointer | `config.json#/config/name` |
| NumPy `.npy` | a header field at fixed bytes; a key of the header dictionary | `header/<field>[bytes a-b]` (counted from 0, both ends included); `header/<key>` | `header/version[bytes 6-7]`, `header/shape` |
| PyTorch ZIP | an archive member | its name as the ZIP lists it | `entire_model/data.pkl` |
| PT2 | a member whose text is the value; a key in a JSON member | its name as the ZIP lists it, root folder included; that, `#`, a JSON Pointer | `rich_model/extra/author`, `rich_model/models/model.json#/graph_module/signature/input_specs` |
| fastText | a field of the `Args` block; the quantisation flag; the dictionary | `args/<name>`; `quant_input`; `dictionary` | `args/model` |
| CRFsuite | a header field; a chunk's field; the labels chunk | `header/<field>`; `<chunk>/<field>`; `labels` | `header/type`, `FEAT/num` |

One entry picked from a list is addressed by the index read; several, by
the list, with what was picked in `Note` (PT2: `Note: kind user_input`).
A key read from the file is written as it is, its `|` as `/` and its line
ends as escapes, like every value of a claim string.

## Entries kept in the older form

These stay in the older form (`Source: <file> | Field: <where>`, under
`legacy` of the statement and on the `Metadata provenance:` line):

- a licence (`license`), whose written form changes with every licence's;
- a value read from several keys at once, a GGUF model's `originators`
  (`general.author` and `general.organization`) or its `datasets` from
  numbered keys: a claim string holds one location, not the list;
- a GGUF dataset's download location made from its Hub id
  (`Method: hub_dataset_id`);
- a NumPy file's type of model (`Field: format type`), a constant of the
  format.

The format version, the framework and the framework version a reader finds
have no entry: the SBOM holds none of these values.
