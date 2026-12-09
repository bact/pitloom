---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: the remote routes in the claim form, before and after

See also: [pull-requests.md](pull-requests.md) (the plan, row 6.2),
[claims.md](claims.md) (the claim of each site),
[failures-and-limits.md](failures-and-limits.md) (the outcomes),
[git-and-pypi.md](git-and-pypi.md) (the PyPI record),
[questions.md](questions.md) and
[questions-9-to-11.md](questions-9-to-11.md) (the rulings).

Status: built on the branch `remote-routes-claim-form`, not pushed, no
pull request. "Before" is `origin/main` at c25f7dd1, read from its tests
(`git show origin/main:tests/extract/remote/test_hub_route_claims.py`,
`tests/assemble/test_generate_pypi_provenance.py`); "after" is the
literal of the tests named in each section, which run the real reader
over mocks of the Hub's answers and over the loopback fake index
(`tests/_fake_pypi_server.py`). No real host was asked; the sweep of
PR 6.0 does not exist, so no corpus was run through both trees.

## Hugging Face Hub: a model

Fixture: `_read()` of `tests/extract/remote/test_hub_route_claims.py`
(model `acme/model`). Before, every entry is
`Source: Hugging Face Hub | Field: <text>`; only `<text>` is shown.
After, `API` stands for `Source: Hugging Face Hub API | Kind: registry`,
`CARD` for `Source: README.md | Kind: card`, `REPO` for
`Container: https://huggingface.co/acme/model`, `ORIG` for
`Asserter: originator | Basis: declared` and `HUB` for
`Asserter: other-party | Basis: declared`.

| Entry | Before (`Field:`) | After |
| --- | --- | --- |
| `name` | `model_id` | `API \| Location: #/id \| HUB`, only when the Hub's answer states that id; else no entry (Q1 B) |
| `description` | `model card` | `CARD \| REPO \| Asserter: originator \| Method: parsed \| Technique: first-paragraph \| Basis: declared`, and `\| Change: cut` over 500 characters |
| `type_of_model` | `config.json (model_type)` | `Source: config.json \| Kind: repository \| Location: #/model_type \| REPO \| ORIG` |
| `architecture` | `config.json (architectures)` | the same, `#/architectures/0` |
| `hyperparameters.<key>` | `<key>` | the same, `#/<key>`; `generation.<key>`: `generation_config.json`, `#/<key>` |
| `domain` | `model card YAML (pipeline_tag)` | `CARD \| Location: #/pipeline_tag \| REPO \| ORIG`; with task tags `Location: #/pipeline_tag, #/tags ... \| Note: task names only` |
| `datasets` | `model card YAML (datasets)` | `CARD \| Location: #/datasets \| REPO \| ORIG` |
| `datasets` (from tags) | `model_info tags (dataset:*)` | `API \| Location: #/tags \| TAG \| Note: prefix dataset:` |
| `base_model` | `model card YAML (base_model)` | `CARD \| Location: #/base_model/0 \| REPO \| ORIG` (`#/base_model` for one string) |
| `base_model_relation`, `doi` | `model_info tags (...)` | `API \| Location: #/tags/<i> \| TAG`, where `TAG` is `Asserter: other-party \| Method: parsed \| Technique: tag-prefix \| Basis: detected` |
| `originators`, `supplier` | `model_info author \| Method: repository_owner` | `API \| Location: #/author \| HUB` |
| `version` | `model_info sha` | `API \| Location: #/sha \| ORIG \| Rule: default-branch` |
| `release_time` | `model_info last_modified` | `API \| Location: #/lastModified \| HUB` |
| parameter count | claim form already (`Location: model_info safetensors.total`) | `API \| Location: #/safetensors/total` (or `#/gguf/total`) `\| Asserter: other-party \| Basis: detected` |
| `extra_data` | `hub API / model card / tokenizer_config.json` (one entry for the table) | one entry per part, `extra_data.hf.<key>`, each its source's claim; none for `hf.url` |
| `extra_lists` | `model card YAML (language / tags) / model_info tags (arxiv:*)` | one entry per part, `extra_lists.hf.<key>` |

With no `sha` in the Hub's answer every `CARD` and file claim ends
`| Rule: default-branch` (before a `Note`); there is then no `version`
entry, as before.

## Hugging Face Hub: a dataset named by a model

| Entry | Before (`Field:`) | After |
| --- | --- | --- |
| `name` | `model card YAML (datasets)` | the model card's claim at its item: `CARD \| Location: #/datasets/<i> \| REPO \| ORIG` |
| `name`, read out of a page URL | the same `\| Method: hub_dataset_id` | the same with `Method: parsed \| Technique: url-path` |
| `name`, from a `dataset:` tag | `model_info tags (dataset:*)` | `API \| Location: #/tags/<i> \| TAG` |
| `download_url` stated as a page URL | `model card YAML (datasets)` | `CARD \| Location: #/datasets/<i> \| REPO \| ORIG` |
| `version` | `dataset_info sha` | `API \| Location: #/sha \| ORIG \| Rule: default-branch` |
| `creator` | `dataset_info author \| Method: repository_owner` | `API \| Location: #/author \| HUB` |
| `description` | `dataset card` | as the model's, container `https://huggingface.co/datasets/<id>` |

## PyPI address route

Fixtures: `tests/assemble/test_generate_pypi_provenance.py`,
`tests/assemble/test_provenance_acquisition_claims.py`.

| Entry | Before | After |
| --- | --- | --- |
| `download_location` | `Source: PyPI \| File: <file> \| Value: <file URL>` | `Source: PyPI JSON API \| Kind: registry \| Location: #/urls/<i>/url \| Asserter: other-party \| Basis: declared`, and `\| Rule: running-environment` for a wheel picked with another compatible wheel passed over |
| `release_version` | `Source: PyPI JSON API \| Value: <v>` (`\| Method: latest-release`, `\| Normalized-From: <spelling>`) | renamed `version`: `Source: PyPI JSON API \| Kind: registry \| Location: #/info/version \| Asserter: originator \| Basis: declared` (`\| Rule: latest`); the spelling asked for is the run record's `asked` |
| `project_url`, `sha256`, `sha256_declared`, `release_status`, `wheel_tags`, `compatible_wheels_skipped` | one entry each | no entry |

A value changes too: the main package's `software_downloadLocation` is
the URL of the file fetched (Q6 C).

## New records

- A source outcome on a model or a dataset (the statement's
  `source_outcome`), fixture `tests/extract/remote/test_hub_outcomes.py`:
  the API request failed (`failed`: `over-hub-timeout`, `access-denied`
  for HTTP 401 and 403, `download-network-failed`); a card or a JSON file
  whose download failed (`failed`, `download-network-failed`), whose
  address was refused (`refused`, `address-refused`) or that is over the
  fixed cap of its kind (`refused`, `over-hub-fetch-limit`, `Note: limit
  <n> bytes`); a dataset past the twenty looked up (`refused`,
  `over-hub-fetch-limit`, `Note: limit 20 dataset lookups`).
- The run record: settings `hub_fetch_limit` (`fixed`) and `hub_timeout`
  (`30 s`) in every SBOM; the key `asked` (`target`, `version`) when a
  PyPI URL spelled the version otherwise than the index.
- `minimal` detail drops a plain read of a card or a repository file
  (Q7 A); a registry's claim is kept.

## Unchanged entries

- Every licence entry of the Hub route (`license`, the detection forms,
  and today's one `extra_data` entry, kept beside the parts only when the
  table holds `hf.license_name` or `hf.license_raw`): step 7 owns them.
- The Git URL route: it writes no entry of its own (0 before, 0 after);
  the readers it hands the checkout to are other steps'. Its commit and
  ref are PR 6.3.
- The local model card and GGUF routes that share
  `core/hub_dataset_id.py` keep `Method: hub_dataset_id`.
- A dataset's `keywords` entry is still written by the reader (claim
  form) and still dropped at assembly, as before.

## Inputs that lost every record

By design, each from a ruling or the plan; none found by a sweep, since
none was run:

- A model's `name` when the Hub did not answer, or answers with another
  id: the old `Field: model_id` entry is gone (Q1 B).
- `extra_data.hf.url`: it was under the table's one entry; it has none
  (the planned run-record default for composed values is not built,
  below).
- The six PyPI entries above, and the yank reason: the SBOM no longer
  holds those values at all (plan row 6.2; format gap FG-15).
- At `minimal`, plain reads of the card and of a JSON file (Q7 A).
  Whether `main` kept today's strings for them at `minimal` was not
  measured.

## Left in today's form or not built, and why

The rule was: use the registered words, never invent one.

| Item of the plan | State | Why |
| --- | --- | --- |
| Run-record defaults for `download_url` and `extra_data.hf.url` (Q11 A) | not built | the technique `identifier-composition` is not ruled; so no second default exists and the checks P5 to P8 of step 9 Q8 are not triggered (`_run_record.py` writes `verified_using` alone) |
| Setting `hub_access` (Q4 A) | not built | its value needs `huggingface_hub` read on every run; the address-refused outcome is written without it |
| A card with malformed front matter, a JSON file that does not parse, an API answer of the wrong shape, a field cut under a reader limit | `WARNING:` only | needs `source-malformed`, `partial`, `over-reader-field-limit`, `reader_field_limit`: not registered |
| A file past a time limit | `WARNING:` only | the error does not tell the 30 s socket limit from the whole-download one; `hub_file_timeout` is not ruled |
| A file over the cap of `max-download-bytes`, too many redirects, a copy not saved | `WARNING:` only | no setting or reason registered (`download_size`) |
| A file's HTTP 401 or 403 | `download-network-failed` | the download's error does not keep the status |
| A moved repository's new id as `asked.target` | not built | conflicts with the rule that the ID registry key never depends on the Hub's answer |
| Message catalogue changes (`download-timeout` for the Hub, a 403 variant) | not built | the catalogue is the skills' contract; the two Hub limits have a reason and no `over-cap/<setting>` variant yet (`tests/messages/test_over_cap_variants.py` pins it) |
| A location list kept in the JSON record | lost | the record is parsed from the claim string until `ClaimEntry` of pull request 707 lands |
| The sweep driver (PR 6.0) | not built | out of this change |

One fix outside the routes: the fold of equal run records now prefers
the merged document's own record by its id
(`_run_record_merge.RunReach.own`); two records of one namespace were
ordered by id alone, which the new settings exposed
(`tests/core/test_fragments_merge_ids.py`).

## For PR 6.3

The Git commit as an `swhid` and the download location (Q8), the ref
asked for, a Git address that differs from the one cloned
(`asked.target`), and the Hub revision asked for (`asked.revision`,
whose key the check already accepts).
