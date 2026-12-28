---
Created: 2026-09-17
Last-Modified: 2026-12-26
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Dataset-to-model relationship linking

See also: [roadmap.md](../design/roadmap.md) (Near-term -- "Extractors"),
[sbom-enrichment.md](../design/sbom-enrichment.md) (the enrichment
design this feeds into).

Split out of `roadmap.md` (2026-09-17) once this item's detail grew
past a summary.

## What shipped

`AiModelMetadata` carries dataset references (`DatasetReference`,
`pitloom.core.dataset_metadata`). `add_datasets_for_model()`
(`src/pitloom/assemble/spdx3/dataset.py`) emits `trainedOn`/`testedOn`
`Relationship`s natively. For the four roles SPDX 3.0.1 lacks it writes
the nearest true type with the comment `dataset role: <role>`:
`finetunedOn` and `pretrainedOn` as `trainedOn`, `validatedOn` and
`evaluatedOn` as `testedOn` (ruled 2026-12-21, as a model's derivation is
`derivation: <word>`: one comment builder, prefix and word; why the type
is the nearest true one is in format gap FG-44, not the comment). Any
other role is `other` with `dataset role: <role>`. The reference keeps the
precise role; SPDX 3.1 has all four types natively.

Wired in from `assemble/spdx3/ai.py` and `_document_model.py`.

## One dataset, several roles

`add_datasets_for_model()` first merges the references that name one dataset
(`pitloom.core.dataset_merge`, key from `core/dataset_names.dataset_key`), then
builds one package, creator and licence elements per dataset and one
relationship per SPDX 3.0.1 type its roles map to
(`assemble/spdx3/dataset_roles.role_relationships`). Two roles on one type
(`trainedOn` and `finetunedOn`, or `finetunedOn` and `pretrainedOn`) give
one edge whose comment names every approximated role in the table's order
(`dataset role: finetunedOn, pretrainedOn`), whatever the references' order, so that the
relationship fold ([fragment-relationship-amend.md](fragment-relationship-amend.md))
finds no two edges of one type from one build to join (or, for `other`, to
keep apart). A blank role is `other` commented `no role stated`,
with a `dataset-field-invalid` `WARNING:`. The `loom` SDK uses the same rule:
`add_validation_dataset()` is the role `validatedOn`.

Before the merge, a `download_url` or `croissant_url` that is no URI (a library
caller's: the readers check theirs) is left out with one `dataset-field-invalid`
`WARNING:` per dataset and field, so another reference may still state it. A
URI with no host (`doi:`, `urn:`, `file:///`) is kept. A local card's
`datasets:` and a Hub card's are read by the same helpers
(`extract/dataset/values.py`), a bare text as one dataset.

The Python SDK (`loom.Run`) builds its packages itself
(`_loom_dataset.LoomElements`) and applies the same name rule: a name that is no
file is keyed by `dataset_key`, so `Org/Data` and `org/data` are one package
named as first declared, with one `WARNING:` when the registry pins another id
under a later spelling. A name that is an existing path (hashed or not) is never
folded (two files may differ only in case). A drift-guard test compares the SDK
with `distinct_dataset_names`. `add_output_dataset(input_datasets=...)` still
matches the strings an input was declared with.

- The first reference's values win. A later one fills a field the first leaves
  unset (`None`, empty text or list, or a placeholder: `noAssertion`, `unknown`,
  `N/A`, any case; a stated `0` is a value), with that field's provenance, and
  drops the provenance of the placeholder it replaced. An empty list counts as
  unset because `DatasetMetadata` cannot tell it from an absent one. `license`
  and `further_licenses` move together.
- Two references that both set a field to different values keep the first and
  log one `WARNING: FIELD=<field>: references to dataset <name> differ; ...` per
  field and dataset. Download locations differing only in case do not count.
- Enrichment's creation info is looked up under every merged spelling.
- Not merged: a dataset's parts (train, test). See
  [dataset-splits.md](../design/dataset-splits.md).
