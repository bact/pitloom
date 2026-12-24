---
Created: 2026-12-24
Last-Modified: 2026-12-24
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

## Writers still live

They must be gone, or typed, before the `legacy` map can go.

| Writer | Where | Whose |
| --- | --- | --- |
| licences, every route | `core/legacy_licence_entry.py`, `extract/_license*.py`, `_core_metadata_license.py`, `extract/project/*`, `huggingface_fetch.py`, `_content_claims.py` (`record_licence_claim`), `with_rule` in `A3/_conflict_written.py`, `A3/_document_files.py`, `deps_pypi.py`, `enrich/readme.py`, the default labels in `ai.py`, `_document_model.py`, `dataset.py` | step 7, 7.3a to 7.3d |
| `conflict/1` of a licence | `A3/_license_conclusion.py`, `_document_conflicts.py`; a full-text licence in `core/field_conflict.py` | step 8, slice 10 |
| `conflict/1` of a dependency's version | `_as_conflict_1` in `A3/_dep_version_record.py`: a declared list that two files state (`setup.cfg` and `setup.py` against a lock), two locks, a caller's string, a record that breaks a rule; an ordinary project reaches it | no plan names it: typed in 14.1b, before 14.2 |
| the other untyped fallbacks of `core/field_conflict.py` (`UntypedConflict`) | a candidate with no typed entry, or a typed record that breaks a rule | after slice 10 and question 1: checked at the start of 14.2 |
| the note `Version resolved: Project lock file` (item N3) | `_LOCK_NOTE` in `A3/_dep_version_record.py`, for a lock whose entry holds no claim | slice 11. It has no key, so the count cannot see it |
| `Source: lock file \| Method: resolved_lockfile` | `_DEFAULT_LOCKED_PROVENANCE` in `A3/deps_installed.py`: a caller's locked dependencies with no provenance | no plan names it: typed in 14.1b |
| the main package's copyright text; the loom data set's licence; `hf.license_name` and `hf.license_raw` of the Hub's `extra_data` | `extract/copyright_notices.py`, `_loom_claims.py`, `_loom_dataset_meta.py`, `extract/remote/_hub_claims.py` | step 7, 7.3b |
| the rest of the Hub's `extra_data` entry | `extract/remote/_hub_part_claims.py`: kept for `hf.url`, whose run-record default is ruled and not built | no plan names it: 14.1b |
| a data set's fields but its licence | `extract/dataset/croissant.py` (11 sites), `card.py`, `enrich/_readme_datasets.py` | no plan named them; now a pull request of its own, before 14.2 |
| the main package's `name` with no `[project]` table | `extract/project/pyproject.py` (a literal) | none is written: the fallback runs only for an empty name. Deleted in the same pull request |
| `dependencies`, replaced before it is written | `extract/project/poetry.py`, `_pyproject_fields.py`, by `field_origin.field_provenance` | no output; they call a printer 14.5 deletes: 14.1b |
| a model's name cut from an entry that is no claim | `cut_name_entry` in `core/model_name_entry.py` | question 1: only a caller's string reaches it |
| a library caller's own string | anything that is no typed claim falls into `legacy` (`A3/_provenance_encoders.py`, `fields_statement`) | open: question 1 below |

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
  typed; `_keeps_one_of` and `_recorded` of `extract/_license_root.py`
  compare licences by the candidates of the `conflict/1` printer. Each is
  retyped first (14.1).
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
| `_entry_rank` in `core/evidence.py` | whether a new fact replaces the one held | 14.1 |
| `_is_high_signal` | what `detail = "minimal"` keeps | 14.1 |
| `A3/_license_elements.py` `_is_noted` | whether a licence note is repeated | 7.3 |
| `extract/_license_family.py` | the `Narrowed-From` tag | 7.3 |
| `extract/_license.py` `stating_file` | the file a message names | 7.3 |
| `extract/lock/cascade.py` | the name of the lock passed over, from a caller's string only | 14.1, after question 1 |
| `extract/project/_optional_dependencies.py` | a claim from a caller's string | 14.1, after question 1 |

## What stays, to read 0.25.2

- The credential check's reader of the old host: `EARLIER_SCHEMA_PREFIX`,
  its key in `NOTE_MAPS`, `_statements.py`; and its reading of the
  unnumbered line `Metadata provenance: ` (gate RG-C4). That reading
  (`export/_spdx3_credentials/_find.py`) calls `parse_provenance_value` and
  `provenance_notes`: both, with the key set they read by, move into the
  check's package in 14.4, and are not deleted.
- `lock_seed_text` in `core/lock_origin.py`: it looks like the old form and
  seeds the document id. Only 9.4a (slice 13) changes it.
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
| 14.1 | each use of the parser that decides something gets a typed replacement (the table above) | none | 7.3; question 1 for two of them |
| 14.1b | the writers no plan named get a claim, or go: the version conflict with no typed candidate, the default entry of a caller's locked dependencies, the `hf.url` entry, the two replaced `dependencies` entries | those records | question 1 for a caller's string |
| 14.2 | the writer sinks: the `legacy` branch, the old comment line, the builder and model of `conflict/1` | none: byte-identical | slices 10 and 11, 7.3, 14.1b, the data set pull request, question 1 |
| 14.3 | the entry module renamed (85 files of `src`, 141 with tests and scripts), alone | none | 14.2 |
| 14.4 | the merge readers; the string parser moves into the credential check | for old input only | 14.3 |
| 14.5 | the old printers, the mapping tables (with `technique_for_was`, and `legacy_counts`, which only a test uses) and the evidence words, with their tests | none | 14.4: the merge readers use the tables and the words |
| 14.6 | the markers | the markers | 14.5; slices 12b and 13, so that each form changes once |

14.1 to 14.3 and 14.5 are row 9.3a, 14.4 is 9.3b, 14.6 is 9.4c. Slice 13 (the ids)
goes before 14.6 only. The gates are RG-E1 to RG-E3: 14.2 starts when the
count shows no writer left outside the files that step 9 owns.

## Questions for the owner

Not ruled; the picks are this plan's.

1. A library caller's own free-text provenance string, once `legacy` is
   gone. A: refused with a coded error that names the claim form. B: the
   entry dropped with a `WARNING:`. C: a map of free text stays. Pick: A;
   nothing is lost silently, and the library has no compatibility to keep.
2. The setting `[tool.pitloom.provenance] schema = "pitloom/2"`: does it go
   to `pitloom/1` too? Q16 speaks of markers, not of this id, and
   `pitloom/1` is refused today; the
   [state table](../steps-8-and-9-remaining/questions.md) has the id (M5) as
   staying. Pick: yes, one number everywhere.

Taken and not confirmed, and 14 rests on both: questions 8 (a backslash in a
field name is escaped on the comment line) and 9 (`loom fragment validate`
says nothing of an old statement) of
[steps-8-and-9-remaining/questions.md](../steps-8-and-9-remaining/questions.md).
