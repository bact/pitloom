---
Created: 2026-12-23
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring steps 8 and 9: what is really left

See also: [questions.md](steps-8-and-9-remaining/questions.md) (questions for the
owner, each with a recommendation; the release gates left, pages out of
date, what was not checked),
[run-record-settings.md](steps-8-and-9-remaining/run-record-settings.md)
(slice 4 in full), [step 8](wiring-step-8/conflicts.md) and its
[pull requests](wiring-step-8/pull-requests.md),
[step 9](wiring-step-9/final-switch.md) and its
[pull requests](wiring-step-9/pull-requests.md),
[content-facts.md](wiring-step-2/content-facts.md) (the step table).

Each item of the two plans checked against the code and `git log` of `main`
at c41daec6 (2026-12-23). Marks: **read** (code or page; paths are under
`src/pitloom/` unless another root is named), **measured** (`loom` run on a
copy of a fixture, `--offline`, `SOURCE_DATE_EPOCH` set), **ruled** (page
named), **proposed** (this page's). Item ids are those of the plans.

Reviewed the same day by a second reader, against the same commit and the
ruling pages: corrections are made in place; what it added is marked
**review**; what it did not re-run is on the questions page.

## Status of every planned item

### Step 8

| Item | State | Evidence |
| --- | --- | --- |
| 8.0a printer, parser, checks, order, two fixtures | done, #714 | `core/claim/conflict.py`; no caller in `src` (read) |
| 8.0a the sweep reads the four other record kinds | partly | `scripts/content_sweep` compares conflict records in the dependency and project sweeps, artifact metadata in the model facts; nothing reads `enrichment` or `unification` (read) |
| 8.0b display escape of `conflict/1` | done, #702 | |
| 8.1a project metadata, typed | done, #725; a licence by slices 1 and 10 | name, version and licence typed |
| 8.1b dependency version, typed | done, #731 | the several-versions record (`core/locked_conflict.py`) is written since 7a |
| 8.1c licences, typed | done (slice 10) | `extract/_license_root_record.py` |
| 8.2a, 8.2b, 8.2c write `conflict/2` | built (slices 3b, 7a, 10) | as built: [8.2a](wiring-step-8/metadata-conflicts-as-built.md), [8.2b](wiring-step-8/dependency-conflicts-as-built.md), [8.2c](wiring-step-8/licence-conflicts-as-built.md) |
| 8.3a `unification/2` | done, #703 | `provenance.py:66` |
| 8.3b `artifact-metadata/3` | built | [as built](wiring-step-8/artifact-metadata-as-built.md) |
| 8.3c `enrichment/2` | built | [as built](wiring-step-8/enrichment-record-as-built.md); the card's licence and dataset keep their old entries on the element (7.3) |
| 8.4 a record at selections with none | `fragment-conflict` built ([as built](wiring-step-8/fragment-conflict-as-built.md)), the other sites left | `tie-break` is written by `loom merge` alone |
| 8.5 one run-record scope per element | built | [as built](wiring-step-8/one-run-record-scope-as-built.md) |
| Q13 b, key `eligibility_rule` | built (slice 2), held, not written | [as built](wiring-step-8/candidate-holds-claim-as-built.md) |
| Q14 B, Q18 B | built, branch `conflict-record-rulings` (slice 1) | on `main` `selected-in-declared-slot` is unconditional (`core/claim/_check_conflict.py:60`); the branch allows it where the record names a rule for the slot; output-neutral; three points left (slices 7a, 10) |
| Q15; Q16; "UNKNOWN never conflicts" | done, #732; #795; #796, #797, #800 | Q15 c (a file name): A, as built ([question 10](steps-8-and-9-remaining/questions.md)) |
| Q17 B | built with it (slice 2), written since 7a | the same page |
| the role of a candidate from its claim | done, #775 | goes with `conflict/1`: `conflict/2` has no `role` |
| a conflict of `base_model`, `base_model_relation` | built: typed (slice 3a), written as `conflict/2` (3c) | [as built](wiring-step-8/base-model-conflicts-as-built.md): four producers; on no plan row |
| noted with Q13: a conflict statement with an unknown `status` or `grade` word gives no record; no cap on its lists | left (**review**: forgotten) | the word is skipped (slice 12b, part C); the cap: question 10 |
| 8.2a's check of `sbom-format-gaps.md` (SPDX 3 has no property for a rival value) | built (slice 3b) | no entry was there: [FG-47](../sbom-format-gaps-provenance.md) |

### Step 9: pull requests

| Item | State | Evidence |
| --- | --- | --- |
| 9.0a remainder report | done, #716 | run here: 543 references in 767 files, of them L3 125, L1 89, L4 50, L7 172 (measured; not the count of lines the plan gives) |
| 9.0b probe corpus of old-form input | built | `tests/fixtures/old-forms/`, `scripts/old_form_corpus/`; what today's merge does with each file is in `tests/scripts/test_old_form_corpus_merge.py` |
| 9.0c schema and term pages | partly, #723 | Q19 B built: the `setting` map (slice 4a), the lists (slice 12a, [as built](../../implementation/claim-schema-generator.md#a-word-registered-later)); a schema for `enrichment` and `artifact-metadata` came with their slices (5, 6a) |
| Q5 C: a reader skips an unknown setting or word with one `INFO:` ("this release must ship that skipping") | built (a setting: slice 4a; a word: slice 12b, part C) | a setting: `_setting_valid`, `_run_record_check.py`; a word: `reason-unknown`, `technique-unregistered`; slices 4a, 12b |
| 9.1a, 9.1b loom library (U4) | built | [as built](wiring-step-9/loom-entries-as-built.md) |
| 9.1a, 9.1b file headers (U1 to U3) | built | [as built](wiring-step-9/file-headers-as-built.md) |
| 9.2a labels of no area | N2, N3, N5 (the skill writes claim strings; `loom fragment validate` warns, Q3 d), T1 built; N6 to N8 gone (ruled 2026-12-24) | N1 gone with U4 ([as built](wiring-step-9/loom-entries-as-built.md)); N2 `document.py:305`, `_dep_groups.py:169`, `:275`; N4 has no writer left |
| 9.2b a `\|` kept | done, #736 | one leftover, question 8 |
| 9.2c three renames | done, #712 | |
| 9.2d reason class | built (slice 12b, part B) | [as ruled](reason.md#ruled-2026-12-24-a-no-claim-reason-has-the-class-inconclusive) |
| 9.3a, 9.3b removal | built (`old-form-writers`, `old-form-removal`) | nothing reads the old form (owner, 2026-12-29) |
| 9.4a id seed from typed facts | built, branch `document-id-lock-facts` | [ids-once.md](wiring-step-9/ids-once.md) |
| 9.4b record ids | built, branch `annotation-ids-by-kind` | [ids-once.md](wiring-step-9/ids-once.md) |
| 9.4c markers to version 1 | built (`provenance-markers-at-one`) | [removal.md](wiring-step-9/removal.md#markers) |
| 9.5a ledger, definitions, term namespace | built (branch `claim-schemas-published`) | RG-N3, RG-N4; the definitions' wording is taken, not ruled |
| 9.5b P1, P4 | built (branch `run-record-points`) | what was taken: [deferred.md](wiring-step-9/deferred.md#built-in-pr-95b) |
| 9.5b P5 to P9 | built (branch `composed-identifier-defaults`) | with the defaults `extra_data.hf.url` and `package_url`: [default-lookup.md](default-lookup.md) |
| 9.6 publish; 9.7 release | partly: schemas and term pages published ([as built](../../implementation/claim-schema-generator.md#published-under-docs)); the reads of docs and skills left | version is 0.25.2 (`__about__.py:8`) |

Step 9's inventory, deferred and gate ids (L, V, C, K, U, N, M, X, T, S, D, A,
G, P), one by one:
[questions.md](steps-8-and-9-remaining/questions.md#step-9-inventory-deferred-and-gate-ids).

## The slices, in order

Each row's detail is below. "Now" means nothing unmerged is needed. All of
this order is proposed; 8.2's three parts and "ids once" are ruled. A
letter marks a slice the review cut in two, each its own pull request.
"Question n" is of [questions.md](steps-8-and-9-remaining/questions.md);
"taken" there means the work goes on with the recommendation.

| # | Slice | Plan rows | Waits for |
| --- | --- | --- | --- |
| 1 | typed records: Q14 B, Q18 B | 8.1a | built on the branch `conflict-record-rulings` |
| 2 | a candidate holds its claim: Q13 b, `eligibility_rule`, Q17 B | 8.2's groundwork | built, branch `conflict-candidate-claim` ([as built](wiring-step-8/candidate-holds-claim-as-built.md)); question 5 taken |
| 3a | base-model conflicts typed, output-neutral | none (**review**) | built, branch `base-model-conflict-typed` ([as built](wiring-step-8/base-model-conflicts-as-built.md)); question 11 ruled A |
| 3b | `conflict/2` for project metadata | 8.2a | built, branch `conflict-record-2-metadata` ([as built](wiring-step-8/metadata-conflicts-as-built.md)); question 1 ruled A |
| 3c | `conflict/2` for base models | none (**review**) | built, branch `base-model-conflict-record-2` ([as built](wiring-step-8/base-model-conflicts-as-built.md)); question 6 taken, 11 ruled A |
| 4a | a merge skips a setting it does not know | step 9 Q5 C, RG-S3 | built |
| 4b | output-shaping settings in the run record | C7 | built, branch `run-record-output-settings` (on 4a's); question 2 taken |
| 5 | `enrichment/2`, with its schema | 8.3c | built; question 4 taken |
| 6a | `artifact-metadata/3`, with its schema | 8.3b | built |
| 6b | one run-record scope per element | 8.5 | built |
| 7a | `conflict/2` for dependencies | 8.2b | built, branch `conflict-record-2-dependencies` ([as built](wiring-step-8/dependency-conflicts-as-built.md)); question 12 taken |
| 7b | a record at each tie | 8.4 | 3b for `fragment-conflict`; else each site's area; question 14 |
| 8 | probe corpus of old-form input | 9.0b | now |
| 9 | file-header and loom entries | 9.1a, 9.1b | built |
| 10 | `conflict/2` for licences | 8.1c, 8.2c | built, branch `conflict-record-2-licences` ([as built](wiring-step-8/licence-conflicts-as-built.md)); question 13 ruled A |
| 11 | labels of no area | 9.2a | 9, rest of 5.2, 7.3 |
| 12a | schema lists opened | Q19 B | built |
| 12b | reason class; an unknown word skipped; pairs in `agrees` | 9.2d, Q5 C, P13 | every area's reasons; question 7 taken |
| 13 | ids, once | 9.4a, 9.4b | 3b, 3c, 5, 6a, 6b, 7a, 10, rest of 5.2; question 3 taken; [9.4a built, 9.4b prepared](wiring-step-9/ids-once.md) |
| 14 | removal; markers to 1 ([removal.md](wiring-step-9/removal.md)) | 9.3a, 9.3b, 9.4c | 8, 9, 11, 13; gates RG-E1 to E3; questions 8, 9 taken |
| 15 | ledger; run-record points | 9.5a, 9.5b | script now; final run after 14 |
| 16 | publish; release | 9.6, 9.7 | all |

Can run beside each other now: 5, 8, 9; 3b after 1 and 2 (3b and 5 both edit
`provenance.py`, in different functions). Other work in progress on 2026-12-23: 6.3 (Git
ref and commit), the rest of 5, step 7 (7.2), the Model Provenance Kit, and
`setup.py`/`setup.cfg`. None blocks 4a, 4b, 5, 6 or 8. The `setup.py`
session (C13) may add conflicts on description, author and URL: slice 3b
must then write those too, or merge first.

### What the order rests on (review)

- **Each area neutral first, then one output change** (ruled, content-facts
  guard 2). The first draft put base models into 8.2a with no typed step
  and licences' `Rule` into a neutral build: hence 3a, and question 12 in 7a.
- **Too big for one pull request, cut:** 3 (two areas, one with an open
  question), 4 (a reader change and seventeen names), 6 (two records' worth
  of files), 7 (8.4 is seven sites in other areas' files), 12 (the schema
  lists need nothing; the reason class needs every area).
- **Output that changes more than once for one reader**, all before the
  one tag: a conflict record at its area's slice (3b, 3c, 7a, 10) and again
  at 14 (the marker goes to 1: ruled, Q16); the run record at 4b, 6a (the
  size leaves the artifact record), 12b and 14; a source outcome at 12b;
  every statement at 14. Skills and docs follow each (ruled with Q7: a
  fresh read of `sbom-enrich` in each such PR).
- **Ids move** at 3b, 3c, 7a and 10 (every `Annotation-<n>` minted after a
  conflict record: ruled, step 8 Q4), then all at 13 in two PRs back to
  back with one report (ruled, Q14 a); 7b moves none. A merged run
  record's `Annotation-run-<16 hex>` also changes with any slice that changes
  the statement (4b, 6a, 12b).
- **Must be on `main` before the tag**, as every written name freezes
  there: all of 1 to 6b, 7a, 9 to 16, and of 7b the fragment site (question 14).
  **May follow the release** if ruled: the other sites of 8.4 (records
  more, no name changed), A1 to A4.
- **Hidden coupling:** 4b and the rest of 5.2 both add `network_access`,
  4b and 6a both `source_metadata_size` (4b adds, the other uses); 6b
  fires more often once 4b is in; 3c shares a file with the kit session;
  10 needs one record where slices 1 and 7.2 hold two (question 13, A); 14's marker
  reset comes after 9.3b so that no reader of the old `fields/1` is left
  (this plan's order, not ruled).

### Slices 1 and 2: typed, output-neutral

Slice 1 (read, the diff of the branch): `selected` in the declared slot is
allowed when the record names a rule for that slot other than `no-rule`,
and such a record may hold `no_conclusion`; the setuptools licence conflict
is a `ConflictRecord`; `conflict/1` is written as before. Slice 2 waits
for it: Q17 B needs the claim's `package` on a candidate (Q13 b), and
Q13 b changes every builder of a `Candidate`, two of which slice 1 and
step 7 are editing. Check at each merge: a sweep `main` against the branch
gives 0 differences. **Must fail without it:** the licence of
`setuptools-installed-conflict` is typed with `selected` and `source-order`;
`selected` there with no rule, or with `no-rule`, is still refused (one
case each: only the status wrong, only the rule missing); for slice 2 a
candidate printed equals its claim printed for a claim with `written` and
`change`, and `eligibility_rule` with a `reason` is refused (question 5).

Slice 2 is built ([as built](wiring-step-8/candidate-holds-claim-as-built.md)), with the lock as an
agreeing source of the pin's candidate (Q18).

Left by slice 1 for output-changing slices: the entry's `Rule` in the Q18
case and the group's version spelling (7a).

### Slice 3a: base-model conflicts typed (review)

Built, output-neutral ([as built](wiring-step-8/base-model-conflicts-as-built.md)):
each producer holds its statements; one function derives each `ConflictRecord`
from the model as the SBOM links it (question 11 is ruled A, 2026-12-24).

### Slice 3b: conflict/2 for project metadata

Built: [as built](wiring-step-8/metadata-conflicts-as-built.md), with what is to confirm.

- **Goal:** an SBOM says which value was kept and by which rule.
- **Files:** `core/field_conflict.py`, `assemble/spdx3/provenance.py`,
  `_document_conflicts.py`, ids `Annotation-conflict-<n>` (ruled: step 8
  Q4); `scripts/licence_sweep/_sweep_sbom.py`,
  `scripts/manual_cli_checks/_checks_setuptools.py:67` (reads `candidates`:
  counts 0 silently after the change); `docs/metadata-provenance.md`;
  `skills/sbom-enrich/SKILL.md` (ruled: Q11);
  `working-docs/design/sbom-format-gaps.md` (an entry if none exists).
- **Before** (measured, `setuptools-installed-conflict`, shortened):

  ```json
  {"candidates": [{"role": "declared", "value": "2.0.0",
     "source": "Source: setup.py | Kind: manifest | Location: version | ..."},
    {"role": "declared", "value": "1.0.0", "source": "Source: setup.cfg | ..."},
    {"role": "declared", "value": "3.0.0", "source": "Source: PKG-INFO | ..."}],
   "field": "version", "kind": "conflict", "schema": ".../conflict/1"}
  ```

- **After** (the typed record this run holds, printed by `main`'s own
  `conflict_statement`; measured, no SBOM writes it yet; shortened):

  ```json
  {"candidate": [{"value": "2.0.0", "status": "selected", "slot": "version",
     "source": "setup.py", "kind": "manifest", "location": "version",
     "method": "parsed", "technique": "call-keyword",
     "asserter": "originator", "basis": "declared"},
    {"value": "1.0.0", "status": "passed-over", "source": "setup.cfg", "...": ""},
    {"value": "3.0.0", "status": "passed-over", "source": "PKG-INFO", "...": ""}],
   "field": "version", "kind": "conflict",
   "rule": {"version": "source-order"}, "schema": ".../conflict/2"}
  ```

- **Tests that must fail without it:** the marker and `selected` for each
  of name, version and licence; the `Rule` of the element's entry equals
  the record's `rule` for the slot, and the selected candidate prints as
  the element's claim (Q3); a field with a record keeps its entry at
  `minimal`; the record is an Annotation in each format and at both levels
  (ruled: Q10); two listing orders give one record (the printer's order,
  not the order met); a hostile value escaped; the id prefix; a merge of a
  `conflict/1` fragment into the new form, passed through with no line, and
  a merge-made candidate names its `fragment` (ruled: Q9 b). Sweep: every
  old candidate has one new candidate with the same value.
- **Risks:** dependencies and licences keep `conflict/1` until
  7a and 10, so `main` mixes the two (ruled acceptable: step 8 Q1).
  Every `Annotation-<n>` after a conflict moves. The licences meant are
  those of step 7's reading (a statement against a file or a caller) and a
  dependency's; two statements of the project's metadata are written here,
  and their record is folded into step 7's by slice 10 (question 13, ruled A).

### Slice 3c: conflict/2 for base models (built)

As built, with the owner's rulings of 2026-12-24:
[base models](wiring-step-8/base-model-conflicts-as-built.md). Two older
faults were mended with it: the claims of a list a caller unset, and the
`Note` of a model file's claim on a Hub card's.

### Slice 4: output-shaping settings in the run record (C7)

In full: [run-record-settings.md](steps-8-and-9-remaining/run-record-settings.md).
Ruled (owner, 2026-12-23): they are recorded. Measured: today the record is
byte-identical across `detail`, `format`, file headers, content types and
offline, though the SBOMs differ.

- **4a, first:** a merge skips a setting it does not know with one `INFO:`
  and keeps the record (step 9 Q5 C; built).
- **4b:** seventeen settings (provenance detail and format, network access,
  lock file use, file headers, the content-type detector, enrichment, the
  usage scan, relationship text, source metadata and its size, the download
  size, the ID registry, the project build, the kit scan and its time
  limit), each in every run, as set (`auto` stays `auto`), on every surface
  from one constructor: CLI, `[tool.pitloom]`, hook, library and Action.
  The left-out list and its reasons are on that page.
- **Must fail without it:** two runs that differ in one setting have
  different records; the five surfaces write the same word; every route
  writes a non-default value it was given (four builders fall back to the
  defaults today); a drift guard over every configuration field and flag.
- **Risks:** every golden SBOM changes once; more records stay apart at a
  merge (6b).

### Slice 5: enrichment/2

- **Goal:** what an enrichment added, in the shape of a `fields` record
  (ruled: step 8 Q7).
- **Files:** `provenance.py` (`build_enrichment_annotation`),
  `enrich/base.py`, `enrich/readme.py`, `_document_model.py:430`,
  `creation_info.py`; its schema in `scripts/claim_schemas/records.py`, in
  this PR (no plan row adds one; Q4 of step 9 rules one per marker).
- **Before** (measured, a model with a card): `{"changes": [{"after": "mit",
  "before": null, "field": "license", "role": "declared", "source": "Source:
  README.md | Method: yaml_frontmatter"}, {"field": "datasets:squad", ...}]}`
- **After** (by hand): `{"field": {"license": {"value": "mit", "source":
  "README.md", "kind": "card", "asserter": "originator", "basis":
  "declared"}, ...}, "kind": "enrichment"}` (the sketch of the ruling).
  `readme.py` builds a claim for the licence and the dataset in place of the
  old string. The element's own entries of the two are still in `legacy`
  (measured) and belong to 7.3: this slice need not wait for them.
- **Tests that must fail without it:** the marker; the record's claim says
  what the element's entry says; no `before`, `role`, `changes`; card licence, dataset and base model cases; a
  kit record (its role is `detected` today, so asserter `sbom-tool`).
  **Risk:** the dataset's field name (question 4, B taken: `dataset.squad`).

### Slices 6a and 6b: artifact-metadata/3; one scope per element

6a is built: [as built](wiring-step-8/artifact-metadata-as-built.md).

- **6a, 8.3b.** Keys to `value_type`, `truncated`, `truncated_key_count`,
  `truncated_key`; `maxEntries` and `maxMetadataBytes` go. Measured, a
  `.pt2` with a 400-byte budget, before: `"maxMetadataBytes": 400,
  "truncated": true, "truncatedKeyCount": 1, "truncatedKeys":
  ["archive_content"]`; after (by hand): `"truncated": true,
  "truncated_key_count": 1, "truncated_key": ["archive_content"]`, with
  `"source_metadata_size": "400 B"` in the run record.
  The check Q8 asked for is answered (read,
  `_provenance_artifact_metadata.py:72-107`): the count also holds keys the
  reader left out unnamed, so neither key can be derived from
  `truncated_key` and **both stay**.
  Must fail without it: the marker and key names; a capped reader with no
  named key keeps its count; no size in the record, the size in the run
  record. Files: that module, its schema, two docs pages,
  `skills/sbom-generate`.
- **6b, 8.5.** An element in two scopes that differ leaves both, its hash
  entries are written out, with one `INFO:` (ruled: step 8 Q6). Files:
  `_run_record_merge.py`, `_run_record_write_out.py`, a message code.
  Before: the element is listed in both `scope.element` lists (read, not
  run). After: in neither, with a `verified_using` claim of its own. Must
  fail without it: two records that differ leave the element in neither
  scope, with the line once; equal records still fold; both fragment
  orders give one SBOM. **Risks:** 4b makes records differ more often, so
  this fires more often; such an element then has no record of the
  settings that shaped it, which is true: two runs did. A fold that changes
  a field other than the hash is still not seen (default-lookup.md, item
  8): out of this slice, named in the docs.

### Slices 7a and 7b: conflict/2 for dependencies; a record at each tie

7a is built: [as built](wiring-step-8/dependency-conflicts-as-built.md), with what is to confirm.

- **7a, 8.2b.** `deps.py:474` writes the typed record; the several versions
  of a locked package get their record on the main package's
  `locked_dependency` (ruled: step 5 Q7, step 8 Q17). Before (measured,
  `dependency-pin-conflict`): `idna` holds three `candidates` under
  `dependency_version`; `cfgv` at 3.4.0 and 3.5.0 is on a `WARNING:` only.
  After: field `version`, the pin `selected` with the lock's equal version
  joined to it (ruled: Q18 B), `rule: {"version": "explicit-pin"}`, ranges
  with `value_type: specifier`; a new `locked_dependency` record with two
  `passed-over` candidates, values `3.4.0` and `3.5.0`, `package: cfgv`
  (ruled: Q17 B), `rule: no-rule`.
- **Three points slices 1 and 2 left to 7a.** (1) In the Q18 case
  the element's `version` entry gains `Rule: explicit-pin` (recommended;
  taken, owner to confirm: question 12). (2) A group of strings takes the version
  spelling of its first string, while the standing pin may be spelt
  otherwise (`3.6` against `3.6.0`): each candidate keeps its own source's
  spelling (step 8 Q3: a candidate equals its claim), equal releases are
  compared the PEP 440 way and joined, and the `selected` candidate has the
  spelling of the element's entry. Proposed; no question. (3) The
  `selected` candidate names the lock in `agrees`, the element's entry does
  not (against Q3 and Q13 b): `agrees` on the entry too, or the exception
  ruled ([as built](wiring-step-8/candidate-holds-claim-as-built.md), point 11).
- **7b, 8.4.** `fragment-conflict` first (`_fragments_props.py`; no area's
  files), before the release ([built](wiring-step-8/fragment-conflict-as-built.md));
  then `dataset-conflict`, ONNX's repeated key,
  `installed-metadata-ambiguous`, `file-discovery-conflict`, the two with no
  value (`no-rule`), and a measured value against a stated one: one PR per
  area, after the release if ruled so (question 14). The value written stays
  (ruled: Q5 A).
- **Must fail without it:** 7a: the marker; the `selected` candidate prints
  as the element's entry in the pin, range and Q18 cases; `3.6` and `3.6.0`
  give one candidate, not a conflict; the `locked_dependency` record exists
  and no candidate value names the package. 7b: one test per site that a
  record exists and that the value is today's.
- **Risks:** 7a edits files the step 5 session holds. A merge-made
  candidate names its `fragment` (ruled: Q9 b).

### Slice 8: probe corpus of old-form input

New files only. SBOMs and fragments made by `v0.25.2` and by one commit
between steps 2 and 8, by a script from named fixtures, with what today's
merge does with each. Must fail without it: the script's `--check` that
the corpus is as generated. Must hold later (slice 14): no crash, no line but
that of a credential, the notes stay as text (RG-C4 as changed 2026-12-29,
RG-W5). This clone has no tags: fetch them.

### Slice 9: file-header and loom-library entries

Built: the [loom library's half](wiring-step-9/loom-entries-as-built.md) and
the [file half](wiring-step-9/file-headers-as-built.md). W19 in
`_loom_dataset_meta.py` and W13, a file's licence tag, are step 7's.

### Slice 10: conflict/2 for licences

[The plan](wiring-step-8/licence-conflicts-plan.md). After 7.2 (statements, `conclude`) and 7.3 (steps per operand), and as
question 13 is ruled (owner, 2026-12-24): A. Slice 1 holds a licence
`selected` in the project's record that step 7's record of the same field may
hold as `coexisting`; one record says it: step 7's, with the rule
(`source-order`) for the one passed over. Writers `_license_conclusion.py` (the main package) and `deps_license.py`, both by `_license_second.emit_licence_conflict`; and
the untyped licence of a full text (slice 3b's as-built note, item 6); the
record missing today for a PEP 639 `license` string beside classifiers in
`[project]` of a directory (one `license-conflict` `WARNING:`, the string concluded; an
sdist with no `PKG-INFO` has the record); adds
passed-over candidates, `grade`, `no_conclusion` and a `WARNING:`. Before:
`docs/metadata-provenance-licences.md:49-61`; after: the sketch of
[conflict.md](conflict.md#record-shape). Must fail without it: each
case of [agreement-conflict.md](wiring-step-7/agreement-conflict.md); one
record per element and field; no `conflict/1` in any corpus SBOM.
**Risk:** the largest output change left; no `conflict/1` writer may remain after it.

### Slices 11 to 16: the final switch

| # | What | Must fail without it | Main risk |
| --- | --- | --- | --- |
| 11 | N2 becomes a claim or no entry; the skill writes a claim string (Q3); T1 (N1, N3, T2 are done) | no such label in any corpus SBOM | N6 to N8 are done |
| 12a | **built**: schema lists as `pattern`, the `setting` map open (Q19 B); the generator only | a word and a setting made up in the test are accepted by the schema and refused by Pitloom's check when writing | regenerated again as names move |
| 12b | `reason_class`, `Reason-Class` beside each reason: `{"reason": "over-hub-fetch-limit", "reason_class": "limit"}`; `not-able` to `unable` (R-80, ruled for this PR); a merge and the conflict parser skip a closed-list word they do not know with one `INFO:` and keep the record (step 9 Q5 C: this release must ship it); the pair rules inside `agrees` (question 7). Part A built: `unable`, the pair rules in `agrees`, and a source outcome Pitloom writes is refused when it breaks a rule. Parts B (the class) and C (an unknown word skipped, [as built](#a-word-of-a-later-release-as-built)) built | each reason word printed with its class; a fragment with an unknown reason, technique or candidate status is adopted with one line; an `ai-agent` entry with `measured` in `agrees` refused | every source outcome changes: after all areas' reasons; "skipped" must not hide a word Pitloom itself writes wrongly: its own check stays closed |
| 13 | seed from typed lock facts; `Annotation-<kind>-<n>`; a moved run record `Annotation-run-<16 hex>` (Q14). Two PRs back to back, one report of moved ids. `#Annotation-1` becomes `#Annotation-fields-1` | a hand-set provenance text does not move the id; no bare `Annotation-<n>` | every id moves once more (after 3b, 3c, 7a, 10); question 3 |
| 14 | the old builders, `legacy` map and `Metadata provenance: ` line go (byte-identical), then their readers, then each marker to 1 (`fields/1`, `Metadata provenance/1: `) | 0 names left by `ast`; the corpus of slice 8 passes; no marker above 1 | an old reader taking the new `fields/1` for the old: 9.4c after 9.3b |
| 15 | the ledger of names with the page that rules each; a definition per term; the namespace in the mapping set; an entry for the loom library's measured hash (P1) and for a number over the limit (P4) | `--check` of the ledger; an entry in both cases | the owner's pass over the "taken" names: done 2026-12-25 |
| 16 | `docs/`, skills read afresh, cumulative sweep against `v0.25.2`, mutation pass on the frozen modules, release commit 0.26.0 | the gates on the second page | docs drift over many PRs: read whole pages, not hits |

## A word of a later release, as built

Slice 12b, part C. Leniency is in `core/claim/later_words.py`, which only
the merge's readers and the conflict parser import (a test holds that);
strict checkers and writers are unchanged. No leading underscore on the
name, as `assemble` imports it.

- A later word is kebab-case, at most 64 characters and in no closed list
  at all, `applies_to`'s among them. A known word under the wrong key is
  today's fault.
- Only what reading the word as none makes is forgiven: a second fault of
  the same source, or two candidates written alike, stays a fault.
- Run setting values are not words: a value of the wrong shape stays
  malformed (slice 4a).
- A merge-made conflict record read past a word (in `agrees` too) is left
  as it is. A licence's record is settled as one with known words is: a
  reason for no conclusion beside one would be false. The words are said
  once the merge is settled, per element: kept, or gone with what held them.
- A run default with one is adopted but never restated: a strict writer
  would lose words. Hashes a default read whole also covers are written out;
  those only an unread one stood for are not, with a line of their own.
- `loom fragment validate` stays strict, to catch a misspelt word; its
  `WARNING:` changes no result.

