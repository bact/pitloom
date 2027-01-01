---
Created: 2026-12-23
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the output change, the plan

See also: [output-plan-reading.md](output-plan-reading.md) (PR 7.2) and
[output-plan-form.md](output-plan-form.md) (PR 7.3) (each pull request:
files, before and after, tests, risks), [licences.md](licences.md) (the plan of
2026-12-08, which this page brings up to date), [questions.md](questions.md) (Q1
to Q7, ruled), [typed-claims-built.md](../../../implementation/provenance-taxonomy/wiring-step-7/typed-claims-built.md) and
[typed-claims-rest-built.md](../../../implementation/provenance-taxonomy/wiring-step-7/typed-claims-rest-built.md) (what PR 7.0 and 7.1
built), [step 8's pull requests](../wiring-step-8/pull-requests.md) (8.1c and
8.2c wait for this).

**Status:** a plan; nothing here is built. Written 2026-12-23 on `main` at
c41daec with LicenseID 0.10.4 installed. Two words mark each example: **run**
(the output of a command on that tree) and **expected** (not written by Pitloom
today). An expected claim string comes from the typed modules, run by hand,
unless the text says "by hand". The page was read a second time against the
code the same day, with the working tree of `licence-families` (not committed
then); what that added is marked "second reading".

PR 7.2 (the reading) becomes seven pull requests and PR 7.3 (the form) four.
**Start with 7.2a**: it changes no output, every later slice needs it, and it
ends the hand-over that the old pages call "Site 1". It waits for one thing, the
merge of the `licence-families` branch.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](../wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

## The slices

| PR | What | Output |
| --- | --- | --- |
| 7.2a | the statements travel from the readers to the element builder; the sweep reads claims | none, proved |
| 7.2b (built) | the root concludes: project directory, Hatchling hook, sdist, `embed-wheel` | licence relationships, rule names |
| 7.2c (built) | a dependency concludes, by the same rules | the same, for packages |
| 7.2d (built) | the settings: the variant (D1), a dependency's licence files (D11) | only when set |
| 7.2e | the outcome of each root licence file: the `INFO:` line, a custom text, a Git LFS pointer; one rule for file names | stderr; a declared text |
| 7.2f (after 0.26.0) | a wheel's own licence files, a model folder's | new declared and concluded licences |
| 7.2g (after 0.26.0) | a Hub model's licence files beside its card | the same, and more requests |
| 7.3a | claims with `Agrees` on the package, none on the licence element or the relationship | provenance entries |
| 7.3b | the same for models, datasets, file tags, copyright notices; today's printer deleted | provenance entries |
| 7.3c (built) | source outcomes of a licence reading | records added |
| 7.3d | `Resolution-<n>` and `Expansion-<n>` per operand | change steps |

Order: 7.2a, 7.2b, 7.2c, then 7.2d and 7.2e in either order, then 7.3a to 7.3d
(7.3c, 7.3d in either order). 7.2f and 7.2g (both need 7.2e) come after 0.26.0
(decided 2026-12-25). 7.3a needs 7.2b and 7.2c only, so the form need not wait
for the Hub; 7.3c needs 7.2e. `main` is consistent after each: a slice moves
whole routes, never half of one record. No release leaves `main` before step 9
([content-facts.md](../wiring-step-2/content-facts.md)), so the forms between
two slices reach no user.

## What the old pages have out of date

Checked in the code, by name.

| Old page | Said | Today |
| --- | --- | --- |
| licences.md, "PR 7.3"; no-record.md | the `fields/2` maps are `fields`, `sources`, `stand_ins`; there is no writer | `fields_statement` (`_provenance_encoders.py`) writes `field`, `legacy`, `stand_in` and the list `source_outcome`; `emit_provenance(source_outcome=)` takes outcomes |
| agreement-conflict.md; licences.md, PR 7.0 item 4 | the claim model has no `agrees` | `Claim.agrees` and `Agreeing` are built and one writer uses them (`enrich/provenance_kit/_enricher.py`) |
| typed-claims-built.md, open question 5 | the encoder takes strings, not claims, so `Agrees` loses its facets | solved: `ClaimEntry` (`core/claim/entry.py`, made by `claims_entry`) keeps the claims, several for one field; the record holds each entry of `agrees` whole |
| licences.md, "Scope" | W12, W15 to W17 wait for steps 3 and 6 | those steps are merged and left the licence in today's form on purpose: `record_licence_claim` (model files), `_resolve_license` (Hub), `enrich/readme.py`. They are in 7.3b |
| licences.md, status | W18 and W19 wait for a rewrite of the Hub dataset code | rewritten (`extract/dataset/licence.py`, one reader for all datasets), still plain strings (`field_provenance`) |
| licences.md, "Licence steps per operand" | the typed result carries no operands | it does: `ResolvedOperand` in `DeclaredResolution`, kept as `LicenseStatement.resolution` |
| licences.md, codes; no-record.md, 7b | `CATALOGUE_TO_REASON` maps to `over-cap` | reasons are `over-<setting>` (`setting_reason`, `core/run_settings.py`); the licence cap (`license-detection`) still has no setting of the run record |
| no-record.md, 7a | reason `outside-project` exists | taken out of the vocabulary; it returns with its writer (R-76): 7.3c |
| questions.md, Q3 | the LFS line needs a code | the family `lfs-pointer` exists (`messages/_lfs_pointer.py`); 7.2e reuses it or adds a variant |
| agreement-conflict.md, sites 1 and 2 | roles are fixed words, both sides compared | the role comes from the claim (`entry_role`, #775); `UNKNOWN` and `NOASSERTION` never conflict (#796) |
| reconcile-0-25-2.md; plan-inputs | LicenseID has no family data | 0.10.4 has `in_family()` and `family_of()`; the `licence-families` branch uses them (below) |
| writers.md | nothing of a placeholder at the root | `apply_in_package_license` gives a placeholder way to the file, with an `INFO:` (`metadata-no-effect/placeholder`); 7.2b must keep it |
| licences.md, "Before" examples | `Tool: licenseid==0.10.1` | the same form, now with the installed version |

Still true: nothing Pitloom writes calls `read_statement`, `conclude` or
`conclusion_claims`; `conflict/1` is written by `emit_licence_conflict`
(`_license_second.py`), called from `build_license_elements`. The rest of PR 7.0
item 3 is built (7.2a, first part).

## What 7.2 takes over from `licence-families`

The branch was in work when this was written. Read: its plan
(`working-docs/implementation/licenseid/licence-families-built.md`, in its own
tree), its new modules and its diff of the typed modules; the typed modules
were run once on its tree (second reading). It makes a member the conclusion
when the project states only its family, with the note `Narrowed-From: BSD
License`. LicenseID's floor becomes `>=0.10.4,<0.11`.

| On the branch | In step 7 |
| --- | --- |
| `extract/_license_family.py`: `named_family`, `in_named_family`, `narrowing`, `Narrowing` | stay: the typed `relate()` asks the first two |
| typed: `statement_family` (`_license_relation.py`); `relate()` is `silent` at the member, `differs` at the family; `conclude()` gives rule `narrowed`; `statement_claims` gives the family a claim of its own (`Value: BSD License`) | stay; 7.2b and 7.2c call them, so the rule needs no code of its own. Run: `BSD License` beside the BSD-3-Clause text gives two declared claims and `Rule: narrowed`, no conflict record: option A of question 4. Beside an expression of several licences the relation is `unknown`, the family is left out and the expression concluded |
| `assemble/spdx3/_license_second.py` (`differ`, `family_of_sides`, `relate_pair`, `emit_licence_conflict`) and `_license_relationship.py` (`build_license_relationship(narrowed=)`), both moved out of `deps_license.py` (495 lines after) | 7.2b ends their use for the root, 7.2c for a dependency; left: the `conflict/1` writer that 8.1c takes |
| a dependency with a family and its member: two declared, no conflict, a `hasConcludedLicense` to the member | 7.2c keeps the three relationships; the conclusion comes from `conclude()` |
| the note on the licence relationship, never on the licence element (`split_narrowed_from` in `get_or_create_license_element`; comment and Annotation, kept at `minimal`) | no longer written, 7.2b for the root and 7.2c for a dependency: the conclusion's claim says `Rule: narrowed` and the family is a declared claim beside it (question 10) |
| `extract/project/_licence_family.py`, `settle_family` (the manifest against the installed metadata, `setup.py` against `setup.cfg`): the member becomes `license_name`, its entry gets `Narrowed-From`; the same in `core/dataset_merge` | stay through 7.2, so the key, `tag_narrowed_from`, its row in `_legacy_labels.py` and its test in `_is_high_signal` stay too; 7.2a keeps both sides' statements; 7.3a (project) and 7.3b (dataset) turn the note into claims |
| the message `license-ambiguous/family` (`INFO:`, `say_project_family`, `say_dataset_family`), said at those two sites only | stays as it is; no line is added for a root or a dependency |
| its open points A to D | A (`License: BSD` beside the classifier) and B are the branch's; C (the level `member` for two ids of one family) changes typed results only; D (where the note sits) ends with question 10 |

If the branch merges after 7.2a, only the comparison's files differ; if it does
not merge, 7.2b keeps `BSD License` as a value that names no licence, and the
case of question 4 stays wrong.

## Results the old plan did not see

Found by running the typed modules over the 143 distributions installed here
(one run, a scratch script, no family data in the typed route).

**1. A licence stated with a name nobody knows would vanish.** The old expected
counts say "0 lost", from a corpus with no such root. **Run:** `license = {text
= "Proprietary"}` with no licence file gives `hasDeclaredLicense` to a custom
text today. The typed route gives only an outcome, `names-no-license`: no
relationship. The same for the dependency ply 3.11 (`License: BSD`, no licence
file). The ruling of 2026-12-08 is about such a value *beside a licence file*
([conflict.md](../conflict.md)). Question 1.

**2. A classifier that states the variant is not heard.** **Run:** fickling has
the LGPL 3 text as its `License` header and as its file, and the classifier `...
v3 or later (LGPLv3+)`. Today it is declared `LGPL-3.0-or-later`. Read alone,
both texts give the bare `LGPL-3.0`, so the typed route concludes
`LGPL-3.0-only` by `variant-default`, against what the package says. Question 2.

**3. The default level of detail loses who agreed and gains a record for each
package.** `_one_claim_is_high_signal` keeps every claim with no source, so the
conclusion of each package is written at `detail = "minimal"`; a manifest's
claim with `Agrees` is dropped there (both checked by a call). 7.3a makes
`agrees` a reason to keep a claim. Question 3 asks about the first.

**4. The typed result holds more than 7.2 may write** (second reading, the
typed modules run on five built cases). `conclusion_claims` gives a conflict
record whenever a candidate is passed over (`Expat license` beside the MIT
text, a file of two texts), not only when two licences differ. 7.2 writes
`conflict/1` for the second kind only; and a stated value passed over is in no
record between 7.2b and 7.3c, so it gets an `INFO:` line
([output-plan-reading.md](output-plan-reading.md), 7.2b).

**5. Three checks outside the tests read licence relationships** (second
reading, read in the code): `scripts/check_sbom_license.py` (CI and the
release: exactly one declared and one concluded licence on Pitloom's own
root), `scripts/g7_coverage_report.py`, and the minimum-element pages of
`skills/sbom-enrich`. Each slice that moves a relationship runs or reads them.

And one measurement for D11, over the same 143:

| | Files read only where no SPDX licence is stated (the default) | All files read (the setting on) |
| --- | ---: | ---: |
| concluded | 142 | 131 |
| none, `several-texts` | 0 | 8 (numpy, mypy, ...) |
| none, `differs` | 0 | 3 (h5py, pip, flit_core) |
| none, no statement | 1 (ply) | 1 |

So the setting costs 11 conclusions here, most by bundled parts' licences; its
documentation has to say so.

## The roadmap items

Every line of [roadmap.md](../../roadmap.md) that names step 7:

| Item | Slice |
| --- | --- |
| A concluded licence for dependencies (BSI, D5) | 7.2c |
| A setting for a licence variant nothing states (D1); in no plan until now | 7.2d |
| Licence files read beside a stated licence (D11) | 7.2b (root, already read), 7.2d (dependency), 7.2f, 7.2g. The local cache stays on the roadmap |
| A wheel's own licence files give no licence | 7.2f. Choosing them by `License-File:` is taken with it: `METADATA` is already read there, and a dependency's files are chosen so (`dist_license_files`) |
| Licence provenance mapping (T14), per operand | 7.3d. `licenseListVersion` stays in the backlog: a property of the licence element, independent of the claim form |
| The project's own licence file is declared, not concluded | 7.2b |
| A shared licence element names one package | 7.3a |

Left to step 7 by other pages (second reading; found by a search for "step
7" in `working-docs/design`):

| Page | What | Slice |
| --- | --- | --- |
| step 5, [claims.md](../wiring-step-5/claims.md), "Left to step 7" | a dependency's licence writers; `emit_weak_license`; its copyright text (no entry today) | 7.2c, 7.3a; the copyright in 7.3b |
| step 6, [inventory.md](../wiring-step-6/inventory.md) and pull-requests.md | L1 to L5 (the Hub's licence writers, the default label of `ai.py`); the claims of `hf.license_name` and `hf.license_raw` | 7.2g (the reading), 7.3b (the claims) |
| step 9, [questions.md](../wiring-step-9/questions.md), Q2 b | U1, a file header's `copyright_text` | 7.3b if PR 7.1 left it, else 9.1a |
| step 4, questions.md, Q5 | a copyright text of `NOASSERTION` | nothing to build (ruled B); a test in 7.3b |
| step 8, [pull-requests.md](../wiring-step-8/pull-requests.md), C2 | the licence sides of the manifest against the installed metadata and of `setup.py` against `setup.cfg` are strings | claims in 7.3a; the record stays step 8's |
| [the ledger](../../known-bugs/licences-and-licenseid.md), "A licence with no source is concluded" | `is_license_concluded` | 7.3b; question 9 |

Near them, not absorbed: "A file of several texts gives the licence its own name
declares" (ruled 2026-12-03, its own item; it changes `read_statement` only and
can follow 7.2e); the exception text beside a licence text and other LicenseID
adoption; an opt-in scan for variant evidence; "Action builds the LicenseID
database" (to decide; with D5 an Action run without one still concludes from
the stated licence, by `sole-statement`); creator-supplied known values
(#570; question 9 touches it).

## Surfaces, profiles and merges

Second reading. What each slice owes beyond the CLI:

| Where | What changes | Slices |
| --- | --- | --- |
| Hatchling hook | the same reading from `self.metadata`; Pitloom's own wheel is the live case, checked by `scripts/check_sbom_license.py` | 7.2a, 7.2b, 7.2d, 7.3a |
| library API | `generate_project_sbom`, `generate_wheel_sbom`, `generate_env_sbom` and the SDK's `license_declared=`; a caller's `license_name=` and `license_concluded=` (question 9); the two settings as arguments | 7.2b, 7.2c, 7.2d, 7.2f, 7.3b |
| GitHub Action | no new input (`args`, `config`); no licence database on a fresh runner, so a text is not matched and the conclusion rests on the stated licence; `docs/github-action.md` | 7.2b, 7.2d |
| skills and plugin | the pages named in each slice; the two option names in the `sbom-generate` description only if a trigger needs them; `tests/test_skill_frontmatter.py` | each slice with a "Docs and skills" line |
| FSCT, BSI and G7 pages (`skills/sbom-enrich/references/minimum-elements*.md`) | a concluded licence for a dependency (BSI, D5) and for a root with one statement; none where statements differ; a model's and a dataset's licence stay declared | 7.2b, 7.2c, 7.2f, 7.3b |
| fragments (`loom merge`, `--fragment`, `loom enrich`) | a fragment's licence relationships pass through; one that concludes beside Pitloom's conclusion (question 9); two forms of entry in one document after 7.3a; licence elements unify by `license_key` as today | 7.2b, 7.3a |
| determinism | the order of statements, relationships, claims and outcomes; ids renumbered by each new relationship; `embed-wheel` twice | every slice |

## Other work it can meet

| Work | Shared files | What to do |
| --- | --- | --- |
| `licence-families` (in work) | `deps_license.py`, `_field_agreement.py`, the typed modules, `pyproject.toml` | merge it before 7.2a |
| step 6, PR 6.3 (Git commit and ref, the Hub revision asked) | `extract/remote/huggingface.py`, `_document_model.py`, the run record | 7.2g after it, or agree the order; no other slice |
| step 5, what is left (tree, hash entries, the run-record default for packages) | `deps.py`, `deps_installed.py`, `_run_record.py` | 7.2c and 7.3a each touch the first two. The run-record default is the same mechanism as question 3: one builder does both, or in turn |
| `setup.py` and `setup.cfg` ([setuptools-config-followups.md](../../setuptools-config-followups.md); step 8 Q14, ruled B, not built) | `_setuptools_build.py`, `_setuptools_conflicts.py`, `core/project.py` (500 lines) | 7.2b sets a new field where these set `license_name`; 7.2a adds the field first, so the rest is one line |
| step 8, 8.1c and 8.2c | `deps_license.py` or its successor | start after 7.2c and after 7.3d. Until then `conflict/1` stays |
| step 9, the switch that removes today's strings | `core/legacy_licence_entry.py`, `is_license_concluded` | 7.3b deleted the second; the first waits for slice 10 ([why](../../../implementation/provenance-taxonomy/wiring-step-7/licence-claim-form-models.md#a-deletion-that-had-to-wait)); `scripts/legacy_remainder` counts them |
| companion files of a model (#809, rulings) | `_model_sidecar_folder.py` | 7.2f uses its folder check; no licence is read there today |

## Questions for the owner

No page read for this plan answers these. Each has a
recommendation the slices follow until answered. "Reversible" means before the
release that step 9 opens.

**Answered.** Owner, relayed 2026-12-23: 9 is B, 10 is A; ruled (owner,
2026-12-24): 1 is A. Not answered: the others (each its recommendation), all
"taken, owner to confirm".

1. **A stated value that names no licence, with nothing beside it**
   (`Proprietary`, `License: BSD` and no file). A: keep today's declared custom
   text, conclude nothing. B: no licence relationship, only the outcome.
   *Ruled: A (owner, 2026-12-24).* The value is the originator's own statement and an SBOM
   that drops it says less than the metadata; the ruling of 2026-12-08 covers a
   value beside a licence file and stays. Needed by 7.2b. Reversible: one
   branch.
2. **A variant the package states in a classifier.** The three headers of Core
   Metadata are one statement by `source-order`, so the classifier is not read
   when `License` holds the text. A: within that one statement a lower header
   that only adds the variant is used for the conclusion (`LGPL-3.0-or-later`),
   the declared licence staying as the header reads. B: `source-order` strictly;
   the convention guesses `-only`. *Recommended: A*: a guess must not win over a
   statement. Rule name proposed: `narrowed`, which already means that one side
   is silent (after the branch it also names a family and its member; a rule
   name of its own, `variant-stated`, is the other choice). Needed by 7.2c.
   Reversible.
3. **The record of a conclusion at the default detail.** Every package with a
   licence gets one Annotation more. A: write each. B: a default in the run
   record for the plainest case (`sbom-tool`, `synthesized`, `inferred`,
   `sole-statement`), as for a hash; every other rule is written. *Recommended:
   B*, in 7.3a; 7.2 writes each. Reversible, but it adds a default that readers
   must know.
4. **A stated family beside its member** (`BSD License` and the BSD-3-Clause
   text). The ruling of 2026-12-08 keeps only the file's licence declared;
   conflict.md adds that with family data the value "is a claim at the family
   level"; the branch keeps it declared. A: both declared, the member concluded
   by `narrowed`. B: only the member declared. *Recommended: A*, as the branch
   does. A value of no known family beside a file follows the ruling (no
   `LicenseRef-`). Needed by 7.2b. Reversible.
5. **The names of the two settings.** Proposed for D1: `--license-variant
   only|or-later|none`, key `license-variant`; D11 as
   `--read-dependency-license-files`, key `read-dependency-license-files`; in
   the run record `license_variant` and `dependency_license_file_read`.
   *Recommended: as proposed.* Hard to change after the release only.
6. **A switch that turns every conclusion off**
   ([reconcile-0-25-2.md](../reconcile-0-25-2.md), "When Pitloom concludes",
   which is marked proposed). *Recommended: not in step 7*; a reader who wants
   only statements can ignore `hasConcludedLicense`. It can be added later with
   no change to the output of a run without it.
7. **The reason of a licence file over the size cap.** The form `over-<setting>`
   is ruled; the cap is fixed and in no run record. The built names end in
   `_size` for a cap with a key (`model_extract_size`) and in `_limit` for a
   fixed one (`hub_fetch_limit`, `reader_model_limit`; second reading).
   *Recommended:* setting name `license_file_limit`, reason
   `over-license-file-limit`, written in the run record as the other fixed
   limits are. Needed by 7.3c. Reversible.
8. **The open decisions of
   [licence-resolution-provenance.md](../../licence-resolution-provenance.md#10-open-decisions-recommended-answer-in-brackets)
   that 7.3d needs**: 4 (`Expansion-<n>` as `from -> to (kind)`), 5 (lexical
   kinds left out), and the two points no page rules: a compound with one
   operand not read (`Apache2 OR Foo`) and the numbers for several classifiers.
   *Recommended:* yes to 4 and 5; an unread compound stays one text with no
   steps, as today; one number per classifier in the order written. Reversible.

9. **A licence given by a caller or a fragment, beside Pitloom's conclusion**
   (ruled B; second reading). A library caller's `license_concluded=`, and a fragment
   that adds `hasConcludedLicense` to a package (the `sbom-enrich` skill tells
   its user to, for the FSCT and BSI checks), meet a conclusion of Pitloom's
   from 7.2b on; today there is rarely one to meet. A: both are written, the
   caller's as `sbom-author`; two that differ are recorded when step 8 has the
   record. B: the caller's stands and Pitloom concludes nothing for that
   element. *Recommended: B*: an explicit statement of the SBOM's author is
   not to be contradicted by a default, and one element keeps one concluded
   licence, as the checks ask. A caller's `license_name=` with no source is a
   declared statement of the caller, asserter `sbom-author` (the ledger's "a
   licence with no source is concluded" ends so). Needed by 7.2b. Reversible.
10. **The key `Narrowed-From`** (ruled A; second reading). Ruled 2026-12-23 with the
   branch: the provenance says that the stated value named only the family.
   This plan says it by the conclusion's `Rule: narrowed` and the family's own
   declared claim beside it, and deletes the key (the relationship's note in
   7.2b and 7.2c, the project's and the dataset's in 7.3a and 7.3b). A: as
   planned. B: the key stays, as a facet of the conclusion's claim.
   *Recommended: A*: one fact said once, and a claim of the family can carry
   its own source. Reversible; B needs a new key in the claim model.
11. **The form of the conclusion's own entry in 7.2.** licences.md keeps
   today's string form until 7.3. A: that one entry is a claim from 7.2b on. B:
   a string printer for it, deleted in 7.3a. *Recommended: A*: today has no
   string for a value with no source, and no release falls between. Reversible.

## Not checked

- The full suite, the licence sweep and the content sweep were not run. The line
  counts of each slice are estimates from the files, not from code.
- The Hub, a wheel and a model folder as roots: read in the code only. How many
  Hub repositories hold a licence file beside a card that states one, and so how
  many requests 7.2g adds, is not measured.
- `Agrees` between more than two sources (a `License` header, a classifier and
  two files) was not built by hand.
- `licence-families`: read and run once as a working tree not yet committed;
  what merges may differ. Its docs and skill pages were not read.
- The 143 distributions were read by a scratch script, statements in the order
  header then files; the counts are of one environment on Linux.
- The size of a real SBOM before and after question 3's two options.
- Whether other SBOM readers use the provenance entry of a licence element,
  which 7.3a removes.
- The issue tracker and open pull requests: not looked at.
- Second reading: whether PR 7.1 wired the file header's copyright entry (U1);
  how a fragment's `hasConcludedLicense` is merged today beside one of the
  document (read in the skill, not run); the Action's self-test, not run.
