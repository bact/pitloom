---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: follow-ups to GitHub PR 701

See also: [pull-requests.md](pull-requests.md) ("Built in PR 6.1": the
deferred facets and the proof), [claims.md](claims.md),
[questions.md](questions.md), [remote-routes.md](remote-routes.md) (the
step page).

GitHub PR 701 (PR 6.1 of the plan, merged 2026-12-08) built the Hub and
PyPI address entries from typed claims with no output change. This page
lists what its author found or left open, in one place. Nothing here is
a ruling, and no fix is started.

Line numbers are those of `main` at `5d75740`. GitHub PR 715 (the output
change, in review when this page was written) was not compared with
this list: an item it settles is to be struck here.

Evidence levels: **run** (a command was run and its result read),
**read** (the code or page was read, nothing run), **inferred**
(concluded from other facts). "Pick" is the author's proposal.

## Needs a ruling

| # | What | Where | Evidence | Pick |
|---|---|---|---|---|
| R1 | The claim for a model id as typed (H1) has facets the plan does not rule: `target as given`, `config`, `sbom-author`, `declared` | `src/pitloom/extract/remote/_hub_claims.py:156` | read | rule them as built, or drop the entry (an output change) |
| R2 | The facets of A1, A6, A7 and A8 are taken by the build, not ruled; the claims would not validate without an asserter and a basis | `src/pitloom/assemble/spdx3/provenance_acquisition.py:62`, `:120`, `:138`, `:189` | run (`claim_problems` refused the claims without them) | the plan drops these entries, so rule only if one is kept |
| R3 | `Acquisition.chosen_by` is free text: a pick word that names no rule is written as given, through a claim with no rule | `src/pitloom/assemble/spdx3/provenance_acquisition.py:189` | run (existing tests give `c` and hostile text) | make the field one of the registered rules at the place it is set, then remove the branch |
| R4 | A dataset's `keywords` (D4): the reader writes an entry the assembler drops, so the claim behind it was not planned | `src/pitloom/extract/remote/huggingface_dataset.py:184`; `src/pitloom/assemble/spdx3/dataset.py:135` | read | stop writing it in the reader, with the output change |
| R5 | `identifier-composition` is proposed, not ruled, so the composed `download_url` and `hf.url` (H7) have no technique to carry | `src/pitloom/extract/remote/_hub_part_claims.py` (no claim for `hf.url`) | read | rule it before the run-record defaults are written |
| R6 | A model the Hub has moved: the name written is still the id given, which does not fit the Q1 ruling as written | `src/pitloom/extract/remote/huggingface.py:220` to `:224` | run (the "moved" case of `tests/extract/remote/test_hub_route_claims.py`) | say in the ruling which id is the name, then one claim for it |
| R7 | The legacy row of `hub_dataset_id` asks for a `card` source; the tag form (`model_info tags (dataset:*)`) fits no row | `src/pitloom/extract/remote/huggingface_field.py:262`; `src/pitloom/core/hub_dataset_id.py:111` | read | a `registry` row for the tag form |

## Work not done

| # | What | Where | Evidence | Pick |
|---|---|---|---|---|
| ~~W1~~ | ~~PR 6.0 is not built: no offline sweep driver for the Hub, PyPI or Git routes, no baseline note.~~ Built: `python scripts/content_sweep --remote`, with its corpus, classes and runs in [remote-routes-sweep.md](../../../implementation/remote-routes-sweep.md). The capture harness and the scratch Hub driver that proved PR 701 were never in the repository and are not rebuilt | `scripts/content_sweep/_cs_remote_*.py` | run (`main` against `main`: 36 inputs, 144 runs, no difference) | done |
| W2 | `Rule: default-branch` is on the API claim of the revision only; card and file claims take no rule and their callers are not told whether the Hub stated a `sha` (Q9) | `src/pitloom/extract/remote/_hub_claims.py:109`, `:140` | read | pass the rule down from where `sha` is read |
| W3 | A dataset element's own claim per index (`#/datasets/<index>`) is not built: the string passes through a module shared with the local card and GGUF | `src/pitloom/core/hub_dataset_id.py:102` | read | convert with the other readers that share it |
| W4 | `Change: cut` is not carried: the reader does not say that it cut a description | `src/pitloom/extract/remote/_card_description.py:99` | read | return the fact from `card_description` |
| W5 | The run record key `asked` (a revision in the URL, a moved repository) is not built | `src/pitloom/extract/remote/huggingface.py:220` | read | as planned, in the output change and PR 6.3 |

## Checks not made

| # | What | Where | Evidence | Pick |
|---|---|---|---|---|
| C1 | Mutation testing was not run on the claim builders. Line and branch coverage is 100%, which does not show that each facet assertion fails on a wrong facet | `src/pitloom/extract/remote/_hub_claims.py`, `_hub_part_claims.py`; `src/pitloom/assemble/spdx3/provenance_acquisition.py` | not run | run it before the output change merges |
| C2 | No independent review: PR 701 merged with no review on GitHub and no fresh-context read of the diff | GitHub PR 701 | run (the PR's reviews were listed: none) | one fresh read against [claims.md](claims.md) |
| C3 | The before and after proof (1,152 records, 0 differences) and the per-file coverage were run on the first commit only, not on the second ("Refuse an empty table in joint_entry; require the repository"). CI was green on it on every OS, full suite | GitHub PR 701 | run for CI; not run for the proof | covered in part: the remote-route sweep across the merge of PR 701 (`main` aca98a36 before it against d6accf72, which holds both commits) differs in nothing on 36 inputs, 144 runs ([remote-routes-sweep.md](../../../implementation/remote-routes-sweep.md), run (c)). That is the sweep's own corpus, not the 1,152 records of the lost harness, and the per-file coverage was not run again on the second commit |
| C4 | The pointers `#/lastModified` and `#/createdAt` are not checked against a real Hub answer | `src/pitloom/extract/remote/_hub_part_claims.py:48`, `:49`; `src/pitloom/extract/remote/huggingface_hub_info.py:121` | inferred | one `network` run of the gpt2 case |
| C5 | The manual CLI checks were not run for PR 701 (they can build fixture projects, which the brief forbade) | `scripts/manual_cli_checks` | not run | run the `extract` and `assemble` sets |
| C6 | The plan names `tests/assemble/test_generator_model_enrichment.py`; no file of that name exists | [pull-requests.md](pull-requests.md), lines 137 and 374 | run (the file was looked for) | name the real file or drop the mention |

## Seen in the sandbox, not caused by PR 701

- Pylint on Python 3.13 reports 14 `E1101` in
  `tests/extract/scanner/test_scanner_project.py`, on a clean `main` as
  well; CI on Python 3.10 is green (run).
- 77 tests under `tests/scripts/action/` fail in a container whose
  `PATH` has no `rm`, on a clean `main` as well (run).

## State (2026-12-09, PR 715)

Read in the code of the branch `remote-routes-claim-form-2` (GitHub PR
715) after the merge of `main` at 5c122d78. Struck means settled, with
the test or ruling named; the per-row state of the plan's deferred table
is in [deferred-state.md](deferred-state.md).

| # | State |
|---|---|
| ~~R1~~ | settled by the owner's ruling "D" (2026-12-09): a value from the invocation is an ordinary claim, `Source: command line \| Kind: config \| Location: target \| Asserter: sbom-author \| Basis: declared` (library: `Kind: caller`); built, `tests/core/test_invocation.py`, `tests/extract/remote/test_hub_route_sbom.py` (`test_a_name_typed_by_the_user_says_where_on_each_surface`) |
| ~~R2~~ | settled: A1, A6, A7 and A8 are dropped (step 4, Q8 point 2, 2026-12-08), so their facets need no ruling; the record is two claims, `test_the_record_is_two_claims_in_a_fixed_order` |
| ~~R3~~ | settled as picked: `chosen_by` is a registered rule where it is set (`pypi.py`), the branch comparing it is gone, and another word is refused: `test_a_pick_word_that_is_no_rule_is_a_programming_error` |
| ~~R4~~ | settled: ruled (owner, 2026-12-09, "drop for now. but note that we cloud map this to field like description or comment if we like"); the Hub dataset reader no longer writes `keywords`; no SBOM byte changes (assembly dropped it; measured: a full-detail SBOM with dataset tags is identical before and after); the local card and Croissant readers still write it, so the assembler's drop stays |
| R5 | ruled (owner, 2026-12-09, "Step 6 Q-a A": the word `identifier-composition`, one run-record default for the composed Hub URL); not built: the second default-lookup source, with the checks P5 to P8, in a follow-up pull request |
| ~~R6~~ | settled by ruling "D": the name is the id typed, a claim of the invocation |
| ~~R7~~ | moot on the Hub route: the claim form is written and no legacy row is looked up; the two-step read of a tag holding a page URL (`tag-prefix`, then `url-path`) has no home yet |
| W1 | built in GitHub PR 724 (the offline remote sweep, not merged when this line was written); its run on PR 715 at f1d33922 against `main` 9a8b4e9d, as its session reported (not run here): 36 inputs, 144 runs per tree, 2,306 differences, 0 unexplained, 0 inputs lost; control 0 differences. Its limits: `working-docs/implementation/remote-routes-sweep.md` on that branch. To strike once PR 724 merges |
| ~~W2~~ | built: `Rule: default-branch` on each card and file claim when the Hub stated no `sha` (`HubRepo.unpinned`): `test_files_read_at_the_default_branch_say_so` |
| W3 | built on the Hub route: `#/datasets/<index>` per dataset (`test_each_dataset_entry_is_its_claim`, `test_a_dataset_name_points_at_its_item`) through an optional `claims` hook added to `core/hub_dataset_id.py` (`CardDatasetSource.claims`, default `None`: the local card and GGUF keep today's strings); that shared module is PR 717's to convert for its readers |
| ~~W4~~ | built: `card_paragraph` says whether it cut; `Change: cut`: `test_a_description_cut_short_says_so` |
| W5 | PyPI: built (a version or a project name spelled otherwise, `test_a_url_spelling_of_the_release_is_kept_in_the_run_record`, `test_a_name_typed_otherwise_keeps_the_address_asked_for`). A Hub revision: PR 6.3. A moved Hub repository: not built; the run record holds no `asked` then, the SBOM names the id typed (`name`, `hf.url`) and the files are read from the id the Hub answers with, which is written nowhere. Pick: no `asked` (nothing written differs from what was asked); whether the id read is recorded is for PR 6.3 with the revision |
| ~~C1~~ | run on PR 715 (2026-12-09, by hand, a scratch copy of `src`): 57 mutants of the facet literals and branch conditions of `core/invocation.py` (7), `_hub_claims.py` (14), `_hub_part_claims.py` (9), `huggingface_field.py` (9), `core/run_settings.py` (5), `provenance_acquisition.py` (10), `_hub_outcomes.py` (3); 57 killed, 0 survived, 0 equivalent. The Git route builds no claim of its own |
| C2 | open for this pull request too: an independent review of PR 715 is the coordinator's |
| C3 | covered by PR 715's fixture comparison and by the sweep of PR 724 (W1) |
| C4 | open: a network run before release |
| C5 | run on PR 715 without the network: `--only 'M/*/target/*,8'`, 8 passed, 0 failed, 7 skipped (need `--network`: `M/project/target/git-url`, `M/wheel/target/pypi-url`, `M/project/target/pypi-url`, `M/wheel/target/pypi-url-over-cap`, `M/project/target/git-url-over-cap`, `M/model/target/hf`, `M/model/target/hf-over-cap`). Not run: 11, 15, 17, 19, 22, 23, whose code builds a wheel or reads model fixtures this session may not open |
| ~~C6~~ | settled: the plan names `tests/assemble/test_provenance_minimal_claims.py` (with `test_annotation_provenance_emit.py`) |

## Order proposed

W1 first (done), then the rulings R1 to R7, then W2 to W5 with the
output change; C1 and C2 before that change merges.
