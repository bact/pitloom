---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Combined review 2026-12-09: the vocabulary as a whole (B)

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [README.md](README.md) (method, triage, counts),
[owner-questions.md](owner-questions.md) (B5, B7, B9, B-O1 to B-O4),
[../claim-schema-generator.md](../claim-schema-generator.md) (the
generator whose counts B checked),
[method.md](../../design/provenance-taxonomy/method.md),
[basis.md](../../design/provenance-taxonomy/basis.md).

Reviewer B read and ran every closed list and registry of the claim model
on `main` c6f17f99 as one set. Reviewer's counts: MUST-FIX 0, SHOULD-FIX
13, OWNER 6, NOTE 9.

## What B ran

- Inventory (RAN; `generate_claim_schemas.py --check` exit 0): 18
  vocabularies of the generator, 152 terms, 114 with no definition in
  the code; the generator page and the generated index agree.
  Outside the generator's set: the 8 run settings and the run values
  (`all`, `safe-only`, `fixed`, `applies_to` words) of
  `core/run_settings.py`, and the statement kinds (B13, B-O4).
- Writers (RAN grep outside `core/claim`): words no production code
  writes: `linked-document`; `escaped`; `strength`,
  `synthesized-yields`, `basis-order`, `tie-break`; `download-timeout`,
  `lfs-pointer`, `outside-project`; `lower-bound`; `stand-in-version`,
  `stand-in-created`; `license-name`; `template-composition`;
  `caller-frame`, `file-extension` and `ai-agent` only through the legacy
  map; `inconclusive`, the no-claim and no-conclusion reasons,
  `not-comparable` and the conclusion rules as claim values only from
  `extract/_license_claims*.py`, which nothing imports.
- Reverse (RAN): `loom project` of a hand-written project with a `uv.lock`
  git entry, `loom model` on GGUF, ONNX, CRFsuite and cut GGUF and ONNX
  copies, `detail = "full"`, `format = "both"`. Every claim-form value in
  the outputs is registered; every `fields/2` and `run/1` statement and
  every `source_outcome` string validates against the generated schemas.
  Seen and in no registry: `Rule: single-text` (legacy map), the
  statement kinds under key `kind`, the `conflict/1` and
  `artifact-metadata/2` markers (no schema, known).
- Naming (RAN): every registry word kebab-case; no word in two
  vocabularies but the four stand-ins (by design); every run setting
  snake_case. Keys in real output that break "snake_case, singular":
  `valueTypes` (planned 8.3b), `normalized-from` and `candidates` (legacy,
  `conflict/1`), `hyperparameters.` (ledger 2).
- Checker against pages (RAN): 55 claim strings taken from the design
  pages: 52 pass, 2 carry placeholders, 1 real reject (B3). The checker's
  rule ids: R1 to R16, no R5 (B2).
- User docs and skills (RAN): every facet value quoted in
  `docs/metadata-provenance*.md`, `docs/ai-model-formats*.md` and
  `skills/**.md` is registered (misses are legacy `Method:` words). The
  skills still teach `Role: inferred` and free-text `Reason:` (planned
  9.1b, 9.2a).
- Versioning: `fields/2`, `run/1`, `conflict/2` (not yet written),
  `unification/2` have schemas; `conflict/1` and `artifact-metadata/2`
  none (9.0c); the source outcome has a comment label `Source outcome/1:`
  and no version in its schema. RAN `git tag --contains 302dd3f7`:
  empty, so today's key additions precede any release.

## Overlaps and gaps (event, word chosen, other word that fits)

| Event | Chosen | Also fits | Decided by |
| --- | --- | --- | --- |
| local model file, `PermissionError` errno 13 | `failed` + `file-unreadable` | `access-denied` | the route: a Hub 401 or 403 is `access-denied` (`_hub_api.py:223`) |
| Hub API timeout | `failed` + `over-hub-timeout` | `refused`, `download-timeout` | `_hub_api.api_outcome` |
| model over `max-model-extract-bytes` | `refused` + `over-model-extract-size` | `partial` (allowed by `reasons_of_outcome`) | scanner |
| reader raises `ModelLimitExceeded` with a setting fault | `failed` + `over-...` | `refused` | the exception class |
| GGUF count past the file end | `failed` + `source-malformed` | `file-unreadable`, an `over-reader-...` limit | `_gguf_bounds._read` |
| Hub API answer of the wrong shape | no record | `source-malformed` | not decided |
| Hub file past a time limit | no record | `download-timeout`, `over-hub-timeout` | not decided |
| Hub file over `--max-download-bytes` | no record; no setting, no reason | a new `over-download-size` | not decided (B9) |
| lock entry with a git source | `partial` + `entry-unusable` (RAN) | - | `core/lock_origin.py:124` |

## Findings

| Id | Class | Kind | Claim | Where | Evidence | Smallest fix |
| --- | --- | --- | --- | --- | --- | --- |
| B1 | SHOULD-FIX | docs | step 9 plan says 110 terms with no definition; code, generator page and index say 114 | `wiring-step-9/pull-requests.md:42` | RAN `--check`; READ | write 114 (done in the PR that added this page) |
| B2 | SHOULD-FIX | docs | the checker's rule ids R1 to R16 are defined on no page; the pages number their rules otherwise; only the generated `checks.md` shows them | `core/claim/_check.py:16`, `_problems.py:43-90` | RAN `git log -S"R16"`: first at 58a1950f (the generator) | a table id to meaning (added to `handover-0-25-2.md` in the PR that added this page); generating it from `_problems.py` into `checks.md` is left |
| B3 | SHOULD-FIX | docs | page example the checker rejects: `Reason: over-cap` (`reason-unknown`) | `examples/sbom-tool.md:156`, SN-1 | RAN | `Reason: over-model-extract-size` (done, as the reading of the model read cap) |
| B4 | SHOULD-FIX | docs | `PROVISIONAL` (20 words) is stale: the pages record each as ruled; the generated term pages mark them provisional, and 9.6 publishes them | `core/claim/_vocab.py:447-462` and each `#: Provisional.` | READ; RAN generated `terms/reason.md` | the owner confirms the list, then empty `PROVISIONAL` |
| B5 | OWNER | owner-question | Pitloom coins snake_case words in fact values outside its table of written words | `crfsuite.py:185`, `fasttext.py:338`, `core/model_parameters.py:35` | RAN | [owner-questions.md](owner-questions.md#step-3-model-readers) |
| B6 | SHOULD-FIX | test-harness | the coined-word guard misses attribute targets, dict values, a `return`, `meta.domain.append(...)`, the `outputs`/`inputs` fields and files outside `extract/ai_model` | `tests/extract/ai_model/test_coined_words.py:39-41,61-90,107` | RAN a probe: 0 caught for those shapes, 1 for an f-string | extend `_targets` to `ast.Attribute` and those fields, scan the other readers; parametrize the shapes |
| B7 | SHOULD-FIX | naming | model warning field lists name fields plural (`properties.label`, `hyperparameters.qout`, `outputs`, ...), `COINED_WORDS` maps to `properties.format_detail`, the SBOM keys are singular; 17 plural spellings in `extract`, `core`, `assemble` | `fasttext.py:183,211-215`, `keras_config.py:70`, `pytorch_pt2.py:238,244`, `coined_words.py:57`; taxonomy `README.md:228` | RAN outputs; READ | owner question on stderr `FIELD=` names, then one sweep; the README sentence (fixed in the PR that added this page) |
| B8 | SHOULD-FIX | docs | 114 of 152 terms have no definition; definitions scattered (`#:` comments, `LICENSE_RULES`, page tables) | `scripts/claim_schemas/terms.py:66-72`; `_vocab.py` | RAN | one `DEFINITIONS` mapping in `core/claim`, a test that every word has one, the generator reads it |
| B9 | OWNER | owner-question | limits with no reason word or setting leave no record (Hub file over `--max-download-bytes`); two cases where a registered word fits and is not used | `extract/remote/_hub_outcomes.py:12-16,79-95` | READ | [owner-questions.md](owner-questions.md#step-6-remote-routes) |
| B10 | SHOULD-FIX | docs | `vcs-tag` (registered, written by PDM `scm`) missing from the technique table | `method.md:136-169`; `_techniques.py:123,331` | READ | add the row (done) |
| B11 | SHOULD-FIX | docs | `basis.md` contradicts code: 401/403 under `download-network-failed` (code writes `access-denied`); `source-malformed`, `format-unsupported`, `tool-incompatible`, `over-hub-fetch-limit`, `address-refused` "not built" (all have writers); "built for two cases only"; `over-cap` in the "written today" table | `basis.md:365-381, 408-414` | RAN outputs; READ | one pass of those sections against `_vocab.py` and the writers (done) |
| B12 | SHOULD-FIX | small-behaviour | `reasons_of_class("not-able")` gives 3 words, `REASON_TO_CLASS` gives the class 4: `entry-unusable` is in the vocabulary and the class table but not in `REASONS` | `_reasons.py:140-143`; `_vocab.py:346,474` | RAN | iterate `VOCABULARIES["reason"]`, or put `entry-unusable` in `REASONS` and keep it out of refused/failed explicitly |
| B13 | SHOULD-FIX | docs | the run record's closed words and the statement kinds are in no vocabulary: no term page, no R1/R2 check across them | `core/run_settings.py:136-167`; `_vocab.py:464-483` | READ; RAN | add them to `VOCABULARIES` so 9.6 publishes them |
| B-O1 | OWNER | owner-question | one limit class, three outcomes (`refused`, `failed`, `partial`); `basis.md` says a limit inside a source always gives `partial` | the table above | READ | [owner-questions.md](owner-questions.md#vocabulary) |
| B-O2 | OWNER | owner-question | dead vocabulary goes into the published schemas and term pages | "What B ran", writers | RAN | [owner-questions.md](owner-questions.md#vocabulary) |
| B-O3 | OWNER | owner-question | "permission denied" has two words by route | the table above, row 1 | READ | [owner-questions.md](owner-questions.md#vocabulary) |
| B-O4 | OWNER | owner-question | key `kind` holds two vocabularies in one SBOM (statement kinds, source kinds) | RAN outputs | RAN | [owner-questions.md](owner-questions.md#vocabulary) |

Refuter on B: B5 CONFIRMED coined (all four words in 0.25.2 too; none is
in the format or a binding; `docs/ai-model-formats-fields.md:272-280`
says every other fact word is in the table, so the doc over-claims
either way). The no-writer words CONFIRMED for every constant traced
(`git grep -w` in `src/pitloom`: used only inside `core/claim`); the
refuter adds two table lookups with no production writer:
`CATALOGUE_TO_REASON` (`_reasons.py:116-132`) and the legacy
translations of `lower_bound`, `download-timeout`, `lfs-pointer`
(`_legacy.py:376,399,401`). Not checked by R: `caller-frame`,
`file-extension`, `ai-agent`.

## Notes

- B-N1: `core/evidence.py:64-97` keeps a second literal copy of 7 reason
  words; `_vocab.py` copies `CONCLUSION_RULES` from extract (tests hold
  both).
- B-N2: the 9 `SHARED_WORDS` are all marked "wait for a review"
  (`_check.py:96-112`).
- B-N3: output writes `Rule: single-text` in the legacy map; planned to
  go (`reconcile-0-25-2.md:336`).
- B-N4: `_license_claims*.py` unreached (known,
  `wiring-step-8/inventory.md:94`).
- B-N5: `valueTypes` camelCase plural in `artifact-metadata/2`: planned
  8.3b.
- B-N6: the skills teach the legacy `Role:`; planned 9.1b, 9.2a.
- B-N7: `_reasons.py:10,72,82` says the class is "never recorded" and
  the names provisional; the taxonomy README says written beside the
  reason (ruled Q12, not built) and the names ruled (Q17). Update the
  docstrings when Q12 is built.
- B-N8: the source outcome string carries `/1` in its comment label, no
  version in its schema.
- B-N9: released `conflict/1` keeps its marker while a typed name or
  version conflict's candidate `source` text is now a claim string
  (`core/field_conflict.py:120-148`; known); relevant to Q19's reading of
  "changed key".

## Not checked by B

The `env` and `wheel` routes; the Hub and PyPI routes (network); the
loom library; merge and fragment readers; the HDF5, Keras, PyTorch,
Safetensors, NumPy and fastText readers' output; the version stand-in
(the topic of #732, not on `main` at c6f17f99; merged since); whether `split` was ruled as a name; the
design pages outside the ten term pages compared; `docs/` pages other
than `metadata-provenance*` and `ai-model-formats*`; Windows.
