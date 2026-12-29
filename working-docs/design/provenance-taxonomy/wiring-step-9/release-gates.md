---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: the release gates

See also: [final-switch.md](final-switch.md) (the plan),
[pull-requests.md](pull-requests.md) (which PR meets which gate),
[inventory.md](inventory.md), [questions.md](questions.md)
(and [Q7 to Q11](questions-7-to-11.md), [Q12 to Q19](questions-12-to-18.md)),
[release-checklist.md](../../../implementation/release-checklist.md)
(the procedure of every release; this page adds to it, it does not
replace it),
[testing-and-review-policy.md](../../../implementation/testing-and-review-policy.md)
(Gate A, Gate B, the pre-release review).

Ids: a gate is `RG-` and a letter for its section; the bare ids (`L1`,
`V1`, `C1`, `K1`, ...) are [inventory.md](inventory.md)'s, and `D`, `A`,
`G`, `P` are [deferred.md](deferred.md)'s.

Everything on this page is **proposed** unless a ruling is named. The
owner ruled on 2026-12-09 only that there is no release candidate (Q9 c).
This plan's own reading (not ruled): where a gate below says "release
candidate" it means the commit that will be tagged. A
gate is a statement that can be checked, with the command or the read
that checks it. The release is made by the owner; this plan prepares
the notes and the target commit and never creates a release.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included ([removal](removal.md)). What
> follows about those forms is history.

## Before step 9's removal starts

| Gate | Check |
| --- | --- |
| RG-E1. Every output PR of steps 2 to 8 is merged: 2.4, 3.3, 3.4, 3.5, 4.2, 5.2, 6.2, 6.3, 7.2, 7.3, 8.2a to 8.2c, 8.3a to 8.3c, and 8.4 and 8.5 or their deferral ruled | `git log` on `main`; each step's page |
| RG-E2. No area writes an old entry | the report script of PR 9.0a prints 0 callers of the old builders outside the files step 9 owns |
| RG-E3. On the sweep corpus no statement holds a `legacy` map and no comment holds the old prefix | the content sweep, every case, both detail levels and both formats |

RG-E2 and RG-E3 are the proof that the writer-side removal changes no byte.

## Code

| Gate | Check |
| --- | --- |
| RG-C1. None of the items of [inventory.md](inventory.md) is left, or each one left has a line saying why | a test asserts 0 for the names of L1 to L7, V1 to V5, C1, K1 to K3 (inventory ids) in `src/pitloom` (by `ast`, not by text, so a docstring does not count); the report script for the rest |
| RG-C2. `core/claim` exports no `Legacy*` name; no module of `src` is named `legacy*` | `python -c "import pitloom.core.claim as c; print([n for n in c.__all__ if 'egacy' in n])"`; `git ls-files src` |
| RG-C3. One comment prefix, one `fields` reader, one encoder | read; `tests/test_schema_markers.py` lists the markers written and nothing else under `SCHEMA_BASE` |
| RG-C4. A fragment of 0.25.2 merges without an error, and its notes stay as text, which nothing reads (changed by the owner's ruling of 2026-12-29, [removal.md](removal.md#nothing-reads-0252); before: a credential in an old-form line or statement is still found) | `tests/scripts/test_old_form_corpus_merge.py`, on files made by `v0.25.2`; `tests/export/test_spdx3_credentials_old_form.py`: the credential check treats an old one as the same text of another tool. Met |
| RG-C4b. The three ruled renames are done on every surface (inventory X1 to X3): no `--content-type-method`, no fragment `role` or `ROLE=`, no `DatasetReference.role` | `grep`; the option matrix (`scripts/manual_cli_checks/_matrix_plan.py`), `skills/`, `docs/` |
| RG-C5. The file size limits hold after the removal; a module emptied to a few lines is folded into its neighbour | `tests/test_file_size_limits.py` |
| RG-C6. A value with a `\|` reads back as written from the JSON record (kept as read) and from the comment line (written `\u007c`), and forges no segment (D13; Q13, ruled 2026-12-09, built in 9.2b); a literal `\u007c` in a value survives (the backslash is escaped first) | a round-trip test per form, with a hostile value (`a \| Basis: measured`), a newline and a repeated input; the cumulative sweep lists each value that changed |
| RG-C7. Every reason written has its class beside it (`reason_class`, `Reason-Class`), in claims and in source outcomes; a test pins each reason to its class (`REASON_TO_CLASS`); no class is written without a reason, nor a reason without its class (ruled 2026-12-09, Q12, C; this gate is this plan's) | a test over the writers and the printers; the sweep corpus holds no reason without a class |

## Names

Ruled (2026-11-28, README.md rule 10): a released term is never
renamed or reused. So before the tag:

| Gate | Check |
| --- | --- |
| RG-N1. A ledger of every name the release writes: each key of a claim string and of each JSON record, each closed-list value (`core/claim/_vocab.py`), each technique (`_techniques.py`), each reason (`_reasons.py`), each run-record setting and default, each marker, each field name | generated from the code by the script of PR 9.5a, with a `--check`; one row per name: the page and date that rule it, or "taken, not ruled"; the reason classes are rows too (Q12). Built 2026-12-24, not in CI yet: [the ledger](../name-ledger/README.md) |
| RG-N2. No row says "taken, not ruled" or "proposed" | the owner's sign-off on the ledger (Q6, ruled: one pass over the "taken" rows); includes the class names (Q17) and the classes of `address-refused` and `entry-unusable` (Q18), ruled 2026-12-09; [deferred.md](deferred.md#proposed-names-still-not-ruled-as-found) has a sample of what it held. The owner accepted the 291 names taken and the 7 proposed on 2026-12-25; a name the code has taken since is a row again. Not on that list: the SPDX property names a merge gives the field of a conflict record |
| RG-N3. Every term has a one-sentence definition (README.md, rule 5); ruled (Q6 b): a definition gates the release; the decision question, the example and the mapping follow on the roadmap, with an owner | a test over the registries |
| RG-N4. The mapping set uses the ruled namespace and has no placeholder prefix under `pitloom.dev` | `grep -c 'pitloom.dev' mappings/pitloom-provenance.sssom.tsv` is 0 (today 5 lines: measured) |
| RG-N5. Each open point of [deferred.md](deferred.md#open-points-no-step-holds) is answered or marked "open on purpose" with the owner's date (P1 to P12: the picks ruled, Q8) | read |
| RG-N6. The checks of P5 to P8 are in the brief of the PR that adds the second default (5.2 or 6.2) and hold on `main` (said by the session with the picks, accepted by the owner, Q8; the gate is this plan's own) | read the brief and the tests of that PR |

## Schema and version markers

| Gate | Check |
| --- | --- |
| RG-S1. Each marker written resolves at its address, in the form Q4 rules | after the docs build: the page or file exists for `fields/2`, `run/1`, `conflict/2` and step 8's three; a test compares the list with `SCHEMA_BASE` users |
| RG-S2. The published schema accepts every statement of the sweep corpus and refuses one seeded fault per record kind | the generator's `--check` and a test; the format's own validator where one exists (a JSON Schema validator is a new test dependency: ask first, AGENTS.md "Boundaries"; this plan's reading of the owner's words on Q4, not ruled) |
| RG-S3. The version rule of Q5 (ruled: a new setting or closed-list word keeps the version, an older reader skips it with one `INFO:`; a new or changed key is a new version) is on the user page, and this release ships the skipping | read; a test that a merge adopts a record with an unknown setting and says one `INFO:` |
| RG-S5. After the restart (ruled: Q16, A): no marker and no comment-line kind above version 1 is written | a test over the `SCHEMA_BASE` users and the comment prefixes (inventory M8, both copies of the prefix literal); the sweep corpus gives 0 lines with a higher number |
| RG-S6. No version 1 marker under the present host, and no comment prefix, equals a form 0.25.x released | verified by 9.4c on SBOMs made by `v0.25.2` (0.25.x wrote under the old host `pitloom.dev`: to verify, not asserted here) |
| RG-S4. Every SBOM of the corpus validates against SPDX (schema and SHACL) | `loom fragment validate`, as each step's proof; the publish workflow's hard gate stays |

## Docs

Pages that describe provenance (read: `mkdocs.yml:54-58` and the
`grep` of [inventory.md](inventory.md#old-terms-in-messages-docs-and-skills)):

| Gate | Check |
| --- | --- |
| RG-D1. `docs/metadata-provenance.md` and its three sub-pages describe one form: no `legacy`, no `fields/1`, no old string as current output | a fresh read in full against a real SBOM of the release candidate; `tests/test_docs_examples.py`, `tests/test_docs_reading_back.py` |
| RG-D2. `docs/metadata-reading-back.md` states the lookup of a default for a consumer (default-lookup.md, Open 1: "a rule for consumers and for the user page") | read |
| RG-D3. `docs/fragments.md` says what a merge does with old-form input (ruled, Q1: kept as text, not read, nothing said) | read |
| RG-D4. No page under `docs/` shows an old-form entry: the patterns of the inventory give 0 lines, a page title aside | the `grep` of the inventory, run again; kept as a drift-guard test if cheap |
| RG-D5. The message reference is generated from the catalogue | `python scripts/generate_message_reference.py --check`; `python -m scripts.message_inventory --check`; `pytest tests/messages tests/test_message_ratchet.py` |
| RG-D6. `docs/` links nowhere into `working-docs/` | `tests/test_docs_links.py` |
| RG-D7. The format-gap ledger has an entry for each stretch the final forms make (hazard 13) | one read of `working-docs/design/sbom-format-gaps.md` against the ledger of names |
| RG-D9. The user page describes the hash comments that stay free text (the Merkle-root text and the Git LFS pointer text; ruled 2026-12-09, Q15, A) | read |
| RG-D8. `README.md`, `docs/index.md`, `docs/configuration-subtables.md` (`schema`, `detail`, `format`) agree with the release | the docs staleness sweep: every spelling, `Last-Modified`, cross-references |

## Skills

| Gate | Check |
| --- | --- |
| RG-K1. Each `SKILL.md` and reference file is read in full against the release candidate's real output, by a session with fresh context | the AGENTS.md rule: a skill has no tests |
| RG-K2. The enrichment skill writes the form Q3 rules; `docs/agent-skills.md:187-188` says the same | read; one fragment written by following the skill, merged, validated |
| RG-K3. Every message a skill quotes is the catalogue's | `tests/messages` (the quote drift guard) |
| RG-K4. Each skill's check runs on a legitimate input and does nothing where it should do nothing | by hand, as AGENTS.md asks |
| RG-K5. No frontmatter `description` names a form that is gone | `tests/test_skill_frontmatter.py`; a read |

## Sweeps

| Gate | Check |
| --- | --- |
| RG-W1. **Cumulative sweep**, `v0.25.2` against the release candidate, over the union of every step's corpus (content, model, project, dependency, remote through the loopback fakes, licence, merge), both detail levels and both formats, pinned time | a report: every record of the base has a counterpart or falls in a class a ruling names (a field no element holds, a measured hash's own entry, ...); **every input that lost every record is listed first**; counts for the owner |
| RG-W2. Values, relationships and `verifiedUsing` differ only where a ruling changed a value (the licence reading of 7.2, the download location of 6.2, a version `unknown` dropped, ...) | the same report, by class, each class with its ruling |
| RG-W3. Ids: each id that moved has its cause (the document id seed of 9.4a, the record ids of 8.2 and 9.4b, an id renumbered by a record that came or went) | the report lists moved ids per input; the CHANGELOG says "ids change once" (hazard 1) |
| RG-W3b. Every Pitloom record's id has the form ruled in step 8 Q4 (`Annotation-<kind>-<n>`; inventory X4; owner, 2026-12-09, [step 8, questions.md](../wiring-step-8/questions.md)), and a run record moved onto a merged document has the ruled form `Annotation-run-<16 hex>` (Q14 c, ruled 2026-12-09), a fresh run `Annotation-run-1`; no bare `Annotation-<n>` of Pitloom's is left and no `RunRecord-` | a test over the corpus; the two id changes (X4 and the seed, G1) are in the one release |
| RG-W4. The removal PRs are byte-identical on the whole corpus | the content sweep, `main` against the tree, two runs, two listing orders |
| RG-W5. The probe corpus of old-form input (fragments and SBOMs made by `v0.25.2`, and by `main` at a commit between step 2 and step 8) through `loom merge`, `loom fragment validate` and the credential scan | after the reader-side removal (ruled, Q1: no old-form reader and no line): old-form input does not crash a merge, `loom fragment validate` or the credential scan, and is kept as text. Not ruled: whether `loom fragment validate` says anything about an old-marker statement |
| RG-W6. Determinism: two runs, two listing orders, two fragment orders of a merge | byte identity |
| RG-W7. The licence sweep and the adoption sweep still run (`scripts/licence_sweep`, `scripts/licence_adoption_sweep.py`) | their own baselines; each reads the new form only on the head side |

The base side of RG-W1 and RG-W5 needs a reader of the old forms after
`src` has none: it lives in the sweep scripts (inventory T7), marked
as the one place old forms are still parsed.

## Tests and review

| Gate | Check |
| --- | --- |
| RG-R1. Gate A on each PR: the full suite once (`-n 4` at most), every CI linter with CI's command, each new regression test failing on the base tree, branch coverage of changed files | testing-and-review-policy.md |
| RG-R2. Gate B on each code PR: mutation testing of what it changed | for 9.3 a mutation run proves little on deleted code: instead each deleted branch is shown unreachable first (RG-E2, RG-E3) |
| RG-R3. **A mutation pass over what the release freezes**: `core/claim/_string.py`, `_fields.py`, `_check.py`, `_check_conflict.py`, the JSON printers of the conflict and run records, the merge's run-record check | survivors triaged before the tag; this is apart from the roadmap's mutation backfill, which comes after the tag (ruled, Q9 b) |
| RG-R4. Manual CLI checks, the full run | `.venv/bin/python scripts/manual_cli_checks -j 8`; `_checks_loom.py` (`_expect_sizes`) and `_checks_setuptools.py` read the final forms (hazard 8; step 8's inventory) |
| RG-R5. Windows: the full suite on every OS for the head of each code PR and for the release candidate | the label `test-all-os`, set after the runs start; each leg's count is the full suite's; a Windows dry run of every new path test; a source label that is a path is project-relative POSIX on every OS (handover-0-25-2.md, "Still open") |
| RG-R6. One fixture's SBOM is byte-identical between the Linux and the Windows leg | proposed; whether a CI job compares across legs today was not checked |
| RG-R7. The pre-release review | as `pre-release-review-0.25.2.md`: sweep agents by area, then the linters and tests run by the session itself |
| RG-R8. A fresh-context sweep of the whole change since `v0.25.2` for leftovers the inventory's patterns miss | one session, read-only, the brief carrying the rules |

## Version and CHANGELOG

| Gate | Check |
| --- | --- |
| RG-V1. The release number: 0.26.0 (ruled, Q9 a). Read: six catalogue lines already say `since="0.26.0"` and a comment names 0.26.0 (`messages/_fragments_merge.py:154`) | every line added since `v0.25.2` carries the release's number; the reference regenerated |
| RG-V2. `CHANGELOG.md`, `[Unreleased]`: the per-PR bullets of steps 2 to 9 compacted by topic, with a fidelity check by a second session; it says that the provenance form changed as a whole, that earlier statements are not read, that ids change once, and names the user page | `tests/test_changelog.py`; ~160 characters a bullet, PR links |
| RG-V3. The version bump: every spelling, without raising the skills' floors by a blanket replace | `scripts/check_version_consistency.py`; a backup first |
| RG-V4. `roadmap.md`: the taxonomy item closed, the left-outs of steps 4 and 5 and A1 to A4 of [deferred.md](deferred.md) filed as items | read |
| RG-V5. The step pages move from `working-docs/design/` to `implementation/` where they describe what was built | the AGENTS.md rule for `working-docs/`; its own docs PR after the tag |
