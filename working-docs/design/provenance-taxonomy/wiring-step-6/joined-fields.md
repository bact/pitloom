---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: fields from several keys or files on the Hub route

See also: [claims.md](claims.md) (the claim of each part),
[inventory.md](inventory.md) (the runs),
[../wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#ruled-for-steps-4-and-6-a-field-from-several-keys-or-sources)
(the ruling), [../source.md](../source.md) (rules 2 and 4),
[../wiring-step-4/joined-fields.md](../wiring-step-4/joined-fields.md)
(the same question for project metadata).

The rulings: one source per claim; a table gets an entry per part; one
value from several keys of one file is one claim whose location is a
JSON list; one value from two files is two claims; a location
addresses and does not select (a list taken whole is the location, the
selection goes to `Note`).

## Fields fed by more than one key or file

Read in `extract/remote/huggingface_field.py`, `huggingface_fetch.py`,
`huggingface_hub_info.py`; the cases marked "seen" were in the base run.

| Field | Keys and files | What wins today | Entries today | Entries by the rulings |
| --- | --- | --- | --- | --- |
| `extra_data` | the API (`author`, `sha`, `created_at`, `last_modified`), the card (`library_name`, `license_name`, `license`, `model-index`, `base_model`), `tokenizer_config.json` (`tokenizer_class`, `model_max_length`), the API tags (`base_model:`, `doi:`), and two values from no source (`hf.model_id`, `hf.url`) | each part has one source; nothing competes | one entry naming three sources; seen | one per part ([claims.md](claims.md)); 14 parts in the base run |
| `extra_lists` | the card (`language`, `tags`) and the API tags (`arxiv:`) | the same | one entry naming two sources; seen | one per part: 3 |
| `domain` (`ai_domain`) | the card's `pipeline_tag`, then each card tag that is a task name (a fixed list of 44, `_DOMAIN_TAGS`, counted by import), once each | both kept, `pipeline_tag` first | `Field: model card YAML (pipeline_tag)`, even when tags added values; no entry when only tags gave one | one claim from one file: location `["#/pipeline_tag", "#/tags"]` when both gave a value, `Note: task names only` for the selection |
| `type_of_model`, `architecture` (one property, `ai_typeOfModel`) | `config.json` `model_type`, and the first of `architectures` | both kept, two values; seen | two entries | two claims (two fields), `#/model_type`, `#/architectures/0` |
| `datasets` (the `trainedOn` relationships) | the card's `datasets`, else the API tags `dataset:` | the card when it lists any; the tags are then not read | `Field: model card YAML (datasets)` or `model_info tags (dataset:*)` | the one source used; a claim per dataset element ([claims.md](claims.md)) |
| a dataset element | its name from the model's card; version and creator from `dataset_info()`; description, licence, keywords from its own card at that `sha` | each field one source | per field; seen | per field, two containers (B2 of [source.md](../source.md)) |
| `originators` and `supplier` | the one API field `author` | the same value in two fields | two entries; seen | two claims, `#/author` |
| `version` and `extra_data.hf.sha` | the one API field `sha` | the same value in two places | two entries (one inside the joint one) | two claims |
| `license` | the card's `license`; else the licence files the API lists; else the card's `unknown` | that order | one entry for what won | step 7 |
| `name` | the id given; the API's `id` when it differs in letter case only | the API's spelling then | `Field: model_id`, whichever won | the API's `#/id` when the Hub's answer states that id; else the id typed, a claim of the invocation (`command line`, `config`, `target`; or the library `caller`): ruling "D" of 2026-12-09, which supersedes Q1 B |

The two sources in one label (`hub API / model card /
tokenizer_config.json`, `model card YAML (language / tags) / model_info
tags (arxiv:*)`) are the "2 entries that name several sources at once"
of the measured page. No Hub field takes one value from two files: each
case above is either one file, or several values each from its own
source.

## Selections with no record

Read in the code; the first two seen in the base run (`architectures`
of two items gave one value; card tags `text-generation` and `demo`
gave the domain `text-generation` with no entry of its own).

| Selection | Where | What is dropped | Record by the rulings |
| --- | --- | --- | --- |
| the first of `architectures` | `_parse_config_data` | the other architectures | location `#/architectures/0`; the others are not held, so no entry |
| task-name tags into the domain, the rest into `hf.tags` | `_extract_domains`, `_build_extra_lists` | nothing; a split of one list | `Note` on each claim (above) |
| the first of a `base_model` list | `_resolve_base_model_id` | every other base model (a merge of several) | location `#/base_model/0`; the others not held |
| the first `base_model:` tag of a known relation (`finetune`, `quantized`, `merge`, `adapter`) | `_parse_info_tags` | later relation tags, and relations not in the list | location `#/tags/<index>` |
| the last `doi:` tag | `_parse_info_tags` (each `doi:` tag overwrites) | earlier DOI tags | location `#/tags/<index>` of the one kept |
| the card's `datasets` over the API's `dataset:` tags | `_extract_datasets` | the tags, unread | none: the tags are another source that was not used |
| card `language` items that YAML reads as `False` (`no` unquoted), and empty items | `_build_extra_lists` | those items | `Change` not needed: the item is no language as read; to check at the build whether `no` (Norwegian) is lost (a fault of the value, not of the entry) |
| `model_max_length` of 10**20 or more (a library's "no limit") | `_populate_tokenizer_info` | the value | none: the sentinel is not a length |
| the first prose paragraph of the card, cut to 500 | `card_description` | the rest of the card | `first-paragraph`, `Change: cut` |
| a repeat of a dataset, a page and its id as one dataset | `hub_card_datasets` | the repeat | location of the entry kept |

One case is not a selection but a value with no source: a dataset named
by a bare id gets the address `https://huggingface.co/datasets/<id>`,
composed by Pitloom (seen; no entry today; `identifier-composition` in
[claims.md](claims.md)).
