---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: rulings and gaps found while building PR 6.2

See also: [questions.md](questions.md) (Q1 to Q8 and the first later
rulings), [questions-9-to-11.md](questions-9-to-11.md),
[claim-form-report.md](claim-form-report.md) (the before and after),
[pr-701-follow-ups.md](pr-701-follow-ups.md).

Questions put to the owner on 2026-12-09 while GitHub PR 715 was in
review, after the offline remote sweep (PR 724) read its output.

## The Hub's settings in the run record: ruled "A: only Hub runs"

What was written: `hub_fetch_limit` and `hub_timeout` in every run
record, also of a PyPI, Git, local model or project run. The two forms
put to the owner:

- A. Only in a run that asks the Hub, as `hub_access` (Q-c of
  [questions.md](questions.md), ruled "B").
- B. In every run record, as the other settings.

**Ruled (owner, 2026-12-09): "A: only Hub runs".** Built: one condition,
`RunSettings.asks_hub` (`core/run_settings.py`), set at the one place a
run asks the Hub (the Hub branch of `assemble/_model_generator.py`); the
same flag is for `hub_access` when it is built. The value written is the
one in force (`SOCKET_TIMEOUT_SECONDS`, read when the record is written).
A project, wheel, environment, PyPI URL or Git URL run never asks the Hub
today (a Hub source is refused for enrichment), so none writes them. A
Hub target with `--offline` is refused before any request and writes no
SBOM at all. For the offline sweep's class `hub-settings`
(`working-docs/implementation/remote-routes-sweep.md`): both lines
(`hub_fetch_limit`, `hub_timeout`) on every Hub run, on no other.

**Open for the owner.** `asks_hub` follows the target's kind alone (a Hub
target, `assemble/_model_generator.py`, `is_hf`): under `HF_HUB_OFFLINE`,
or with `HF_ENDPOINT` refused, nothing is asked of the Hub, yet both
settings are written (the sweep's `hub-offline-variable` and
`hub-endpoint-refused` show them). The ruling's word is "a run that asks
the Hub". A: keep (a Hub target: the settings were in force even if no
request left). B: write them only when a request was really made. No
pick.

## An invisible character in a typed target: ruled "A" (refuse)

The options: refuse; accept and write it escaped with `Change: escaped`;
strip it and warn. **Ruled (owner, 2026-12-09): "A", refuse.** Why: the
typed target goes into the run record (`asked`) and into a claim; a
look-alike name must not be fetched silently.

Built on the PyPI route: a URL holding a character that is not printable
(a soft hyphen `­`, a zero-width space `​`, a joiner `‍`,
a bidi mark `‎`, a BOM `﻿`, a line break) is refused before any
request, `pypi-url-invalid`, line `URL=<url>: holds an invisible or
control character; type the address without it`, the character shown as
an escape in the URL (one predicate, `run_record_text`, for the parser,
the writer and the merge check). Not built: the character's position in
the line.

Measured on the other routes (the parsers called alone, nothing
fetched; 2026-12-09):

| Route | Character in | Today |
| --- | --- | --- |
| Hub id or URL (`loom model`, `generate_model_sbom`) | the id or the host | refused before any request, `hf-url-invalid` (the id's pattern), with that code's own wording, not the invisible-character line |
| Git URL (`loom model`, `loom project`, the library) | the host or the path | not refused by `parse_git_page`: the character is kept in the repository URL (a line break is dropped by `urlsplit`); what the clone then does was not run |

Built with PR 6.3 on both routes ([git-state.md](git-state.md)). The
follow-up as written then: the Git URL route refuses through the same
predicate with a line of `git-url-invalid`, with a test per surface; and
the Hub route says the invisible-character line rather than its generic
one. Each needs a catalogue line and tests on every surface that takes a
target, more than a few lines, in files PR 6.3 plans to change.

## A description cut at its limit: a known gap

Plan row (h) of [pull-requests.md](pull-requests.md#pr-62-the-output-change)
writes a cut description `Change: cut` and a source outcome `partial`
with `over-reader-field-limit`. Built: `Change: cut`. Not built: the
outcome `partial` and the reason `over-reader-field-limit` (and its
setting `reader_field_limit`): neither word is registered.

## A Hub dataset's page composed from its id: a follow-up

PR 717 (step 3, Q-d, form A) writes a GGUF dataset's page built from a
Hub id as a claim `Asserter: sbom-tool | Method: synthesized | Technique:
identifier-composition | Basis: inferred`, no `Written`
(`extract/ai_model/_gguf_datasets.py`, `_hub_entry`). The Hub and local
card route builds the same page (`core/hub_dataset_id.py`,
`hub_card_dataset`, `locate_ids`) and writes no `download_url` entry for
it, as before. Not built here: the composition sits inline in PR 717's
GGUF reader, not in a builder both routes can share, and the shared card
module is the model readers'; one identity rule needs that builder
first. Step 6's Q11 A also ruled a run-record default for this
`download_url`, which the per-element claim of Q-d would override: the
two rulings meet here and the follow-up must say which form the card
route writes.

## Two `version` statements on the PyPI route

The PyPI record's `version` claim is written in an Annotation of its own,
beside the main package's statement that holds the archive's `version`
claim. Plan example (j) asks for "a second claim on the package's
version ... beside the sdist's PKG-INFO claim of step 4", and a field two
sources state is one list under one key (README, "Keys"): one statement.
Not built in this round: the record is written last so that no other id
moves, and folding it into the main package's statement moves the ids of
later Annotations at `minimal` where that statement was empty; a
follow-up with its own before and after.

## The Hub's limit notes: changed by #728

GitHub PR 728 gave a limit's `Note` one writer (`Cap.note`) in every
area, so the Hub route's two notes changed form, not number:
`limit 20 dataset lookups` became `Hub dataset lookup, dataset limit 20`,
and a file's `limit 1048576 bytes` became `model card, byte limit
1048576` (the cap of its kind named). The remote sweep classes it
`limit-note-form`.

## Found for other pull requests (not changed here)

- (Done: [loom-entries-as-built.md](../wiring-step-9/loom-entries-as-built.md).)
  `_loom_caller.py` (the loom SDK) writes `hyperparameters.<key>` plural
  (on `main` too); the singular ruling of step 3 covers it.
- `tests/extract/project/test_archive_containers.py` (two tests, the
  renamed sdist and the one above it) call `generate_project_sbom` twice
  with no `creation_datetime` and no `SOURCE_DATE_EPOCH`: `created` comes
  from the clock, so the test fails when the second ticks over between
  the two calls (seen once in a wide run of this branch; measured by a
  review).
