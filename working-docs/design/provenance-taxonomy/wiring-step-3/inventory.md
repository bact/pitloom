---
Created: 2026-12-08
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the writing sites of the model readers

See also: [model-readers.md](model-readers.md) (the step, headline
numbers, what was not checked), [claims.md](claims.md) (the claim each
site becomes), [rulings.md](rulings.md),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md)
(the first measurement).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular))
makes them singular at each output change.

A bare `Qn` in these pages is a PT2 site (Q1 to Q13 below), unless it
is written "question Qn" (the questions of [questions.md](questions.md),
Q1 to Q8).

The plan of a step since built, in 0.26.0. Every site below was found by a script walking the
syntax tree of `src/pitloom/extract/ai_model/*.py` and
`extract/ai_model/formats/*.py` on the tree of 2026-12-08, then read in
the code. Entry counts come from running `loom model` offline on the
27 model fixtures (`SOURCE_DATE_EPOCH=1767225600`, Annotation form,
detail `full`) and assigning each entry to a site by a rule per format,
field and location (script `site_of_entry.py`; every entry matched one
rule, none was left over). Re-run 2026-12-09 on `main` 5b267982: the
syntax-tree rows, the 27 SBOMs, the entries and the counts per site
are identical, and every `file:line (function)` below still holds the
cited statement (`src/pitloom` showed no difference from the tree of
2026-12-08). `crfsuite.py` is `extract/ai_model/crfsuite.py`, not its
namesake in `formats/`.

## How a site is counted

A site is one place in the code that composes the text of an entry: a
`provenance_segment(..., "Field", ...)` call that is not inside another,
a helper that writes an entry for every key of a map, a copy of one
entry to another field, or a `record_claim` call (already converted in
step 2). A helper used by several fields with different locations
(`_Progress.field_at` in `hdf5_config.py`) counts once per caller. Two
calls that compose one entry (a `Field` then a `Method` segment) are
one site.

## Totals

| What | Number | How obtained |
|---|---|---|
| Outermost `provenance_segment` calls in the folder | 71 (63 `Field`, 8 `Method`) | run, script `count_outer_segments.py` |
| Map helpers (`record_dict_field_provenance`) called in the folder | 6 | run, script `inventory_sites.py`; the helper itself is in `extract/_extract_utils.py` |
| Copies of an entry to another field | 1 (PT2 `originators`) | read |
| Sites converted in step 2 (W1 to W4) | 4 | read, `record_claim` calls |
| Sites outside the folder writing a model element's entry | 2 (`core/ai_metadata.py`) | read |
| Sites in all | 84: 80 not converted, 4 converted | counted from the table |
| Of those, on the model element | 80 (4 write on a dataset element) | counted |
| Sites reached by the 27 fixtures | 58 (54 not converted) | run |
| Entries on the model elements | 297 on 27 SBOMs (one more on a licence element) | run |
| Entries with a `Method` word | 60: 30 of W1 to W4, 20 `file_name_stem`, 10 of five unconverted sites | run |
| Entries pinned by the golden file | 277 (297 less the 20 `file_name_stem`, which `read_ai_model` does not write) | read the golden file, counted by script |

### Against the first measurement (71 sites, 297 entries)

- 297 entries: the same number, on the same 27 fixtures.
- 71 sites: reproduced exactly as the number of outermost
  `provenance_segment` calls (63 `Field`, 8 `Method`). That count is a
  count of calls, not of sites. From it to the 84 here: the six map
  helpers write 126 of the 297 entries and call no
  `provenance_segment` in the folder (+6); `field_at` is one call for
  four sites (+3); three sites take two calls each (ONNX `originators`
  and `version`, the GGUF dataset `name` of `_named_entry`) (-3); the
  PT2 copy (+1); W1 to W4 (+4); `core/ai_metadata.py` (+2).
- "63 plain, 8 with a method word": both hold as call counts. By site,
  8 unconverted sites write a method word (C3, C6, C7, T4, T7, O4, O9,
  D1); 5 of them are reached by the fixtures (10 entries).
- The first measurement did not say how many of the 71 the fixtures
  reach: 54 of the 80 unconverted sites are reached, 26 are not
  (marked 0 below).

## The sites

`Converted`: `W1` to `W4` are the step-2 writers (their claims are in
`extract/ai_model/_content_claims.py`). `<where>` is `model_config` for
HDF5 and `config` for Keras v3 (`ConfigLayout.where`); `<training>` is
`training_config` (HDF5) or the Keras compile layout. File names are
under `src/pitloom/extract/ai_model/` unless a folder is given.

| Id | File:line (function) | Field | `Field` text today | Method, Evidence | Converted | Entries |
|---|---|---|---|---|---|---|
| A1 | `archive_member.py:87` (`record_archive_contents`) | `properties.archive_contents` | `ZIP archive structure` | - | no | 4 |
| A2 | `archive_member.py:90` | `properties.archive_member_count` | `ZIP archive structure` | `member_count` | W4 | 4 |
| P1 | `parameter_count.py:86`; callers `gguf.py:220`, `onnx.py:430`, `safetensors.py:131`, `_pt2_graph.py:247` | `parameter_count` | `tensor_infos`; `graph.initializer, graph.sparse_initializer`; `tensor shapes (header only)`; `data/weights/model_weights_config.json tensor_meta.sizes` | `tensor_element_sum` | W1 | 13 |
| C1 | `crfsuite.py:147` (`read_crfsuite`) | `framework` | `magic` | - | no | 2 |
| C2 | `crfsuite.py:148` | `format_version` | `version` | - | no | 2 |
| C3 | `crfsuite.py:149` | `type_of_model` | `header.type` | `crfsuite_model_type` | no | 2 |
| C4 | `crfsuite.py:159` | `properties.<key>` (5 keys) | `header.type`, `header.num_attrs`, `FEAT.num`, `header.num_labels`, `labels CQDB` | - | no | 10 |
| C5 | `crfsuite.py:167` | `parameter_count` | `FEAT.num` | `one_weight_per_feature` | W2 | 2 |
| C6 | `crfsuite.py:174` | `description` | `labels CQDB` | `generated_from_labels` | no | 2 |
| C7 | `crfsuite.py:182` | `outputs` | `header.type (one label per item)` | `derived_from_format` | no | 2 |
| T1 | `fasttext.py:328` (map helper) | `hyperparameters.<key>` | `args.<key>` | - | no | 20 |
| T2 | `fasttext.py:336` (`read_fasttext`) | `quantization` | `quant_input` | - | no | 2 |
| T3 | `fasttext.py:338` | `type_of_model` | `args.model` | - | no | 2 |
| T4 | `fasttext.py:340` | `domain` | `args.model` | `derived_from_format` | no | 2 |
| T5 | `fasttext.py:349` | `properties.lossName` | `args.loss` | - | no | 2 |
| T6 | `fasttext.py:353` | `properties.labels` | `labels` | - | no | 2 |
| T7 | `fasttext.py:356` | `outputs` | `labels (supervised class count)` | `derived_from_format` | no | 2 |
| G1 | `gguf.py:160` (`_first_stated`) | `name`, `description`, `architecture` | `general.name`, `general.description`, `general.architecture` | - | no | 7 |
| G2 | `gguf.py:179` | `version` | `general.version` | - | no | 0 |
| G3 | `gguf.py:185` | `quantization` | `general.file_type` | - | no | 3 |
| G4 | `gguf.py:201` (`_originators`) | `originators` | the keys present, comma-joined: `general.author, general.organization` | - | no | 0 |
| G6 | `gguf.py:246` (map helper) | `hyperparameters.<key>` | `<key>` | - | no | 29 |
| G7 | `gguf.py:247` (map helper) | `properties.<key>` | `<key>`, also `GGUF.version`, `GGUF.tensor_count`, `GGUF.kv_count` | - | no | 57 |
| G8 | `gguf.py:255` | `properties.<key>.length` | `<key>` | `array_length`; `Evidence: declared` when the header budget stopped inside the array | W3 | 11 |
| G9 | `_gguf_datasets.py:347`, stored at `gguf.py:363` | `datasets` | the parts used, comma-joined: `general.dataset.<id>.*`, `general.datasets` | - | no | 0 |
| G10 | `gguf.py:366` | `format_version` | `GGUF.version` | - | no | 4 |
| L1 | `_gguf_licence.py:47` | `license` | `general.license` | - | no | 0 |
| L2 | `_gguf_licence.py:51` | `license` | `general.license.name` | - | no | 0 |
| D1 | `_gguf_datasets.py:138` (`_hub_entry`) | dataset `name`, `download_url` | the `repo_url` key | `hub_dataset_id` | no | 0 |
| D2 | `_gguf_datasets.py:156`, `:171` (`_named_entry`) | dataset `name`, `download_url` | `general.dataset.<n>.name`, `general.dataset.<n>.repo_url` | - | no | 0 |
| D3 | `_gguf_datasets.py:210` (`_numbered_entry`) | dataset `version` and other fields | `general.dataset.<n>.<key>` | - | no | 0 |
| D4 | `_gguf_datasets.py:237` (`_listed_entry`) | dataset `name`, `download_url` | `general.datasets` | - | no | 0 |
| H1 | `hdf5.py:184` (`_keras_format_version`) | `framework_version` | `keras_version attribute` | - | no | 1 |
| H2 | `hdf5.py:192` | `format_version` | `keras_version attribute (major version)` | - | no | 1 |
| H3 | `hdf5.py:275` (`read_hdf5`) | `properties.backend` | `backend attribute` | - | no | 1 |
| H4 | `hdf5.py:292` | `properties.model_config_raw` | `model_config attribute (unparsed)` | - | no | 0 |
| K1 | `hdf5_config.py:200` (`extract_input_from_layers`) | `inputs` | `<where>.config.layers[InputLayer].config.batch_shape` | - | no | 2 |
| K2 | `hdf5_config.py:210` | `inputs` | `<where>.config.layers[<i>].build_config.input_shape` | - | no | 0 |
| K3a | `hdf5_config.py:314` (via `field_at`, `:279`) | `properties.layer_count` | `<where>.config.layers (count)` | - | no | 2 |
| K3b | `hdf5_config.py:352` | `type_of_model` | `<where>.class_name` | - | no | 2 |
| K3c | `hdf5_config.py:363` | `name` | `<where>.config.<key>` | - | no | 2 |
| K3d | `hdf5_config.py:389` | `inputs` | `<where>.build_config.input_shape` | - | no | 0 |
| K4 | `hdf5_config.py:330` (map helper) | `hyperparameters.<key>` | `<where>.config.<key>` | - | no | 2 |
| KC1 | `keras_config.py:155` (`read_metadata`) | `framework_version`, `properties.date_saved` | `metadata.json <key>` | - | no | 2 |
| KT1 | `keras_training_config.py:92` (`_read_optimizer`) | `properties.optimizer` | `<training>.optimizer_config.class_name` (or `.optimizer`, `.optimizer.class_name`) | - | no | 0 |
| KT2 | `keras_training_config.py:203` | `properties.<key>` (loss, metrics, ...) | `<training>.<key>` | - | no | 0 |
| N1 | `numpy.py:117` (`_read_npy_metadata`) | `format_version` | `.npy format header version (bytes 6-7)` | - | no | 3 |
| N2 | `numpy.py:121` | `properties.header_encoding` | `.npy header encoding (from format version)` | - | no | 3 |
| N3 | `numpy.py:132` | `properties.array_shape`, `properties.array_dtype` | `.npy header` | - | no | 6 |
| N4 | `numpy.py:206` (`_read_npz_metadata`) | `properties.array_count` | `.npz archive members` | - | no | 1 |
| N5 | `numpy.py:306` (`read_numpy`) | `type_of_model` | `format type` | - | no | 4 |
| O1 | `onnx.py:182` (map helper) | `properties.<key>` | `<key>` (`producer_name`, `opset.<domain>`, `metadata_props.<key>`, ...) | - | no | 13 |
| O2 | `onnx.py:230` (`_resolve_onnx_name`) | `name` | `graph.name` | - | no | 2 |
| O3 | `onnx.py:281` (`_resolve_onnx_license`) | `license` | `metadata_props.model_license` | - | no | 0 |
| O4 | `onnx.py:300`, `:302` (`_resolve_onnx_originators`) | `originators` | `metadata_props.model_author` | `comma_list` when the text holds a comma | no | 0 |
| O5 | `onnx.py:385` (`read_onnx`) | `format_version` | `ir_version` | - | no | 5 |
| O6 | `onnx.py:392` | `writing_tool` | `producer_name` | - | no | 4 |
| O7 | `onnx.py:397` | `writing_tool_version` | `producer_version` | - | no | 3 |
| O8 | `onnx.py:404` | `description` | `doc_string` | - | no | 0 |
| O9 | `onnx.py:409`, `:411` | `version` | `model_version` | `semver_bit_packed` when the SemVer flag is set | no | 0 |
| O10 | `onnx.py:424` | `inputs` | `graph.input` | - | no | 5 |
| O11 | `onnx.py:428` | `outputs` | `graph.output` | - | no | 5 |
| Y2 | `pytorch.py:259` (`_read_pytorch_zip`) | `type_of_model` | `<member>.pkl (fickling)` | - | no | 2 |
| Y3 | `pytorch.py:328` (`read_pytorch`) | `properties.format_detail` | `raw pickle format` | - | no | 0 |
| Y4 | `pytorch.py:335` | `type_of_model` | `raw pickle (fickling)` | - | no | 0 |
| Q1 | `pytorch_pt2.py:101` (`_read_pt2_meta_entry`) | `name` | `<member>.name` or `<member>.model_name` | - | no | 0 |
| Q2 | `pytorch_pt2.py:217` (`_read_pt2_extra_files`) | `name` | `extra/name` | - | no | 0 |
| Q3 | `pytorch_pt2.py:221` | `description` | `extra/description` | - | no | 1 |
| Q4 | `pytorch_pt2.py:227` | `version` | `extra/<version key>` | - | no | 1 |
| Q5 | `pytorch_pt2.py:233` | `license` | `extra/license` | - | no | 1 |
| Q6 | `pytorch_pt2.py:238` | `properties.author` | `extra/author` | - | no | 1 |
| Q7 | `pytorch_pt2.py:246` | `properties.tags` | `extra/tags` | - | no | 1 |
| Q8 | `pytorch_pt2.py:310` (`_read_pt2_format_version`) | `format_version` | `<prefix>archive_version` | - | no | 1 |
| Q9 | `pytorch_pt2.py:384` (`_read_pt2_zip`) | `format_version` | `version file` | - | no | 0 |
| Q10 | `pytorch_pt2.py:507` (`read_pytorch_pt2`) | `originators` | a copy of Q6's entry | - | no | 1 |
| Q11 | `_pt2_graph.py:160` (`read_pt2_graph`) | `inputs` | `models/model.json signature.input_specs user_input` | - | no | 1 |
| Q12 | `_pt2_graph.py:164` | `outputs` | `models/model.json signature.output_specs user_output` | - | no | 1 |
| Q13 | `_pt2_graph.py:168` | `framework_version` | `models/model.json torch_version` | - | no | 1 |
| S2 | `safetensors.py:160` (`_originators`) | `originators` | `__metadata__.modelspec.author` | - | no | 0 |
| S3 | `safetensors.py:177` (`_license`) | `license` | `__metadata__.<key>` | - | no | 0 |
| S4 | `safetensors.py:195` (`_stated_field`) | `framework`, `name`, `description`, `version`, `architecture`, `quantization` | `__metadata__.<key>`, the first key present | - | no | 5 |
| S5 | `safetensors.py:269` (map helper) | `properties.<key>` | `__metadata__.<key>` | - | no | 5 |
| X1 | `core/ai_metadata.py:528` (`resolve_name`) | `name` | none: `Source: Pitloom generator \| Method: file_name_stem` | `file_name_stem` | no | 20 |
| X2 | `core/ai_metadata.py:531` | `name` (appended) | `\| Note: cut to 1024 characters` on the name's entry | - | no | 0 |

The table has 84 rows; the PyTorch and PT2 archive listings and member
counts (`keras.py:70`, `pytorch.py:248`, `pytorch_pt2.py:366`) are the
three callers of A1 and A2, and are not rows of their own.

After the owner's ruling that an entry is only for a value the SBOM
holds ([rulings.md](rulings.md)), ten sites write only such a field
and stop writing an entry at PR 3.3: C1, C2, G10, H1, H2, N1, O5, Q8,
Q9, Q13 (20 of the 26 dropped entries in the corpus; the other 6 are
site S4's `framework`, 5, and site KC1's `framework_version`, 1; counted from
the re-run's entries). The ONNX type, written
today with no entry and no site, gets a site of its own at PR 3.5 (O12
in [claims.md](claims.md)).

## Other writers that touch these entries

Read in the code; none writes an entry of its own.

- `extract/ai_model/limits.py:162` (`cap_entries`): drops the entries
  of map keys cut by the per-field entry cap.
- `extract/scanner.py`: puts the real member name back for a model read
  from a wheel (`relabel_entry`, which reads both forms).
- `core/provenance.py:63` (`GENERATED_METHODS`) and
  `assemble/spdx3/_fragments_generated.py`: read the `Method` words
  `generated_from_labels` and `derived_from_format` to let a fragment
  replace a generated value (listed for the flip in
  [../wiring-step-2/flip.md](../wiring-step-2/flip.md), "PR 2.3b").
- `assemble/spdx3/_ai_package.py`: writes the element; it adds no entry
  (read on `origin/main` of 2026-12-08, not re-read after PR 683).

## Tests that pin these strings

- `tests/extract/ai_model/test_provenance_golden.py` with
  `tests/fixtures/aimodels/provenance-golden.json`: 277 entries, the 27
  fixtures, every segment of every entry `read_ai_model` returns
  (read). It does not hold X1, X2 or a dataset element's entries.
- The 26 sites the fixtures do not reach: named in other test files, by
  a grep of `tests/extract/`, `tests/extract/ai_model/`, `tests/core/`
  and `tests/assemble/` for one literal of each (for example
  `general.license`: 7 files, `semver_bit_packed`: 3,
  `comma_list`: 2, `hub_dataset_id`: 2, `raw pickle (fickling)`: 1,
  `model_config attribute (unparsed)`: 1). Not checked: that each such
  test asserts the whole entry. No file in those folders names
  `optimizer_config.class_name`, `training_config.loss`,
  `compile_config.loss` or `cut to 1024 characters`.
- `tests/_provenance_methods.py` (the guard on method words in the
  source) and `tests/test_provenance_builders_lint.py`: read only in
  their step-2 description.
