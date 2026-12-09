---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Combined review 2026-12-09: cross-cutting rules across `src/pitloom` (E)

See also: [README.md](README.md) (method, triage, counts),
[deferred-ledger.md](deferred-ledger.md) (E's verdict on the 26 earlier
items and its fix groups), [owner-questions.md](owner-questions.md) (E18).

Reviewer E checked the project rules of `CLAUDE.md` across `src/pitloom`
on `main` c6f17f99, with 21802693 as the base for "added today", and went
through the deferred ledger. Python 3.10.19 from the repository's
virtual environment. Reviewer's counts: MUST-FIX 0; SHOULD-FIX 9 (E1 to
E6, E8, E12, E17); NOTE 9; OWNER 3 (plus ledger items routed to the
owner).

## What held

- Private imports (RAN, an AST scan of every `src/pitloom` import on both
  commits): 62 import lines of a private name across package directories
  on `main`, 58 on the base. New since the base: only
  `pitloom.extract._license_entries` and
  `pitloom.extract._core_metadata_license` (E1).
- File sizes (RAN `wc`): no exception in the size baseline grew (one line
  lowered, four removed, none raised or added). Over 30720 bytes:
  `src/pitloom/id_registry/_registry.py` (32054 B, unchanged, in the
  baseline by lines; the ratchet counts lines only, so the byte excess is
  never flagged: NOTE). Six files changed or added that day sit at
  exactly 500 lines and are not in the baseline (E11).
- Provenance strings (RAN, a hand scan of every f-string, `.format` and
  `%` holding a claim or segment key, both commits): 7 sites on the base,
  the same 7 on `main`, all allowed or inside the helpers; claim and
  outcome strings go through `keyed_string`. No new `repr()` in a
  message; three new ones are `InternalError` texts.
- Messages (RAN): `python -m scripts.message_inventory --check` and
  `python scripts/generate_message_reference.py --check` exit 0; no file
  grew its count of bare `log.*`, `print_error(<literal>)` or
  `ValueError(<literal>)`; the drift and quote tests pass (1389 + 113).
  Every `--flag` in `skills/` is a real flag but for `--no-*` forms and
  other tools' options; no `content-type-method` or `ROLE=` left. No
  `add_parser(` added.
- Python 3.10 (RAN): `compileall` exit 0; 614 modules imported, 0
  failures; no later syntax found by grep; `tomllib` guarded.
- No `assert` and no `import *` in `src/pitloom` (RAN). New suppressions
  carry a reason, but one (E14). No new `type: ignore`, no new warning
  filter. `flake8 src/` clean.
- Docs (RAN): every page changed that day has a `Last-Modified` of
  2026-12-08 or 2026-12-09; every page added that day has a "See also" in
  its first 30 lines; no `docs/` link into `working-docs/`; no broken
  relative link in `working-docs/` but pre-existing placeholders (one
  link into a fixture folder not verified).
- Test harness (RAN `tests/_platform.is_platform_file` over 215 changed or
  added test files using paths, archives or processes): 62 have no
  `platform` marker; of the added ones only
  `tests/extract/remote/test_hub_outcomes.py`, which uses `tmp_path` as
  an opaque stand-in (E9). Five new path test files read as Windows would
  run them: no concrete Windows failure found (E10 is a vacuous assert).

## Findings

| Id | Class | Kind | Claim | Where | Evidence | Smallest fix |
| --- | --- | --- | --- | --- | --- | --- |
| E1 | SHOULD-FIX | naming-private-imports | two modules added with a leading `_` are imported from `assemble/spdx3` | `extract/_license_entries.py` (from `assemble/spdx3/_deps_license_files.py:40`, `_document_files.py:45`, `deps_originator.py:59`), `extract/_core_metadata_license.py` (from `deps_installed.py:53`) | RAN AST scan | drop the underscore, or move the shared part to `core` |
| E2 | SHOULD-FIX | naming-private-imports | a public module added that day is imported only inside `core` (not even by tests) | `core/model_name_entry.py` (by `core/ai_metadata.py:26`) | RAN | `_model_name_entry.py` |
| E3 | SHOULD-FIX | docs | the status of the redesign is stale in 11 design pages and the roadmap | taxonomy `README.md`, `summary.md`, `talk-outline.md`, `talk-questions.md`, step 3, 6 and 9 pages, `design/roadmap.md` | READ | one status sweep (done in the PR that added this page) |
| E4 | SHOULD-FIX | docs | the user reason table lacks `entry-unusable`, `access-denied`, `address-refused`, all written on `main` | `docs/metadata-provenance.md:236-249` | READ, grep | two or three table rows |
| E5 | SHOULD-FIX | docs | a user page names the old comment prefix for models | `docs/ai-model-formats-fields.md:329` | RAN `loom model` on a cut `.pt`: the comment starts `Metadata provenance/2:` | the new prefix |
| E6 | SHOULD-FIX | small-behaviour | four ways to read an installed tool's version, four fallbacks (`None`, name alone, raise, `"unknown"`) | `core/installed_tool.py`, `core/field_origin.backend_tool:101-104`, `assemble/spdx3/_document_files._magika_version:88-104` | READ | route all through `installed_version` with one stated stand-in; the magika one with step 7.3 |
| E7 | NOTE | naming | `core/invocation.under` (textual) beside `core/path_confine.is_inside` (textual, then file identity) | 2.9 of E | READ | say why in its docstring or reuse `is_inside` |
| E8 | SHOULD-FIX | small-behaviour | `SourceOutcome` is built in three areas and no builder checks the rules at write time | `extract/_format_only.py`, `extract/remote/_hub_outcomes.py`, `core/lock_origin.py` | READ | one checked factory raising `InternalError`; it also guards ledger 5 at the writer |
| E9 | NOTE | test-harness | the new `test_hub_outcomes.py` carries no `platform` marker; logic only | `tests/extract/remote/test_hub_outcomes.py:117-139` | RAN collect-only: 0 | none |
| E10 | NOTE | test-harness | `assert str(tmp_path) not in one` passes vacuously on Windows (JSON escapes `\`); the line above still carries the test | `tests/assemble/test_model_source_outcome.py:306` | READ | compare to the JSON-escaped path too |
| E11 | NOTE | docs | six files changed that day sit at exactly 500 lines; one added at 99 % of 30 KiB (`remote-routes-sweep.md`) | `core/claim/__init__.py`, `messages/_fields.py`, `scripts/content_sweep/__main__.py`, `_cs_remote_classify.py`, `talk-outline.md`, `wiring-step-3/questions.md` | RAN | split before the next edit |
| E12 | SHOULD-FIX | output-change | a truncated PyTorch ZIP is recorded as `raw pickle`, `Basis: measured`, with no outcome | `extract/ai_model/pytorch.py:347-353` | RAN (ledger 7's case) | ZIP magic with `is_zipfile` false gives `failed`/`source-malformed` |
| E13 | NOTE | docs | ledger 2 is in step 9 PR 9.1a's scope | `wiring-step-9/pull-requests.md:43` | READ | fold |
| E14 | NOTE | naming | one new `pylint: disable-next` without a reason | `extract/_license_resolve.py:113` | RAN | a reason comment |
| E15 | NOTE | docs | the enrich skill teaches the released `Role:` words | `skills/sbom-enrich/SKILL.md:83-87` | READ | step 9 PR 9.2a |
| E16 | NOTE | small-behaviour | runtime `str \| Path` annotations without `from __future__ import annotations` (pre-existing; legal on 3.10, against the style rule) | `src/pitloom/loom.py:128-134` | READ; RAN import on 3.10 | add the import |
| E17 | SHOULD-FIX | test-harness | the provenance-builder lint sees neither the claim keys (`Kind:`, `Asserter:`, `Basis:`, `Technique:`, `Location:`, `Container:`, `Outcome:`) without `Source:` in the same literal, nor `%`, `.format()`, a marker held in a constant, nor a join with another separator | `tests/test_provenance_builders_lint.py` | READ; RAN hand scan clean | add the claim keys and `%`/`.format` |
| E18 | OWNER | owner-question | does a test import count as "outside" for the module-naming rule? | `extract/ai_model/coined_words.py`, `onnx_type.py` | RAN | [owner-questions.md](owner-questions.md#process-and-project-rules) |

### E12 reproduction (RAN)

Build a stored ZIP with members `archive/data.pkl` (bytes
`\x80\x02}q\x00.`) and `archive/version` (`3\n`), fixed `ZipInfo` dates;
keep its first 70 bytes as `trunc.pt`; run `loom model trunc.pt
--offline --creation-datetime 2026-01-01T00:00:00Z -o out.json`.
Observed: exit 0, one `WARNING: ... [model-field-unreadable]`, `fields/2`
holds `property.format_detail` with `Technique: format-signature |
Basis: measured`, artifact metadata `format_detail: raw pickle`, no
`source_outcome`. Expected: no `raw pickle` claim; an outcome `failed`,
reason `source-malformed`.

Refuter: CONFIRMED with its own bytes. 70 bytes of hash output instead:
exit 1, `[model-wrong-format]` with the path through `repr` (evidence for
ledger 6's quoting point); an empty file: exit 1, `file is empty`. READ
`pytorch.py:346-359`: `zipfile.is_zipfile()` false gives `RAW_PICKLE`;
`is_zipfile` looks for the end-of-central-directory record, not the first
bytes, so the comment "Told from the file's first bytes" and
`format-signature`/`measured` are false for a file starting
`PK\x03\x04`. Older behaviour (0.25.2 wrote `raw pickle` too, as `Field:
raw pickle format`); the `measured` basis is new. Fix: read the first 4
bytes; `PK\x03\x04` or `PK\x05\x06` with `is_zipfile` false gives
`failed`, `source-malformed`, no `format_detail`.

### E1 importers (refuter, RAN `git grep`)

CONFIRMED. Importers in `src`: `assemble/spdx3/{_deps_license_files,
_document_files, deps_installed, deps_originator}.py` (across packages),
`extract/{_core_metadata_license, _license, _license_detect, wheel}.py`,
`extract/project/{_pyproject_fields, _pyproject_license, hatchling,
installed, sdist}.py`; docstring mentions in four more. Tests in
`tests/assemble`, `tests/extract`, `tests/extract/project`,
`tests/messages`, `tests/scripts` (named files). No string patch target
found in `src`, `scripts`, `docs`, `working-docs/implementation` or those
test folders; the `entries_mod` aliases patch by object, so a rename is
safe once the imports move. Not searched: the other test folders.
Mechanical, about 30 files; E notes `_document_files.py` is step 7.3's,
so E1 goes before 7.3 or inside it.

## Not checked by E

`loggable()` on every interpolated value of the new modules; each
`SKILL.md` read end to end against the code (only flags, subcommands,
renames and the drift tests); the 61 modified test files without a
`platform` marker; a Windows read of more than five new files; pylint,
mypy, pyright, pyrefly and bandit on the whole tree; the `docs/` pages of
the licence and enrichment areas against `main`'s output; ledger item 26
(needs the network).
