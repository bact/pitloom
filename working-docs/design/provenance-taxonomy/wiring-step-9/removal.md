---
Created: 2026-12-24
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: the removal of the old form, item by item

See also: [pull-requests.md](pull-requests.md) (rows 9.3a, 9.3b, 9.4c),
[inventory.md](inventory.md) (the items, by id),
[release-gates.md](release-gates.md) (the gates),
[steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md) (slice 14),
[legacy-remainder-report.md](../../../implementation/legacy-remainder-report.md)
(the count).

Slice 14 of what remains: the old provenance string, its writers, readers
and markers go. Read on `main` at 003ba2a9c (2026-12-24), before the licence
branches of step 7 and the licence conflict records of step 8 were merged.
Paths are under `src/pitloom`; `A3` is `assemble/spdx3`. The counts of tests
and docs are by `grep`, an upper bound.

## Ruled already

- Step 9 Q1 (owner, 2026-12-09): no code reads any old form, the old
  one-line comment included. Old input is kept as text; nothing is said.
- Step 9 Q16 (owner, 2026-12-09): every marker and comment line restarts at
  1 in one mechanical pull request. After the readers are gone: this plan's
  order.
- The one exception (O-8 as changed 2026-12-24): the credential check reads
  statements under the old marker host.
- A library caller's free text (owner, 2026-12-25; question 1 of this page):
  refused with a coded error that names the claim form, once `legacy` goes.
  No shim, no alias. No exception: refused for a licence too. A caller's own
  words go in the `Note` of a typed entry. Built by 14.1c (below).
- The setting `schema = "pitloom/2"` (owner, 2026-12-25; question 2 of this
  page): it becomes `pitloom/1` when the markers go to 1, in 14.6, not before.

## Writers still live

They must be gone, or typed, before the `legacy` map can go.
A data set's fields but its licence are claims since the pull request
`dataset-field-claims`; the literal for a main package's `name` with no
`[project]` table went with it (nothing reached it). The note
`Version resolved: Project lock file` (N3) went with `resolved-version-source`:
a declared package's version names the library caller. A package only such a lock
lists still has no `version` entry.

| Writer | Where | Whose |
| --- | --- | --- |
| licences, every route | `core/legacy_licence_entry.py`, `extract/_license*.py`, `_core_metadata_license.py`, `extract/project/*`, `huggingface_fetch.py`, `_content_claims.py` (`record_licence_claim`), `with_rule` in `A3/_conflict_written.py`, `A3/_document_files.py`, `deps_pypi.py`, `enrich/readme.py`, the default labels in `ai.py`, `_document_model.py`, `dataset.py` | step 7, 7.3a to 7.3d |
| `conflict/1` of a dependency's version | `_as_conflict_1` in `A3/_dep_version_record.py`: two locks, a caller's string, a record that breaks a rule. A declared list that two files state (`setup.cfg` and `setup.py` against a lock) is typed (14.1b, built), so a library caller reaches it, and a project file only through a record that breaks a rule (question 3) | 14.1c for a string; question 3 for the rest |
| the other untyped fallbacks of `core/field_conflict.py` (`UntypedConflict`) | a candidate with no typed entry, or a typed record that breaks a rule | 14.1c for the first; question 3 for the second; checked at the start of 14.2 |
| the main package's copyright text; the loom data set's licence; `hf.license_name` and `hf.license_raw` of the Hub's `extra_data` | `extract/copyright_notices.py`, `_loom_claims.py`, `_loom_dataset_meta.py`, `extract/remote/_hub_claims.py` | step 7, 7.3b |
| the rest of the Hub's `extra_data` entry | `extract/remote/_hub_part_claims.py`: kept for `hf.url`, whose run-record default is ruled and not built | 14.1b, after 7.3b and 9.5b |
| a model's name cut from an entry that is no claim | `cut_name_entry` in `core/model_name_entry.py` | 14.1c: only a caller's string reaches it |
| a library caller's own string | anything that is no typed claim falls into `legacy` (`A3/_provenance_encoders.py`, `fields_statement`) | 14.1c |

## What goes

- **Writers**: the old-form half of `core/legacy_entry.py` (named in 85
  files of `src`; `claim_entry`, `claims_entry`, `record_claim` and
  `stand_in_mark` stay, under the new name of 14.3),
  `core/legacy_licence_entry.py` (7.3b, which removes it, goes first), `core/claim/_legacy*.py`, the builders in
  `core/provenance.py`, the old words of `core/evidence.py`, the `legacy`
  branch, the old comment line, `UntypedConflict`, `ConflictCandidate`,
  `legacy_role`. `sanitize_provenance_text` and `unescape_provenance_value`
  stay: the claim string uses both.
- **Uses of what goes that are neither writer nor reader**: `Fact` of
  `_loom_dataset_keys.py` holds the old evidence words on a route already
  typed (it no longer prints them: `Fact.provenance` went with 14.1);
  `licences_recorded` of `extract/_license_root_values.py` and `_sides_of` of
  `_license_root_statements.py` read licences from the candidates of the
  `conflict/1` printer. Each is retyped before 14.2: the two of a licence
  after 7.3, which edits those files.
- **Readers of a merge**: the `fields/1` branch of `core/claim/_fields.py`,
  `A3/_fragments_flip.py`, `_fragments_flip_project.py`, and the old
  branches of `_provenance_fields_read`, `_provenance_comment`,
  `_fragments_concluded`, `_fragments_evidence`, `_fragments_generated`,
  `_fragments_model_names`, `_run_record_write_out`, with their callers
  `_fragments_annotations`, `_fragments_props`, `_fragments_relationships`; then
  `parse_provenance_value` leaves `core/provenance.py` for the credential
  check, its last user (below).
- **Uses of that parser that decide output or a message**; each needs a
  typed replacement first:

| Use | Decides | Whose |
| --- | --- | --- |
| `is_license_concluded` | declared or concluded | 7.3b |
| `_entry_rank` in `core/evidence.py` | whether a new fact replaces the one held | built (14.1): by the claim's `Basis`; a string that is no claim ranks as `declared`, unread |
| `_is_high_signal` | what `detail = "minimal"` keeps | after 7.3b: until then a licence, the copyright text and the Hub's `extra_data` still take the string path |
| `A3/_license_elements.py` `_is_noted` | whether a licence note is repeated | 7.3 |
| `extract/_license_family.py` | the `Narrowed-From` tag | 7.3 |
| `extract/_license.py` `stating_file` | the file a message names | 7.3 |
| `extract/lock/cascade.py` | the name of the lock passed over, from a caller's string only | built (14.1) for a claim; the string path goes with 14.1c |
| `extract/project/_optional_dependencies.py` | a claim from a caller's string | built (14.1): the entry's own claims; no caller reaches it |

## What stays, to read 0.25.2

- The credential check's reader of the old host: `EARLIER_SCHEMA_PREFIX`,
  its key in `NOTE_MAPS`, `_statements.py`; and its reading of the
  unnumbered line `Metadata provenance: ` (gate RG-C4). That reading
  (`export/_spdx3_credentials/_find.py`) calls `parse_provenance_value` and
  `provenance_notes`: both, with the key set they read by, move into the
  check's package in 14.4, and are not deleted.
- The old-form corpus and the old-form readers of the sweep scripts.

So the count does not end at 0. Left on purpose: `NOTE_MAPS` (V5), the
prefix (C1), the parser (L2) and the key `Role` in its key set (L8), in
`export/_spdx3_credentials/` only. Gate
RG-C1 allows an item that has a line saying why: its test asserts 0 outside
that package. What the count cannot see is in the
[report's limits](../../../implementation/legacy-remainder-report.md#limits).

For a merge, nothing. Three effects on a merged 0.25.2 file, for the
CHANGELOG: a superseded `not_measured` entry stays in the comment; an old
licence conclusion entry is no longer removed when another conclusion wins;
one element can hold both comment forms.

## Markers

`fields/2`, `conflict/2`, `enrichment/2`, `unification/2`,
`artifact-metadata/3` and `Metadata provenance/2: ` go to 1. `run/1` and
`Source outcome/1: ` are there already.

- Not only constants: the names `FIELDS_SCHEMA_V1` and `_V2`,
  `V2_STATEMENT_KEYS`, `parse_fields_statement_v2`, `PitloomV2Encoder`; the
  names and `$id` of the generated schemas; two message texts; about 18
  pages of `docs/`; references of the three skills; about 100 test files.
- `fields/1` and `conflict/1` under the present host mean the old shape
  today. Their reader and writer must be gone first.
- The corpus of `step-2a` and `step-2` (never released) would then be read
  as the new form and may give `[fragment-invalid/provenance]`: its expected
  results change. The files of 0.25.2 are safe, under another host.
- `scripts/name_ledger/names.py` raises `ValueError` when the statement of
  `conflict/1` is gone; `scripts/legacy_remainder` counts `fields/1` and
  `conflict/1` as old. Both change in the pull request that causes it.

## Tests, docs and skills

- About 65 test files use the old names, about 290 hold `"Source: ` (a claim string
  too);
  `tests/fixtures/aimodels/provenance-golden.json` holds the old form too.
  Guards to rewrite: `test_provenance_builders_lint`,
  `test_provenance_method_rows`, `test_schema_markers`,
  `test_legacy_remainder`, `test_old_form_corpus_merge`.
- `docs/`: `metadata-provenance.md` and its sub-pages, `fragments.md`,
  `configuration-subtables.md`, `url-credentials.md` (reworded, not
  removed), `python-api-tracking.md`, `ai-model-scan-limits.md`.
- `skills/`: `known-limitations-licences.md`, `examples.md`,
  `model-stub-diagnosis.md`, `sbom-validate/SKILL.md`.

## The pull requests

| PR | What | Output | Needs |
| --- | --- | --- | --- |
| 14.0 | the count sees the hand-written strings and the `conflict/1` names; unused functions go | none | nothing |
| 14.1 | each use of the parser that decides something gets a typed replacement (the table above). Built: `_entry_rank`, the lock cascade, the optional dependencies. Left: `_is_high_signal`, and the rows of 7.3 | none | 7.3b for what is left |
| 14.1b | the writers no plan named get a claim, or go. Built: a version in a list of two files, a caller's declared or locked dependencies with no provenance (`caller`, `originator`), the two replaced `dependencies` entries. Left: the `hf.url` entry, blocked by 7.3b (the licence parts of `_hub_part_claims.py`) and 9.5b (`_run_record*.py`, where its default goes) | those records | as said |
| 14.1c | a caller's free text is refused ([its entries](#where-a-caller-can-give-provenance)) | a coded error where a caller gives a string | 7.3b |
| 14.2 | the writer sinks: the `legacy` branch, the old comment line, the builder and model of `conflict/1` | none: byte-identical | slices 10 and 11, 7.3, 14.1b, 14.1c, question 3 |
| 14.3 | the entry module renamed (85 files of `src`, 141 with tests and scripts), alone | none | 14.2 |
| 14.4 | the merge readers; the string parser moves into the credential check | for old input only | 14.3 |
| 14.5 | the old printers, the mapping tables (with `technique_for_was`, and `legacy_counts`, which only a test uses) and the evidence words, with their tests | none | 14.4: the merge readers use the tables and the words |
| 14.6 | the markers | the markers | 14.5; slices 12b and 13, so that each form changes once |

14.1 to 14.3 and 14.5 are row 9.3a, 14.4 is 9.3b, 14.6 is 9.4c. Slice 13 (the ids)
goes before 14.6 only. The gates are RG-E1 to RG-E3: 14.2 starts when the
count shows no writer left outside the files that step 9 owns.

## Where a caller can give provenance

For 14.1c, on top of 7.3b: every public way in, each to be checked.

| Entry | What carries the text |
| --- | --- |
| `pitloom.assemble.generate_project_sbom`, with `project_metadata` and `pitloom_config` both given (else the metadata is not used, with a `WARNING:`) | `ProjectMetadata.provenance`; the sources in `field_conflicts` |
| `pitloom.assemble.spdx3.build`; `build`, `build_deployed`, `build_model` and `build_enrichment_fragment` of `A3/document.py` | the project; `AiModelMetadata.provenance`, its base-model entries; `DatasetMetadata.provenance` |
| `pitloom.extract.apply_locked_dependencies` | `provenance["locked_dependencies"]` |
| `pitloom.enrich`: `run_enrichers`, `run_enrichers_for_models`, `run_model_enrichers` | the model's provenance |
| `add_hub_dataset_metadata` of `extract/remote/huggingface_dataset.py` | the data set's provenance |
| the assembler parts with a public name: `emit_provenance`, `build_provenance_annotation`, `build_provenance_comment`, `filter_high_signal`, `build_conflict_annotation` (`A3/provenance.py`); `add_dependencies` (`deps.py`); `add_ai_models` (`ai.py`) | a map or a string, as an argument |
| `add_datasets_for_model`, `written_provenance` (`A3/dataset.py`) | `DatasetMetadata.provenance` |
| `ReadmeEnricher.enrich`, and any `Enricher.enrich` | the model's provenance: the base-model entries it joins to |
| `fill_from_poetry` (`extract/project/pyproject.py`), `merge_project_metadata` (`core/project.py`) | `ProjectMetadata.provenance`, carried into the merged metadata |
| `merge_dataset_into`, `merge_dataset_references` (`core/dataset_merge.py`) | `DatasetMetadata.provenance`, carried into the merged metadata; a licence's gets `Narrowed-From` |
| licences: `DatasetLicence.provenance`, `apply_dataset_licence` (`extract/dataset/licence.py`); `add_model_license` (`ai.py`), `add_dataset_license` (`dataset.py`) | the `license` entry |
| licences: `add_license_relationships`, `build_license_elements`, `build_file_declared_license` (`A3/deps_license.py`); `get_or_create_license_element` (`A3/_license_elements.py`) | the argument `license_provenance` |

`set_dataset_fields` (`A3/dataset.py`) reads no provenance.

`generate_git_sbom` and `generate_git_project_sbom` take a `project_metadata`
only to say that it has no effect. The functions of `pitloom.loom` have no
provenance parameter (signatures read, not tried).

- The error is `claim-invalid/entry` with rule `no-claim`, as for an entry
  with no claim today. Its line does not name the claim form yet.
- A string from Pitloom's own reader must not be refused. The ones left are
  the licences and the copyright text (7.3b), a `LegacyEntry` of `setup.cfg`
  (`keywords`, `readme`, `requires_python`), and `extra_data` of the Hub
  until 9.5b.
- Today `apply_locked_dependencies` raises an `InternalError` when the entry
  names no lock file of the cascade, and so does `generate_project_sbom` for
  a hand-made `ClaimText` that cannot be read. Both are a caller's input, so
  both should be the coded error.
- What puts a caller's words in a `Note` today has no use after it:
  `core/base_model_caller.py`, the byte size in `A3/dataset.py`; and the line
  of `docs/python-api-tracking.md` that says so.

## Questions for the owner

Questions 1 and 2 are ruled ([above](#ruled-already)). Open:

3. A conflict whose *typed* record breaks our own rule. Today it is written
   as `conflict/1` with a `DEBUG:` line at most, and 14.2 removes that form.

   What reaches it (tried through `generate_project_sbom`): mostly a library
   caller. (a) A `dependencies` or `locked_dependencies` entry of two claims.
   (b) An entry whose claim breaks a rule (`basis-tool-only`) and whose side
   is passed over: only the side that stands is refused. (c) A claim given as
   its string (`claim_text`), not as an entry. (d) A `ConflictRecord` in
   `field_conflicts` that breaks a rule. One project file
   does, by hand: (e) `dependencies = ["idna===1*\u202e", "idna===1*\\u202e"]`
   in `pyproject.toml` beside a `pylock.toml` with idna 3.7. The two ranges are
   of one source and are written alike once sanitised, so the record breaks
   `candidate-repeated`. The sample projects and some 1,100 random ones do not.

   - A: `InternalError`. A fault of ours is seen at once; but a caller's
     input, a project file (e), or a fault in a record nobody asked for, costs
     the whole SBOM.
   - B: the record is left out, with a coded `WARNING:`, as
     `license-record-invalid` does for a licence. The kept value and its
     claim stay; the reader of the log knows a rival value is not recorded.
   - C: B, and a passed-over claim that breaks a rule is refused
     (`claim-invalid/entry`), as the one that stands is.

   Pick: C. A caller's bad claim is refused whichever side wins, one rule for
   licences and the rest, and no SBOM is lost to a fault in a side record.
   With it, two candidates of one source that are written alike become one,
   so (e) has its record. It should be built with 14.1c, or before 14.2.

Taken and not confirmed, and 14 rests on both: questions 8 (a backslash in a
field name is escaped on the comment line) and 9 (`loom fragment validate`
says nothing of an old statement) of
[steps-8-and-9-remaining/questions.md](../steps-8-and-9-remaining/questions.md).
