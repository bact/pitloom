---
Created: 2026-12-09
Last-Modified: 2026-12-23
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

Status: merged (GitHub PR 715; built on the branch
`remote-routes-claim-form-2`). "Before" is `origin/main` (c25f7dd1, then c78dca4d after
the merge), read from its tests
(`git show origin/main:tests/extract/remote/test_hub_route_claims.py`,
`tests/assemble/test_generate_pypi_provenance.py`); "after" is the
literal of the tests named in each section, which run the real reader
over mocks of the Hub's answers and over the loopback fake index
(`tests/_fake_pypi_server.py`). No real host was asked; the sweep of
PR 6.0 does not exist, so no corpus was run through both trees.

One comparison was run through both trees (2026-12-09, c78dca4d's `src`
as a `git archive` copy on `PYTHONPATH`, the same test helpers): the
Hub model of `test_hub_route_claims.py` (`_patch_hf_calls`, three
datasets) in five cases (as served; a model the Hub knows by another id;
no API answer; no `sha`; licence `other`), every entry key of the model
and of each dataset at `full` and after `filter_high_signal`
(`minimal`). A key counts as kept when it, or a part of it
(`extra_data.<key>`), is written after. Lost then: only the model's
`name` with no API answer (Q1 B). Since the owner's ruling "D" of the
same day the name the user typed is a claim of that input, so the loss
count for `name` is zero (by the tests of `name_entry`, which give an
entry in every case; the comparison was not run again). At `minimal`
nothing was lost: the model kept 2 entries before and 6 to 16 after; a
looked-up dataset 1 before and 3 after.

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
| `name` | `model_id` | `API \| Location: #/id \| HUB` when the Hub's answer states that id; else (no answer, or a moved model) the id typed: `Source: command line \| Kind: config \| Location: target \| Asserter: sbom-author \| Basis: declared`, or through the library `Source: <calling script> \| Kind: caller \| ...` (ruling "D", which supersedes Q1 B). Known limit, as for `loom` today: a notebook cell's file name changes per kernel, so the caller label can differ between two runs of one notebook |
| `description` | `model card` | `CARD \| REPO \| Asserter: originator \| Method: parsed \| Technique: first-paragraph \| Basis: declared`, and `\| Change: cut` over 500 characters |
| `type_of_model` | `config.json (model_type)` | `Source: config.json \| Kind: repository \| Location: #/model_type \| REPO \| ORIG` |
| `architecture` | `config.json (architectures)` | the same, `#/architectures/0` |
| `hyperparameter.<key>` (was `hyperparameters.<key>`) | `<key>` | the same, `#/<key>`; `generation.<key>`: `generation_config.json`, `#/<key>` |
| `domain` | `model card YAML (pipeline_tag)` | `CARD \| Location: #/pipeline_tag \| REPO \| ORIG`; with task tags `Location: #/pipeline_tag, #/tags ... \| Note: task names only` |
| `dataset` (was `datasets`) | `model card YAML (datasets)` | `CARD \| Location: #/datasets \| REPO \| ORIG` |
| `dataset` (from tags) | `model_info tags (dataset:*)` | `API \| Location: #/tags \| TAG \| Note: prefix dataset:` |
| `base_model` | `model card YAML (base_model)` | `CARD \| Location: #/base_model/0 \| REPO \| ORIG` (`#/base_model` for one string) |
| `base_model_relation`, `doi` | `model_info tags (...)` | `API \| Location: #/tags/<i> \| TAG`, where `TAG` is `Asserter: other-party \| Method: parsed \| Technique: tag-prefix \| Basis: detected` |
| `originator` (was `originators`), `supplier` | `model_info author \| Method: repository_owner` | `API \| Location: #/author \| HUB` |
| `version` | `model_info sha` | `API \| Location: #/sha \| ORIG \| Rule: default-branch` |
| `release_time` | `model_info last_modified` | `API \| Location: #/lastModified \| HUB` |
| parameter count | claim form already (`Location: model_info safetensors.total`) | `API \| Location: #/safetensors/total` (or `#/gguf/total`) `\| Asserter: other-party \| Basis: detected` |
| `extra_data` | `hub API / model card / tokenizer_config.json` (one entry for the table) | today's one entry for the table, kept (it stands for `hf.url` and the licence parts), and one entry per other part, `extra_data.hf.<key>`, each its source's claim |
| `extra_lists` | `model card YAML (language / tags) / model_info tags (arxiv:*)` | one entry per part, `extra_list.hf.<key>` (singular: a key the Hub route alone writes) |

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
  `over-hub-fetch-limit`, `Note: limit 20 dataset lookups`). Both notes
  changed form in #728 (`<what>, <unit> limit <n>`; see
  [rulings-after-build.md](rulings-after-build.md)).
- The run record: settings `hub_fetch_limit` (`fixed`) and `hub_timeout`
  (`30 s`) in every SBOM; the key `asked` when a PyPI URL names the
  project otherwise than PyPI was asked (letter case, `_` for `-`:
  `target`) or spells the version otherwise (`target`, `version`), each
  compared as text (Q9). `target` is at most 2,048 characters, one bound
  for the parser, the writer and the merge check
  (`core/run_settings.py`, `RUN_RECORD_TEXT_MAX`).
- `minimal` detail drops a plain read of a card or a repository file
  (Q7 A); a registry's claim is kept.

## Unchanged entries

- Every licence entry of the Hub route (`license`, the detection forms):
  step 7 owns them.
- Today's one `extra_data` entry, beside the parts: it is the only entry
  of `hf.url` and of the licence parts. The default for `hf.url` is ruled
  ("Step 6 Q-a A") and not built here; it replaces the table entry in the
  same change that builds it. A Hub model always holds `hf.url`, so every
  Hub model keeps the entry.
- Keys the model file readers write too: singular since the merge of
  PR 717, through its shared constants (`core/model_keys.py`:
  `DATASET_KEY`, `HYPERPARAMETER_PREFIX`; `ORIGINATORS_PROVENANCE_KEY`),
  which the Hub route uses: `dataset`, `originator`,
  `hyperparameter.<key>`. No plural Pitloom key is left on the Hub or
  PyPI route (`git grep` of the plural spellings over `src`: what remains
  is a card's or an API's own key, a message's field list, and the loom
  SDK's `hyperparameters.<key>` in `_loom_caller.py`, another area's).
- The Git URL route: it writes no entry of its own (0 before, 0 after);
  the readers it hands the checkout to are other steps'. Its commit and
  ref are PR 6.3.
- The local model card and GGUF routes that share
  `core/hub_dataset_id.py` keep `Method: hub_dataset_id`.
- A dataset's `keywords`: the Hub reader no longer writes an entry
  (follow-up R4 of PR 701); the SBOM never held it, so no byte changes.
- The PyPI record's pick rule (`chosen_by`) is a rule of the claim model
  where it is set; another word is refused (follow-up R3).

## Inputs that lost every record

None lost its last record without a dated owner ruling; each entry
dropped:

- The six PyPI entries above (`project_url`, `sha256`,
  `sha256_declared`, `release_status`, `wheel_tags`,
  `compatible_wheels_skipped`), and with `release_status` the yank
  reason: step 4, Q8 point 2 (owner, 2026-12-08, final): "entries for
  values the SBOM does not hold are dropped at the output change ... The
  rule, for every area: an entry is about a value the SBOM holds"
  ([../wiring-step-4/questions.md](../wiring-step-4/questions.md)); this
  step's plan applies it to these six ([git-and-pypi.md](git-and-pypi.md)).
  Not compared through both trees: read from the tests of each tree.
- `project_url.Source` of a file read from a PyPI URL (since the merge
  with PR 707, which writes an entry per URL label used): the package's
  download location is the file fetched, not that label's URL, so no
  element holds the value the entry is about. It follows from two
  rulings together, and no ruling names it alone: step 4, Q8 point 2
  (owner, 2026-12-08, final): "entries for values the SBOM does not hold
  are dropped"; and step 6, Q6, ruled C (owner, 2026-12-09): "On the PyPI
  address route ... `software_downloadLocation` is the exact file URL
  fetched". `project_url.Homepage` keeps its entry for the home page.
- At `minimal`: none. Plain reads of the card and of a JSON file were
  dropped before too (the label `Hugging Face Hub` was transparent) and
  are dropped after (kinds `card`, `repository`, Q7 A); the comparison
  above found no key kept before and dropped after.

## Left in today's form or not built, and why

The rule was: use the registered words, never invent one.

| Item of the plan | State | Why |
| --- | --- | --- |
| Run-record default for `extra_data.hf.url` (Q11 A, Q-a A) | ruled, not built; `hf.url` keeps today's table entry | the second default-lookup source: it comes with the checks P5 to P8 of step 9 Q8 as tests in a follow-up pull request; so no second default exists here and P5 to P8 are not triggered (`_run_record.py` writes `verified_using` alone; `_run_record_check.py`, `_DEFAULT_FIELDS`, accepts it alone) |
| Setting `hub_access` (Q4 A; ruled "B": only in a run that asks the Hub) | ruled, not built | knowing that a run asked the Hub needs a flag carried to the run record from the route; left to a follow-up with its determinism test |
| A dataset named by a `dataset:` tag whose text is a page URL | `Technique: tag-prefix` only | the id is also cut out of the URL (`url-path`); a claim holds one technique and no page rules a two-step read: not invented |
| The `action input` label | not written | the Action runs the command line, and Pitloom cannot tell the two apart: its runs write `command line` |
| A card with malformed front matter, a JSON file that does not parse, an API answer of the wrong shape, a field cut under a reader limit | `WARNING:` only | needs `source-malformed`, `partial`, `over-reader-field-limit`, `reader_field_limit`: not registered |
| A file past a time limit | `WARNING:` only | the error does not tell the 30 s socket limit from the whole-download one; `hub_file_timeout` is not ruled |
| A file over the cap of `max-download-bytes`, too many redirects, a copy not saved | `WARNING:` only | no setting or reason registered (`download_size`) |
| A file's HTTP 401 or 403 | `download-network-failed` | the download's error does not keep the status (since 0.26.0: `access-denied`) |
| A moved repository's new id as `asked.target` | not built | conflicts with the rule that the ID registry key never depends on the Hub's answer |
| Message catalogue changes (`download-timeout` for the Hub, a 403 variant) | not built | the catalogue is the skills' contract; the two Hub limits have a reason and no `over-cap/<setting>` variant yet (`tests/messages/test_over_cap_variants.py` pins it) |
| A location list kept in the JSON record | lost | the record is parsed from the claim string until `ClaimEntry` of pull request 707 lands |
| The sweep driver (PR 6.0) | not built | out of this change |

One fix outside the routes: the fold of equal run records now prefers
the merged document's own record by its id
(`_run_record_merge.RunReach.own`); two records of one namespace were
ordered by id alone, which the new settings exposed
(`tests/core/test_fragments_merge_ids.py`).

## History of the branch

Commit 4229d67d ("Write the Hub route's provenance keys singular")
renamed `datasets`, `originators` and `hyperparameters.<key>` on the Hub
route as well as `extra_lists`; the merge eaf27b56 reverted the first
three, which the model readers' pull request (717) renamed at their
shared place; the merge 42ce3909 of `main` after PR 717 brought them, and
the Hub route writes them through PR 717's constants.

## Owner questions, as ruled (2026-12-09)

1. `identifier-composition`: "Step 6 Q-a A", the word and one default in
   the run record for the composed Hub URL. Ruled, not built.
2. A moved model's `name`: "D", a claim of the user's input (above);
   built. It supersedes Q1 B.
3. `hub_access`: "B", only in a run that asks the Hub. Ruled, not built.

Open for a network check before release: whether a Hub 404 without the
Hub's `RepoNotFound` code (a mirror's) is rightly `download-network-failed`
(read: a mirror's 404 says nothing of the repository, so it is a failure
of the request, as `reason.md` rules "a 404 stays a fault"); and whether
a `dataset:` tag, which the Hub builds from the card's `datasets`, is
the Hub's (`other-party`, `detected`, as written) or the card's claim
relayed (`originator`, `declared`).

## For PR 6.3

The Git commit as an `swhid` and the download location (Q8), the ref
asked for, a Git address that differs from the one cloned
(`asked.target`), and the Hub revision asked for (`asked.revision`,
whose key the check already accepts). Built: [git-state.md](git-state.md).
