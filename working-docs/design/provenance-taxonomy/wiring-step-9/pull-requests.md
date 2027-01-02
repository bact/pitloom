---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: the pull requests, their order and their proof

See also: [final-switch.md](final-switch.md) (the plan),
[inventory.md](inventory.md) (the items, by id),
[removal.md](removal.md) (9.3a, 9.3b and 9.4c, item by item),
[deferred.md](deferred.md) (D, G and P ids),
[release-gates.md](release-gates.md) (the gates, by id),
[questions.md](questions.md), [questions-7-to-11.md](questions-7-to-11.md),
[questions-12-to-18.md](questions-12-to-18.md) (which question holds up which PR;
the owner ruled Q1 to Q18 on 2026-12-09, Q19 on 2026-12-21 (B); built: 9.0a,
9.0c, 9.2b, 9.2c, below; what is left:
[steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md)),
[pull-requests.md of step 8](../wiring-step-8/pull-requests.md) (the
step before, and the merge points it lists).

Every PR number below is a proposal. "Merged" is as read in `git log`
on `main` at 75c83e99
([final-switch.md](final-switch.md#where-main-stands)).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included ([removal](removal.md)). What
> follows about those forms is history.

## Can step 9 start before steps 3 to 8 finish?

Partly, as the last column of the table says. Whole, now: 9.0a, 9.0b,
9.0c (new files only) and the questions. In part, now: 9.1a, 9.2b,
9.2c and 9.5a (each has files no area holds and files an area holds;
the table names them). After one area: 9.4a (after 5.2). After step 8:
9.4b, 9.5b. Not before every output change of steps 2 to 8: the
removal (9.3a, 9.3b), which deletes what the unmerged PRs still call
(measured: 139 lines in 42 files,
[inventory.md](inventory.md#the-legacy-route)).

## The order

| PR | What | Output | Needs | Can start now? (files it touches) |
| --- | --- | --- | --- | --- |
| 9.0a | **built** (#716; [legacy-remainder-report.md](../../../implementation/legacy-remainder-report.md)): a report script of the remainder (`scripts/legacy_remainder`): per file, the callers of the old builders and parser, `LegacyForm`, the old prefix, `legacy`, `fields/1`, by `ast`; no baseline file, so no area's PR has to edit it; its test runs it on a seeded tree | none (a script) | nothing | **yes**: new files only |
| 9.0b | **built** ([old-form corpus](../../../../tests/fixtures/old-forms/README.md), made by `scripts/old_form_corpus`; what today's merge does with each file is in `tests/scripts/test_old_form_corpus_merge.py`): the probe corpus of old-form input: fragments and SBOMs made by `v0.25.2` and by `main` at one commit between step 2 and step 8, made by a script from named fixtures (never the hostile folder), with a note of what today's merge does with each | none (fixtures, a working doc) | nothing (Q1 is ruled: after the switch each input passes as text, with no crash and no line) | **yes**: new files under `tests/fixtures/` and `scripts/`; `tests/fixtures/README.md` is shared |
| 9.0c | **built** (#723; [claim-schema-generator.md](../../../implementation/claim-schema-generator.md)): the generator (`scripts/generate_claim_schemas.py`, `--check`), from `core/claim`: seven JSON Schemas (`fields/2`, `run/1`, `conflict/2`, `unification/2`, `enrichment/2` since 8.3c, `artifact-metadata/3` since 8.3b, the source outcome string) and a page per vocabulary, under [generated/](../generated/README.md); no new dependency (pydantic measured: no gain); the checks a schema cannot say and the terms with no definition are counted ([generated/README.md](../generated/README.md)); a page per term (Q4) and a validator library in the tests (RG-S2) are not built; no schema for the one marker real SBOMs carry today beside these, `conflict/1` (not planned: step 8 replaces it in 8.2a to 8.2c) | none until its pages are published (9.6) | Q4 (ruled: A; "evaluate existing tools first, measure one on one real schema, a docs-only dependency" is this plan's reading of the owner's words, not ruled); Q19 (ruled 2026-12-21: B, the lists open in the schemas; built, slices 4a and 12a) | **yes** for the generator (new files); its output is regenerated after step 8, as the names still move |
| 9.1a | **loom half (U4) built** ([loom-entries-as-built.md](loom-entries-as-built.md)); **file half (U1 to U3) built** ([file-headers-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-9/file-headers-as-built.md)): the file-header and loom-library writers: U2 to U4 as typed claims through `claim_entry`, printed as today's strings; U1 only if PR 7.1 does not take it (it is step 7's field: ruled, Q2 b) | none, proved | Q2 (ruled: step 9 wires `file_type`, `content_type`, `file_contributors`, the loom library's caller entry and `hyperparameters`; kind `artifact-content`) | **partly**: `_loom_caller.py` (W7 is merged) is free; `assemble/spdx3/_document_files.py` is shared (W13 at `:257` and U1 are step 7's, W6 is step 2's), as is `_loom_dataset_meta.py` (W19, step 7) |
| 9.1b | **loom half (U4, with N1, T2) built** ([loom-entries-as-built.md](loom-entries-as-built.md)); **file half built** ([file-headers-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-9/file-headers-as-built.md)): their output change: U2 to U4 (and U1 by Q2) in the claim form; `Role: sbomAuthorSupplied` becomes `Asserter: sbom-author` with the config key as its location (README.md, "Worked examples", the last row) | changes | 9.1a | no |
| 9.2a | **N2, N3, N5, T1 built** (N6 to N8 left): the labels of no one area: N1 (done with U4), N2 and N6 if their areas left them; the enrichment skill's marker lines (N5), `docs/agent-skills.md`; catalogue line T1 (T2 is done with U4) | changes (labels); skills | Q3 (ruled); 9.1b; 5.2 and 7.3 merged (N2, N6 are theirs first) | no; the skill text can be drafted now |
| 9.2b | **built** (#736): a `\|` in a value without loss (D13): one change for every area and for step 8's candidates; the design is ruled, Q13 | changes (a value that holds a `\|`) | Q13 (ruled: the JSON record keeps the value as read, the one-line form writes `\u007c`; point e amended 2026-12-09, owner's "A": one sanitiser for both one-line forms); every area's claim form merged, or it is done once per area | **partly**: the escape and its reader can be written and tested now in new code; `core/provenance.py` (`sanitize_provenance_text`) and `core/claim/_string.py` are shared (two branches hold the second now: step 8's page) |
| 9.2c | **built** (#712; with them, ruled 2026-12-09: the config key `[tool.pitloom.content-type] method` is `detector`, the name `content_type_method` is `content_type_detector`, the Action input follows the flag; `ProjectFile.content_type_method`, a file record's result, stays): the three ruled renames (X1 to X3, D16): `relationship_type`, `describes` and `DESCRIBES=`, `--content-type-detector`; every surface, the option matrix, docs, skills (also S2 of [inventory.md](inventory.md#found-by-the-cross-pr-sweep-2026-12-09), found by the cross-PR sweep 2026-12-09, this plan's, not ruled) | changes: an API name, a config key, a stdout key, a flag; no SBOM byte | nothing from the owner (ruled 2026-11-23); in this release (ruled 2026-12-09, Q10 a); other flags are not renamed (Q10 b) | **partly**: X2 and X3 (`core/_config_parse_fragment.py`, `core/_config_keys.py`, `cli/commands/fragment.py`, `cli/parser.py`) touch no area's file as far as read; X1 (`core/dataset_metadata.py`) is used by the model readers (step 3) and the enrichment (8.3c) |
| 9.2d | the reason class written beside every reason (the builder also fixes the docstring of `core/claim/_reasons.py` and the comment of `REASON_TO_CLASS`, which still say "never recorded"): `reason_class` in the JSON record, `Reason-Class` in the one line, in claims and in source outcomes; a test pins reason to class (`REASON_TO_CLASS`); the printers and readers of `core/claim/_string.py`, every writer of a reason (this plan's PR, from Q12; not ruled as a PR) (also S3 of [inventory.md](inventory.md#found-by-the-cross-pr-sweep-2026-12-09), found by the cross-PR sweep 2026-12-09, this plan's, not ruled) | changes: every claim or outcome that holds a reason | Q12 (ruled); Q17 and Q18 (ruled 2026-12-09: the names, `unable` for the code's `not-able`, and the classes of `over-hub-fetch-limit`, `address-refused`, `entry-unusable`); every area's reasons merged | **partly**: the key in new code; `core/claim/_string.py` is shared (see 9.2b) |
| 9.3a | the writer-side removal: L1, L3, L4, L5, L7, L8, C1, K1 to K3; the module renamed; tests and scripts follow | none, proved byte-identical | RG-E1 to RG-E3 of [release-gates.md](release-gates.md); 9.1b, 9.2a | no |
| 9.3b | the reader-side removal: L2, L6, V1 to V6, C2 to C5, plain removals (ruled, Q1: a merge reads no old form and says nothing of it) (also S5 of [inventory.md](inventory.md#found-by-the-cross-pr-sweep-2026-12-09), found by the cross-PR sweep 2026-12-09, this plan's, not ruled) | changes only for old-form input | 9.3a; 9.0b (no question) | no |
| 9.4a | the document id seeded from typed facts only (G1) | changes: ids, once | Q7 (ruled: typed facts of the lock source, before the release; the exact fields shown to the owner in the PR); 5.2 merged (`core/lock_origin.py` and the lock strings are step 5's) | no |
| 9.4b | `Annotation-<kind>-<n>` for every record kind but the conflict record, in one PR (X4, D14) (also S1 (open for the owner) and S4 of [inventory.md](inventory.md#found-by-the-cross-pr-sweep-2026-12-09), found by the cross-PR sweep 2026-12-09, this plan's, not ruled) | changes: ids of Annotations, once | 8.2a to 8.2c merged (the conflict records' ids move there), 8.3a to 8.3c and 8.5 merged (they touch the same builders); Q14 (ruled: two PRs, the kind word as is, `Annotation-run-<16 hex>` for a moved run record) | no: `assemble/spdx3/provenance.py`, `_provenance_artifact_metadata.py`, `_document_model.py`, `ai.py`, `_run_record.py`, `_run_record_merge.py`, `_loom_dataset.py` |
| 9.4c | every marker set to version 1 under the present host, and the comment prefix to `Metadata provenance/1: ` (M8, D17); mechanical; ruled (Q16, A) | changes: the markers only | 9.3b merged (no reader of the old `fields/1` left; this plan's order); step 8's record PRs merged; beside 9.4a and 9.4b, so that the forms change once | no: the files of M8, the docs and tests that name a marker |
| 9.5a | the ledger of names (generated, `--check`); the term namespace in the mapping set (M6); definitions for every term (G6) | none | Q5, Q6 (both ruled); step 8 merged for the final run | **built**: the ledger script, 2026-12-24 ([the ledger](../name-ledger/README.md)); the namespace and the definitions, 2026-12-25 (its final run after slice 14) |
| 9.5b | the open points P1 to P12 that their answers settle in code (Q8) | by the answer: changes where a record or an entry changes (P1, P4), none where only a check is tightened | Q8 (ruled: the picks, with the checks of P5 to P8 in the brief of the PR that adds the second default); step 8 merged | no: `assemble/spdx3/_run_record*.py` (2.4, 3.4, 8.5) |
| 9.6 | the schema files and term pages published under `docs/`; the user pages' last pass (gates RG-D1 to RG-D8); the skills' fresh read (RG-K1 to RG-K5); the message reference | none (docs, skills) | 9.0c, 9.3b, 9.5a | no |
| 9.7 | the release commit (ruled 2026-12-09, Q9 c: no release candidate; 0.26.0): the cumulative sweep (RG-W1 to RG-W3), the mutation pass (RG-R3), the full manual CLI run, the full suite on every OS, the pre-release review, the CHANGELOG compaction, the version bump (also S6 of [inventory.md](inventory.md#found-by-the-cross-pr-sweep-2026-12-09), found by the cross-PR sweep 2026-12-09, this plan's, not ruled) | none | everything above | no |

With Q2 answered B (the writers go to steps 3, 4 and 7), 9.1a and 9.1b
leave this list. With Q7 answered B, 9.4a moves after the release;
9.4b does not (ruled for step 9). Ids "change once" (hazard 1) is read
here per release: 9.4a, 9.4b and step 8's 8.2 each move ids, all
before the one tag; 9.4a and 9.4b are merged back to back so that the
cumulative sweep (RG-W3) lists every moved id once.

## Dependencies

```text
now:            9.0a, 9.0b, 9.0c; parts of 9.1a, 9.2b, 9.2c, 9.5a
after 7.1:      9.1a -> 9.1b
after 5.2:      9.4a
after 5.2, 7.3: 9.2a (needs 9.1b)
after step 8:   9.2b, 9.4b (next to 9.4a), 9.5a, 9.5b
after all that: 9.3a -> 9.3b -> 9.6 -> 9.7
```

9.3a needs 9.1b and 9.2a (no old entry left) and gates RG-E1 to RG-E3;
9.3b needs 9.0b; 9.6 needs 9.0c, 9.3b and 9.5a. 9.2b, 9.2c, 9.2d, 9.4a, 9.4b
and 9.5b must be on `main` before 9.7's sweep, in any order among
themselves but for 9.4a next to 9.4b.

### Merge points with work in progress

- **`core/claim/_string.py`, `_vocab.py`, `__init__.py`**: held by the
  rest of 3.0, by 7.0 and by 8.0a (step 8's page). 9.2b and 9.3a edit
  them; both wait.
- **`assemble/spdx3/_document_files.py`**: 9.1a (U1 to U3), 7.1 and
  7.3 (W13). Whoever comes second rebases a small file region.
- **`core/legacy_entry.py`**: every area's neutral PR extends
  `LegacyForm` (4.1, 5.1 did; 3.2, 6.1, 7.1 will). 9.3a deletes it:
  last.
- **`scripts/content_sweep`**: each of 3.0a, 4.0, 5.0, 6.0, 7.0 and
  8.0a extends it. The cumulative sweep of 9.7 is a mode of the same
  script; it is written after 8.0a.
- **`skills/sbom-enrich`**: step 8's Q11 (option A) edits `SKILL.md`
  in 8.2; 9.2a edits the marker lines of the same file.

## Proof per pull request

Every code PR: the linters of AGENTS.md with CI's commands, the touched
tests between rounds, the full suite once at Gate A, branch coverage of
every changed file by real tests, each new regression test failing on
the base tree, Gate B before handoff, the Windows dry run.

| Check | 9.0a to 9.0c | 9.1a | 9.1b, 9.2a, 9.2b, 9.2d | 9.3a | 9.3b | 9.4a, 9.4b | 9.5a, 9.5b, 9.6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| content sweep, `main` against the tree | - | byte-identical, with cases for file headers (`--extract-file-header`, the three content-type methods) and a loom fragment | `--expect-diff`: each old entry has one claim with the same source and field; 0 lost; for 9.2b only values with a `\|` differ | byte-identical: SBOM, stdout, stderr, exit status, every case | byte-identical for every case of new-form input; the probe corpus (RG-W5) by Q1's answer | only ids differ; each moved id listed with its document; for 9.4b only Annotation ids | byte-identical (9.5b: by Q8's answers, each difference in a class) |
| new tests | the script on a seeded tree; the generator's `--check` | per writer, the claim and today's string | per writer (9.2d: a test pins each reason to its class); `minimal` keeps what it kept, or more, never fewer (R-3 as amended 2026-12-09); a hostile label and value | a test that asserts 0 for the removed names; the lint guards `claim_entry` only | old-form input: the merge's line, the credential found (gate RG-C4), a generated value and a `not_measured` entry in an old-form fragment (C3, C4 of the inventory) | the seed from typed facts; a hand-set provenance text no longer moves the id | the ledger's `--check`; a definition per term |
| schema and SHACL | - | - | the changed SBOMs | - | one merge of each probe | one SBOM | every SBOM of the corpus against the published schema (RG-S2) |
| ids | - | unchanged | unchanged (an entry's form moves no `Annotation-n`: to prove) | unchanged | unchanged | change once | unchanged |
| determinism | - | two runs, two listing orders | the same | the same | two fragment orders | the same | - |
| `scripts/manual_cli_checks` | - | `--only` the file and loom sets | the same, and the provenance set | full (`-j 8`) | `--only` merge | full | - (docs) |
| messages | - | - | T1, T2: the three checks of AGENTS.md | - | none: no line for old-form input (ruled, Q1); `fragment-invalid/provenance` stays for a statement under the new marker | - | the reference regenerated |

9.2c has no column: it changes no SBOM byte. Its proof is the content
sweep byte-identical, the stdout diff (`DESCRIBES=`), the option
matrix (`scripts/manual_cli_checks/_matrix_plan.py`, `M/completeness`),
each surface tested (CLI, config, library, hook, Action), and each
`skills/*/SKILL.md` that names the flag or the key changed in the same
PR.

## Docs, skills, CHANGELOG, catalogue

| PR | Docs | Skills | CHANGELOG |
| --- | --- | --- | --- |
| 9.0a to 9.0c | a working doc each | none | none |
| 9.1a | none | none | none |
| 9.1b | `metadata-provenance.md` (file entries), `cli.md`, `python-api-tracking.md:174` | `sbom-enrich/references/model-stub-diagnosis.md`, `sbom-generate/SKILL.md:310` read again | one bullet |
| 9.2a | `agent-skills.md:187-188`; `message-codes-files.md` (generated) | `sbom-enrich/SKILL.md:83-87`, `:146-168`; `references/provenance-roles.md`; `references/examples.md`; the two `messages-files.md` (generated) | one bullet |
| 9.2d | `metadata-provenance.md` (the key `Reason-Class`), the page that lists the reasons | the skills that quote a reason line (none read; grep first) | one bullet, with 9.2b if the same release line |
| 9.2b | `metadata-provenance.md` (how a value is escaped), `metadata-reading-back.md` | none quote a `\|` in a value (not checked) | one bullet |
| 9.2c | `cli.md`, `cli-flags.md`, `configuration*.md`, `fragments.md`, `python-api*.md` (expected; the pages were not listed by a `grep` per name) | each file that names `--content-type-method`, `ROLE=` or the `role` of a dataset reference | one bullet for the three renames |
| 9.3a | none | none | none (a refactoring) |
| 9.3b | `metadata-provenance.md:66-72`, `:406`; `fragments.md:64`; `configuration-subtables.md` | `sbom-validate/SKILL.md:240`, `sbom-enrich/references/examples.md:268`, `pypi-url-base.md:19`, `sbom-generate/references/pypi-url.md:109-112` | one bullet: earlier forms are not read |
| 9.4a, 9.4b | `id-registry.md` or the page that says what an id is made from (not read which); `metadata-reading-back.md` if it shows a record's id | none | one bullet, merged: ids change once |
| 9.5a | none | none | none |
| 9.5b | `metadata-provenance.md`, "The run record", where an answer changes it | none | a bullet where output changes |
| 9.6 | the schema and term pages; RG-D1 to RG-D8 | RG-K1 to RG-K5 | none |
| 9.7 | - | - | the compaction (RG-V2) |

Labels (the CHANGELOG check), by what a PR changes: 9.0a to 9.0c
`tests`; 9.3a `refactoring`; 9.5a `tests` (a script and its check; the
mapping set is a working doc); 9.6 `documentation`; 9.5b none of the
three, as it may change a record (an entry in the CHANGELOG where it
does); every code PR `test-all-os`.
