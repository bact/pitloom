---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: the inventory of what is left of the old forms

See also: [final-switch.md](final-switch.md) (the plan),
[deferred.md](deferred.md) (what the pages leave to this step),
[pull-requests.md](pull-requests.md), [questions.md](questions.md),
[inventory.md of step 8](../wiring-step-8/inventory.md) (the conflict
record and the other statement kinds, not repeated here),
[renames-and-migration.md](../renames-and-migration.md) ("Code that
goes away", the hazards).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included ([removal](removal.md)). Of the
> old-form readers and writers listed below, none
> is left.

## How it was measured

On `main` at 75c83e99 (`git rev-parse --short HEAD` after
`git switch -c ... origin/main`), 2026-12-09, by this session, each
command run once, macOS.

- **Counts**: `grep -rnE --include='*.py' <pattern> src/pitloom`, lines
  and files. A count of lines includes definitions, imports where the
  pattern fits them and mentions in docstrings; it is not a count of
  writing sites.
- **Tests**: the same over `tests/*.py` and the named subfolders
  `assemble`, `cli`, `conformance`, `core`, `export`, `extract`,
  `id_registry`, `logging`, `messages`, `scripts`; never over
  `tests/fixtures`.
- **Docs, skills, scripts**: `grep -rnE` over `docs/`, `skills/`,
  `scripts/`, `examples/`.
- **Read**: the lines named, `file:line` under `src/pitloom/` unless
  another root is named.
- **"Planned to go with"** is read from the step pages; a PR number is
  that page's proposal. "Inferred" marks an owner this plan gives from
  the file's path where no page says it.
- **One run** of Pitloom, named in [final-switch.md](final-switch.md).

An item is one row of a table below with an id. There are 56. The ids
of this page are bare letters (`L`, `U`, `V`, `C`, `K`, `N`, `M`, `T`,
`X`); [deferred.md](deferred.md) has `D`, `A`, `G`, `P`, and a gate of
[release-gates.md](release-gates.md) is `RG-` and its letter.

## The legacy route

What writes, carries and reads an entry in the old string form.

| Id | What | Where (read) | Measured | Planned to go with | Left for step 9 |
| --- | --- | --- | --- | --- | --- |
| L1 | the old string builders `provenance_source`, `provenance_segment` (`provenance_note` went in 14.0) | `core/provenance.py:218`, `:226`, `:241` | 139 lines in 42 files match `provenance_(source\|segment)\(`; tests: 42 lines in 10 files | each area's output PR (the groups below) | the three functions, once no caller is left; `tests/test_provenance_builders_lint.py` then guards `claim_entry` only |
| L2 | the old parser `parse_provenance_value`, with `_KEY_MAP` (`field` to `location`, `role`, `evidence`), `PROVENANCE_SEGMENT_KEYS`, `_KNOWN_KEYS` | `core/provenance.py:257`, `:50`, `:160`, `:183` | 37 lines in 16 files; tests: 62 lines in 19 files | no page gives a PR; "`_KEY_MAP`'s `field` to `location` rename: one name in both forms" (renames-and-migration.md, "Code that goes away") | all of it; each reader that uses the parsed dict as data moves to the claim record first (L9 to L12) |
| L3 | the hint for today's string: `LegacyForm`, `PLAIN_FORM`, `NO_FIELD`, `legacy_claim_entry`, `record_legacy_claim`, `states_same_fact`, `relabel_entry` | `core/legacy_entry.py:57-253` | `LegacyForm`: 44 lines in 14 files; tests: 66 lines in 9 files; the module name: 57 lines in 40 files of `src` | each area's output PR drops its hints (2.3b did for content facts: flip.md, "PR 2.3b") | the class and the legacy printer; `states_same_fact` and `relabel_entry` read both forms (step 3, inventory.md:198) and are cut to one; the module renamed (proposed: `core/claim_entry.py`) |
| L4 | the legacy mapping: 107 values, 13 with no row | `core/claim/_legacy.py` (422 lines), `_legacy_labels.py` (237), `_legacy_methods.py` (397); exported at `core/claim/__init__.py:71-75` | used outside `core/claim` only at `core/legacy_entry.py:97`, `:124`, `:143`; tests: 36 lines in 5 files | none | the three modules and their tests; the "was" column of `core/claim/_techniques.py:16` (the old `Method` word each technique replaces) is kept or dropped by Q1's answer on old input |
| L5 | the `legacy` map of a `fields/2` statement, writer | `assemble/spdx3/_provenance_encoders.py:310-328` (`fields_statement`; `:327`) | 5 of 5 entries of one project run are under `legacy` (the run of final-switch.md) | emptied area by area: 3.3, 4.2, 5.2, 6.2, 7.3 | the branch that fills it, and the writers that would still fill it (U1 to U4) |
| L6 | the `legacy` map, readers | `core/claim/_fields.py:77`, `:81`, `:305`, `:340`; `assemble/spdx3/_provenance_fields_read.py:39`, `:55`; `_fragments_flip.py:69`; `_run_record_write_out.py:94`; `export/_spdx3_credentials/_fields.py:133` (`NOTE_MAPS`) | tests: `"legacy"` on 54 lines in 28 files | none | all; then a statement with `legacy` has "a key its schema lacks" and is unreadable with `[fragment-invalid/provenance]` (flip-rulings.md, "Built", (c)); Q1 |
| L7 | the old evidence words `measured_stat`, `measured_read`, `declared`, `lower_bound`, `not_measured`; `EVIDENCE_KEY`; `evidence_segment`; `Fact.provenance` | `core/evidence.py:43-55`, `:103`, `:237`; `LEVEL_BASIS` at `:139` maps them to a basis | `not_measured`: 55 lines in 13 files; `EVIDENCE_KEY`: 7 lines in 3 files; tests: 86 lines in 20 files | content facts flipped in 2.3b; the entry rank reads `Basis` since PR 2.0 | `_entry_rank`'s old branch (`core/evidence.py:272`), the words, the map |
| L8 | `Role:` as a written key | `assemble/spdx3/_document_files.py:185` (`Role: sbomAuthorSupplied`, a content type from config) | **gone with U2** ([file-headers-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-9/file-headers-as-built.md)); was the one writer of `Role` in `src` (`grep -rn '"Role"'`: this line, the key list at `core/provenance.py:169` and the mapping row) | none (U2) | with U2 |

L1 by group (measured counts; the grouping by path is inferred, the
PR is each step page's):

| Group | Files | Lines | Planned to go with |
| --- | --- | ---: | --- |
| model readers: 13 files of `extract/ai_model/`, `core/ai_metadata.py`, `core/hub_dataset_id.py`, `extract/_extract_utils.py`, `extract/scanner.py`, `enrich/readme.py` (W17) | 18 | 70 | 3.2 (output-neutral), 3.3 |
| project metadata: `extract/_core_metadata.py`, `extract/project/hatchling.py` | 2 | 3 | 4.2 |
| dependencies: `assemble/spdx3/deps.py`, `deps_installed.py` | 2 | 4 | 5.2 |
| remote routes: four files of `extract/remote/`, `assemble/spdx3/provenance_acquisition.py` | 5 | 20 | 6.1, 6.2 |
| licences: `extract/_license.py`, `_license_classify.py`, `_license_detect.py`, `_license_resolve.py`, `_license_text_match.py`, `assemble/spdx3/_deps_license_files.py`, `extract/dataset/licence.py`, `extract/project/_pyproject_license.py`, `_loom_dataset_meta.py` (W19), `extract/copyright_notices.py`, and `_document_files.py:257` (W13) | 11 | 18 | 7.1, 7.3 (`copyright_notices.py`: step 4's claims.md:124 says "steps 7 and 5"; step 7's writers.md does not name the file: `grep`) |
| file headers and the loom library: `_document_files.py:155-203` (U1 is step 7's field, its writer not inventoried there; U2, U3 on no step page), `_loom_caller.py:125`, `:126`, `:190` (U4, on no step page) | 2 | 11 | U1 to U4 below |
| the builders themselves: `core/provenance.py`, `core/legacy_entry.py`, `core/evidence.py` | 3 | 13 | L1, L3, L7 |

The rows sum to the 139 lines of the `grep`; `_document_files.py` is
in two rows, so the files are 42.

## Writers no step plan names

Found by `grep` for each writer's file and line, each field name and
each method word over `wiring-step-*/` and the two measured pages. U2
to U4: no hit. U1 is different: its field is step 7's, "A notice that
was found keeps its entry (`copyright_text`), wired in PR 7.1 as any
writer" (step 7, licences.md:102), and the same step says "The
copyright writers were not inventoried" (step 7, questions.md:378). So
U1 has an owner and no inventory of its writer; it is listed here so
that it is not lost. Each of the four still writes an old-form entry,
so the `legacy` map cannot go before they move.

| Id | Writer (read) | Field | Today | Seen |
| --- | --- | --- | --- | --- |
| U1 | **built** ([file-headers-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-9/file-headers-as-built.md)): was `assemble/spdx3/_document_files.py:155-166` (a file's header tags); step 7's field, PR 7.1, the writer not inventoried there | `copyright_text` | `Source: <path> \| Field: SPDX-FileCopyrightText`, or `Field: bare Copyright line` when the notice is no SPDX tag (`:161-165`) | 1 entry in the run of final-switch.md (with `--extract-file-header`), the SPDX tag form |
| U2 | **built** ([file-headers-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-9/file-headers-as-built.md)): was the same file, `:174-193` | `file_type`, `content_type` | `Field: SPDX-FileType`; `Role: sbomAuthorSupplied` (a `[tool.pitloom]` override); `Method: magika_content_detection \| Tool: magika==<version>` (`:187-190`); `Method: extension_guess` | not run |
| U3 | **built** ([file-headers-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-9/file-headers-as-built.md)): was the same file, `:203` | `file_contributors` | `Field: SPDX-FileContributor` | not run |
| U4 | **built** ([loom-entries-as-built.md](loom-entries-as-built.md)): was `_loom_caller.py:125-147` (the loom library's caller), `:190` | the caller entry; `hyperparameters.<key>` | `Source: <script> \| Method: inspect_caller (tool: pitloom.loom, function: ...)`; `Source: unknown \| Method: inspect_caller (tool: pitloom.loom)` (`:147`); `<caller entry> \| Field: <key>` (`:190`) | not run |

Read: the techniques these need are registered
(`core/claim/_techniques.py:181` `content-type`, `:239`
`file-extension`, `:227` `caller-frame`, `:158` `copyright-lines`).
`_document_files.py` is also W6 (step 2) and W13 (step 7); whether
U2 and U3 were left out of step 4 on purpose is not said on any page.
The entries of U1 to U3 sit on the file's own `software_File`
(`:155-203`, read), which decides their source kind (Q2).

Ruled (owner, 2026-12-09, Q2): step 9 wires U2 to U4 (9.1a, 9.1b); U1
is step 7's (PR 7.1) and step 9 takes it only if 7.1 does not; an entry
read from a file's own header for that file's own element has kind
`artifact-content` (rule 10 of [source.md](../source.md)); a content
type is `matched` (detected), `synthesized` with kind `artifact-name`
(guessed from the extension) or kind `config`, asserter `sbom-author`
(set in config). Not built.

## The version 1 readers

Ruled (2026-12-08, content-facts.md, question 1): "the first version
is neither written nor read". Nothing writes `fields/1` (read:
`_provenance_encoders.py:332-353`, one encoder, `pitloom/2`).

Ruled since (owner, 2026-12-09; [questions.md](questions.md), Q1): no
old form is read after the switch, so V1 to V6 are plain removals in
9.3b, with no line said in their place.

| Id | Reader (read) | Reads | Planned to go with |
| --- | --- | --- | --- |
| V1 | `core/claim/_fields.py:69`, `:102-112` (`FIELDS_SCHEMA_V1`, `fields_statement_version`) | which version a statement is | none; step 8's plan: "keep reading until step 9" (conflicts.md, section 2) |
| V2 | `assemble/spdx3/_provenance_fields_read.py:55`, `:98`, `:115` (the `fields` map of version 1) | an element's entries at a merge | none |
| V3 | `assemble/spdx3/_fragments_flip.py:57-76`, `:77`, `:122` (`newer_fields_statement`, `one_comment_form`) | two forms on one element at a merge; keeps one | none; with it the paragraph of `docs/fragments.md:64` |
| V4 | `assemble/spdx3/_run_record_write_out.py:92-94` | a `fields/1` statement as a `legacy` map | none |
| V5 | `export/_spdx3_credentials/_fields.py:133-134` (`NOTE_MAPS`), `_find.py:127-150` | the notes of `fields/1` and of `legacy`, for the credential scan | none; hazard 7 warns that "a new schema silently stops the splitting of notes there" |
| V6 | `FIELDS_SCHEMA_V1` in tests | 27 lines in 12 files (`FIELDS_SCHEMA_V1\|fields/1`) | with V1 to V5 |

## The old comment line

| Id | What (read) | Where | Planned to go with |
| --- | --- | --- | --- |
| C1 | the prefix `Metadata provenance: ` and its writer | `assemble/spdx3/_provenance_comment.py:29`, `:43-64` | each area's flip moves its entries to the `/2` line; the old prefix: step 9 (step table) |
| C2 | its reader, for both prefixes | `_provenance_comment.py:67-100` (`read_provenance_comment_line`) | step 9 |
| C3 | a fragment's generated value read from the line's `Method` | `assemble/spdx3/_fragments_generated.py:56-75`, `:117-130`; `GENERATED_METHODS`, `core/provenance.py:63` | PR 3.3: "after the change they read the technique" (step 3, pull-requests.md:274-279); the old branch: step 9 |
| C4 | a superseded `not_measured` entry dropped from the line | `assemble/spdx3/_fragments_evidence.py:50`, `:66-103`; `_fragments_model_names.py:98-115` | the claim branch exists since PR 2.0; the old branch: step 9 |
| C5 | the credential scan's copy of the prefix, and its pointers `/comment/<field>/<key>` | `export/_spdx3_credentials/_fields.py:148`; `_find.py:185-198` | step 9; hazard 17 (the pointers "move too") |
| C6 | tests and scripts that name the old prefix | tests: 35 lines in 20 files; `scripts/content_sweep/_cs_constants.py:44` | with C1 |

## Label sets and rules keyed on old words

| Id | What (read) | Where | Planned to go with | Left for step 9 |
| --- | --- | --- | --- | --- |
| K1 | `TRANSPARENT_SOURCES`, the labels `minimal` drops, with its helpers `_source_name` and `_names_transparent` | `assemble/spdx3/_provenance_encoders.py:45`, `:159`, `:171-175` | restated by kind in 4.2 (step 4, pull-requests.md:228-236) and 6.2 (ruled 2026-12-09, step 6, Q7); `_source_name` is named in renames-and-migration.md, "Code that goes away" | the label set, the two helpers and the old-entry rule `_is_high_signal` (`:211`), once no old entry is left; `_claim_is_high_signal` (`:184`) stays |
| K2 | `is_license_concluded`, a licence's slot from "has a source" | `_provenance_encoders.py:229`; `deps_license.py:250` | "replaced by the asserter table" (renames-and-migration.md, "Code that goes away"); no step page names it (`grep`); inferred: 7.2 | whatever 7.2 leaves |
| K3 | `GENERATED_METHODS` | `core/provenance.py:63` | 3.3 (C3): done in PR 3.3 (717), replaced by `GENERATED_TECHNIQUES` (`core/claim/technique_names.py`) | the constant |
| K4 | conflict candidates with `role` and a whole old `source` string | `deps_license.py:281-287`, `deps_installed.py:216-234`, `extract/project/_setuptools_conflicts.py:58`, `_installed_reconcile.py:91-94` | 8.1a to 8.2c | none, if step 8 ends as planned |

## Labels that belong to no one area

The seven of the measured page, with the three model-reader labels
that page lists beside them, read again at 75c83e99:

| Id | Label | Writer (read) | Which page takes it |
| --- | --- | --- | --- |
| N1 | `unknown` (`Source: unknown \| Method: inspect_caller ...`) | **gone** ([loom-entries-as-built.md](loom-entries-as-built.md)) | none; with U4, the last with slice 11 |
| N2 | `Unknown source` | **gone**: a list with no entry names the library caller (`caller_list_entry`) | step 4 |
| N3 | `Version resolved: Project lock file`, `... Build-time environment (importlib.metadata)` | **gone**: the environment one with PR 5.2, the lock one with `resolved-version-source` | step 5 (versions.md:42-44), PR 5.2 |
| N4 | `Phantom dependency bundled in distribution artifact` | **gone**: claims, `bundled_library_entries` | step 5 |
| N5 | `SBOM author`, `AI agent`, the agent-with-vendor label | no code; `skills/sbom-enrich/SKILL.md:83-87`, `references/provenance-roles.md`, `references/examples.md` (18 lines with `Role: ` in 4 skill files) | step 9 (conflicts.md of step 8, "Not in step 8"); Q3 |
| N6 | `Source: AI model metadata` | `assemble/spdx3/_document_model.py:416` (the default label of `add_model_license`) | **gone** (ruled 2026-12-24, N6 to N8: no source entry when none is recorded) |
| N7 | `Source: model file / Hugging Face Hub` | `assemble/spdx3/ai.py:407` | **gone**, as N6 |
| N8 | `Source: Dataset metadata` | `assemble/spdx3/dataset.py:145` | **gone**, as N6 |

## Schema markers

Read: every `SCHEMA_BASE + "..."` in `src/pitloom` (`grep -rn
SCHEMA_BASE`). The host is `https://bact.github.io/pitloom/provenance/`
(`core/claim/_vocab.py:396`); no `pitloom.dev` is left in `src`,
`docs/`, `skills/` or `scripts/` (measured: 0 lines). From 2026-12-24
to 2026-12-29 the credential check named the old host, to read 0.25.2
statements (O-8, [removal.md](removal.md#nothing-reads-0252)).

| Id | Marker | Where | Planned change |
| --- | --- | --- | --- |
| M1 | `fields/1` | `core/claim/_fields.py:78` (read only) | V1 |
| M2 | `fields/2`, `run/1` | `_fields.py:80`; `core/claim/_vocab.py:406` | kept; frozen at the release (Q5) |
| M3 | `conflict/1` written, `conflict/2` defined | `assemble/spdx3/provenance.py:69`; `_vocab.py:401` | step 8 (8.2) |
| M4 | `enrichment/1`, `unification/2` (`unification/1` until #703: written no more, a merge still reads it), `artifact-metadata/3` (`/2` until 8.3b) | `ENRICHMENT_SCHEMA_URL`, `UNIFICATION_SCHEMA_URL`, `ARTIFACT_METADATA_SCHEMA_URL` in `provenance.py` | step 8 (8.3a to 8.3c) |
| M5 | the encoder id `pitloom/2`, the only one known | `core/provenance.py:33-36`; `_provenance_encoders.py:337`; `messages/_config_place.py:253` | none; `pitloom/1` is refused (O-10) |
| M6 | the term namespace `https://pitloom.dev/provenance/terms/` and three placeholder prefixes under it | `mappings/pitloom-provenance.sssom.tsv:2`, `:20-23` (this folder; 130 lines) | step 9 (M-2, ruled 2026-12-08) |
| M7 | schema files | none in the repository: `grep -rlE 'json-schema.org\|"\$schema"'` over `docs`, `src/pitloom`, `scripts` and this folder gives nothing | step 9 (step table); Q4 |
| M8 | the constants a restart at version 1 would change (D17, Q16; read again on `main` at c25f7dd1) | `core/claim/_fields.py:78`, `:80` (`FIELDS_SCHEMA_V1`, `FIELDS_SCHEMA_V2`); `core/claim/_vocab.py:401`, `:406` (`CONFLICT_SCHEMA` `conflict/2`, `RUN_SCHEMA` `run/1`); `ARTIFACT_METADATA_SCHEMA_URL` in `assemble/spdx3/provenance.py` (`artifact-metadata/3`); `assemble/spdx3/provenance.py:66`, `:69`, `:72` (`unification/2`, `/1` before #703; `conflict/1`; `enrichment/1`); the comment prefix `Metadata provenance/2: ` at `assemble/spdx3/_provenance_comment.py:41` and `export/_spdx3_credentials/_fields.py:153`, two copies of one literal: a drift point; likewise `Source outcome/1: ` (#705) at `_provenance_comment.py:43` and `_fields.py:157` | 9.4c (ruled: Q16, A) |

## Ruled changes with no step

Ruled, and on no step page (`grep` over `wiring-step-*/` for each old
and new name). X1 to X3 are in the library API, the configuration or
the CLI, not in the SBOM's provenance; X4 to X6 are in the SBOM.

| Id | What | Where (read) | Ruling | Measured |
| --- | --- | --- | --- | --- |
| X1 | `DatasetReference.role` becomes `relationship_type` | `core/dataset_metadata.py:137-160` (its docstring: "a provisional name, revised with the provenance taxonomy") | 2026-11-23, "the three words stand" (renames-and-migration.md:41-47) | `\.role\b` on 7 lines of `src` (other classes' `role` among them: not told apart) |
| X2 | the fragment config key `role` becomes `describes`; stdout `ROLE=` becomes `DESCRIBES=` | `core/_config_parse_fragment.py:68`, `core/_config_keys.py:107`, `cli/commands/fragment.py:191-197` | the same | `ROLE=` in `docs/cli.md`, `docs/fragments.md`, `skills/sbom-enrich/references/examples.md` |
| X3 | `--content-type-method` and the key `content-type-method` become `--content-type-detector`, `content-type-detector` | `cli/parser.py:277`; the name on lines of 26 files of `src` (either spelling) and 5 files of `docs/` and `skills/` | the same | a flag: `scripts/manual_cli_checks/_matrix_plan.py` and each `SKILL.md` that names it follow |
| X4 | the id of every record but the conflict record becomes `Annotation-<kind>-<n>`, one counter per kind, the word being the record's `kind`: `fields`, `run`, `enrichment`, `artifact-metadata`; `unification` has the form already | `generate_spdx_id("Annotation", ...)` at `assemble/spdx3/provenance.py:228` (`fields`), `_provenance_artifact_metadata.py:231`, `_document_model.py:286`, `:408` and `ai.py:399` (enrichment), `_loom_dataset.py:214` (the loom library; which record not read); the run record's `RunRecord-<n>` (`_run_record.py:66`) and, after a merge, `RunRecord-<16 hex>` (`_run_record_merge.py:18`); `Annotation-unification` at `fragments.py:310` | owner, 2026-12-09, [step 8, questions.md](../wiring-step-8/questions.md), Q4: conflict records move in step 8 (8.2), all other kinds together in one step 9 PR | 9 call sites with `"Annotation"` found by `grep -A1` (a call that names the prefix further down is missed); 3 of them are conflict records (`deps.py:483`, `_document_conflicts.py:54`, `deps_license.py:299`): step 8's. Ruled 2026-12-09, Q14: `Annotation-artifact-metadata-<n>`; a moved run record `Annotation-run-<16 hex>`, a fresh run `Annotation-run-1`; the loom library's Annotation by its record's kind (which record: the builder reads and reports first) |
| X5 | the hash comments that are not provenance: the Merkle root comment of a loom dataset directory (`_loom_dataset_keys.py:72-79`, read), that of the main package and the Git LFS pointer comment of `export/spdx3_json.py` (named on content-facts.md, "Also found"; not located here) | as named | "no statement kinds: step 9 and the areas" (step 8, conflicts.md:336-338, a plan's sentence, not a ruling); "no family for the hash comment texts" (content-facts.md) | 3, as counted on content-facts.md; not counted again. Ruled 2026-12-09, Q15: A, they stay free text for the release |
| X6 | the class of every reason written: `reason_class` (JSON), `Reason-Class` (one line), written wherever a reason is, in claims and in source outcomes | `core/claim/_reasons.py` (`REASON_TO_CLASS`, `reason_class`: the table exists and is never recorded); every writer of a reason; the claim and outcome printers and readers of `core/claim/_string.py` | owner, 2026-12-09, Q12 (C); the names (Q17) and three classes (Q18) ruled 2026-12-09, not built | not counted: `grep` finds the function `reason_class` in `_reasons.py` and `__init__.py` only, no printer or reader writes the key; PR 9.2d is this plan's |

## Old terms in messages, docs and skills

| Id | Where (measured or read) | Old term | Planned to go with |
| --- | --- | --- | --- |
| T1 | `messages/_file_unreadable.py:102`, `:305-306` | "Evidence: not_measured \| Reason: ..." in two `did` texts | **gone**: both texts say `Basis: not-measured` |
| T2 | `messages/_loom_sdk.py:38`, `:57-58` | "Source 'unknown'; Method: inspect_caller" | **done** with U4 and N1 ([loom-entries-as-built.md](loom-entries-as-built.md)) |
| T3 | `messages/_license_expression.py:139` | "Method: licenseid_resolution, Resolution-1" | step 7 (7.3; licences.md, "Docs and skills") |
| T4 | `core/evidence.py:76`; `download-timeout` on 19 lines in 15 files of `src`, 17 lines in 10 pages of `docs/`, 19 lines in 9 files of `skills/` | the reason `download-timeout`, "to be retired" (ruled 2026-12-09, O-17) | step 6 (failures-and-limits.md:29); whether the message code of the same spelling stays is not said there |
| T5 | `docs/`: `metadata-provenance.md:34`, `:66-72`, `:102`, `:406`, `:438-443`; `cli.md:241`; `ai-model-scan-limits.md:53`; `python-api-tracking.md:174`; `fragments.md:64`; `ai-model-formats-fields.md:282`; `metadata-provenance-licences.md:56-75`; `agent-skills.md:187-188`; `licence-decision-rules.md:136` and `pypi-urls.md:227` (`Normalized-From`; 8 lines in 4 pages in all) | old strings, `legacy`, `fields/1`, `"role"`, `Role: inferred`, `Normalized-From` | each area's output PR (`Normalized-From`: 7.2 and 7.3 by step 7's licences.md, "Docs and skills"; `pypi-urls.md:227` is the PyPI route's, step 6); the two paragraphs on `legacy` and on two forms in a merge, and `agent-skills.md`: step 9 |
| T6 | `skills/`: `sbom-enrich/SKILL.md:83-87`, `:146-168`; `references/provenance-roles.md`; `references/examples.md`; `references/model-stub-diagnosis.md:19`; `references/pypi-url-base.md:19`; `sbom-generate/SKILL.md:310`; `references/pypi-url.md:109-112`; `references/known-limitations-ai-models.md:25`; `references/known-limitations-licences.md:110-137` (`Normalized-From`, `Deprecated-License-Id`); `sbom-validate/SKILL.md:240` | `Role:` lines, `\| Field: ...`, `legacy`, both comment prefixes, the two licence keys | areas for the quoted entries (the licence keys: 7.3); N5 and the two prefixes: step 9 |
| T7 | `scripts/extract_wheel_sbom.py:120-121`; `scripts/content_sweep/_cs_constants.py:41-44`, `_cs_facts.py:153-154`; `scripts/licence_sweep/_sweep_sbom.py:112-115` | readers of `legacy` and of `fields/1` | step 9; the sweeps keep an old-form reader for the base side of a sweep against `v0.25.2` ([release-gates.md](release-gates.md#sweeps)) |
| T8 | tests: `"Source: ` on 708 lines in 179 files; `parse_provenance_value` in 19; `not_measured` in 20; the drift guards of hazard 8 (`tests/test_provenance_method_rows.py`, `test_provenance_key_sets.py`, `test_provenance_hostile_*.py`, `tests/provenance_helpers.py`) | whole old strings | each area's PR; what compares an old string after step 8 fails or is dead: step 9 lists it with the report script |

## Found by the cross-PR sweep (2026-12-09)

Items found by a sweep of `main` at c25f7dd1 after #705, #708 and #710.
Each is this plan's, not ruled. Line numbers are as read that day.

| Id | Item | Where | Status and proof |
| --- | --- | --- | --- |
| S1 | a third id form: `<root>#VerifiedUsing-<16 hex>` for a `fields` Annotation added when a merge writes a fragment's fields out | `assemble/spdx3/_run_record_write_out.py:49` (`_WRITTEN_OUT`), `:146-148` (`_new_annotation`: the digest is the first 16 hex of the SHA-256 of the element's id) | read. Step 8 Q4 rules `Annotation-fields-<n>`; Q14 c names only the moved run record as a content-derived exception. 9.4b (X4) must cover this site, or the owner rules a second exception. **Open for the owner**; no pick is made here |
| S2 | the JSON keys `"field"` and `"legacy"` are hand-copied at five sites, and `unification/2`'s `fragment` and `applies_to` are not held by the key-name test | `core/claim/_fields.py:85-86`; `assemble/spdx3/_provenance_fields_read.py:39-40`; `_provenance_encoders.py:349`, `:351`; `_fragments_flip.py:70-71`; `_run_record_write_out.py:95`, `:96`, `:103`; `provenance.py:144` (`fragment`), `:166` (`field`); `tests/core/claim/test_key_names.py` lists `field` and `legacy` as plain words, not as the constants' values | read. One constant each, the test extended to read them; goes with the key work of step 9 |
| S3 | two stale comments in `core/claim`, for the builder of the next code PR there | `_vocab.py:23-24` ("No output is in the claim form yet": content facts and model-file source outcomes are, #694, #705); `_fields.py:263-266` ("the `fields` map", `fields[<n>].<place>`: the map is `field` and the code writes `field[<n>]`, `:305`) | read |
| S4 | to verify by running (inferred, **not run**): a merged `format = "comment"` document whose only provenance is `Source outcome/1:` lines may get an Annotation added | `_run_record_write_out.py:107-112` (`_comment_entries` counts a line only if `read_provenance_comment_line` returns one, which is read for `Metadata provenance` lines) | inferred from the code; a run with a fragment holding such a document settles it |
| S5 | the file-size baseline can tighten | `tests/fixtures/file-size/baseline.txt`: `src/pitloom/assemble/spdx3/deps_license.py` 556 listed, 542 lines now; `tests/assemble/test_fragments_generated.py` 587 listed, 531 now (`wc -l`) | measured |
| S6 | CHANGELOG: whether the `wheel-name-conflict` `INFO:` and the 255-character wheel-name warning of #705 need a bullet of their own | `CHANGELOG.md` | open: the owner or the release notes of step 9 decide |
| S7 | a `\|` in a claim's `Source` label is written as `/` too: `src/a\|b.py` reads `src/a/b.py`, a file name that may exist (a PDM `tool.pdm.version.path` reaches it; a module path, a `file:` directive) | `core/claim/_string.py:262` (the label passes `sanitize_provenance_text` as every value does) | measured (`claim_string` of a `src/a\|b.py` source prints `Source: src/a/b.py`); found by the review of #707; covered by D13's lossless change ([deferred.md](deferred.md)), which must name the label as well as the value |
| S8 | a `\|` in a key a model file holds is written as `/` in the claim's `Location`, so a JSON Pointer names another address: a Keras `config.json` key `a\|b` reads `config.json#/config/a/b`, the nested key `{"a": {"b": ...}}` (`json_pointer` escapes `~` and `/` rightly; the sanitiser runs after it) | `extract/ai_model/_content_claims.py` (`json_pointer`, `pointer_location`); `core/claim/_string.py` (the sanitiser) | measured, `tests/extract/ai_model/test_model_reader_claims_hostile.py` (pinned as this known defect); found by the review of #717; cured by Q13's lossless pipe (D13), which must name a location as well as a value and a label |

## Not an item

Read and left out, with the reason:

- `core/placeholder_words.py` (`_LEGACY_UNKNOWN = "UNKNOWN"`, until
  2026-12-09 `core/document.py`'s `_LEGACY_PLACEHOLDER`): a
  placeholder of package metadata, not of provenance.
- `over-cap` as a message code (75 lines in 38 files of `src`): the
  code stays, with a variant per setting (O-9, O-12); only the reason
  `over-cap` went, in PR 2.3b.
- The six catalogue lines with `since="0.26.0"` (measured:
  `grep -rhoE 'since="[0-9.]+"'`): new lines, not old forms; see
  [release-gates.md](release-gates.md#version-and-changelog).
