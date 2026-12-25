---
Created: 2026-12-09
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: the state of PR 6.1's deferred items after PR 6.2

See also: [pull-requests.md](pull-requests.md#built-in-pr-61) (the table
"Deferred to PR 6.2" and the list "Found while building", which this page
answers row by row), [claim-form-report.md](claim-form-report.md) (the
before and after of PR 6.2), [questions.md](questions.md) and
[questions-9-to-11.md](questions-9-to-11.md) (the rulings).

State on 2026-12-09, read in the code of the branch
`remote-routes-claim-form-2` (GitHub PR 715), each "built" row with the
test that holds it. Test files are under `tests/extract/remote/` unless a
folder is named.

## The deferred table

| Site | Planned facet | State |
| --- | --- | --- |
| H2, D3 | technique `first-paragraph` | built: `test_hub_route_claims.py`, `test_each_model_entry_is_its_claim`, `test_each_dataset_entry_is_its_claim` |
| H2, D3 | `Change: cut` over 500 characters | built (`card_paragraph` says whether it cut): `test_hub_route_claims.py`, `test_a_description_cut_short_says_so`. The outcome `partial` with `over-reader-field-limit` is not built: neither word is registered |
| H7 tag form, H9, H10, `hf.arxiv` | technique `tag-prefix` | built: `test_hub_route_claims.py`, `test_each_model_entry_is_its_claim`, `test_datasets_from_the_tags_the_hub_adds` |
| H1, the id as typed | no entry | superseded by the owner's ruling "D" (2026-12-09): a value from the invocation is an ordinary claim; built: `name: Source: command line \| Kind: config \| Location: target \| Asserter: sbom-author \| Basis: declared`, or `Kind: caller` through the library; `test_hub_route_sbom.py`, `test_a_name_typed_by_the_user_says_where_on_each_surface`; `tests/core/test_invocation.py` |
| H6 | location `["#/pipeline_tag", "#/tags"]`, `Note: task names only`; an entry when only tags gave a domain | built: `test_hub_route_claims.py`, `_MODEL` (both keys, the note) and `test_an_entry_follows_where_the_value_came_from` (`pipeline-only`, `task-tags-only`, `no-domain`) |
| H7, a dataset's `name` and `download_url` | `#/datasets/<index>`; `parsed`, `url-path` for a name from a page URL | built on the Hub route (`CardDatasetSource.claims`): `test_hub_route_claims.py`, `test_each_dataset_entry_is_its_claim`, `test_a_dataset_name_points_at_its_item`. The helper still appends `Method: hub_dataset_id` for the local card and GGUF (step 3's), not on this route. A `dataset:` tag whose text is a page URL says `tag-prefix` only: the id is also cut out of the URL, and no page rules a two-step read (not built, no home yet) |
| H7, a composed `download_url`; `hf.url` | two run-record defaults | not built. Ruled: Q11 A; `identifier-composition` and one default for the composed Hub URL ("Step 6 Q-a A", 2026-12-09). It is the second default-lookup source, so it waits for a follow-up pull request with the checks P5 to P8 of step 9 Q8; until then `hf.url` keeps today's `extra_data` table entry and a composed `download_url` has no entry, as before |
| H11, H12 | an entry per part | built: `test_hub_route_claims.py`, `test_each_model_entry_is_its_claim` (`extra_data.hf.<key>`, `extra_list.hf.<key>`) |
| every card and file claim | `Rule: default-branch` on each claim of a file read at the default branch (Q9, ruled E) | built (`HubRepo.unpinned`): `test_hub_route_claims.py`, `test_files_read_at_the_default_branch_say_so` |
| the run record, Hub route | the key `asked`: `target` and `revision` for a URL naming a revision; `target` for a moved repository | the revision: built with 6.3 (`tests/extract/remote/test_hub_asked.py`). The moved repository: superseded by ruling "D" with `hub_model_name`: the SBOM writes the id typed, so nothing written differs from what was asked and no `asked` is due |
| D4 `keywords` | no entry | built: the Hub dataset reader writes no `keywords` entry (step 4, Q8: no SBOM property holds them); no SBOM byte changes, as assembly dropped it; `test_huggingface_dataset.py`, `test_hub_route_claims.py`, `test_each_dataset_entry_is_its_claim` |
| `hf.license_name`, `hf.license_raw` | their claims | not built, waits for step 7 (under today's `extra_data` table entry) |
| H5 `generation.<key>` | the printed location | built (`generation_config.json`, `#/<key>`): `test_hub_route_claims.py`, `_MODEL` |
| H14 | `#/safetensors/total`, `#/gguf/total` | built: `test_huggingface_producer_count.py` (the `safetensors`, `gguf`, `both` cases) |
| H16, `hf.last_modified`, `hf.created_at` | `#/lastModified`, `#/createdAt` | built: `test_hub_route_claims.py`, `_MODEL`. The spellings are still not checked against the real API: a network run before release |
| A2 | location `#/urls/<i>/url`; `Rule: running-environment` | built: `tests/assemble/test_generate_pypi_provenance.py`, `test_a_pinned_files_record`, `test_the_wheel_picked_among_several_says_the_rule`; `tests/assemble/test_provenance_acquisition_claims.py`, `test_the_download_location_entry` |
| A5 | the spelling asked for, in the run record's `asked` | built, with a name spelled otherwise too (Q9): `tests/assemble/test_generate_pypi_provenance.py`, `test_a_url_spelling_of_the_release_is_kept_in_the_run_record`, `test_a_name_typed_otherwise_keeps_the_address_asked_for` |
| A6 | `prerelease` as Pitloom's own reading | built as planned: the entry is dropped (step 4, Q8 point 2, 2026-12-08: "entries for values the SBOM does not hold are dropped"); the release's status shows in its PEP 440 version and on stderr |
| A1, A6, A7, A8 | dropped | built: `tests/assemble/test_provenance_acquisition_claims.py`, `test_the_record_is_three_entries_in_a_fixed_order` |

## Found while building

| Item | State |
| --- | --- |
| The legacy row of `hub_dataset_id` asks for a `card` source; a `dataset:` tag's page URL gave a `registry` claim no row fits | moot on the Hub route: the claim form is written, no legacy row is looked up. The two-step read (`tag-prefix`, then `url-path`) is not said: no home yet (above) |
| Q1 B and a moved model | superseded by ruling "D" (2026-12-09): the name is the id typed, a claim of the invocation |
| `Acquisition.chosen_by` is free text | built: the pick is a rule of the claim model where it is set (`pypi.py`, `RUNNING_ENVIRONMENT` is `RULE_RUNNING_ENVIRONMENT`) and is written as the claim's rule when other wheels matched; another word is refused (`InternalError`): `tests/assemble/test_provenance_acquisition_claims.py`, `test_a_pick_word_that_is_no_rule_is_a_programming_error` |
| `test_generator_model_enrichment.py` named under `tests/assemble/`, not there | the plan's text now names the real file, `tests/assemble/test_provenance_minimal_claims.py` |
