---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: the pull requests, their order and their proof

See also: [final-switch.md](final-switch.md) (the plan),
[inventory.md](inventory.md) (the items, by id),
[deferred.md](deferred.md) (D, G and P ids),
[release-gates.md](release-gates.md) (the gates, by id),
[questions.md](questions.md) (which question holds up which PR),
[pull-requests.md of step 8](../wiring-step-8/pull-requests.md) (the
step before, and the merge points it lists).

Every PR number below is a proposal. "Merged" is as read in `git log`
on `main` at 75c83e99
([final-switch.md](final-switch.md#where-main-stands)).

## Can step 9 start before steps 3 to 8 finish?

Partly. Four pieces touch no file an area holds and can start now:
9.0a, 9.0b, 9.0c and the questions. Three more can start once their
one area has merged (9.1a, 9.2b, 9.4). The removal (9.3a, 9.3b) cannot:
it deletes what the unmerged PRs still call (measured: 139 lines in 42
files, [inventory.md](inventory.md#the-legacy-route)).

## The order

| PR | What | Output | Needs | Can start now? (files it touches) |
| --- | --- | --- | --- | --- |
| 9.0a | a report script of the remainder (`scripts/legacy_remainder`): per file, the callers of the old builders and parser, `LegacyForm`, the old prefix, `legacy`, `fields/1`, by `ast`; no baseline file, so no area's PR has to edit it; its test runs it on a seeded tree | none (a script) | nothing | **yes**: new files only |
| 9.0b | the probe corpus of old-form input: fragments and SBOMs made by `v0.25.2` and by `main` at one commit between step 2 and step 8, made by a script from named fixtures (never the hostile folder), with a note of what today's merge does with each | none (fixtures, a working doc) | Q1 for the expected results after the switch (the corpus itself needs none) | **yes**: new files under `tests/fixtures/` and `scripts/`; `tests/fixtures/README.md` is shared |
| 9.0c | the generator of the schema files and of the term pages, from `core/claim`, with `--check` | none until its pages are published (9.6) | Q4 | **yes** for the generator (new files); its output is regenerated after step 8, as the names still move |
| 9.1a | the writers no step holds (U1 to U4): typed claims through `claim_entry`, printed as today's strings | none, proved | Q2; the kind of a project's own source file | **partly**: `assemble/spdx3/_document_files.py` (W13 at `:257` is step 7's, W6 is step 2's), `_loom_caller.py` (W7), `_loom_dataset_meta.py` (W19, step 7) |
| 9.1b | their output change: U1 to U4 in the claim form; `Role: sbomAuthorSupplied` becomes `Asserter: sbom-author` with the config key as its location (README.md, "Worked examples", the last row) | changes | 9.1a | no |
| 9.2a | the labels of no one area: N1 (with U4), N2 and N6 if their areas left them; the enrichment skill's marker lines (N5), `docs/agent-skills.md`; catalogue lines T1, T2 | changes (labels); skills | Q3; 9.1b; 5.2 and 7.3 merged (N2, N6 are theirs first) | no; the skill text can be drafted now |
| 9.2b | a `\|` in a value without loss (D13): the JSON record keeps the value as read, the one-line form escapes it; one change for every area and for step 8's candidates | changes (a value that holds a `\|`) | Q13; every area's claim form merged, or it is done once per area | **partly**: `core/provenance.py` (`sanitize_provenance_text`), `core/claim/_string.py` (two branches hold it now: step 8's page) |
| 9.3a | the writer-side removal: L1, L3, L4, L5, L7, L8, C1, K1 to K3; the module renamed; tests and scripts follow | none, proved byte-identical | E1 to E3 of [release-gates.md](release-gates.md); 9.1b, 9.2a | no |
| 9.3b | the reader-side removal: L2, L6, V1 to V6, C2 to C5; what a merge says of old-form input | changes only for old-form input | Q1; 9.3a; 9.0b | no |
| 9.4 | the document id seeded from typed facts only (G1) | changes: ids, once | Q7; 5.2 merged (`core/lock_origin.py` and the lock strings are step 5's) | no |
| 9.5 | the ledger of names (generated, `--check`); the term namespace in the mapping set (M6); definitions for every term (G6); the open points P1 to P12 answered in code or on the page | none for the ledger and the namespace; changes if an answer to P1 to P12 changes a record | Q5, Q6, Q8; step 8 merged | **partly**: the ledger script (new files) |
| 9.6 | the schema files and term pages published under `docs/`; the user pages' last pass (gates D1 to D8); the skills' fresh read (K1 to K5); the message reference | none (docs, skills) | 9.0c, 9.3b, 9.5 | no |
| 9.7 | the release candidate: the cumulative sweep (W1 to W3), the mutation pass (R3), the full manual CLI run, the full suite on every OS, the pre-release review, the CHANGELOG compaction, the version bump | none | everything above | no |

With Q2 answered B (the writers go to steps 3, 4 and 7), 9.1a and 9.1b
leave this list. With Q7 answered B, 9.4 moves after the release.

## Dependencies

```text
9.0a ----------------------------.
9.0b --------------------.       |
9.0c ---------------.    |       |
steps 2 to 8 -> 9.1a -> 9.1b -> 9.2a -> 9.3a -> 9.3b -> 9.6 -> 9.7
        |                          9.2b ---^       |      ^
        '-> 9.4 ---------------------------------- | -----'
            step 8 merged -> 9.5 ------------------'
```

9.2b and 9.4 change output and must be on `main` before 9.7's sweep,
in any order among themselves.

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

| Check | 9.0a to 9.0c | 9.1a | 9.1b, 9.2a, 9.2b | 9.3a | 9.3b | 9.4 | 9.5, 9.6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| content sweep, `main` against the tree | - | byte-identical, with cases for file headers (`--extract-file-header`, the three content-type methods) and a loom fragment | `--expect-diff`: each old entry has one claim with the same source and field; 0 lost; for 9.2b only values with a `\|` differ | byte-identical: SBOM, stdout, stderr, exit status, every case | byte-identical for every case of new-form input; the probe corpus (W5) by Q1's answer | only ids differ; each moved id listed with its document | byte-identical |
| new tests | the script on a seeded tree; the generator's `--check` | per writer, the claim and today's string | per writer; `minimal` keeps what it kept, or more, never fewer (R-3 as amended 2026-12-09); a hostile label and value | a test that asserts 0 for the removed names; the lint guards `claim_entry` only | old-form input: the merge's line, the credential found (gate C4), a generated value and a `not_measured` entry in an old-form fragment (C3, C4 of the inventory) | the seed from typed facts; a hand-set provenance text no longer moves the id | the ledger's `--check`; a definition per term |
| schema and SHACL | - | - | the changed SBOMs | - | one merge of each probe | one SBOM | every SBOM of the corpus against the published schema (S2) |
| ids | - | unchanged | unchanged (an entry's form moves no `Annotation-n`: to prove) | unchanged | unchanged | change once | unchanged |
| determinism | - | two runs, two listing orders | the same | the same | two fragment orders | the same | - |
| `scripts/manual_cli_checks` | - | `--only` the file and loom sets | the same, and the provenance set | full (`-j 8`) | `--only` merge | full | - (docs) |
| messages | - | - | T1, T2: the three checks of AGENTS.md | - | the line for old-form input: reuse `fragment-invalid/provenance` before a new code | - | the reference regenerated |

## Docs, skills, CHANGELOG, catalogue

| PR | Docs | Skills | CHANGELOG |
| --- | --- | --- | --- |
| 9.0a to 9.0c | a working doc each | none | none |
| 9.1a | none | none | none |
| 9.1b | `metadata-provenance.md` (file entries), `cli.md`, `python-api-tracking.md:174` | `sbom-enrich/references/model-stub-diagnosis.md`, `sbom-generate/SKILL.md:310` read again | one bullet |
| 9.2a | `agent-skills.md:187-188`; `message-codes-files.md` (generated) | `sbom-enrich/SKILL.md:83-87`, `:146-168`; `references/provenance-roles.md`; `references/examples.md`; the two `messages-files.md` (generated) | one bullet |
| 9.2b | `metadata-provenance.md` (how a value is escaped), `metadata-reading-back.md` | none quote a `\|` in a value (not checked) | one bullet |
| 9.3a | none | none | none (a refactoring) |
| 9.3b | `metadata-provenance.md:66-72`, `:406`; `fragments.md:64`; `configuration-subtables.md` | `sbom-validate/SKILL.md:240`, `sbom-enrich/references/examples.md:268`, `pypi-url-base.md:19`, `sbom-generate/references/pypi-url.md:109-112` | one bullet: earlier forms are not read |
| 9.4 | `id-registry.md` or the page that says what an id is made from (not read which) | none | one bullet: ids change once |
| 9.5 | none | none | none |
| 9.6 | the schema and term pages; D1 to D8 | K1 to K5 | none |
| 9.7 | - | - | the compaction (V2) |

Labels (the CHANGELOG check): 9.0a to 9.0c `tests`, 9.3a
`refactoring`, 9.5 and 9.6 `documentation`; every code PR
`test-all-os`.
