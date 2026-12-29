---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Combined review of `main` c6f17f99 (2026-12-09)

> A dated review. What its pages say of old provenance forms being read,
> carried or still written is superseded: 0.26.0 writes no form of 0.25.2
> or earlier, and only its credential check reads one (to stop too).

See also: the findings by area,
[routes-findings.md](routes-findings.md) (A),
[vocabulary-findings.md](vocabulary-findings.md) (B),
[whole-sbom-findings.md](whole-sbom-findings.md) (C),
[since-release-findings.md](since-release-findings.md) (D),
[rules-findings.md](rules-findings.md) (E);
[owner-questions.md](owner-questions.md) (every question for the owner);
[deferred-ledger.md](deferred-ledger.md) (the 26 earlier items);
[the claim model](../../design/provenance-taxonomy/README.md) and its
[summary](../../design/provenance-taxonomy/summary.md).

## Why

`git log --first-parent 21802693..c6f17f99` shows 28 merged pull
requests, every merge dated 2026-12-09, ending at c6f17f99 (#728); 16
of them changed `src/pitloom` (#701, #705, #706, #707, #709, #712, #714,
#715, #717, #719, #721, #723, #725, #726, #728, #731), the other 12
only scripts, tests or docs. 21802693 is the base reviewer E used for
"added that day". Each PR had its own review (as the reviewers' rules
state). A per-PR review cannot see a fault
between the changes; earlier faults of that kind were one outcome word
defined by two PRs, a manual check no PR owned failing for days, and a
test counting a value another PR stopped writing. So five read-only
reviewers looked at the whole of `main`, each by one cross-cutting area,
and a sixth agent tried to refute their findings. The finding ids (A1,
B4, ...) stay as given so a fix PR can cite them.

## Method

- Areas: A, one input through the local routes; B, every closed list
  and registry of the claim model as one set; C, whole SBOMs read as a
  consumer; D, `main` against the tag `v0.25.2` as one change; E, the
  project rules across `src/pitloom`, plus the ledger of 26 findings the
  per-PR reviews had left (owner agreed that day to fix them after this
  review).
- Rules for every reviewer: change nothing tracked; no network; build or
  install nothing; never `--allow-build` or `--trust-model-files`; never
  unpickle; never open the hostile fixture folder; read the repository
  through the object store, run code from an extracted copy of c6f17f99
  with an absolute `PYTHONPATH` checked from another folder; every CLI
  run `--offline --creation-datetime 2026-01-01T00:00:00Z`; projects
  written by hand were read by Pitloom, never built.
- Evidence level of every claim: RAN (a command and its result), READ
  (`file:line`) or INFERRED (never presented as fact).
- Classes: MUST-FIX (wrong, lost or contradictory output; a security
  fault; a broken surface; a `CLAUDE.md` rule broken with user-visible
  effect; with a reproduction); SHOULD-FIX (drift, a missing test, a doc
  that over- or under-claims, a duplicated pattern, a private import
  across packages); NOTE; OWNER (a question of taxonomy or product
  meaning, with a real example and options, no pick).
- Refutation: the refuter (R) took 15 findings and tried to disprove
  each by its own runs (its own inputs, `main` and `v0.25.2` side by
  side). Its table lists 15 findings: CONFIRMED 12 (C1 and C8 also
  "widened"; D3 "by ruling"), NARROWED 3 (A3, A6, C5), none refuted
  outright; one sub-claim refuted (C5's merge risk). It also judged whether each is
  older than this day's work. Where R narrowed or refuted, the tables
  below carry R's verdict and say so.

## What held

As the reports state them; never stronger.

- Determinism (RAN, A): 42 run pairs and their stderr byte-identical
  under two hash seeds; (RAN, C) byte-identical across two working
  directories and two absolute project locations.
- Route parity (RAN, A, offline): name, version, description, PURL,
  author, declared licence and dependency edges agree on the four routes
  A compared (project directory, library, sdist, wheel; the network
  routes, the hook and `loom env` were not run); `generate` equals each subcommand byte for
  byte; `wheel --embed` embeds the same SBOM as `wheel`; model facts
  equal across `model FILE`, directory and wheel where read.
- Validity (RAN): A, 12 outputs valid through the SPDX validator library
  with an offline model snapshot; C, `loom fragment validate --no-merge`
  `STATUS=valid` on 14 outputs (whether the SHACL leg ran was not
  checked); A and C, every `fields/2`, `run/1` and `source_outcome` of
  their outputs validates against the generated schemas; C, `claim_problems` finds 0
  problems on every claim record of its outputs.
- Vocabulary (RAN, B): every claim-form value in B's outputs (one
  hand-written project with a `uv.lock` git entry, and `loom model` on
  GGUF, ONNX, CRFsuite and cut GGUF and ONNX copies) is registered;
  every registry word kebab-case; no word in two vocabularies but the
  four stand-ins (by design); every facet value quoted in
  `docs/metadata-provenance*.md`, `docs/ai-model-formats*.md` and the
  skills is registered (misses are legacy `Method:` words); `generate_claim_schemas.py --check` exit 0.
- Since the release (RAN, D): no element id changed in a 24-input
  corpus; every fact change and every lost fact there has a CHANGELOG
  bullet (of the provenance keys dropped, `framework` has none, D4; no
  SPDX fact carried it); 15 bullets checked true (in #694's, a `loom
  enrich` fragment of a model with no card had no run record: it had no
  element at all, and a non-empty fragment was not checked; in #715/#717's, `dataset` and `originator` were not reached); the only CLI change is the announced flag rename;
  both renamed config keys warn with the new name; every new code in the
  catalogue's index tables is `since` 0.26.0; no input more than 2x slower or larger.
- Credentials (RAN, C, on C's adversarial inputs): a password in a URL
  reached no annotation, comment or run record and is masked on stderr; a token in a
  dependency URL appears nowhere; forged `| Kind:` segments in a file
  name could not add a segment.
- Rules (RAN, E): no new hand-built provenance string (E's scan of
  f-strings, `.format` and `%`); the message
  inventory and reference checks exit 0; no file grew its count of bare
  messages; Python 3.10 compiles and imports all 614 modules; no
  `assert`, no wildcard import, no new `type: ignore` or warning filter;
  no size exception grew.

## Counts

As each reviewer counted (the refuter's changes are in the triage).

| Reviewer | MUST-FIX | SHOULD-FIX | OWNER | NOTE |
| --- | --- | --- | --- | --- |
| A routes | 0 | 8 (A3 also OWNER) | 1 (A3) | 9 |
| B vocabulary | 0 | 11 counted (B's summary says 13) | 6 | 9 |
| C whole SBOM | 1 (C1) | 8 (C6, C7 also OWNER) | 3 (C11 to C13) | 7 (C10, N1 to N6) |
| D since release | 0 | 5 | 1 (D7, NOTE/OWNER) | 3 (D6 to D8) |
| E rules | 0 | 9 | 1 listed, E18 (E's summary says 3, with ledger items routed to OWNER) | 8 listed (E's summary says 9) |

Counted from each report's findings table; where a report's own
summary gives another number, both are shown. C's hand-check table has
26 rows where its text says 25 statements. C counts C10 a NOTE and calls the fault an over-claim (MUST-FIX by its
rule); E's "MUST-FIX 0" did not cover third-party stderr (R).

## What no reviewer checked

Union of the five "not checked" lists and R's:

- The network routes: Git URL, PyPI URL, Hugging Face Hub (and the
  CHANGELOG items about them); `loom env`.
- The Hatchling hook (read, never run: no build) and the GitHub Action
  surface; D did not run `embed-wheel`, `generate` or the library API (A
  did).
- Windows and Linux: every run was on macOS; E read five new path tests
  as Windows would and found no concrete failure, the other new path
  tests were not read.
- `--trust-model-files` (forbidden): GGUF and ONNX inside a wheel never
  read; HDF5, Keras and PyTorch fixtures not run (D); only GGUF, ONNX,
  CRFsuite (B) or seven model files (D) run; reader field and model
  limits not exercised (A).
- The SHACL leg of `loom fragment validate`; `loom fragment validate`
  itself offline (A); validity of D's SBOMs against the SPDX schema.
- Merge and fragment readers (B, C), `unification/2` (D), ID registries
  (A), `format = "comment"` or `"annotation"` alone on most outputs.
- The mirror case of C2 (INFERRED only); GGUF values recomputed
  independently; `uv.lock` in C's corpus.
- `loggable()` on every interpolated value of the new modules; each
  `SKILL.md` end to end; pylint, mypy, pyright, pyrefly and bandit on the
  whole tree; the `docs/` pages of the licence and enrichment areas.
- The version stand-in and #732 (not on `main` at c6f17f99, excluded
  by the reviewers' rules; merged since, 38bd8a32); whether `split` was
  ruled as a name; ledger item 26.
- CHANGELOG items D did not verify: #703 (`unification/2`), the #721
  credential bullet and its `partial` lock outcome, the #702 fixes, the
  #728 reader outcomes (`refused`, `partial`, `failed`).
- B: the loom library (SDK); the design pages outside the ten term pages
  it compared; `docs/` pages other than `metadata-provenance*` and
  `ai-model-formats*`.
- E: the 61 modified test files that carry no `platform` marker.
- R: the B words it did not trace (`caller-frame`, `file-extension`,
  `ai-agent`); no pytest run by R.

## Where the reports disagree

R lists these; both readings are kept here.

1. Ledger 11 (C10): C calls the false "Fetched from AUTHORS" note an
   over-claim (MUST-FIX by its rule); E says LEAVE, ruled C, own
   follow-up. R: CONFIRMED, SHOULD-FIX, already ruled C. Same facts.
2. Model provenance on the project route: A (N2, N5) counts the missing
   artifact metadata against `model FILE` as stated and fine; C3 says the
   project route's `property.*` claims describe values the SBOM does not
   hold. Both RAN; they judge the same output differently.
3. Two statements per element: A N6 is a NOTE ("not documented either
   way"); C5 a SHOULD-FIX with a merge risk the merge code does not have
   (R, READ).
4. C1 MUST-FIX against E's "MUST-FIX 0": not a factual clash (E's pass
   did not cover third-party stderr).

R's five findings most important for the model's long-term structure:
C2 (licence provenance on the shared element, not the relationship), E12
(`measured` given to an inference from absence), C3 (claims about values
the SBOM does not hold), ledger 11 (composed text carried as fetched),
C8 (a lossy `|` to `/` makes two sources one).

## Triage

Class after refutation (R's verdict where R tested it, marked "R:").
"Older" is whether the fault predates this day's work, as a report or R
states it; "not stated" where none does. Kinds: docs, test-harness,
naming, small-behaviour, output-change, owner-question. Planned home:
"this PR" is the docs PR that added this folder; the other homes are a
plan, not a ruling. Notes (NOTE) are on the area pages and not repeated.

| Id | One line | Class | Older | Kind | Planned home |
| --- | --- | --- | --- | --- | --- |
| A1 | directory route adds a `build` Sbom rooted at one arbitrary model | SHOULD-FIX (R: confirmed) | yes | output-change | own PR, after the owner question |
| A2 | run record `model_extract_size` differs by flag or config key | SHOULD-FIX (R: confirmed) | no | small-behaviour | own PR with step 3 Q13 |
| A3 | an sdist's model files dropped with no record | R: SHOULD-FIX docs; OWNER for behaviour | behaviour yes; doc sentence no | docs, owner-question | docs PR; owner question |
| A4 | source-outcomes page: read model claims name the file alone | SHOULD-FIX | not stated | docs | docs PR |
| A5 | an sdist's package has no hash, undocumented | SHOULD-FIX | not stated | docs | docs PR |
| A6 | project route omits bundled libraries the hook records | R: NOTE (docs) | yes | docs | docs PR |
| A7 | a version conflict candidate's source string unlike its claim's | SHOULD-FIX | not stated | small-behaviour | own PR, step 8.2 |
| A8 | manual check 3 compares the comment only | SHOULD-FIX | not stated | test-harness | test-harness PR |
| B1 | step 9 plan: 110 terms without definition, code says 114 | SHOULD-FIX | no | docs | this PR (done) |
| B2 | rule ids R1 to R16 defined on no page | SHOULD-FIX | no | docs | this PR (table added); generating it: own PR |
| B3 | page example `Reason: over-cap` rejected by the checker | SHOULD-FIX | not stated | docs | this PR (done) |
| B4 | `PROVISIONAL` list stale | SHOULD-FIX | not stated | docs | owner question, then own PR |
| B5 | coined snake_case words in fact values | OWNER (R: confirmed coined) | yes | owner-question | owner question |
| B6 | coined-word guard misses shapes and files | SHOULD-FIX | not stated | test-harness | test-harness PR |
| B7 | message field lists plural, SBOM keys singular | SHOULD-FIX | not stated | naming | owner question, then own PR; README sentence: this PR |
| B8 | 114 of 152 terms without definition | SHOULD-FIX | not stated | docs | step 9 (9.5a) |
| B9 | Hub limits that leave no record | OWNER | not stated | owner-question | owner question |
| B10 | `vcs-tag` missing from the technique table | SHOULD-FIX | not stated | docs | this PR (done) |
| B11 | `basis.md` reason and outcome sections contradict code | SHOULD-FIX | not stated | docs | this PR (done) |
| B12 | `reasons_of_class` and `REASON_TO_CLASS` disagree on `entry-unusable` | SHOULD-FIX | not stated | small-behaviour | own PR |
| B13 | run-record words and statement kinds in no vocabulary | SHOULD-FIX | not stated | docs | step 9 (9.5a, 9.6) |
| B-O1 | one limit class, three outcomes | OWNER | not stated | owner-question | owner question (with ledger 5) |
| B-O2 | words with no writer published | OWNER (R: no writer confirmed) | not stated | owner-question | owner question |
| B-O3 | permission denied: two words by route | OWNER | not stated | owner-question | owner question |
| B-O4 | key `kind` holds two vocabularies | OWNER | not stated | owner-question | owner question |
| C1 | untagged third-party warning lines on stderr | MUST-FIX (R: confirmed, widened) | yes | small-behaviour | #734 (in review, not merged) |
| C2 | a file's licence tag loses its provenance on a reused element | SHOULD-FIX (R: confirmed) | yes | output-change | step 7.3 |
| C3 | `property.*` claims about values the SBOM does not hold | SHOULD-FIX (R: confirmed, 14 claims) | partly (14 new, 1 older) | docs, output-change | own PR |
| C4 | an exact pin's version claim names both list keys | SHOULD-FIX | not stated | output-change | own PR |
| C5 | two `fields/2` statements on one element | R: narrowed to NOTE/SHOULD-FIX docs; merge risk refuted | yes | docs | docs PR |
| C6 | `comment` with `full` writes manifest claims nowhere | SHOULD-FIX; OWNER | not stated | docs, owner-question | docs PR; owner question |
| C7 | run record cannot say how the SBOM was made | SHOULD-FIX; OWNER | not stated | docs, owner-question | docs PR; owner question |
| C8 | `\|` becomes `/` in file names, two sources become one | SHOULD-FIX (R: confirmed, widened) | yes | output-change | #736 (in review, not merged; step 9 row 9.2b) |
| C9 | output words not decodable from `docs/` | SHOULD-FIX | not stated | docs | docs PR |
| C10 | "Fetched from AUTHORS" offline (ledger 11) | C: over-claim; E: LEAVE; R: SHOULD-FIX, ruled C | yes | output-change | own PR (attribution-text follow-up) |
| C11 | basis of an ONNX type from Pitloom's table | OWNER | not stated | owner-question | owner question |
| C12 | wheel dependency version from Pitloom's environment | OWNER | not stated | owner-question | owner question |
| C13 | setup.py against setup.cfg: description not checked | OWNER | not stated | owner-question | owner question |
| D1 | three `over-cap` variants with no bullet | SHOULD-FIX | no | docs | docs PR (CHANGELOG) |
| D2 | old flag fails with no hint of the new name | SHOULD-FIX | no | small-behaviour | own PR, or the bullet (owner's choice per D) |
| D3 | `schema = "pitloom/1"` refused, no bullet | SHOULD-FIX (R: confirmed, by ruling) | no | docs | docs PR (CHANGELOG) |
| D4 | no map of 0.25.2 keys to `main`'s | SHOULD-FIX | no | docs | step 9 (9.6) |
| D5 | CHANGELOG fold candidates | SHOULD-FIX | no | docs | docs PR (CHANGELOG) |
| D7 | merge carries old statements unread, silently | NOTE/OWNER | not stated | owner-question | owner question |
| E1 | two `_` modules imported from `assemble/spdx3` | SHOULD-FIX (R: confirmed) | no | naming | own PR (before or inside 7.3) |
| E2 | public module imported only inside `core` | SHOULD-FIX | no | naming | own PR |
| E3 | redesign status stale in 11 pages and the roadmap | SHOULD-FIX | no | docs | this PR (done) |
| E4 | user reason table lacks three written reasons | SHOULD-FIX | no | docs | docs PR (user docs) |
| E5 | user page names the old model comment prefix | SHOULD-FIX | not stated | docs | docs PR (user docs) |
| E6 | four ways to read a tool's version | SHOULD-FIX | not stated | small-behaviour | own PR; magika with 7.3 |
| E8 | `SourceOutcome` built in three areas, unchecked | SHOULD-FIX | not stated | small-behaviour | own PR |
| E12 | truncated PyTorch ZIP recorded `raw pickle`, `measured` | SHOULD-FIX (R: confirmed) | behaviour yes; `measured` no | output-change | #733 (in review, not merged) |
| E17 | provenance lint blind to claim keys, `%`, `.format` | SHOULD-FIX | not stated | test-harness | test-harness PR |
| E18 | do test imports count for the naming rule | OWNER | not stated | owner-question | owner question |

The 26 ledger items, each with E's verdict, are on
[deferred-ledger.md](deferred-ledger.md).

## Left open by the PR that added this folder

- SN-2 of `examples/sbom-tool.md` (a gated repository's file, HTTP 401,
  `Reason: download-network-failed`): `reason.md` rules `denied` for
  HTTP 401 and 403, but the code splits them off (`access-denied`) only
  for a Hub API answer (`extract/remote/_hub_api.py`); a failed file
  download is `download-network-failed`
  (`extract/remote/_hub_outcomes.py`). Which applies to SN-2's case needs
  a reading of the ruling, not a page correction.
- `basis.md` stands at exactly 500 lines and is not split: the natural
  cut, "Outcome of a source", is to move out of the page, but where it
  goes (its own page or under `reason.md`) is "not decided" (item 4 of
  [rulings-2026-12-09-late.md](../../design/provenance-taxonomy/rulings-2026-12-09-late.md)).
- Ledger item 24 (rename `questions-12-to-18.md`, which holds Q19): not
  done; the page says the file keeps its name so that no link to it
  moves, and a status PR moves no file.
- The rest of ledger item 23 (the README facet table's `Reason` row and
  "6, closed", the two usefulness slides): not page corrections of
  status; left to the docs PR of late ruling 4.

## The source

The five reports, the refuter's report and the ledger were scratch files
of the session that ran the review, not kept in the repository; these
pages are their durable record. Commands named in them are as the
reviewers ran them; the hand-made inputs are described, not stored.
