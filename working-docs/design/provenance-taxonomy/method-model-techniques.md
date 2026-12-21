---
Created: 2026-12-16
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Method: four techniques of model provenance

See also: [method.md](method.md) (the classes, the registry table and
"Adding a technique"; this section was moved out of it on 2026-12-16,
for the size of the page, and narrowed the same day),
[model-claims-replay](../../implementation/model-claims-replay/README.md)
(the decision log) and its
[mapping.md](../../implementation/model-claims-replay/mapping.md) (what
the Model Provenance Kit's outputs map to).

Added for the replay of the model provenance work; registered in
`core/claim/_techniques.py`. `same-folder-grouping` is final (owner,
2026-12-17) and has a writer since slice 3 of the replay
(`extract/_model_grouping_attach.py`); `relation-implied` is final
(owner, 2026-12-20); the two comparisons are in `PROVISIONAL` until the
owner rules each name. The two comparisons have a
writer since slice 8 (`enrich/provenance_kit/_enricher.py`;
[slice-8.md](../../implementation/model-claims-replay/slice-8.md));
`relation-implied` since slice 6 (`core/dataset_roles.py`;
[slice-6.md](../../implementation/model-claims-replay/slice-6.md)). Each was checked against the 38 techniques
registered on `main` (34 and the four stand-ins) first
([method.md](method.md), "Adding a technique"): none is the same
operation.

| Technique | Class, basis | Nearest existing | Why not that one |
| --- | --- | --- | --- |
| `relation-implied` | `synthesized`, `inferred` | `format-implied` | its proxy is the file's format; here the proxy is the kind of a relationship another claim states. `code-lookup` (`derived`) maps a code the content holds and has one right answer; a role taken from a relation can be wrong |
| `same-folder-grouping` | `synthesized`, `inferred` | `bundled-library`, `library-file-suffix`, `file-name-stem` | each makes one value about one file from its place or name; this one says several files are one model. The folder decides: only files directly in one folder whose `config.json` is a model's are grouped, each of another format; a like file name is one more condition for a variant, never enough alone (the old stack's `_model_grouping.py`, `_model_variants.py`), so the name stays |
| `weight-comparison` | `matched`, `detected` | `license-text`, `content-type` | each names the best match of one content in a reference set of texts or types; here the set is of models and what is matched is the weights |
| `architecture-comparison` | `matched`, `detected` | `installed-requirement-match` | that one matches a requirement to a package by name; here what is matched is the configuration a model states |

## `same-folder-grouping`: a judgement only (narrowed 2026-12-16)

The technique is for one statement: "these files are one model". That
is a judgement Pitloom makes from where the files lie, it can be wrong
(two unrelated models saved into one folder), so it needs a claim:
`synthesized`, `inferred`.

"The files of the model directory" is not that. The files a directory
holds are a listing, read from the file system; nothing is judged, so
it gets no claim and no technique (a fact with no judgement and no
value on an element has no entry, as on `main`). The first definition
covered both; the listing is dropped from it.

Two writers make the judgement (2026-12-18): a primary's entry, of the
unread files listed under it (`other_serialization`, slice 3), and a
variant's entry, of the read file it is another serialisation of
(`variant_of`, slice 7: the same folder and config, each format once,
names alike). One technique for both: the judgement is the same, only
the SPDX form differs (`contains`, `hasVariant`).

## The two comparisons: a scan's best match only (narrowed 2026-12-16)

Why two techniques and not one: they examine different things (the
weights; the stated configuration), a tool can run one without the
other, and agreement of stated structure says less than agreement of
weights. Why `matched`: the value names its best match in a reference
set, of models, by similarity (the class's definition; step 1 of
"Choosing the class"), so the claim carries `Tool` (owner, 2026-12-15:
a finding of the Model Provenance Kit, which Pitloom runs, is
`sbom-tool`, `matched`, `detected`, `Tool: cisco-ai-provenance-kit
<version>`; asserter.md, rule 3). The names hold no tool, format or
product name and no basis word; `relation-implied` follows
`format-implied`.

`matched` is a best match in a reference set, so the two techniques
are for the kit's **scan** mode only (the model, among a reference
set, that best matches). What they do not cover:

| The kit's output | Is | Written as |
| --- | --- | --- |
| compare mode: does model A agree with a named model B | agreement of two values, no best match in a set | the kit's own claim under `base_model_match`, `Method: matched` with no technique and no value, carrying the existing key `Agrees`, which points at the card's claim of `base_model` (owner, slice 8; the class for a comparison with one named model is provisional: slice-8.md) |
| a value relayed from `config.json` (`model_info.*`) | the file's own statement, passed on (a relay does not change the asserter) | `originator`, `declared`, source that file; no match |
| the command line of the run | no method | the run is `Tool` |
| the score of a match | no facet | `Note` |
| the identity of the reference set | the claim key `Reference` (owner, slice 8; [basis.md](basis.md), "What a reader can check again": the kit's data ships apart from the tool and the format has no property for it) | `Reference: <set name> sha256:<hex>`, on a scan's claim only; what names the set: slice-8.md |
| a scan that ran and matched nothing | a source read that gave no claim | outcome `inconclusive`, reason `no-match` (existing) |
| a kit that could not run | a source that gave nothing | a kit that is not there stops the command (owner, slice 8), so `tool-missing` has no writer; a run that gave no report is outcome `failed`, reason `tool-incompatible` (existing; provisional for a timeout: slice-8.md) |

## A note for the readers that count (slices 9 and 10)

`tensor-element-sum` is defined in [method.md](method.md) by the tables
it sums (a safetensors header, GGUF `tensor_infos`, ONNX initializers,
PT2 `model_weights_config.json`). A reader that adds a table (TF Lite
tensors, a Core ML ML Program's `weight.bin` index) must name the new
table and its counting rule in that row, in the same change: a count
summed from shapes a file states is `measured` only because the
technique names the part that was read in full
([basis.md](basis.md), "The part that carries the fact").
