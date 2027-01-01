---
Created: 2026-12-08
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: locations, qualifiers and the notation per format

See also: [model-readers.md](model-readers.md) (the step page),
[inventory.md](inventory.md) (the sites), [claims.md](claims.md) (the
claims), [rulings.md](rulings.md) ("Locations"),
[questions.md](questions.md) (questions Q4, Q5; open points OP1, OP7),
[../source.md](../source.md) (rule 6: "`Location` is a locator, not
prose"), [../wiring-step-2/flip.md](../wiring-step-2/flip.md) (P-4b).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular))
makes them singular at each output change.

The plan of a step since built, in 0.26.0. Every location below was read in the code of its
site (all 84), and checked against the entries of the 27 fixture runs
where a fixture reaches it: once, by one sub-agent, on 2026-12-08. The
re-run of 2026-12-09 (one sub-agent) found the same entries; it did
not re-check this page's references. The rulings applied:

- P-4b ([../wiring-step-2/flip.md](../wiring-step-2/flip.md)): a
  bracket that is an address stays, as a path; one that says how the
  value was read is dropped; a part of the value or a fallback goes to
  its own key.
- Step 3 (owner, 2026-12-08,
  [../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#step-3-model-readers)):
  a way of reading by a tool that does not run the source is `parsed`
  plus `Tool`; `(header only)` and `(unparsed)` are dropped; a location
  in words becomes an address in the format's notation (`/@<attribute>`,
  `header/version[bytes 6-7]`).
- A value inside a JSON document that another part holds: the part,
  `#`, and a JSON Pointer (RFC 6901) (owner, 2026-12-08,
  [rulings.md](rulings.md)).
- A location addresses; it does not select: one entry taken from a
  list is addressed by the index the reader used; several entries,
  by the list, with the selection in `Note` (owner, 2026-12-08,
  [rulings.md](rulings.md)).
- Several keys of one source: a JSON list in `location`.
- An entry only for a value the SBOM holds (owner, 2026-12-08): the
  entries of `format_version`, `framework` and `framework_version` go,
  and their locations with them (marked "goes" below).

## (a) Every qualifier in a location

Round brackets: 10 sites, the same number as the first measurement.

| Site | Text | Kind | Becomes |
|---|---|---|---|
| N1 | `(bytes 6-7)` | address | goes: N1 writes `format_version`. The notation `header/version[bytes 6-7]` stays for N2 |
| H2 | `(major version)` | part of the value | goes with H2's entry (`format_version`); nothing moves to `Note` |
| P1 (Safetensors) | `(header only)` | way of reading | dropped (ruled) |
| H4 | `(unparsed)` | way of reading | dropped (ruled) |
| Y2, Y4 | `(fickling)` | way of reading, by a tool that does not run the pickle | `parsed`, `Tool: fickling <version>` (ruled) |
| K3a | `(count)` | way of reading | dropped; technique `element-count` |
| N2 | `(from format version)` | way of reading | dropped; technique `code-lookup` |
| C7 | `(one label per item)` | way of reading (the rule that fixes the output's shape) | dropped; technique `format-implied` says it |
| T7 | `(supervised class count)` | way of reading | dropped; `format-implied` |

So 8 say how the value was read, 1 is a part of the value, 1 an
address; none is a fallback written in a bracket. The two that are not
a way of reading both go with their entries.

Other qualifiers, not in round brackets, rewritten by the rulings
(`<where>` is `model_config` for HDF5 and `config` for Keras v3):

| Site | Today | Becomes |
|---|---|---|
| K1 | `<where>.config.layers[InputLayer].config.batch_shape` (the first layer whose `class_name` is `InputLayer`) | the index the reader used: `/@model_config#/config/layers/0/config/batch_shape` (HDF5, ruled example); `config.json#/config/layers/0/config/batch_shape` (Keras v3) |
| K2 | `<where>.config.layers[<i>].build_config.input_shape` | `/@model_config#/config/layers/<i>/build_config/input_shape`; Keras v3 as K1 |
| Q11, Q12 | `models/model.json signature.input_specs user_input` (the entries of kind `user_input`) | the list and `Note`: `models/model.json#/signature/input_specs`, `Note: kind user_input` (ruled example); Q12 `.../output_specs`, `Note: kind user_output` |
| G9 | `general.dataset.<id>.*`, `general.datasets` (a pattern) | proposed: `general.datasets` when the array is read; for numbered keys the list of keys read (OP7, below) |
| O1, O3, O4 | `metadata_props.<key>`, `opset.<domain>` (a list entry picked by its key) | the index, in the ONNX notation, by the ruled rule below (OP1): `/metadata_props/<i>/value`, `/opset_import/<i>/version`; a key goes in `Note` if wanted |
| KC1 | `metadata.json keras_version`, `metadata.json date_saved` | `metadata.json#/date_saved` (ruled form); the `keras_version` entry goes (`framework_version`), so the ruling's own example has no case left |
| Q13 | `models/model.json torch_version` | goes (`framework_version`) |
| P1 (PT2) | `data/weights/model_weights_config.json tensor_meta.sizes` | step 2's content fact (P-4b, O-4); by the ruling of question Q4 the part and a JSON Pointer, not decided here |
| G4; P1 (ONNX) | `general.author, general.organization`; `graph.initializer, graph.sparse_initializer` | a JSON list of the keys present (ruled form); P1 is step 2's |

OP7 (settled by an existing ruling, applied, 2026-12-09): one value
from several keys of one file is one claim whose location is the list
of keys read ([rulings.md](rulings.md)). The earlier proposal of this
page (no location of its own and `Note: numbered keys`) is replaced by
it: the `datasets` claim takes the list of the keys read. Each dataset element keeps the exact keys it was read from
(D2, D3, `general.dataset.<n>.name`). Not checked: whether the reader
reads `general.dataset.count`, which would be an address for the whole.

## (b) Every location written as words

A location is "in words" here when it is not a key, a field or a path
the format has, in part or whole. 21 sites, counting G7 for its three
header names only and P1, which step 2 owns.

| Site | Today | Address | Ruled or proposed |
|---|---|---|---|
| H1 | `keras_version attribute` | goes (`framework_version`) | the ruled example `/@keras_version` has no case left |
| H2 | `keras_version attribute (major version)` | goes (`format_version`) | - |
| H3 | `backend attribute` | `/@backend` | proposed, by the HDF5 ruling |
| H4 | `model_config attribute (unparsed)` | `/@model_config` | proposed |
| N1 | `.npy format header version (bytes 6-7)` | goes (`format_version`) | - |
| N2 | `.npy header encoding (from format version)` | `header/version[bytes 6-7]` | proposed: the value is decoded from it; the ruled notation keeps this case |
| N3 | `.npy header` | `header/shape`, `header/descr` | proposed: the header dictionary's keys |
| N4 | `.npz archive members` | none (a count; what is counted is told by the field) | proposed, as W4 |
| N5 | `format type` | goes (the constant `numpy array` goes; OP4, ruled 2026-12-09) | - |
| Y3 | `raw pickle format` | none | proposed |
| Y4 | `raw pickle (fickling)` | none: the whole file | proposed |
| Q9 | `version file` | goes (`format_version`) | - |
| A1, A2 | `ZIP archive structure` | none | ruled for A2 (W4); proposed for A1 |
| C4, C6 | `labels CQDB` | `labels` (the labels chunk) | proposed |
| T7 | `labels (supervised class count)` | `dictionary` | proposed |
| C7 | `header.type (one label per item)` | `header/type` | proposed |
| G7 | `GGUF.version`, `GGUF.tensor_count`, `GGUF.kv_count` (names the `gguf` package gives the header's own fields, no key in the file) | `header/version`, `header/tensor_count`, `header/kv_count` | proposed, by the NumPy ruling; G10's `GGUF.version` goes (`format_version`) |
| P1 (Safetensors) | `tensor shapes (header only)` | step 2's content facts decide (P-4b, O-4) | not step 3 |

## ONNX (ruled 2026-12-09)

The rulings page left open the notation of an address inside an ONNX
file, which is protobuf and not JSON, "to propose with the plan".
Ruled (owner, 2026-12-09; OP1 of [questions.md](questions.md)): the
field names of `onnx.proto` joined by `/`; a repeated field by its index
(`/metadata_props/2/value`, `/producer_name`); a key goes in `Note` if
wanted. The other options put to the owner, not chosen: a map entry by
its key; protobuf field numbers. The reason given with the question
(this session's): a map entry by its key is a selection, and
`metadata_props` is a repeated list with possible duplicate keys. The details below are this plan's proposal
unless marked ruled; the two marked "proposed" are not part of the
ruling:

- The field names of `onnx.proto` as the file's schema names them
  (snake_case), joined by `/`, from a leading `/` for the
  `ModelProto`: `/ir_version`, `/producer_name`, `/doc_string`,
  `/model_version`, `/graph/name`, `/graph/input`, `/graph/output`.
- An entry of a repeated field by its index in the file, as JSON
  Pointer does for an array: `/metadata_props/2/value`,
  `/opset_import/0/version`, `/graph/node/17/op_type`. Proposed: where
  a key is repeated, ONNX keeps the last, as its library does
  ([../conflict.md](../conflict.md)); the index is that of the entry
  kept.
- Proposed: `~` and `/` in a name escaped as JSON Pointer does (`~0`,
  `~1`); protobuf field names hold neither.

Why: one notation for every "path of names and indexes" in this step,
the same shape as the JSON Pointer of the ruling; the names are those
the ONNX documentation and the `onnx` library show. Not chosen: the
dotted path of today (`graph.name`), which a key of `metadata_props`
holding a dot would make ambiguous; ProtoJSON's camelCase names
(`metadataProps`), which no ONNX reader writes; a filter form
(`metadata_props[key=model_author]`), out by the ruling. Cost: the map
helper that writes O1 (`record_dict_field_provenance`) is keyed by the
property name and does not know the index; O1, O3 and O4 need the
index passed from the loop over `metadata_props` and `opset_import`.

## Notation per format

One table per format belongs in the user pages
(`docs/ai-model-formats-fields.md`, which has none today: read on
`main` 5b267982). The rows below cover every location a site writes
after PR 3.3.

| Format | A part of the file | Notation | Example |
|---|---|---|---|
| HDF5 (Keras 2) | a root attribute | `/@<name>` (ruled) | `/@backend` |
| HDF5 (Keras 2) | a key inside the JSON an attribute holds | the attribute, `#`, a JSON Pointer (ruled) | `/@model_config#/config/name` |
| NumPy `.npy` | a header field at fixed bytes | `header/<field>[bytes a-b]` (proposed; only the example is ruled) | `header/version[bytes 6-7]` (ruled) |
| NumPy `.npy` | a key of the header dictionary | `header/<key>` | `header/shape` |
| NumPy `.npz` | a member array | its member name | `weights.npy` |
| ONNX | a field of `ModelProto`; an entry of a repeated field | by the ruled rule above (OP1) | `/graph/name`, `/metadata_props/2/value` |
| GGUF | a key/value pair | the key as written (one flat key; its dots are part of it) | `general.name` |
| GGUF | a field of the fixed header | `header/<field>` | `header/kv_count` |
| GGUF | the tensor infos | `tensor_infos` | as today |
| Safetensors | a key of the JSON header | `#` and a JSON Pointer (ruled) | `#/__metadata__/modelspec.author` |
| PyTorch ZIP | an archive member | the member path | `entire_model/data.pkl` (ruled) |
| PyTorch raw pickle | the whole file | no location | - |
| PT2 | a member whose whole text is the value | the member path | `extra/license` |
| PT2 | a key in a JSON member | the member, `#`, a JSON Pointer (ruled) | `models/model.json#/signature/input_specs` |
| Keras v3 | a key in `metadata.json` or `config.json` | the member, `#`, a JSON Pointer (ruled) | `config.json#/config/name` |
| fastText | a field of the `Args` block | `args/<name>` | `args/model` |
| fastText | the quantisation flag; the dictionary | `quant_input`; `dictionary` | as named in fastText's `FastText::loadModel` order (read in `formats/fasttext_layout.py`, not in fastText's source) |
| CRFsuite | a field of the file header; a chunk's field; the labels chunk | `header/<field>`; `<chunk>/<field>`; `labels` | `header/type`, `FEAT/num` |

`/` separates parts of a binary layout here, as the ruled NumPy
example does; a format whose path syntax is its own keeps it (a ZIP
member path, a GGUF key). The training layout of HDF5 and Keras v3
(KT1, KT2) follows the same rule: `/@training_config#/optimizer_config/class_name`
for HDF5; for Keras v3 the pointer into `config.json` the reader
walks (not written out here: the layout was not re-read).

Not checked: the CRFsuite and fastText field names against the
formats' own sources (read from Pitloom's `formats/crfsuite.py` and
`formats/fasttext_layout.py`); whether a GGUF key can hold a `/`
(nothing in the GGUF specification was read for this page); the ONNX
proposal on a file with `metadata_props` (no fixture has one).
