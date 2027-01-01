---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 8: the pull requests, their order and their proof

See also: [conflicts.md](conflicts.md) (the plan), [inventory.md](inventory.md)
(the sites), [questions.md](questions.md) and
[questions-7-to-12.md](questions-7-to-12.md) (Q1 to Q13 ruled, Q1
cutting the output change into three; Q15 ruled and built; Q16 ruled
2026-12-21, built by #795; Q14 ruled 2026-12-21, built 2026-12-23),
[questions-17-to-18.md](questions-17-to-18.md) (Q17, Q18, from 8.1b, ruled 2026-12-21; Q18 built 2026-12-23),
[rulings-14-18-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-8/rulings-14-18-as-built.md),
[content-facts.md](../wiring-step-2/content-facts.md)
(the rule of the steps), the step pages whose pull requests this one
waits for: [step 3](../wiring-step-3/pull-requests.md),
[step 4](../wiring-step-4/pull-requests.md),
[step 5](../wiring-step-5/pull-requests.md),
[step 6](../wiring-step-6/pull-requests.md),
[step 7](../wiring-step-7/licences.md).

Every PR number below is a proposal. "Merged" is as read in `git log`
on `main` at c0b35115: PR 2.3b (#694), 3.0 in part and 3.1 (#699), 4.1
(#691) and 5.1 (#693) are merged; 2.4, the rest of 3.0, 3.2 to 3.5,
4.2, 5.2, 6.x and 7.x are not. Merged since, of this step: 8.0b
(#702) and 8.3a (#703), on `main` at 2ddbabf4; then the typed side of
8.0a (#714), 8.1a in part (#725) and 8.1b (#731), on `main` at c6f17f99.

Twelve questions are ruled (owner, 2026-12-09); one more,
[step 8 Q13](questions-7-to-12.md#step-8-q13-what-a-candidate-holds-of-its-claim-ruled),
was opened 2026-12-09 by PR 714 and is ruled (b: a candidate holds its
`Claim`; then A: the key `eligibility_rule`; built 2026-12-23 as its own
output-neutral change:
[as built](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md)). "Ruled" below
names the question. Apart from #702, #703, the typed side of 8.0a (its
row), 8.1a for `name` and `version`
([as built](#81a-as-built-the-project-metadata-sites)) and 8.1b
([as built](#81b-as-built-a-dependencys-version)) nothing of this
page is built. The file names and line
numbers of the tables were read before #702 and #703 merged and not
read again, except in the rows of 8.0a (#714), 8.1a (PR 725) and
8.1b (PR 731), which were written as those were built.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](../wiring-step-9/removal.md)). What follows about those forms is
> history.

## Can step 8 be built now, apart from steps 3 to 7?

Partly. What needs no area: the JSON printer and parser of
`conflict/2`, its checks, the sweep, the display-escape fix of today's
record, and the rename of the unification record (and of the artifact
metadata keys, once PR 3.4 has given the run record `reader_field_limit`). What needs an
area: every conflict record is made by an area's producer
([inventory.md](inventory.md#the-sites)), so turning its candidates
into typed claims edits the files of step 4 (C2), step 5 (C3) and
step 7 (C1), which their builders hold now or soon; and a candidate in
the claim form needs that area's claim form (4.2, 5.2, 7.3). The
enrichment record needs step 3's claim form of the card's entries
(3.3, W17). The run-record points need the run-record files, which PR
2.4 and step 3's 3.4 hold.

A single output PR for all conflict records would wait for the last of
4.2, 5.2 and 7.3; step 7 has not started (read: its plan is merged,
#684, nothing built). Cut by area group (ruled: Q1, B), the first
output change can follow 4.2.

## The order

| PR | What | Output | Needs | Can start now? (files it touches) |
| --- | --- | --- | --- | --- |
| 8.0a | printer and parser of `conflict/2` (`conflict_statement`, `parse_conflict_statement`), the candidate order, the record-level checks; the content sweep reads the four statement kinds; two new fixture projects (a `setup.py` against a `setup.cfg`; a pin and a range against a lock) | none | Q2, Q3 (ruled: the words, the slot words `version`, `declared_license`, `concluded_license`, and a value sanitised as a claim's) | **partly**: new `core/claim/_conflict_json.py`, new `scripts/content_sweep/_cs_statements.py`, new `tests/fixtures/projects/setuptools-conflict/` and `dependency-pin-conflict/` are free; shared: `core/claim/_string.py` (a candidate printer sharing the facet part of `claim_record`, which takes a `Claim`, not a `Candidate`; in progress on two branches), `core/claim/_vocab.py` (the rest of 3.0), `core/claim/__init__.py` (exports; the rest of 3.0, 7.0), `core/claim/_records.py` (the `value-type` docstring; 7.0 adds `agrees` to `Claim`), `core/claim/_check_conflict.py` (place names `no-conclusion`), `scripts/content_sweep/_cs_corpus.py`, `_cs_facts.py`, `_cs_writers.py`, `_cs_constants.py`, `_cs_synthetic.py` (3.0a, 4.0, 5.0, 6.0 each extend the sweep), `tests/fixtures/README.md`. **Built in part** (2026-12-09, the pull request that adds `core/claim/_conflict_json.py`; output-neutral, no writer calls it): `conflict_statement`, `parse_conflict_statement` and `ordered_conflict` (one order whatever order the builder met them in: the candidates by status, slot, value and source label, then by everything else a candidate writes; each `grade` pair moved with them, the lower place first, the grades sorted) in `_conflict_json.py`, a candidate's facets printed by `claim_record` itself (so `_string.py` is not edited); `Candidate.fragment`; the slot constants `declared_license` and `concluded_license` (no writer printed the old values: `core/claim/_defaults.py` and `_check_conflict.py` read them for the checks, and `extract/_license_claims.py` builds typed records with them, which nothing in `src` imports); the checks: the place `no_conclusion`, and four new ones (`passed-over-with-slot`, `slot-not-of-field`, `rule-slot-not-of-field`, `candidate-repeated`: two candidates written alike, also two that differ only by what the sanitiser changes, are one to a reader and would have no one order). The parser (this plan's, not ruled): a statement that cannot be read whole gives no record; one read whole gives its record and the problems of the checks, and a reader takes the record from the one accessor `ParsedConflict.usable_record`, which gives none when there is any problem. **Waits**: the sweep's reader of the four statement kinds and the two fixture projects (both need the shared `scripts/content_sweep/_cs_*.py` and `tests/fixtures/README.md`, and no writer makes a `conflict/2` to sweep before 8.2a); the exports from `core/claim/__init__.py` (shared, and at the size limit: the module is imported by its own name until a writer needs it). **Ruled before 8.2c** (2026-12-09: b, then A; [built 2026-12-23](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md); [step 8 Q13](questions-7-to-12.md#step-8-q13-what-a-candidate-holds-of-its-claim-ruled); not step 9's Q13, the lossless `|`): what a candidate holds of its claim |
| 8.0b | today's `conflict/1` through the display escape, with a regression test (the hostile case of [inventory.md](inventory.md); confirmed on `main` by a probe); **merged** as #702 (2026-12-09); it also fixed a lone-surrogate crash in `display_statement`. This row listed two points as open in it (a project run has no `StatementEscapes` collector, so which warning says the escape; a fragment's `conflict/1` still passes a merge unescaped): not read again against the merged PR | only for a value with a control or bidi character | nothing | **merged** (#702): `assemble/spdx3/provenance.py` (`build_conflict_annotation`), `_provenance_encoders.py` (`display_statement`'s docstring excludes a statement naming elements by spdxId, and C1 has `ref`), `_display_text.py`, `scripts/licence_sweep/_sweep_sbom.py` (it compares raw values), a new test file under `tests/assemble/` |
| 8.1a | project metadata: `field_conflicts` holds typed records with the winner and rule; printed as today's `conflict/1` | none, proved | PR 4.2 merged (#707) | **built in part**, merged as #725 (2026-12-09; [as built](#81a-as-built-the-project-metadata-sites)): a conflict on `name` or `version` is a typed `ConflictRecord` (the one kept `selected` in the slot of the field name, the others `passed-over`, `rule` `source-order`), a conflict on `license` is held as today's candidates; one printer writes `conflict/1` from either. New `core/field_conflict.py` (the holder, the one constructor of a candidate from a claim, the printer; `ConflictCandidate` moved there from `core/project.py`, which is at the size limit); edited: `extract/project/_installed_reconcile.py`, `_setuptools_conflicts.py`, `_field_agreement.py`, `core/project.py`, `assemble/spdx3/_document_conflicts.py`; `provenance.py` is not edited (`build_conflict_annotation` takes the candidates printed, as C1 and C3 still give theirs); two fixture projects, `tests/fixtures/projects/setuptools-conflict/` and `setuptools-installed-conflict/` (8.0a's first; its `dependency-pin-conflict/` came with 8.1b) |
| 8.1b | dependency version: typed records at C3; the several versions of one locked package built as a typed record, not written | none, proved | PR 5.2 merged (#721: the claim form) | **built**, merged as #731 (2026-12-09; [as built](#81b-as-built-a-dependencys-version)): a version conflict is a typed `ConflictRecord` (`version`, `explicit-pin`) where each side's entry keeps one claim, else today's candidates; the several versions of a locked package a typed record on `locked_dependency` (`no-rule`), held on the `LockOrigin` and on the document's `ProjectDependencies`, not written. New `assemble/spdx3/_dep_version_conflict.py` (moved out of `deps_installed.py`, with `ruled_conflict` added to `core/field_conflict.py`), `core/locked_conflict.py`; edited: `deps.py`, `_dep_groups.py`, `_document_locked_deps.py`, `document.py`, `core/lock_origin.py`, `extract/lock/_pins.py`, `_uv_graph.py`, `_common_warnings.py`, `common.py`, `cascade.py`, `extract/project/pyproject.py`; the fixture `tests/fixtures/projects/dependency-pin-conflict/` (8.0a's second) |
| 8.1c | licences: C1 writes from step 7's typed `ConflictRecord` | none, proved | PR 7.2 merged (it carries the statements to `build_license_elements`; [agreement-conflict.md](../wiring-step-7/agreement-conflict.md#what-each-site-lacks-for-the-ruled-forms)) | **no**: `assemble/spdx3/deps_license.py`, `_deps_license_files.py`, `src/pitloom/_embed_overlay.py` (step 7's files) |
| 8.2a | **Built** ([as built](../../../implementation/provenance-taxonomy/wiring-step-8/metadata-conflicts-as-built.md)). `conflict/2` for project metadata (C2), its records under `Annotation-conflict-<n>` (ruled: Q4; so in 8.2b and 8.2c for theirs); docs page section; CHANGELOG. Ruled for 8.2, placed in the first of the three by this plan: a merge-made candidate's key `fragment` (Q9 b), the `sbom-enrich` `SKILL.md` change (Q11). No `WARNING:` for a fragment's old `conflict/1`: that half of Q9 a is superseded (step 9, Q1) | changes | 8.0a, 8.1a; Q1, Q2 (ruled) | **no** (as 8.1a) |
| 8.2b | **Built** ([as built](../../../implementation/provenance-taxonomy/wiring-step-8/dependency-conflicts-as-built.md)). `conflict/2` for a dependency's version (C3) and the record on `locked_dependency` (ruled: step 5, Q7) | changes | 8.1b; Q1, Q2 (ruled) | **no** (as 8.1b) |
| 8.2c | `conflict/2` for licences: candidates passed over, `grade`, `no_conclusion`, and a `WARNING:` (conflict.md, item 6); each licence candidate inherits 7.3's per-operand change steps (`Resolution-<n>`, `Expansion-<n>`, as `resolution` and `expansion` lists in its record; licences.md, "Licence steps per operand") | changes | 8.1c and PR 7.3 merged; Q1, Q2 (ruled) | **no** (as 8.1c, and `messages/`) |
| 8.3a | `unification/2`: `fragments` becomes `fragment` | changes (merges only) | nothing | **built** in #703 (2026-12-09): `assemble/spdx3/provenance.py` (`build_unification_annotation`: the marker and the JSON key), `docs/fragments.md`, three of the tests of [inventory.md](inventory.md#tests-that-pin-todays-forms) and a new `tests/core/test_fragments_unification_record.py`. This row said "`fragments.py` (one call)": wrong, the builder's parameter keeps the name `fragments`, so the call is as it was |
| 8.3b | (two property names in the record, `label` and `archive_content`, are singular already: step 3's output change, 717, owner 2026-12-09) `artifact-metadata/3`: the keys `value_type`, `truncated`, `truncated_key_count`, `truncated_key`; `maxEntries` goes (the run record's `reader_field_limit`, ruled for step 3); `maxMetadataBytes` becomes a run-record setting `<what>_<dimension>` (name proposed: `source_metadata_size`); the builder checks whether `truncated` and `truncated_key_count` are derivable from `truncated_key` and drops them if that list is never cut (the check agreed, its outcome not ruled) | changes (model SBOMs) | Q8 (ruled: B); PR 3.4 merged (it writes `reader_field_limit`) | **built** (2026-12-24), with its schema: [artifact-metadata-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-8/artifact-metadata-as-built.md) |
| 8.3c | `enrichment/2` in the shape of a `fields` statement: `field`, a map from field name to claim record; no `before`, `role` or `change` list (ruled: Q7) | changes | PR 3.3 merged (the claim form of W17's entries); Q7 (ruled) | **built** (2026-12-23), with its schema: [enrichment-record-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-8/enrichment-record-as-built.md) |
| 8.4 | a record at the selections with none (conflict.md's 7, the measured page's 6, the measured value against a stated one) | changes; at the 7 rows no value written today is lost (ruled: Q5, A: `tie-break`, and `source-order` for ONNX's repeated key and configured fragments) | Q5, Q9 (ruled); 8.2a; each site's area merged (3.3 for ONNX, 4.2, 5.2, 7.3, 6.2 for a Hub card against its files) | **no**, but `fragment-conflict` (`assemble/spdx3/_fragments_props.py`) touches no area's files and can go first after 8.2a |
| 8.5 | the run-record points (ruled: Q6, A): an element in at most one scope; in two that differ it leaves both, its entries are written out, with an `INFO:` line | changes (merges only) | Q6 (ruled); PR 2.4 and 3.4 merged | **built** (2026-12-24): [one-run-record-scope-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-8/one-run-record-scope-as-built.md) |

Q1 is ruled B: 8.2a, 8.2b and 8.2c are three PRs, by area. Not a
PR of this step (ruled: Q4): the ids of the other record kinds
(`fields`, `run`, `enrichment`, `artifact-metadata`) move to
`Annotation-<kind>-<n>` together, in one step 9 PR.

### Merge points with work in progress

- **PR 4.2** changes what `metadata.provenance` holds for the project
  fields, and C2 copies that string into each candidate's `source`
  (read: `_installed_reconcile.py:88`, `static.provenance[...]`). So
  4.2 moves the `source` text of today's `conflict/1` unless it keeps
  the old string for it; step 4's page lists the conflict `source` as
  kept in 4.1 (its pull-requests.md, about line 116) and says nothing
  for 4.2. 4.2 also drops the `requires_python` record (ruled, Q8
  there). Its sweep must class both.
- **PR 5.2** does the same for C3: `dep_provenance` and the lock's
  string are the candidates' `source` (read: `deps_installed.py:265`,
  `_resolve_dependency_with_conflict`).
- **PR 7.2** builds the typed licence record and keeps `conflict/1`
  (its plan); 7.3 moves the licence entries to the package. 8.1c and
  8.2c come after; the passed-over candidates 7.2 tests are written by
  8.2c (case 6b loses its `conflict/1` until then: licences.md).
- **Step 3** holds `extract/ai_model/` (ONNX, a site of 8.4) and W17
  (the card's entries the enrichment record repeats).
- **The run-record work** (2.4, 3.4) holds `_run_record*.py` (8.5, and
  8.3b if the limits move).

## Proof per pull request

Every PR: the linters of AGENTS.md, the touched tests between rounds,
the full suite once at Gate A, 100 % line and branch coverage of every
changed file by real tests (no mock of the printer, the checker or the
merge), each new regression test failing on the base tree, mutation
testing of the printer's order and of each producer's winner at Gate B,
the Windows dry run (no path in a record; the fixture projects' files
read on Windows), message checks where a line changes.

| Check | 8.0a | 8.0b | 8.1a-c | 8.2a-c | 8.3a-c | 8.4 | 8.5 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| content sweep, `main` against the tree | byte-identical, all cases with the new ones | byte-identical; the hostile case differs only by the escape | byte-identical, SBOM, stdout, stderr, exit status | `--expect-diff`: each base `conflict/1` has one `conflict/2` on the head with the same subject, field and candidate values (as a multiset, `requires_python` excepted in 8.2a if 4.2 has not dropped it); the selected candidate equals the element's own claim, printed alike (Q3); 0 lost | the record's own keys only; values and ids unchanged | every value moved or lost listed per input, those that lost every record first (a reversed reading) | the merges of two records in reach of one element, before and after |
| new tests | round trip printer and parser; the order; checks; the parser gives no record for a statement it cannot read whole, and a record with the checks' problems, never usable, for one that breaks a rule (as built; this plan's, not ruled) | the escape and the note | per site the winner and the rule (pin, range, `setup.py` wins, `setup.cfg` wins, static wins, a licence both declared) | the `Rule` of the element's entry equals the record's `rule` for that slot; a field with a record keeps its entry at `minimal`; the record in all four formats and both levels | per kind, one case each | per site; for `A and B` rules, one case where only A fails and one where only B fails | each fold case |
| schema and SHACL (`loom fragment validate`) | - | the hostile SBOM | - | the changed SBOMs, one merge | the changed SBOMs | the changed SBOMs | the merged SBOMs |
| ids | - | unchanged | unchanged | ruled (Q4): the area's records move to `Annotation-conflict-<n>` and every `Annotation-n` minted after them moves, once per area PR; the sweep lists each move | unchanged | ruled (Q4): a new record is `Annotation-conflict-<n>`, no `Annotation-n` moves | unchanged |
| determinism | - | - | two runs, two listing orders | two runs, two orders, two fragment orders of a merge | the same | the same | the same |
| merge across | - | - | - | a `conflict/1` fragment into a `conflict/2` base and the reverse: both pass, with no line about the old form (Q9 a as superseded) | an old `unification/1` passes (8.3a: tested, #703) | - | - |
| `scripts/manual_cli_checks` | - | - | `--only` the area's set | `--only` provenance, setuptools, dependencies, licences | `--only` merge, models | full (`-j 8`) | `--only` merge |

The sweep reads the records as data: one record per (input, subject,
kind, field), its candidates as (value, status, slot, facets), keyed
so that a moved candidate shows. Which `scripts/content_sweep` modules
the reader joins was not decided (8.0a).

## 8.1a as built: the project-metadata sites

Built 2026-12-09, output-neutral. A site is one branch that records a
conflict ([inventory.md](inventory.md#the-sites), C2). Both sites call
one builder, `source_order_conflict` (`core/field_conflict.py`), and
every candidate is made by `claim_candidate` there, the one place the
model change of step 8 Q13 b touches.

| Site | Field | Now | Why |
| --- | --- | --- | --- |
| C2-setuptools (`_setuptools_conflicts.py`, `_record`) | `name`, `version` | typed: `setup.py`'s value `selected`, slot the field name; `setup.cfg`'s `passed-over`; `rule` `source-order` | conflict.md, rule 5 (`setup.py` over `setup.cfg`); the two are one statement |
| C2-setuptools | `license` | left then; typed since 2026-12-23 ([Q14 as built](../../../implementation/provenance-taxonomy/wiring-step-8/rulings-14-18-as-built.md)) | no status fitted; its sides' entries are today's strings, not claims (step 7's) |
| C2-installed (`_installed_reconcile.py`, `_reconcile_conflict_checked_field`) | `version` | typed: the static value `selected`, the installed one `passed-over`, `source-order` | conflict.md, rule 5 (static over installed) |
| C2-installed | `license` | as above | as above |
| both sites on one field | `version` | one record of three candidates when the second comparison has the winner and rule of the record held last; else the second is held apart | a candidate set is every claim for the field (conflict.md, "Definitions"); no record gets a second winner |

Left as today's candidates at either site, whatever the field: a side
whose value is no text or whose entry does not keep exactly one claim;
a claim that states another value than the site compares (until
2026-12-23 also one with a `package`, `change` or `rule`: step 8 Q13 b); a record that
`conflict_problems` reports. None was met in the sweep's corpus for
`name` or `version`.

Ruled 2026-12-21 (B), built 2026-12-23: the status of a licence that stands over
another inside one statement, now
[step 8 Q14](questions-14-to-16.md#step-8-q14-a-licence-over-another-in-one-statement-ruled).

Model: a candidate holds its `Claim`, made at the one construction
(`claim_candidate`, `core/field_conflict.py`). A record that fails its checks falls
back to the untyped form with no log (`:197-200`); harmless today, as
the output is the same either way.

Also as today: a version stated and empty is a candidate with the
value `""`; ruled 2026-12-21, built by #795: it is absent, no candidate
([step 8 Q16](questions-14-to-16.md#step-8-q16-an-empty-stated-value-as-a-candidate-ruled));
`UNKNOWN` as a version was a candidate until
[step 8 Q15](questions-14-to-16.md#step-8-q15-a-placeholder-over-a-real-value-ruled)
was ruled (C) and built (below); `role` is
written `declared` for every candidate; the `WARNING:` line is not
written from the record; a record keeps the order met (the winner
first), not `ordered_conflict`'s; it sets no `element`.

Proof: `content_sweep --project`, `main` at 3fcefee9 against the tree,
offline: 78 inputs, 312 runs per tree (8 the two allow-listed
failures), no difference; every saved SBOM, stdout, stderr and exit
status equal (`diff -r` of the two saved trees; the paths in stdout and
stderr masked by the sweep). 20 of the runs (5 inputs) hold a
project-metadata conflict: 16 `version` records of two candidates, 4
of three, 4 on `name`, and the `license` records of the two new
fixtures. The sweep ends with status 2: its base-coverage check of
`authors`, `urls`, `readme`, `keywords`, `requires_python` (the classes
of PR 4.2) finds no base entry since #707. The scratch inputs were not
run (no `make_scratch.py` in the repository).
A seeded change (winner and loser swapped, the print guard off) on
the three `*conflict*` project inputs gives 16 unexplained differences.
Mutation, by hand: 25 changes to the builder, the join, the printer
and the two sites, 24 caught by the tests; the one not caught is
equivalent (an entry of several claims is also refused by the print
guard). Not run: Python 3.10, Windows and macOS (Linux, Python 3.13
only); `scripts/manual_cli_checks` beyond `1` and `S1` (`2` and `18`
build a project; the `M/project/*` cells include `--trust-model-files`).

## 8.1b as built: a dependency's version

Built 2026-12-09, output-neutral. The rule each site names is the one
the code applies: `_resolve_version` keeps an exact pin over the lock
and the lock over a range it does not meet, and `_dep_claims` already
writes `Rule: explicit-pin` on the standing claim for both (ruled: step
5, Q2 A, the owner accepting that a lock over a range is
`explicit-pin`).

| Site | Now | Why |
| --- | --- | --- |
| C3-pin (`_dep_version_conflict.py`, `build_dependency_version_conflict`) | typed: the pin `selected` in the slot `version`, the lock's version `passed-over`, `rule` `explicit-pin`; the record's field `version` (Q2 e), `conflict/1` still says `dependency_version` | conflict.md, rule 4 |
| C3-range (the same) | typed: the lock's version `selected`, the range `passed-over` with `value_type: specifier` (Q2 e); held in the order written (the range first) | rule 4, as step 5 Q2 A reads it |
| C3, the strings of one package (`group_version_conflicts` until 8.2b, now `version_conflict`, in place of `merge_conflict_candidates`) | one record of every candidate when the winner and rule agree (two ranges: three candidates); two spellings of one pin (`==1.15`, `==1.15.0`) are two records, so no record has two winners; printed as before, each candidate once | `with_conflict`, as 8.1a |
| C3 with an entry that keeps no one claim (a declared list read from two files; a library caller's string; the default lock label) | today's candidates (`UntypedConflict`) | no claim to make a candidate from |
| several versions, lock reader (`_pins.py`, `_uv_graph.py`, noted while the cascade or `_try_read_poetry` reads: `several_versions_entries`) | typed, held on `LockOrigin.several_versions`, built by `lock_conflicts`: each release a candidate `passed-over`, no slot, `rule` `no-rule`, value `name==version`, sorted | conflict.md, "Sites of rules 9 and 10" (`no-rule`); step 5, Q7 A |
| several versions, the document (`_dedup_and_locked_versions`) | typed from the lock entry's one claim, held with the reader's on `ProjectDependencies.locked_conflicts` | the same |
| several versions, not held | a `uv.lock` entry with no version (Q16); a `requirements.txt` refused whole (no lock is used); an entry of today's form | |

Held as today then: [Q15](questions-14-to-16.md#step-8-q15-a-placeholder-over-a-real-value-ruled)
(`six===UNKNOWN` stood over the lock; ruled 2026-12-22, "UNKNOWN never
conflicts": the lock's version stands, no record, built by #796:
[questions-17-to-18.md](questions-17-to-18.md)), [Q16](questions-14-to-16.md#step-8-q16-an-empty-stated-value-as-a-candidate-ruled)
(the uv entry with no version; ruled 2026-12-21: absent, no
candidate, built by #795), and ruled 2026-12-21: [Q17](questions-17-to-18.md) (a
`locked_dependency` candidate's value;
[built](../../../implementation/provenance-taxonomy/wiring-step-8/candidate-holds-claim-as-built.md)
2026-12-23), [Q18](questions-17-to-18.md)
([built](../../../implementation/provenance-taxonomy/wiring-step-8/rulings-14-18-as-built.md) 2026-12-23;
a pin that agrees with the lock beside a range that does not: the
record selected the lock's candidate, the entry is the pin's claim).
For 8.2b (Q3): the `selected` pin is the list's claim as read, the
element's entry that claim `parsed` with `Rule: explicit-pin`; the
record keeps the order written, not `ordered_conflict`'s.

Proof (offline, Python 3.10, macOS; base `git archive origin/main src`
at 51f218ee): `content_sweep --dependencies` 79 inputs, 316 runs per
tree, 0 differences; the content sweep 151 runs, 0 files different;
`loom project --creation-datetime 2026-01-01T00:00:00Z`, default and
`detail = "full"`, `format = "both"`, on the three conflict fixtures
and six scratch projects (a pin; a range; two ranges; two spellings of
a pin; a list from two files, untyped; `===UNKNOWN` and a uv package at
two versions): SBOM, stdout, stderr and exit status byte-identical (18
of 18).

## Q15 C as built

Built 2026-12-09, output-changing: a project's version stated as
`UNKNOWN` is no version in any format, with one `INFO:` when nothing
better is read. Tables and proof:
[placeholder-version-as-built.md](../../../implementation/provenance-taxonomy/wiring-step-8/placeholder-version-as-built.md).

## Docs, skills, CHANGELOG, catalogue

| PR | Docs | Skills | CHANGELOG |
| --- | --- | --- | --- |
| 8.0a | none (a working doc for the sweep, as `content-facts-sweep.md`) | none | none (tests and a script) |
| 8.0b | none | none | one bullet: a control or bidi character in a conflict value is escaped |
| 8.1a-c | none | none | none |
| Q15 C | `metadata-provenance-project.md` (Conflicts), `cli.md` (setuptools), the message reference (`project-version-missing`) | the generated message references only (no skill quotes the case) | two bullets |
| 8.2a-c | `metadata-provenance.md` (the conflict section), `metadata-provenance-licences.md` (8.2c), `dependency-sources.md` (8.2b), `message-codes-metadata.md` if a line changes | `sbom-enrich/SKILL.md` changes (ruled: Q11): the skill reads `conflict/2` before it proposes a value for a field that has one, and says so in its report | one bullet for the record, merged across 8.2a-c |
| 8.3a | `fragments.md` | `sbom-enrich/references/examples.md` read again | one bullet |
| 8.3b | `metadata-provenance-artifact-metadata.md`, `metadata-reading-back.md`, `ai-model-formats-fields.md` | `sbom-generate/references/known-limitations-ai-models.md` and the pages of [inventory.md](inventory.md#docs-and-skills-that-show-the-old-forms) | one bullet |
| 8.3c | "What an enrichment run added" in `metadata-provenance-model-claims.md` (`metadata-provenance.md` is at its size limit, and links to it) | the grep and the fresh read (below); no skill quotes a key of `enrichment/1` (measured 2026-12-09) | one bullet |
| 8.4 | each site's page (`fragments.md`, `dependency-sources.md`, the model pages) | each message the skills quote, if a line changes | one bullet per area |
| 8.5 | `metadata-provenance.md`, "The run record" | none | one bullet |

Ruled with Q7 for every PR that changes a record's shape (8.2a-c,
8.3b, 8.3c, the step 9 id PR): a `grep` of `skills/` and a fresh full
read of `skills/sbom-enrich/SKILL.md` and its references, in the same
PR.

Catalogue (proposed): the licence conflict of 8.2c reuses
`metadata-conflict` with a new line before a new code ("reuse an
existing code first", AGENTS.md); `fragment-conflict`,
`dependency-pin-conflict`, `lock-entry-conflict` and
`metadata-conflict` keep their lines; a line for 8.5's fold, `INFO:`
(ruled: Q6). No line for a fragment's old `conflict/1` (the
`WARNING:` of Q9 a is superseded: [step 9, Q1](../wiring-step-9/questions.md)).
The message reference is regenerated with each change. A gap of the
format (SPDX 3 has no property for a rival value) is checked against
`working-docs/design/sbom-format-gaps.md` in 8.2a: none was there, so
[FG-47](../../sbom-format-gaps-provenance.md) was added.
