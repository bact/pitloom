---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Combined review 2026-12-09: the deferred findings ledger

See also: [README.md](README.md) (the review),
[rules-findings.md](rules-findings.md) (reviewer E, who checked each
item), [owner-questions.md](owner-questions.md) (the ledger's open
owner questions).

The per-PR reviews of the claim-model PRs left 26 findings unfixed (not
must-fix when found); the owner agreed on 2026-12-09 to fix them after
the combined review. The source PR of each is in brackets. Reviewer E
checked every item on `main` c6f17f99: still true or not, where it is
now, the smallest fix, its risk, and a verdict (FIX NOW, FIX IN OWN PR,
LEAVE, OWNER). E's evidence level per item is in the "Still true"
column. Where another reviewer or the refuter added evidence, it is
named.

## Code and behaviour

| # | Item [PR] | Still true (E) | Where now; smallest fix | Verdict (E) |
| --- | --- | --- | --- | --- |
| 1 | the credential check does not scan a package's `comment` (pre-existing) [721] | yes, READ | `export/_spdx3_credentials/_find.py:252-281` reads only lines starting `Metadata provenance:`, `.../2:`, `Source outcome/1:`; `_fields.py:148` calls other lines prose; scan prose lines as URL text (~15 lines and tests); may raise false hits, touches `loom` exit and warnings | FIX IN OWN PR (security) |
| 2 | (done: [loom-entries-as-built.md](../../design/provenance-taxonomy/wiring-step-9/loom-entries-as-built.md)) `_loom_caller.py:190` writes plural `hyperparameters.{key}` [715] | yes, READ | `core/model_keys.py:40` has `HYPERPARAMETER_PREFIX = "hyperparameter"`; one line and a test; changes loom library fragment keys | LEAVE to step 9 PR 9.1a, which lists the file (`wiring-step-9/pull-requests.md:43`); else own PR |
| 3 | an `agrees` entry with a wrong asserter/basis pair is refused by neither the model check nor the schema [723] | yes, READ | `core/claim/_check.py:329-343` (`_agrees` checks R1 and R10 only), `_agrees.py:150-171`; call `_pair` per entry (~6 lines, a test) | FIX NOW for the model check; the schema half waits on step 9 Q19: OWNER |
| 4 | `run_record_is_valid` accepts a run record with no `schema` key [723] | yes, READ; unreachable from the merge | `assemble/spdx3/_run_record_check.py:128-140`; the one `src` caller pre-filters by schema; public through `run_record_check.py`, used by `scripts/claim_schemas/records.py`; one line and a test | FIX NOW |
| 5 | `refused`/`failed` accept any reason [728] | yes, READ | `core/claim/_reasons.py:153-154`; narrow the list | OWNER (which reasons each outcome may carry) |
| 6 | `loom model FILE` on an unreadable file: exit 1, `ERROR:` with no `[code]` [728] | yes, RAN (a mode-000 GGUF: `ERROR: loom model: [Errno 13] Permission denied: ...`, exit 1; the path is the `OSError`'s `repr`, not `quote_source`) | a coded `ERROR:` through `pitloom.messages` (catalogue line, reference, skill quote) | FIX IN OWN PR (catalogue). The refuter adds: a non-model file gives `[model-wrong-format]` with the path through `repr` too |
| 7 | a 70-byte truncated PyTorch ZIP: field skip only, no `failed` outcome (seen once) [728] | yes, confirmed, RAN; worse: `format_detail` = `raw pickle`, `Basis: measured` (E12) | ZIP magic with `is_zipfile` false gives `failed`/`source-malformed`, no `raw pickle` claim | FIX IN OWN PR (#733, in review, not merged). Refuter: CONFIRMED |
| 8 | the sweep CLI silently ignores `--outcome --network`, `--dependencies --network`, `--scratch-inputs` with some modes [721, 728] | yes, READ | `scripts/content_sweep/__main__.py:238-243`; 3 checks (~6 lines); the file is at exactly 500 lines: needs a split or trim | FIX NOW (scripts) |
| 9 | `legacy_tool_text` splits at the first space [719] | yes, READ | `core/legacy_licence_entry.py:51` `tool.partition(" ")`; `rpartition`, a test | FIX NOW |
| 10 | one `magika==` tool string outside claims [719] | yes (moved), READ | `assemble/spdx3/_document_files.py:191-196` | LEAVE to step 7.3 (as routed) |
| 11 | the note "Fetched from AUTHORS at <url>" written when composed or for another file name [721] | yes (moved), READ | `assemble/spdx3/deps_originator.py:379-382` | LEAVE (ruled C, its own follow-up). C classes it MUST-FIX (C10); the refuter CONFIRMED, SHOULD-FIX, already ruled C |
| 12 | `core/claim/__init__.py` at 500 lines; four re-exports dropped [715] | yes, RAN `wc -l`: 500, not in the baseline: the next added line fails the ratchet | split the re-export list; wide import surface, shares files with 9.2b and 9.2d | FIX IN OWN PR (refactor) |
| 13 | flake8 CCR001 in `_order_invariants.py`; pylint R0916 in `_order_failures.py` (outside CI scope) | yes, RAN (`_order_invariants.py:129:5 CCR001 (20 > 19)`; `_order_failures.py:108:8 (7/5)`) | extract a helper each | FIX NOW (scripts) |
| 14 | `tests/core/claim/test_key_names.py` imports private `_run_record_check` [723] | yes, READ (`:17`; also `:16` imports private `_main_package_provenance`) | the public `run_record_check` re-exports the names; one line | FIX NOW |
| 15 | a script and tests import private `pitloom.assemble.spdx3._provenance_comment` [729] | yes, READ (`scripts/manual_cli_checks/_model_routes.py:26`; 10 test files) | re-export `read_provenance_comment_line` from `assemble/spdx3/provenance.py` (322 lines), switch the script | FIX NOW |

## Tests and harness

| # | Item [PR] | Still true (E) | Where now; smallest fix | Verdict (E) |
| --- | --- | --- | --- | --- |
| 16 | two timing helpers; three absolute bounds left [727] | yes, READ (`test_url_masking_hits.py:346,371` `_tick`, `_growth`, `:411 < 40`; `test_url_masking_modes.py:186 < 5`; `test_url_masking_query.py:101 < 5`) | fold into `tests/_linear_time.py` | FIX NOW |
| 17 | floor-dominated cases only assert "5N under 75 ms" [727] | yes, READ (`tests/_linear_time.py:123`) | as the ledger says | FIX NOW, with 16 |
| 18 | the credential and model-originator timing tests carry no `platform` marker [727] | yes, RAN collect-only of the four files: "no tests collected (69 deselected)" | `pytestmark = pytest.mark.platform` in the three timing files | FIX NOW |
| 19 | no CI workflow runs `scripts/manual_cli_checks` | yes, RAN grep of `.github`: no hit | a CI job (CI cost) | OWNER (queued) |
| 20 | some `core/claim` tests use `licenseid==...` as an arbitrary input string [719] | yes, RAN grep: 10 lines in `tests/core/claim/*.py` | a neutral input string | FIX NOW |

## Docs

| # | Item [PR] | Still true (E) | Where now; smallest fix | Verdict (E) |
| --- | --- | --- | --- | --- |
| 21 | stale `licenseid==` inside claims outside step 7 [719] | yes, RAN grep: taxonomy `README.md:328`, `asserter-licence.md:149,342,345`, `conflict.md:394`, `examples/originator.md:111-112`, `examples/sbom-tool.md:79` | the space form `licenseid 0.10.0` | FIX NOW. Done in the PR that added this page (claim forms only; the legacy `Method: licenseid_detection` forms keep `==`, as the legacy printer writes) |
| 22 | `docs/metadata-provenance.md` reason table lacks `entry-unusable` [728] | yes, wider, READ: also `access-denied`, `address-refused` (E4) | table rows | FIX NOW (user docs) |
| 23 | `talk-outline.md` and `summary.md` status stale; two usefulness slides not in the outline; the README facet table lacks a `Reason` row; Basis "6, closed"; source-outcome text out of `basis.md` | yes, wider (E3) | a status sweep | FIX NOW. The status part is done in the PR that added this page; the slides, the facet row, "6, closed" and the move of the source-outcome text are not |
| 24 | `wiring-step-9/questions-12-to-18.md` holds Q19 [723] | yes, READ (`:266`) | rename to `questions-12-to-19.md`, fix links | FIX NOW. Not done: the page says the file keeps its name so that no link to it moves (`questions-12-to-18.md`, Q19) |
| 25 | when the pages move to `docs/` (9.6) the generated README's link `../../../implementation/...` must change [723] | yes (future) | at 9.6 | LEAVE (9.6) |
| 26 | the text of PR 715 was 781 characters (over 600) | not checkable offline; the PR is merged | - | LEAVE (nothing to fix after the merge) |

## E's fix groups (one small PR each)

| Group | Items | Files | Conflicts named by E |
| --- | --- | --- | --- |
| G1 docs (working-docs) | 21, 23, 24, E3 | taxonomy pages, `wiring-step-*` status pages, the Q19 file rename and its links, `design/roadmap.md` | any open docs PR on the same pages |
| G2 docs (user) | 22, E5 | `docs/metadata-provenance.md`, `docs/ai-model-formats-fields.md` | none |
| G3 test harness and scripts | 8, 13, 16, 17, 18, 20 | `scripts/content_sweep/__main__.py` (500 lines), `scripts/manual_cli_checks/_order_*.py`, `tests/_linear_time.py`, the URL-masking tests, three timing test files, `tests/core/claim/*` | G4 if 20 edits `test_key_names.py` |
| G4 naming and private imports | 14, 15, E1, E2 | `tests/core/claim/test_key_names.py`, `assemble/spdx3/provenance.py`, `_model_routes.py`, the two renamed `extract` modules and their importers, `core/model_name_entry.py` | `_document_files.py` is step 7.3's (item 10): E1 before 7.3 or inside it |
| G5 small behaviour, no SBOM byte | 3 (model half), 4, 9 | `core/claim/_check.py`, `_run_record_check.py`, `core/legacy_licence_entry.py` | `_check.py` against a step 9 PR on `core/claim` (9.2b, 9.2d) |

G1, G2, G3 and G5 can run in parallel; G4 after or beside the planning of
7.3 (E's reading).
