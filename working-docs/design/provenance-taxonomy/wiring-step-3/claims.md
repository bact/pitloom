---
Created: 2026-12-08
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 3: the claim each site becomes

See also: [model-readers.md](model-readers.md) (the step page),
[inventory.md](inventory.md) (the sites, by id),
[locations.md](locations.md) (the address notation per format),
[rulings.md](rulings.md), [questions.md](questions.md) (the open points,
all ruled 2026-12-09), [../method.md](../method.md), [../basis.md](../basis.md),
[../source.md](../source.md), [../change.md](../change.md).

Keys in this page written before 2026-12-09 are in their plural form;
the naming ruling ([../wiring-step-5/questions.md](../wiring-step-5/questions.md#names-are-singular))
makes them singular at each output change.

The plan of a step since built, in 0.26.0. Each row applies the taxonomy pages and the owner's
rulings for step 3 ([rulings.md](rulings.md);
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#step-3-model-readers))
to the code as read. A row marked "proposed" makes a choice no page
makes; "OP<n>" points to an open point of [questions.md](questions.md).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## The defaults of a row

Unless the row says otherwise, a claim is:

- asserter `originator`: the model's producer wrote the header the
  reader reads (as the legacy rows of `comma_list` and `array_length`
  already have it);
- method class `read`, not written ([../method.md](../method.md),
  "Classes": one key, field, tag or attribute of a structured format);
- no technique; basis `declared`;
- source: the model file's name as read, kind `artifact-content`
  (legacy label row `<model file name>`);
- no tool, no note.

The class of a value decoded from a code the file holds is `derived`
with `code-lookup`, by step 3 of "Choosing the class" in
[../method.md](../method.md) ("a lookup of a code the content holds").
Today four such values are written as a plain read: T2, T3, T5 and
the GGUF quantization (G3); a fifth, site S4's `framework` from the
`format` key, goes (question Q3). By the same rule two counts written as
plain reads today, K3a and N4, are `derived` with `element-count`. N5's
constant `numpy array` goes (OP4, ruled 2026-12-09: a type of model is
written only when observed). These corrections come from the class rule of the method page,
not from a legacy row (no old word exists for them).

"Goes (question Q3)": the field is one the SBOM does not hold
(`format_version`, `framework`, `framework_version`); by the ruling its
entry is dropped at PR 3.3 and no claim is built for it. Ten sites
write only such a field (C1, C2, G10, H1, H2, N1, O5, Q8, Q9, Q13); sites S4
and KC1 write one among others. Proposed: these ten are not converted
in PR 3.1 and PR 3.2, only removed in PR 3.3.

## Claims

| Id | Field | Asserter, class, technique, basis | Location | Tool, note, change |
|---|---|---|---|---|
| A1 | `properties.archive_contents` | default | none: what was listed is told by the field (as W4, [typed-claims.md](../wiring-step-2/typed-claims.md), item 3) | `Change: cut` when over 20 names (proposed; [../change.md](../change.md): "shortened to a limit") |
| A2 (W4) | `properties.archive_member_count` | `sbom-tool`, `derived`, `element-count`, `measured` | none (ruled, W4) | - |
| P1 (W1) | `parameter_count` | `sbom-tool`, `derived`, `tensor-element-sum`, `measured` | as step 2 decides; ONNX's two keys a JSON list | - |
| C1 | `framework` | goes (question Q3) | - | - |
| C2 | `format_version` | goes (question Q3) | - | - |
| C3 | `type_of_model` | `sbom-tool`, `derived`, `code-lookup`, `measured` (legacy row) | `header/type` | - |
| C4 | `properties.model_type`, `num_attributes`, `num_features`, `num_labels`, `labels` | default | `header/type`, `header/num_attrs`, `FEAT/num`, `header/num_labels`, `labels` | - |
| C5 (W2) | `parameter_count` | `sbom-tool`, `derived`, `element-count`, `measured` | `FEAT/num` | - |
| C6 | `description` | `sbom-tool`, `synthesized`, `label-summary`, `inferred` (legacy row) | `labels` | - |
| C7 | `outputs` | `sbom-tool`, `synthesized`, `format-implied`, `inferred` (legacy row) | `header/type`; `(one label per item)` dropped | - |
| T1 | `hyperparameters.<key>` | default | `args/<key>` | - |
| T2 | `quantization` | `sbom-tool`, `derived`, `code-lookup`, `measured` (a flag mapped to a word) | `quant_input` | - |
| T3 | `type_of_model` | `sbom-tool`, `derived`, `code-lookup`, `measured` | `args/model` | - |
| T4 | `domain` | `sbom-tool`, `synthesized`, `format-implied`, `inferred` (legacy row) | `args/model` | - |
| T5 | `properties.lossName` | `sbom-tool`, `derived`, `code-lookup`, `measured` | `args/loss` | - |
| T6 | `properties.labels` | default | `dictionary` | - |
| T7 | `outputs` | `sbom-tool`, `synthesized`, `format-implied`, `inferred` (legacy row) | `dictionary`; `(supervised class count)` dropped | - |
| G1 | `name`, `description`, `architecture` | default | the key (`general.name`, ...) | - |
| G2 | `version` | default | `general.version` | - |
| G3 | `quantization` | `sbom-tool`, `derived`, `code-lookup`, `measured` | `general.file_type` | - |
| G4 | `originators` | default (each key one name, no split) | JSON list of the keys present, `["general.author", "general.organization"]` (ruled form) | - |
| G6, G7 | `hyperparameters.<key>`, `properties.<key>` | default | the key; the three header fields as `header/version`, `header/tensor_count`, `header/kv_count` (proposed) | - |
| G8 (W3) | `properties.<key>.length` | whole array: `sbom-tool`, `derived`, `element-count`, `measured`; budget case: `originator`, `read`, `stated-length`, `declared` | the key | - |
| G9 | `datasets` | default | `general.datasets`; numbered keys: the list of keys read (OP7, settled by an existing ruling) | `Change: cut` past 1000 (F8) |
| G10 | `format_version` | goes (question Q3) | - | - |
| L1, L2 | `license` | default; converted here, written form changed in step 7 (question Q6, taken) | `general.license`, `general.license.name` | - |
| D1 | dataset `name` | `originator`, `parsed`, `url-path`, `declared` (legacy row; a GGUF variant needed: the row has kind `card`) | the `repo_url` key | - |
| D1 | dataset `download_url`, from the id | ~~default, with `Written` and `Change: respelled`~~ (superseded, owner 2026-12-09, Q-d: C, [questions.md](questions.md)): ~~`sbom-tool`, `synthesized`, `identifier-composition`, `inferred`, `Written` the id as stored, no `Tool`~~ (superseded the same day, Q-d: A): `sbom-tool`, `synthesized`, `identifier-composition`, `inferred`, no `Written`, no `Tool` (owner, 2026-12-09, Q-d: A); a stored URL that is the page: a plain read | the `repo_url` key | - |
| D2 to D4 | dataset fields | default | the key read | - |
| H1 | `framework_version` | goes (question Q3) | - | - |
| H2 | `format_version` | goes (question Q3); with it the fallback `v2` and the proposed technique `version-generation` | - | - |
| H3 | `properties.backend` | default | `/@backend` (proposed) | - |
| H4 | `properties.model_config_raw` | default | `/@model_config`; `(unparsed)` dropped (ruled) | `Change: cut` over 500 characters (F9) |
| K1 | `inputs` | default | the index used: `/@model_config#/config/layers/0/config/batch_shape` (ruled example); Keras v3 under `config.json#` | - |
| K2, K3d | `inputs` | default | `/@model_config#/config/layers/<i>/build_config/input_shape`, `/@model_config#/build_config/input_shape`; Keras v3 under `config.json#` | - |
| K3a | `properties.layer_count` | `sbom-tool`, `derived`, `element-count`, `measured` | the `layers` list: `/@model_config#/config/layers`; `(count)` dropped | - |
| K3b, K3c, K4 | `type_of_model`, `name`, `hyperparameters.<key>` | default | `/@model_config#/class_name`, `/@model_config#/config/name`, `/@model_config#/config/<key>`; Keras v3 under `config.json#` | - |
| KC1 | `properties.date_saved` | default | `metadata.json#/date_saved`; its `framework_version` entry goes (question Q3) | - |
| KT1, KT2 | `properties.optimizer`, `properties.<key>` | default | `/@training_config#/...` (HDF5); Keras v3 under `config.json#` ([locations.md](locations.md)) | - |
| N1 | `format_version` | goes (question Q3) | - | - |
| N2 | `properties.header_encoding` | `sbom-tool`, `derived`, `code-lookup`, `measured` (as [renames-and-migration-sweeps.md](../renames-and-migration-sweeps.md) mapped it) | `header/version[bytes 6-7]` | - |
| N3 | `properties.array_shape`, `array_dtype` | default | `header/shape`, `header/descr` | - |
| N4 | `properties.array_count` | `sbom-tool`, `derived`, `element-count`, `measured` | none (as W4) | - |
| N5 | `type_of_model` | goes (the constant `numpy array`; OP4, ruled 2026-12-09: written only when observed) | - | - |
| O1 | `properties.<key>` | default | `/producer_name`, `/domain`, ...; entries of `opset_import` and `metadata_props` by index: `/opset_import/<i>/version`, `/metadata_props/<i>/value` (by the ruled rule, OP1) | - |
| O2, O6 to O8, O10, O11 | `name`, `writing_tool`, `writing_tool_version`, `description`, `inputs`, `outputs` | default | `/graph/name`, `/producer_name`, `/producer_version`, `/doc_string`, `/graph/input`, `/graph/output` (by the ruled rule, OP1) | - |
| O3 | `license` | default; step as L1 (question Q6) | `/metadata_props/<i>/value` (by the ruled rule, OP1) | - |
| O4 | `originators` | `originator`, `parsed`, `list-split`, `declared` when split (legacy row); else default | `/metadata_props/<i>/value` (by the ruled rule, OP1) | `Change: split` ([../method.md](../method.md), ruled 2026-12-08); `Change: cut` past the bound (F6) |
| O5 | `format_version` | goes (question Q3) | - | - |
| O9 | `version` | SemVer flag set: `sbom-tool`, `derived`, `packed-version`, `measured` (legacy row); else default | `/model_version` (by the ruled rule, OP1) | - |
| O12 (new) | `type_of_model`, only when the graph is one `ai.onnx.ml` model of one kind (OP10, ruled B) | `sbom-tool`, `derived`, `code-lookup` (ruled, OP3), `measured` | the node: `/graph/node/<i>/op_type`, the first model node (ruled, OP3; by the ruled rule, OP1) | - |
| Y2 | `type_of_model` | `originator`, `parsed`, no technique, `declared` (ruled) | the member, `entire_model/data.pkl` (ruled) | `Tool: fickling <version>` (ruled) |
| Y3 | `properties.format_detail` | `sbom-tool`, `derived`, `format-signature` (taken, not ruled), `measured` | none | - |
| Y4 | `type_of_model` | as Y2 | none: the whole file | as Y2 |
| Q1 | `name` | default | the member, `#`, the key: `<member>#/name` or `<member>#/model_name` (ruled form) | - |
| Q2 to Q7 | `name`, `description`, `version`, `license`, `properties.author`, `properties.tags` | default (the licence, site Q5: as L1) | the member, `extra/name`, ... (its whole text is the value) | - |
| Q8, Q9 | `format_version` | goes (question Q3) | - | - |
| Q10 | `originators` | as site Q6 | `extra/author` | - |
| Q11, Q12 | `inputs`, `outputs` | default | `models/model.json#/signature/input_specs`, `Note: kind user_input` (ruled example); `output_specs`, `user_output` | - |
| Q13 | `framework_version` | goes (question Q3) | - | - |
| S2 to S5 | `originators`, `license`, the stated fields, `properties.<key>` | default; site S4's `framework` goes (question Q3) | `#/__metadata__/<key>` (ruled; `#/__metadata__/modelspec.author`) | - |
| X1 | `name` | `sbom-tool`, `synthesized`, `file-name-stem`, `inferred` (legacy row) | none; source: the file's name, kind `artifact-name` | - |
| X2 | `name` (cut) | as the name's claim | as it | `Change: cut` ([../change.md](../change.md) lists this case); the `Note` goes |

O12 is no site today: `_onnx_type_of_model` (`onnx.py:246`) writes the
constant `neural network` with no entry, and nothing for a graph with
an `ai.onnx.ml` node. By the ruling of 2026-12-09 the constant goes and
the type is written only when observed (PR 3.5); the table from an
`ai.onnx.ml` operator to a type word is the builder's, shown in the
user pages (OP3, ruled). The name of a model with no name of its own
and no file-name stem is `unknown` with the mark
`"stand_in": {"name": "stand-in-name"}` (OP5, ruled): a stand-in, no
claim, so no row; the format word as a name goes at PR 3.3
([questions.md](questions.md)). The licence claims
(sites L1, L2, O3, S3, Q5) are built in this step and printed as today's
strings until step 7 (question Q6).

The technique of this step ([rulings.md](rulings.md), "Taken, not
ruled"; none is registered in `core/claim/_techniques.py` on `main`
5b267982):

| Name | Class | Definition (one line) | Site |
|---|---|---|---|
| `format-signature` | `derived` | a file's format or container told from its signature bytes | Y3 (`raw pickle`: not a ZIP) |

`version-generation`, proposed by the draft for H2, is not needed: H2's
entry goes (question Q3).

## The legacy lookup on each old word and label

Run 2026-12-08 (`legacy_rows.py`, `pitloom.core.claim.legacy_lookup`);
re-run once, 2026-12-09, on `main` 5b267982 by one sub-agent with the
same script, output identical.

| Old word or label | Family | Rows | Fits the claim above |
|---|---|---|---|
| `tensor_element_sum` | method | 2 (file route, Hub route) | yes (file route) |
| `one_weight_per_feature`, `member_count` | method | 1 each | yes |
| `array_length` | method | 2 (whole array, header budget) | yes |
| `crfsuite_model_type` | method | 1: `derived`, `code-lookup` | yes |
| `generated_from_labels` | method | 1: `synthesized`, `label-summary` | yes |
| `derived_from_format` | method | 1: `synthesized`, `format-implied` | yes |
| `comma_list` | method | 1: `parsed`, `list-split` | yes |
| `semver_bit_packed` | method | 1: `derived`, `packed-version` | yes |
| `file_name_stem` | method | 1: `synthesized`, `file-name-stem`, kind `artifact-name` | yes, but see X1 below |
| `hub_dataset_id` | method | 2 (name: `parsed`, `url-path`; location: `read`), both kind `card` | no: the GGUF route's source is the model file (`artifact-content`); `claim_entry` compares the kind a row sets and would raise |
| `declared` | evidence | 2 (the source's own; a registry's digest) | yes (G8 budget case) |
| a model file name (`stories260K.gguf`) | label | none by exact lookup; the pattern row `<model file name>` gives `artifact-content` | yes, the kind is passed by the writer as a constant (as in step 2) |
| `Pitloom generator` | label | 1: lands on "no source" | no for X1: the `file_name_stem` row gives kind `artifact-name`, which needs a source; see below |
| `Field`, `Method`, `Note`, `Evidence`, `Source`, `Value` | key | 1 each (`Location`; `Method`, `Technique`; `Note`; `Basis`; `Source`, `Kind`; `Value`) | yes |

Each of the 11 method words has at least one row. Two rows do not fit the
writer that would use them (writer's choices, not the owner's):

- `hub_dataset_id` needs a variant with kind `artifact-content` for the
  GGUF route before D1 can go through `claim_entry`.
- X1: `claim_entry` (`core/legacy_entry.py:122`) writes
  `Source: <claim.source.label>`. To print today's `Source: Pitloom
  generator` the claim would need that label, which is no file and has
  no kind; the claim the rows describe has the model's file name and
  kind `artifact-name`. So X1 stays a constant string until PR 3.3, or
  `LegacyForm` gains a label override.

No lookup exists for a `Field` text: the locations of
[locations.md](locations.md) were classified by reading, not by the
mapping.
