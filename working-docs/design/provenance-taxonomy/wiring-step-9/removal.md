---
Created: 2026-12-24
Last-Modified: 2026-12-29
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
- No exception since 2026-12-29 ([below](#nothing-reads-0252)); from 2026-12-24
  the credential check read statements under the old marker host (O-8).
- A library caller's free text (owner, 2026-12-25; question 1 of this page):
  refused with a coded error that names the claim form, once `legacy` goes.
  No shim, no alias. No exception: refused for a licence too. A caller's own
  words go in the `Note` of a typed entry. Built (`old-form-writers`).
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
A package's licence strings, once built beside each claim for `conflict/1` to
copy, and the `LegacyEntry` of a `setup.cfg` option went with
`licence-entries-typed` (built): a reader of Pitloom's gives a `ReadEntry`,
which is the string of its claims, and `core/legacy_licence_entry.py` is gone.
The type still tells what Pitloom read from what a caller gave. The Hub's
`extra_data` entry went with 9.5b (the run record holds the default of `hf.url`).
A line on a wheel's licence then names `METADATA`, no longer `wheel METADATA`.

None is left (`old-form-writers`): an entry that is not a claim is refused,
and a record that breaks a rule is left out.

## What goes

All of this section is built (`old-form-removal`).

- **Writers**: the old-form half of `core/legacy_entry.py` (named in 85
  files of `src`; `claim_entry`, `claims_entry`, `record_claim` and
  `stand_in_mark` stay, under the new name of 14.3),
  `core/claim/_legacy*.py`, the builders in `core/provenance.py`, the old words of `core/evidence.py`, the `legacy`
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
| `_entry_rank` in `core/evidence.py` | whether a new fact replaces the one held | built (14.1): by the claim's `Basis`; a string that is no claim ranks as `declared`, unread |
| `extract/project/_optional_dependencies.py` | a claim from a caller's string | built (14.1): the entry's own claims; no caller reaches it |

## Nothing reads 0.25.2

**Ruled (owner, 2026-12-29):** "i think we can safely drop the support of old format. we can put in documentation that user may like to rerun 0.26.0 for generate those SBOM fragments". It replaces O-8 as
changed 2026-12-24, by which the credential check still read what 0.25.2 and
earlier wrote. Built (`provenance-markers-at-one`):

- `export/_spdx3_credentials/_earlier.py` and every branch for it are gone:
  the old host, the line `Metadata provenance: ` with no number, its parser and
  key set. A merge's comment join and its unsaid-notes rule know today's forms
  only, and a later version's number.
- An old statement or comment line is text of another tool to every rule, the
  credential check's rules for free text included. Those rules did not change.
  A password in a URL is told of at the whole comment or statement; a token
  alone, an scp-style address and a `code` value with no URL are not (the
  first two are in a given SBOM, `embed-wheel --sbom`, as in any string of
  one); a
  credential a conflict record holds is masked in it, as in any such text.
- Proof: 5,356 graphs of the tests of the credential check, before and after.
  Of the 2,381 with nothing of the old form none changed. Each of the 5,356,
  its old marks replaced by another tool's, gave before what it gives now.
- One rule served 0.25.2 alone but held for today's address too: a dataset
  named after `datasets:` in a statement's `field`, which no present writer
  writes, had its `code` value masked. It now stays as
  written, with a line only where the name is a URL.
- The user pages say to generate such an SBOM or fragment again with 0.26.0.
- Kept: the old-form corpus and the old-form readers of the sweep scripts,
  which compare with the release. The count of the
  [report](../../../implementation/legacy-remainder-report.md) is 0, and
  `test_nothing_of_src_reads_or_writes_an_old_form` holds it there (RG-C1).

For a merge, nothing. Four effects on a merged 0.25.2 file, for the
CHANGELOG: a superseded `not_measured` entry stays in the comment; an old
licence conclusion entry is no longer removed when another conclusion wins;
that conclusion counts as the fragment's own and replaces the one of today;
one element can hold both comment forms. Since 2026-12-29 two old lines, or one
and another comment, are joined with `; ` as any text is, and two `other`
relationships whose only notes are old statements stay two.

## Markers

Built (`provenance-markers-at-one`). `fields/2`, `conflict/2`,
`enrichment/2`, `unification/2`, `artifact-metadata/3` and
`Metadata provenance/2: ` are at 1; `run/1` and `Source outcome/1: ` were.

- The names with a number went too: `FIELDS_SCHEMA`, `FIELDS_STATEMENT_KEYS`,
  `parse_fields_statement`, `PitloomEncoder`; so did the names and `$id` of
  the generated schemas.
- The setting `schema` is `pitloom/1`, the value 0.25.2 had; `pitloom/2`,
  never released, is refused.
- The corpus of `step-2a` and `step-2` (never released) is gone with its
  tests: under the present host `fields/1` is now the new form only. The files
  of 0.25.2 are under another host, and their comment line has no number.
- The count no longer looks for the literals `fields/1` and `conflict/1`.
- Guard: `tests/test_schema_markers.py` (no marker or comment line above 1).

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
| 14.1 | each use of the parser that decides something gets a typed replacement (the table above). Built: `_entry_rank`, the lock cascade, the optional dependencies. `_is_high_signal` and the rows of 7.3 went with 14.1c | none | built |
| 14.1b | the writers no plan named get a claim, or go. Built: a version in a list of two files, a caller's declared or locked dependencies with no provenance (`caller`, `originator`), the two replaced `dependencies` entries. The `hf.url` entry went with 9.5b | those records | built |
| 14.1c | a caller's free text is refused ([its entries](#where-a-caller-can-give-provenance)) | a coded error where a caller gives a string | built (`old-form-writers`) |
| 14.2 | the writer sinks: the `legacy` branch, the old comment line, the builder and model of `conflict/1` | none: byte-identical | built (`old-form-removal`); slices 10 and 11, 7.3, 14.1b, 14.1c, question 3 |
| 14.3 | the entry module renamed (85 files of `src`, 141 with tests and scripts), alone: `core/claim_entry.py` | none | built, after 14.2 |
| 14.4 | the merge readers; the string parser moves into the credential check | for old input only | built, after 14.3 |
| 14.5 | the old printers, the mapping tables (with `technique_for_was`, and `legacy_counts`, which only a test uses) and the evidence words, with their tests | none | built, after 14.4: the merge readers use the tables and the words |
| 14.6 | the markers | the markers | built (`provenance-markers-at-one`); 14.5; slices 12b and 13, so that each form changes once |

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

Built (`old-form-writers`). `document.py` makes a copy of each project, model
and data set given it, whose provenance is claims alone
(`A3/_given_provenance.py`), at each of its four entries; the parts called by
themselves refuse where they write (`fields_statement`, the comment line,
`filter_high_signal`) or read a claim (`given_claims`).

- The error is `claim-invalid/entry`; its line names
  `pitloom.core.claim.claim_text()`.
- A claim given as its string is taken as that claim. One of the `urls`
  table is a claim of each URL.
- A blank entry is none.
- `apply_locked_dependencies` raises the coded error, not an
  `InternalError`, for an entry that names no lock file of the cascade.

## Questions for the owner

Questions 1 and 2 are ruled ([above](#ruled-already)). Taken, owner to
confirm: C, built with 14.1c; the `WARNING:` is `claim-invalid/record`, and the
record of a dependency, a dataset or a model is left out by one function
(`A3/_conflict_written.py`).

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

   Taken: C. A caller's bad claim is refused whichever side wins, one rule for
   licences and the rest, and no SBOM is lost to a fault in a side record.
   With it, two candidates of one source that are written alike become one,
   so (e) has its record.

Taken and not confirmed, and 14 rests on both: questions 8 (a backslash in a
field name is escaped on the comment line) and 9 (`loom fragment validate`
says nothing of an old statement) of
[steps-8-and-9-remaining/questions.md](../steps-8-and-9-remaining/questions.md).
