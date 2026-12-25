---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: the writing sites and the runs

See also: [remote-routes.md](remote-routes.md) (the step page),
[claims.md](claims.md) (what each site becomes),
[git-and-pypi.md](git-and-pypi.md) (sites A1 to A8, and the Git route),
[failures-and-limits.md](failures-and-limits.md) (the 47 nodes that
raise or warn).

Read and run at `main` 5b267982, 2026-12-09.

## The script

Kept outside the repository (the session's scratch folder); about 75 lines
of Python on `ast`. For each file it walks the tree and lists, with
file, line, enclosing function and the node's source text:

| Kind | What it matches |
| --- | --- |
| `SET` | an assignment to a subscript of a name or attribute holding `prov` |
| `CALL` | a call of `provenance_source`, `provenance_segment`, `provenance_note`, `field_provenance`, `claim_entry`, `record_claim`, `evidence_segment`, `record_dict_field_provenance`, `_hub_field_provenance`, `acquisition_provenance`, `Claim`, `SourceRef`, `CardDatasetSource`, `Acquisition`; and of the warning and error helpers `say_hub_failure`, `warn_instead`, `warn_over_cap`, `remote_error` |
| `STR` | a string constant, not a docstring, holding `Source:`, `Field:`, `Method:` or `File:` |
| `FSTR` | an f-string holding one of the four |
| `DICTOP` | `update`, `pop` or `setdefault` on such a name |

Run on the 28 files of `src/pitloom/extract/remote/` and 8 more:
`core/hub_dataset_id.py`, `core/model_originators.py`,
`core/model_parameters.py`, `extract/dataset/licence.py`,
`assemble/spdx3/provenance_acquisition.py`,
`assemble/_generators_pypi.py`, `assemble/_generators_git.py`,
`assemble/spdx3/ai.py`. Result: 131 nodes in 22 files; 84 write
provenance, 47 are the error and warning helpers (used in
[failures-and-limits.md](failures-and-limits.md)).

| File | Provenance nodes |
| --- | --- |
| `extract/remote/huggingface_field.py` | 25 |
| `assemble/spdx3/provenance_acquisition.py` | 22 |
| `extract/remote/huggingface_hub_info.py` | 11 |
| `extract/remote/huggingface_dataset.py` | 9 |
| `extract/remote/huggingface_fetch.py` | 7 |
| `extract/dataset/licence.py` | 5 |
| `core/hub_dataset_id.py` | 2 |
| `extract/remote/huggingface.py`, `assemble/_generators_pypi.py`, `assemble/spdx3/ai.py` | 1 each |
| the 8 Git files of `extract/remote/`, `assemble/_generators_git.py`, the 3 PyPI files of `extract/remote/` | 0 |

What the script does not see, found by reading: a value passed into a
shared helper and written there (`CardDatasetSource(source, source, ...)`
carries the model card's string onto every dataset element:
`hub_card_dataset`); the key prefix of `record_dict_field_provenance`
(`hyperparameters.<key>`). Several nodes are one site; the fold below
was done by hand.

## Sites

"Today" is the exact string, `<x>` a varying part. "Seen" means the
string was printed by a run of this plan ("The Hub runs", below);
"read" that it was only read in the code. "Test" names a test that
holds the exact string (by `grep -F` of the location text over
`tests/assemble`, `cli`, `conformance`, `core`, `export`, `extract`,
`id_registry`, `logging`, `messages`, `scripts` and `tests/*.py`, then
the hit read); "presence" means a test checks only that the key is
there or the prefix.

All Hub strings start `Source: Hugging Face Hub | `, left out below.

| Id | File, function | Field | Today | Seen | Test |
| --- | --- | --- | --- | --- | --- |
| H1 | `huggingface.py`, `_read_repository` | `name` | `Field: model_id` | seen | presence (`test_huggingface_metadata.py`, `test_read_huggingface_provenance_populated`) |
| H2 | `huggingface_field.py`, `_extract_description` | `description` | `Field: model card` | seen | none of the writer; `test_annotation_provenance_emit.py:274` uses the string as an input of the `minimal` filter |
| H3 | same, `_parse_config_data` | `type_of_model` | `Field: config.json (model_type)` | seen | presence |
| H4 | same | `architecture` | `Field: config.json (architectures)` | seen | presence |
| H5 | same, through `record_dict_field_provenance` (`extract/_extract_utils.py`) | `hyperparameters.<key>`, `hyperparameters.generation.<key>` | `Field: <key>`; `Field: generation.<key>` | seen | none |
| H6 | same, `_extract_domains` | `domain` | `Field: model card YAML (pipeline_tag)` | seen | none |
| H7 | same, `_extract_datasets`; `core/hub_dataset_id.py`, `hub_card_dataset`, `hub_card_datasets` | `datasets` on the model; `name`, `download_url` on each dataset | `Field: model card YAML (datasets)`, else `Field: model_info tags (dataset:*)`; a name taken from a page URL adds `\| Method: hub_dataset_id` | seen (card form) | card form: `test_every_stated_field_is_read_with_its_provenance`, `test_a_local_page_entry_has_one_method_per_record`, `test_a_listed_dataset_page_is_named_by_its_hub_id`; tag form: none |
| H8 | same, `_build_extra_data` | `base_model` | `Field: model card YAML (base_model)` | seen | none |
| H9 | same | `base_model_relation` | `Field: model_info tags (base_model:relation)` | seen | none |
| H10 | same | `doi` | `Field: model_info tags (doi:*)` | seen | none |
| H11 | same | `extra_data` | `Field: hub API / model card / tokenizer_config.json` | seen | none |
| H12 | same, `_build_extra_lists` | `extra_lists` | `Field: model card YAML (language / tags) / model_info tags (arxiv:*)` | seen | none |
| H13 | `huggingface_hub_info.py`, `_OWNER_PROVENANCE`, `hub_producer_and_count` | `originators`, `supplier` | `Field: model_info author \| Method: repository_owner` | seen | `test_huggingface_producer_count.py` (module constant, line 45) |
| H14 | same, `_stated_count_claim` (a typed claim, W5) | `parameter_count` | `Field: model_info safetensors.total \| Method: tensor_element_sum` (`gguf.total`) | seen | `test_huggingface_producer_count.py` (a format string, line 48) |
| H15 | same, `hub_revision` | `version` | `Field: model_info sha` | seen | presence and prefix (`test_huggingface_revision.py`) |
| H16 | same | `release_time` | `Field: model_info last_modified` | seen | presence |
| D1 | `huggingface_dataset.py`, `_apply_info` | `version` of a dataset | `Field: dataset_info sha` | seen | `test_every_stated_field_is_read_with_its_provenance` |
| D2 | same | `creator` | `Field: dataset_info author \| Method: repository_owner` | seen | the same, and `test_the_provenance_names_the_card_fields_and_no_keywords` |
| D3 | same, `_apply_card` | `description` | `Field: dataset card` | seen | the same two |
| D4 | same | `keywords` | `Field: dataset card tags` | written, then dropped: `keywords` is in `UNWRITTEN_DATASET_FIELDS` (`assemble/spdx3/dataset.py`); seen absent | `test_every_stated_field_is_read_with_its_provenance` |

Licence writers met (step 7; listed, left alone):

| Id | File, function | Today | Seen |
| --- | --- | --- | --- |
| L1 | `huggingface_fetch.py`, `_resolve_license` | `Field: model card YAML (license)` (two sites: a licence, and `unknown`) | read |
| L2 | same, through `_detect_license_from_hf_files` | `File: LICENSE \| Method: licenseid_detection \| Rule: single-text` (the `Rule` from the reading) | seen |
| L3 | same | `Method: licenseid_detection`, when the detector gives no string (fallback) | read |
| L4 | `extract/dataset/licence.py`, `dataset_licence`, `field_provenance` (called with `field_prefix="dataset card "`) | `Field: dataset card license \| Normalized-From: <x> \| Tool: licenseid==<v>` | seen |
| L5 | `assemble/spdx3/ai.py`, `_add_single_ai_model` | the default label `Source: model file / Hugging Face Hub` for `add_model_license` (a fault by rule 5 of [source.md](../source.md); removed, a licence with no recorded origin has no source entry) | read |

The acquisition record of the PyPI address route, sites A1 to A8, and
the Git route, which has no site, are in
[git-and-pypi.md](git-and-pypi.md).

## The Hub runs

A scratch driver (not in the repository) patches the three calls the
tests patch, `huggingface_hub.model_info`, `huggingface_hub.dataset_info`
and `HubFiles.fetch` (`tests/extract/remote/hf_patches/_hf_patches_base.py`,
`patch_hub_fetch`), to serve a scratch repository, and runs
`pitloom.assemble.generate_model_sbom("demo-org/demo-model", ...)`. All
of Pitloom between them runs: `_load_model_info`, `_fetch_all_hf_data`,
`read_card`, the dataset lookups, the assembly and the encoders.

The scratch repository: a card with `license: other`, `license_name`,
`pipeline_tag`, `tags`, `language` (`en`, `'no'`), `library_name`,
`base_model`, three `datasets` (a bare id, a page URL, a plain name);
`config.json` with two `architectures`; `tokenizer_config.json`;
`generation_config.json`; a `LICENSE` (the MIT text of an installed
package); an API answer with an `author`, a 40-digit `sha`, two times,
five tags (`arxiv:`, `doi:`, `base_model:finetune:`, `dataset:`, a
task) and `safetensors.total`; a dataset answer and a dataset card.

| Run | What differs | Exit | Stderr |
| --- | --- | --- | --- |
| base | as above, `LICENSE` of one line | 0 | one `INFO:` (`field-not-recordable`) |
| licence | the MIT text | 0 | the same |
| minimal | as licence, `detail="minimal"` | 0 | the same |
| timeout | `model_info` raises `TimeoutError` | 0 | `WARNING: ... no complete answer within 30 seconds; author, sha, ... not recorded; licence files not looked for; the model is named by the id as given [download-timeout]`, then `[hub-revision-unpinned]` |
| http403 | `model_info` raises `HfHubHTTPError` 403 | 0 | `... 403 Forbidden; ... [download-network-failed]`, `[hub-revision-unpinned]` |
| bad | `model_info` raises `ValueError` | 0 | `... the Hub's answer could not be read ... [hub-response-invalid]`, `[hub-revision-unpinned]` |
| dtimeout | `dataset_info` raises `TimeoutError` | 0 | one `[download-timeout]` per dataset id looked up (2) |
| longdesc | a first paragraph of 750 characters | 0 | nothing more |
| manydatasets | 27 dataset ids in the card | 0 | `WARNING: ... larger than the 20-dataset Hub-dataset-lookup cap; the first 20 looked up, 7 not [over-cap]` |

What the runs show (statement and comment line read on each element):

- base: 20 entries on the model, from H1 to H16 (H5 gives four,
  H13 two), 5 or 6 on a dataset looked up, 1 on the
  plain-name dataset; the SBOM is 19425 bytes.
- licence: the model gains `license` (L2) and a licence element with
  the same entry.
- minimal: the model keeps 4 entries, the 3 with a `Method`
  (`originators`, `supplier`, `parameter_count`) and the licence; every
  other Hub entry is dropped, as the label is in `TRANSPARENT_SOURCES`
  (`hugging face hub`, `_provenance_encoders.py`).
- timeout, http403, bad: the model has 13 entries; no `originators`,
  `supplier`, `parameter_count`, `version`, `release_time`, `doi`,
  `base_model_relation`; the card, config and dataset entries stay.
  Nothing in any Annotation or comment says that the request failed.
- longdesc: the description is 500 characters; its entry is the
  plain H2 string.
- manydatasets: the 7 datasets not looked up carry their `name` entry
  only; nothing on them or on the model says they were not looked up.

Values the SBOM holds with no entry, seen in the base run: the dataset
`download_url` composed from a bare id; `hf.model_id` and `hf.url`
(inside the `extra_data` entry, which names no part); the domain taken
from a card tag.

## Where the extra values are held

`extra_data` and `extra_lists` are written in the model's
`artifact-metadata/2` Annotation (seen: `hf.arxiv`, `hf.author`,
`hf.base_model`, `hf.base_model_relation`, `hf.created_at`, `hf.doi`,
`hf.language`, `hf.last_modified`, `hf.library_name`, `hf.license_name`,
`hf.license_raw`, `hf.model_id`, `hf.sha`, `hf.tags`,
`hf.tokenizer_class`, `hf.tokenizer_max_length`, `hf.url`). So the SBOM
holds each part, and the ruling of an entry per part applies
([measured page](../wiring-steps-3-to-6-measured.md#ruled-for-steps-4-and-6-a-field-from-several-keys-or-sources)).
Not seen: `hf.model_index` (no `model-index` in the scratch card).
