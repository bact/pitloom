---
Created: 2026-12-09
Last-Modified: 2026-12-30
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
Safetensors, Keras and HDF5, NumPy, PyTorch, PT2, TensorFlow Lite, Core ML,
fastText, CRFsuite) has a
claim: a record under `field` in the model's `fields/1` statement and a
claim string on the `Metadata provenance/1` line of its comment. Real
entries of the fixture `tests/fixtures/aimodels/onnx/squeezenet1.1-7.onnx`:

```text
name: Source: squeezenet1.1-7.onnx | Kind: artifact-content | Location: /graph/name | Asserter: originator | Basis: declared
property.opset.ai.onnx: Source: squeezenet1.1-7.onnx | Kind: artifact-content | Location: /opset_import/0/version | Asserter: originator | Basis: declared
```

Each key is singular, as every key Pitloom writes: `property.<key>`,
`hyperparameter.<key>` (the file's own key, or Pitloom's name of the
property, kept as the property is named), `input`, `output`,
`author`, `dataset`, `model_format`, `format_version`; the model's own
field names (`properties`,
`inputs`, ...) and the warnings that name a field keep their spelling.

## Techniques

A value read as the file states it is `Asserter: originator`, `Basis:
declared`, with no `Method`; a count a header states has `Technique:
stated-count` too. A value Pitloom made has `Asserter:
sbom-tool`, a `Method` and a `Technique`; the `Basis` of a `derived` one
is in [Measured or declared](#measured-or-declared):

| `Technique` | `Method` | Meaning |
| --- | --- | --- |
| `code-lookup` | `derived` | (`Basis: declared`) The word for a code the file stores: a GGUF `general.file_type`, a fastText model kind, loss and quantisation flag, a CRFsuite header type, the encoding a `.npy` format version implies, a Keras HDF5 file's format generation (`format_version`, `Location: /@keras_version`: `v1` for Keras 1.x, `v2` for any later version, none when the version's major part is not a number), the type of model an ONNX-ML operator is, when the graph is one model of one kind (`Location: /graph/node/<i>/op_type`, the first model node; the rule and table: [What each format holds](ai-model-formats-fields.md#what-each-format-holds), note 17); a TensorFlow Lite model's operators and tensor types; a Core ML model's `Type` member, the property `model_type`, and the type of model a generalised linear model, a support vector machine or a tree ensemble is (`Location: /<member>`, `/glmClassifier`; note 34 there). |
| `element-count` | `derived` | (`Basis: measured`) A count of things Pitloom met one by one: a Keras model's layers (`layer_count`), a `.npz` archive's arrays (`array_count`), a ZIP archive's members (`archive_member_count`), the length of a GGUF array of strings or of arrays (`<key>.length`), a TensorFlow Lite model's subgraphs, tensors and weight buffers. |
| `stated-count` | none written | (`Asserter: originator`, `Basis: declared`) A count a header states, taken as it is: Pitloom counted nothing. The length of a GGUF array of fixed-size elements (numbers, booleans), or of any GGUF array the read did not reach the end of; a CRFsuite model's parameter count (its `FEAT` feature count, one weight each); a TensorFlow Lite model's `buffer_count`. |
| `packed-version` | `derived` | (`Basis: declared`) An ONNX integer `model_version` decoded as bit-packed SemVer. |
| `format-signature` | `derived` | (`Basis: measured`) A model's format told by its own bytes (`model_format`): a magic, a header only that format opens, an HDF5 file's `/@keras_version`; a model directory's by a marker file in it (`Location`: the marker). A PyTorch file told to be a raw pickle, not a ZIP. Bytes told under the file's suffix only (Core ML, OpenVINO, an unconfirmed GGUF or CRFsuite magic) say `Note: admitted by its .mlmodel suffix`. Also the `content_type` of a model's own file, when its format has a registered media type (HDF5). |
| `file-extension` | `synthesized` | (`Kind: artifact-name`, `Basis: inferred`) A model's format told by its file's suffix (`model_format`), its bytes no signature; `Note: its bytes open a ZIP archive` (or a pickle) when they were checked. |
| `conventional-file-name` | `synthesized` | The same, told by the exact name the format gives its file (`flax_model.msgpack`, `rust_model.ot`). |
| `list-split` | `parsed` | An ONNX `model_author` split on its commas; with `Change: split`. A name that holds a comma (`Doe, Jane`) is split too. |
| `url-path` | `parsed` | A GGUF training dataset's name, the Hugging Face Hub id in its `repo_url`. |
| `identifier-composition` | `synthesized` | A GGUF training dataset's download location, its Hub page built from the Hub id taken from the model-path URL its `repo_url` holds (`Basis: inferred`; the location is that key). A `repo_url` that is already the page is read as stated. |
| `label-summary` | `synthesized` | A CRFsuite model's description, written from its labels (`Basis: inferred`). |
| `format-implied` | `synthesized` | A value the format fixes and the file does not state: a fastText model's domain and outputs, a CRFsuite model's outputs, a `.keras` archive's format version, the tool that wrote a Core ML model (coremltools, from its version key) (`Basis: inferred`). |
| `file-name-stem` | `synthesized` | A model's name made from its file's name (`Kind: artifact-name`): the file names no model. `Note: named m.onnx in the distribution` when the name it was made from is not its source's (a Git URL clone's file renamed in the distribution). |
| `same-folder-grouping` | `synthesized` | Several model files judged to be one model, from the folder they lie in (`Basis: inferred`): [below](#files-judged-to-be-one-model). |

A PyTorch model's type is `Method: parsed` with `Tool: fickling <version>`:
the pickle's top-level class, read by fickling, which runs none of it (the
library's name alone when its version cannot be read).

The base models a model states are one entry under the field key
`base_model`: one claim per base model, in the order the source states
them, each at its own place (`Location: #/base_model/1` in a card's list,
`#/base_model` for a single string, `general.base_model.1.repo_url` in a
GGUF file). A spelling stated twice by one source is one claim; another
spelling of one model (a letter case, a Hub URL and its id) keeps its own
claim, though the SBOM draws one package. A GGUF entry's claim is at each
of its keys read (`general.base_model.0.name`, `.version`,
`.organization`, `.url`). The claims a card adds follow those of the model
file, but for the spelling the model file states. `Change: cut` on the
last claim of a source says that source stated more than the 100 kept; a
card's claims may follow it. A source that states there is none (a card's empty list, a
GGUF `general.base_model.count` of 0) gives one claim at that key, and no
base model. A card's base models beside a GGUF count of 0 are linked; the
count is a candidate passed over in a [conflict
record](ai-model-formats-base-models.md#conflict-records), its `value` `[]`,
its `location` `general.base_model.count`.

A model the weights match, found by a run of the Model Provenance Kit
(`--provenance-scan`; [Model Provenance Kit](model-provenance-kit.md)), is a
claim under the field key `base_model_match`: `Asserter: sbom-tool`,
`Method: matched`, `Basis: detected`, `Tool: cisco-ai-provenance-kit
<version>`, the model's own file as `Source` (`Kind: artifact-content`), and
one of two techniques:

| `Technique` | Meaning |
| --- | --- |
| `weight-comparison` | A model of a reference set whose weights the tool's similarity measure matches with this one's (a scan; not a comparison with one named model). |
| `architecture-comparison` | A model a scan matched by its weights, whose stated configuration the tool also matches with this one's. Written only beside a `weight-comparison` claim of the same model. |

A comparison with one declared base model (of several, the first that names
a Hugging Face model) is no best match in a set: its claim has no
technique, and carries `Agrees`, the claim of that base model.

A model card's relation to its base models (`base_model_relation`, one
for the model) is a claim under that field key; a Hub model's relation
tags state one per base model, and a GGUF file's `general.source` key the
relation `converted`. One of a base model that is
[not linked](ai-model-formats-base-models.md#conflict-records) is in the
claim's `Note`. When the relation of a base model the SBOM
draws is `finetune` or `adapter` (the first such base model's, in stated
order), each dataset the card lists is the data the model was fine-tuned
on (`finetunedOn`, not `trainedOn`), and the dataset's package has a claim
under `relationship_type`, Pitloom's, citing where that relation is stated
(a local card's `#/base_model_relation`, a Hub model's tag), with a `Note`
naming the relation and whether the card states it or only a Hub tag:

```text
relationship_type: Source: README.md | Kind: card | Location: #/base_model_relation | Asserter: sbom-tool | Method: synthesized | Technique: relation-implied | Basis: inferred | Note: derivation: finetune (card-stated)
```

A local card that names no base model states its relation of the base
models the model file names; the `Note` then ends `, relation from the
card, which names no base model`, as the relation's own claim's `Note`
says. A card relation recorded on no edge (each base already has a
relation, none is drawn, or the card states `base_model: []`) still
gives the role; the role's `Note` ends with that claim's `Note`, for
example `, the card states no base model`.

Another relation (`quantized`, `merge`), none, or no base model leaves
the card's datasets `trainedOn`, with no such claim; a dataset the model
file names keeps its own role.

`Change: cut` says the value shown is the start of what the file holds:
the archive listing past 20 names, an HDF5 `model_config` kept raw past 500
characters, a name past 1024 characters, a value over a reader's limit on
one field.

A file inside a wheel or a Git URL's repository is named as its source
outcome names it: `Source` is its path there, `Container` the wheel's file
name (as its own metadata gives it) or the repository's URL.

## Measured or declared

`Method: derived` says that Pitloom did the work. `Basis` says what the
value rests on:

- `Basis: measured`: Pitloom read or counted the things themselves. The
  entries of a GGUF array of strings or of arrays (each entry's length
  is read to reach the next), the members a ZIP archive lists, the
  layers of a Keras configuration, a file's first bytes.
- `Basis: declared`: Pitloom computed the value from what the file
  states, and did not read what the statement is about. A parameter count
  summed from tensor shapes (`tensor-element-sum`: no tensor is read),
  the word for a stored code (`code-lookup`), a version decoded from a
  packed integer (`packed-version`).

A count the file states and Pitloom takes as it is has no `Method`:
Pitloom counted nothing, so the file says it (`Asserter: originator`,
`Technique: stated-count`, `Basis: declared`). The length of a GGUF
array of fixed-size elements (numbers, booleans: the count the array
states, checked only to fit in the file; no element is read), the
length of a GGUF array the read did not reach the end of, a CRFsuite
model's parameter count (its `FEAT` chunk's feature count) and a TensorFlow
Lite model's `buffer_count`.

A value derived from several things is no stronger than the weakest of
them. So `Basis: measured` marks only what Pitloom saw of the file
itself; a parameter count is as right as the shapes the file states.

## A key an ONNX file states twice

An ONNX file can hold one `metadata_props` key several times. The last value
stands, as protobuf keeps it, for the property and for a field read from it (the
licence of `model_license`). When the values differ, one
[`conflict/1` record](metadata-provenance-project.md#conflicts) of the property
(`property.metadata_props.model_license`) lists them: the last `selected` by
`source-order`, each other one `passed-over`, with its own `Location`. An empty
value left out is not listed. A file's records list 1,000 other values
together, up to 1,048,576 characters with the keys and the values that stand; a
`WARNING:` says when there were more. The `note` of the value that stands counts
those of its key that are not listed. A key with none listed has no record and no
note, and nor has one past the limit on a model's properties: the warnings alone
tell of it.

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
| TensorFlow Lite | a field of the root `Model` table or of the first subgraph; a field met in every table of a vector; a key of the TFLite Model Metadata | `/<field>`, `/subgraphs/0/<field>`; the schema's field names joined by `.`; `TFLITE_METADATA#/<key>` | `/version`, `/subgraphs/0/inputs`, `subgraphs.tensors.type`, `TFLITE_METADATA#/author` |
| Core ML | a field of the `Model` message; an entry of `userDefined` by its key; a field of a multi-function model's default function by its index | protobuf's JSON field names joined by `/` (a JSON Pointer); in an `.mlpackage`, after the file's path in it and `#` | `/specificationVersion`, `Data/com.apple.CoreML/model.mlmodel#/specificationVersion`, `Manifest.json#/fileFormatVersion`, `/description/metadata/author`, `/description/metadata/userDefined/com.github.apple.coremltools.version`, `/description/functions/0/input` |
| fastText | a header field; a field of the `Args` block; the quantisation flag; the dictionary | `header/<field>[bytes a-b]`; `args/<name>`; `quant_input`; `dictionary` | `header/version[bytes 4-7]`, `args/model` |
| CRFsuite | a header field; a chunk's field; the labels chunk | `header/<field>[bytes a-b]`; `<chunk>/<field>` (a chunk lies where the header says: no fixed bytes); `labels` | `header/type[bytes 8-11]`, `FEAT/num` |

`[bytes a-b]` counts from 0 and includes both ends. One entry picked from
a list is addressed by the index read; several, by the list, with what
was picked in `Note` (PT2: `Note: kind user_input`). A value read from
several keys of one file (a GGUF model's `author`, from
`general.author` and `general.organization`; its `dataset` from numbered
keys) is one claim whose location is the keys in the order read: a list
in the record, joined by `, ` on the comment line.

A key read from the file is written as it is, its line ends and its `|`
as escapes (`\u007c`), like every value of a claim string; the claim
record holds it as read (`a|b`).

The `Location` of a parameter count that Pitloom summed names what was
summed, and is mostly not such an address: `tensor_infos` (GGUF),
`tensor shapes` (Safetensors), `graph.initializer, graph.sparse_initializer`
(ONNX), `subgraphs.tensors, buffers` (TensorFlow Lite),
`data/weights/model_weights_config.json tensor_meta.sizes` (PT2). For Core ML
it is the address `/mlProgram/functions`, in an `.mlpackage` after the
file's path and `#`.

One CRFsuite field has two spellings: the location of the parameter count
is `FEAT.num` (a dot), that of the feature count `FEAT/num`.

## Files judged to be one model

A model file read beside files of formats Pitloom has no reader for, in a
folder whose `config.json` describes a model, has those files listed under
its package ([the rule](ai-model-formats-unread.md#beside-a-model-pitloom-reads)).
That they are one model is a judgement Pitloom makes from where the files
lie, and it can be wrong (two unrelated models saved into one folder), so
it has a claim, under the key `other_serialization`. Real entry:

```text
other_serialization: Source: model.safetensors | Kind: artifact-name | Asserter: sbom-tool | Method: synthesized | Technique: same-folder-grouping | Basis: inferred
```

`Source` is the model file, by its name: its place is what the judgement
is made from. The list of the files of a model directory is no judgement
and has no entry.

Two model files Pitloom reads, in such a folder, may be one model in two
formats ([the rule](ai-model-formats.md#several-serialisations-of-one-model)):
each is its own package, and the primary's has a `hasVariant` to the
other's. That judgement has one claim per relationship, on the variant's
package, under the key `variant_of`, its `Source` the variant's own file:

```text
variant_of: Source: model.onnx | Kind: artifact-name | Asserter: sbom-tool | Method: synthesized | Technique: same-folder-grouping | Basis: inferred
```

## Files beside a model

A model on disk takes what its own file does not state from the Hugging
Face config and tokenizer files of its folder
([which files, which fields](ai-model-formats-companion-files.md)). Each
such fact has a claim whose source is the file, of the kind
`companion-file`: a file found beside the model, in a folder with no
address, and not part of the model. `Source` is the file's name,
`Container` the folder that holds the file and the model (its path in the
project; for a model named on its own, the folder's name), `Location` `#`
and a JSON Pointer into the file. Real entries (`detail = "full"`; the
statement holds them all, the comment line only the last):

```text
type_of_model: Source: config.json | Kind: companion-file | Location: #/model_type | Container: hf | Asserter: originator | Basis: declared
hyperparameter.vocab_size: Source: config.json | Kind: companion-file | Location: #/vocab_size | Container: hf | Asserter: originator | Basis: declared
property.tokenizer_class: Source: tokenizer_config.json | Kind: companion-file | Location: #/tokenizer_class | Container: hf | Asserter: originator | Basis: declared
property.tokenizer_max_length: Source: tokenizer_config.json | Kind: companion-file | Location: #/model_max_length | Container: hf | Asserter: originator | Basis: declared
property.tokenizer_vocabulary_size: Source: tokenizer.json | Kind: companion-file | Location: #/model/vocab | Container: hf | Asserter: sbom-tool | Method: derived | Technique: element-count | Basis: measured
```

- **A value read as stated** is the statement of whoever saved the model:
  `Asserter: originator`, `Basis: declared`. `detail = "minimal"` (the
  default) leaves such an entry out, as it does for the same file read
  from a Hugging Face Hub repository: the field implies the file, which
  can be read again where it lies. `detail = "full"` keeps it.
- **A count Pitloom makes** of what it read (the vocabulary's entries) is
  `Asserter: sbom-tool`, `Method: derived`, `Basis: measured`, and is kept
  at `minimal`.
- **The same file has another kind elsewhere**: `repository`, with the
  repository's address as `Container` and its path there as `Source`, in a
  checkout Pitloom fetched in this run from a Git URL or read from the
  Hugging Face Hub; a model card (`README.md`) is `card` wherever it is; a
  file inside a model that is a directory is that model's own content
  (`artifact-content`). The files shipped beside a model in a wheel or an
  sdist are not read.
- **No entry** for a field the model file itself states (its own claim
  stands), nor for a field no file states.

## Weights not counted

A model file read whose weights Pitloom does not count has a parameter
count claim `Basis: not-measured` and a [source
outcome](metadata-provenance-source-outcomes.md) `partial` with the same
`Reason` and `Note`, one of these two. A count not summed because the file
contradicts itself or a tensor dimension cannot be a size has the claim only,
`Reason: source-malformed`, and no outcome.

| Key | Word | Meaning |
| --- | --- | --- |
| `Reason` | `weights-undecoded` | The model file was read and gave entries, and the stored bytes of its weights are not the weights yet: an operation Pitloom does not perform (decompression, de-quantisation, a lookup-table expansion) stands between, so nothing was counted from them (a Core ML ML Program with compressed weights, `Note: mlProgram: compressed weights`). Only for a model type whose weights Pitloom has a rule to count; for another type the reason is `format-unsupported`. |
| `Reason` | `format-unsupported` | On `partial`: the file was read and gave entries, and one part of it, named in `Note`, is in a form Pitloom does not interpret (a Core ML model type whose weights Pitloom has no rule to count: `Note: neuralNetwork`; a tensor dimension that is unknown or symbolic: `Note: a tensor dimension has no fixed size`). On `failed` it keeps its meaning: the reader could not read the file. |

A model type that holds no weights (a Core ML `identity` or `normalizer`)
has no parameter count claim and no outcome: there is nothing to count.

## What an enrichment run added

A run that adds something to a model (`--enrich`, `loom enrich`,
`--provenance-scan`) leaves one more `Annotation` on the model's package for
each source it read: an `enrichment/1` record, whose creation information
names the run's own tool (`pitloom.enrich.readme`,
`pitloom.enrich.provenance_kit`) and when it ran. It has the shape of a
`fields/1` statement with the `field` map only, and each claim has its
`value`. From a card with `license: mit`, two `base_model` entries and the
dataset `squad` (shortened: each claim also has `"asserter": "originator"`,
`"basis": "declared"`, `"kind": "card"` and `"source": "README.md"`):

```json
{
  "field": {
    "base_model": [
      {"location": "#/base_model/0", "value": "org/base-a"},
      {"location": "#/base_model/1", "value": "org/base-b"}
    ],
    "dataset.squad": {"location": "#/datasets/0", "value": "squad"},
    "license": {"location": "#/license", "value": "mit"}
  },
  "kind": "enrichment",
  "schema": "https://bact.github.io/pitloom/provenance/enrichment/1"
}
```

| Key | What was added |
| --- | --- |
| `license` | each licence the card states and the model file does not ([where the two differ](metadata-provenance-licences.md#a-model-file-and-its-card)) |
| `dataset.<name>` | a dataset the model file does not name, by the name of its package; `Method: parsed`, `Technique: url-path` when the card gives the address of its Hub page |
| `base_model` | a base model only the card names, one claim each; the value `""`: the card states there is none (`base_model: []`, `none`) |
| `base_model_relation` | the card's word for how the model was derived, a Hub word in lower case with `Change: form` (`Finetune` is `finetune`) |
| `base_model_match` | a model whose weights the [Model Provenance Kit](model-provenance-kit.md) matched, one claim for each technique |

A value the SBOM does not record (`UNKNOWN`, the model's own id) has no
claim. A field with one value holds one claim, a field with several a list. Two
datasets whose names differ only in a value masked in the SBOM
(`?code=***`) share one key and are such a list.

## Licence and framework

A licence (`license`) has a claim like any other key, with the licence as
recorded as its `Value`
([licence claims](metadata-provenance-licence-claims.md#the-licence-claims-of-a-model-a-dataset-or-a-file)).

The framework and the framework version a reader finds have no entry: the
SBOM holds neither value.
