---
Created: 2026-12-23
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the output change, the reading (PR 7.2)

See also: [output-plan.md](output-plan.md) (the order, the old pages' errors,
the surfaces, the questions, what was not checked),
[output-plan-form.md](output-plan-form.md) (PR 7.3, slice by slice) and
[licences.md](licences.md) (the rulings behind each change).

**Status:** a plan of 2026-12-23. **Run** marks real output of `main` at c41daec
(`loom project <dir> --offline`, LicenseID 0.10.4); **expected** marks output no
code writes yet. "Question n" is one of
[output-plan.md](output-plan.md#questions-for-the-owner). Line counts are
estimates of changed source lines, tests not counted.

Common to every slice: a before/after run of `scripts/licence_sweep` with the
base and head trees, each kind of move listed, **inputs that lost every licence
record first**; the area's `--only` set of `scripts/manual_cli_checks`; a test
per surface that the slice reaches. The CHANGELOG gets one entry for 7.2 and one
for 7.3, extended by each slice. Where no **Settings** line stands, there is
none.

Also common, each a check of the slice's own pull request:

- the sweep compares the stderr lines with a licence code as well as the
  records, and by element and value, never by id: one relationship or
  Annotation more gives every later `Relationship-<n>` and `Annotation-<n>` a
  new number;
- two runs of one input give the same bytes; the statements, relationships
  and claims of one element stand in the order of its reading, never in set
  or dict order;
- each new set of relationships passes the schema and SHACL validation, and
  `scripts/check_sbom_license.py` passes on Pitloom's own wheel (the hook's
  route; `build.yml` and `pypi-publish.yml` run it: exactly one declared and
  one concluded licence on the root);
- one run with no licence database (the Action installs none), which must
  differ from the run with one only where a text was to be matched;
- `loom merge` of an SBOM of the base tree with a fragment of the head tree,
  and the reverse.

## 7.2a: carry the statements (no output change; about 450)

**Why first.** The element builder gets two values and two strings; the files,
readings and relations are gone by then. Without this slice each later one
invents its own way to hand them over. No message, setting, doc or
skill changes.

**Cut in two (2026-12-23).** The first part is built: the rest of item 3 and the
sweep's reader (the two bullets marked *built*). The record's candidates stand
in the order of `ordered_conflict`; a licence the concluded one holds
(`holds_licence`: `MIT` in `MIT OR Apache-2.0`, `GPL-2.0` beside
`GPL-2.0-only`) is not passed over, nor is a family of licences, which has a
claim of its own. **Run:** the licence sweep against `licence-families` moves
nothing, the typed trial included, which records no candidates.

**The second part, the carrying, is built (2026-12-23)**, and differs from the
list below in four points:

- the carried value is `StatedLicence` (`core/stated_licence.py`: the text as
  written, its `SourceRef`, whether it is a whole file; the classifiers of one
  source are one tuple, joined only when read: joining asks LicenseID and says
  so), in the field
  `ProjectMetadata.stated_licences`: `core` may not import `extract`.
  `LicenceReading` and `read_licences` (`extract/_license_reading.py`) read it
  when asked;
- the provenance keys moved out of `core/project.py`
  (`core/provenance_keys.py`), not `ProjectFile`;
- both lists are joined in `merge_project_metadata`, not in
  `placeholder_merge.py`; `settle_family` needs no change, both its sides are
  carried before it is asked;
- `embed-wheel` carries the project directory's files only when the wheel
  states a licence: with none, no file is read today, and reading one could say
  a line (a file over the cap). 7.2b decides whether to read them.

**Left to 7.2b**, as ruled there: the archived `pyproject.toml` of an sdist that
has a `PKG-INFO` is not carried; a `file` table and the same file on disk are
two entries with equal text; the
`license` of a `[project]` table with no `name`, which gives way to `setup.py`,
is not carried; several classifiers are read as today's one `AND`, in which a
family (`BSD License` beside `MIT License`) is no longer named.

**Files.**

- New `extract/_license_reading.py`: `LicenceReading`, the statements of one
  element in a fixed order, each with its `SourceRef`; built from the origins
  the readers already hold (`LicenceOrigin`, `LicenseCandidate`).
- `core/project.py`: one field on `ProjectMetadata`. The file is at 500 lines,
  so `ProjectFile` or the alias table moves out first. Every constructor and
  copy of the metadata sets the field: `core/placeholder_merge.py`,
  `_installed_reconcile.py`, `_embed_overlay.py`, the setuptools, Poetry,
  Hatchling, sdist, wheel and installed readers.
- `extract/_license.py`: `apply_in_package_license` fills it beside
  `license_name` and `license_concluded`, and still decides as today.
- *Built.* The rest of PR 7.0 item 3, in `_license_claims_conflict.py` and
  `_license_relation.py`: a stable order of the passed-over candidates; a stated
  value compared with the members of an expression by canonical id.
- *Built.* `scripts/licence_sweep/_sweep_sbom.py`: `_licence_keys` read `fields`
  and `legacy`; it learns `field`, a list of claims under one field, `agrees` and
  `source_outcome`. This is needed by 7.2b, not only by 7.3.
- Where one source's licence replaces another's before the builder: the
  placeholder merge, `_installed_reconcile.py`, `_setuptools_conflicts.py`
  and, from the branch, `settle_family`
  (`extract/project/_licence_family.py`), which sets `license_name` to the
  member. Each keeps the statements of both sides in the reading, the family
  included, or 7.2b cannot conclude by `narrowed` there.

**Proof of "none".** Nothing asks a reading in this slice, so no file is read
again and `read_statement` says no line (it has an `INFO:` of its own for a
missing database): a spy on it in one test per route (directory, hook, sdist,
`embed-wheel`, `loom wheel`, `loom env`, a model). Then the byte comparison
and the stderr comparison of the sweep, with and without the database. The
rest of item 3 changes typed results only: the stored typed trial
(`tests/scripts/test_licence_sweep_typed.py`) moves, and the pull request
lists each move.

**Tests.** The same statements on every project route for one fixture
(directory, hook, sdist, its wheel); a merge that keeps the licence of one side
keeps its statements too, each of the four merges above; the reading's order
is the same for two orders of the files on disk.

**Risks.** Reading each file twice (once by today's reader, once alone): time
doubles for a licence text. Read lazily, when the builder asks; then nothing
is read twice before 7.2b, and 7.2b removes today's reader for the root. A
field added to a dataclass and missed by one constructor is silent: the route
test above is the guard.

**Size.** If it passes 450 lines it is cut in two, both without output: the
rest of item 3 with the sweep's reader; then the carrying.

**Needs:** `licence-families` merged. **Meets:** setuptools work
(`core/project.py`).

## 7.2b: the root concludes (about 550)

*Built 2026-12-23*: what was decided on the way, and what is left, is in
[root-licence-conclusion.md](../../../implementation/root-licence-conclusion.md).

**What.** `conclude()` decides for the main package on the directory, hook and
sdist routes and in `embed-wheel --project-dir` (one consumer,
`attach_main_package_license`). Each statement is declared; the conclusion is
Pitloom's.

**Files.** New `assemble/spdx3/_license_conclusion.py` (from one element's
reading to its relationships and entries), `deps_license.py` (556 lines on
`main`, 495 on the branch; the two-candidate mode and W14's default literals
go), the branch's `_license_second.py` (the root no longer asks
`differ`) and `_license_relationship.py` (`narrowed=` unused for the
root), `extract/_license.py` (`resolve_license_concluded` and the stated hint
go; `stated_license` and `license_from_candidates` give one statement for
each of `CITATION.cff` and `codemeta.json`, where today the first wins),
`_embed_overlay.py` (`add_concluded_license`), `extract/project/sdist.py` and
`_sdist_pyproject.py` (`PKG-INFO` first, the archived manifest fills in and is
compared: ruled), `hatchling.py` and `_pyproject_license.py` (a `file` table is
one source; where the path is lost, equal text).

**Before and after.**

| Case | Run, today | Expected |
| --- | --- | --- |
| `license = "MIT"`, no file | declared `MIT` | and concluded `MIT`, `sole-statement` |
| `license = "MIT"`, the MIT text | declared, concluded `MIT`, entry `Rule: single-text` | the same two; rule `statements-agree` |
| no licence stated, the MIT text | declared `MIT` | and concluded `MIT`, `sole-statement` |
| `license = {file = "LICENSE"}` | declared and concluded `MIT`, two entries | the same two relationships, one source, `sole-statement` |
| `Apache-2.0` stated, the MIT text | declared `Apache-2.0`, concluded `MIT`, `conflict/1` | two declared, none concluded, `conflict/1` with both roles `declared` |
| classifier `BSD License`, the BSD-3-Clause text | declared a custom text, concluded `BSD-3-Clause`, `conflict/1` | both declared, concluded `BSD-3-Clause`, `narrowed`, no conflict (question 4; the branch gives this without the declared member) |
| `MIT` stated, a file of the MIT and BSD texts | declared `MIT`, one `INFO:` | the same: a file of several texts ends the conclusion (`several-texts`) |
| `license = {text = "Proprietary"}`, no file | declared a custom text | the same (question 1, ruled A) |
| `GPLv2` stated, no file | declared `GPL-2.0` | declared `GPL-2.0`; concluded `GPL-2.0-only`, `variant-default` |

The fifth case in full. **Run**, the conflict record as written today:

```json
{"candidates": [
  {"ref": "...#License-1", "role": "declared", "value": "Apache-2.0",
   "source": "Source: pyproject.toml | Field: project.license"},
  {"ref": "...#License-2", "role": "detected", "value": "MIT",
   "source": "Source: LICENSE | Method: licenseid_detection | Rule: single-text | Tool: licenseid==0.10.4"}],
 "field": "license", "kind": "conflict", "schema": ".../conflict/1"}
```

**Expected**: the second `role` is `declared`, its `source` has no `Rule` (D2:
none on a declared claim), and no `hasConcludedLicense` exists.

**What 7.2 writes from the typed result** (the typed modules, run on
2026-12-23; `conclusion_claims` gives more than 7.2 may write):

- one `hasDeclaredLicense` for each distinct licence among the statements;
  statements that agree share one relationship and one element;
- `conflict/1` only when the typed record holds two or more `coexisting`
  candidates. The record made for a candidate passed over (`Expat license`
  beside the MIT text; `MIT` beside a file of two texts) is written by 8.2c,
  not here;
- the entry of a second declared statement, in today's string form, sits on
  its licence element, as a dependency's does today; the package's `license`
  key holds the first;
- a stated value passed over (`Expat license`) is in no record until 7.3c
  writes its outcome. So that it does not vanish in silence, 7.2b says one
  `INFO:` for it, a variant of `metadata-no-effect` (the value is read and has
  no effect); the sweep lists each such value.

**The conclusion's entry between 7.2 and 7.3.** licences.md keeps today's string
form in 7.2, but a conclusion has no source and no string of today. Proposed:
write that one entry as a claim at once, key `license_concluded` in the map
`field`, so that no printer is made for one slice (question 11). **Expected** (the typed
modules' output for the second case):

```text
Asserter: sbom-tool | Method: synthesized | Basis: inferred | Rule: statements-agree | Value: MIT
```

`is_license_concluded` ("no source is concluded") is then asked for no main
package.

**Messages.** `license-ambiguous/notice` speaks of a partial notice only (a
notice that is the whole file now declares: D8a). No new code; the per-file line
is 7.2e. The placeholder line `metadata-no-effect/placeholder` keeps its
condition.

**Docs and skills.** `docs/licence-decision-rules.md` is rewritten;
`docs/metadata-provenance-licences.md` (rule names, both sections on the second
opinion); the `licences` message page and its generated copies in `skills/`;
`skills/sbom-generate/references/known-limitations-licences.md`;
`skills/sbom-enrich/references/minimum-elements.md` (it names
`license_concluded`).

**Tests.** The table above, each row on each of the four routes; for "all agree"
one test where only the first and one where only the second differs; a
placeholder beside a file; a `file` table with and without its path; the same
file in the wheel and the project directory counted once; a deterministic order
of two files; SHACL validation of an element with two declared; `CITATION.cff`
and `codemeta.json` that differ; a library caller's `license_name=` and
`license_concluded=`, and a fragment that adds `hasConcludedLicense` to the
root (question 9); the Action's self-test workflow (`action-selftest.yml`).
Sweep: expected from the run of 2026-12-08 for the project route, 19 of 71
gain a conclusion, one declared value moves (numpydoc), none lost.

**Risks.** A root whose file differs loses its `hasConcludedLicense` (ruled; the
CHANGELOG entry says so). A user who read the detected licence there finds it
declared. The minimum-element checks that ask a concluded licence (FSCT
COMP-007, BSI COMP-006: `skills/sbom-enrich/references/minimum-elements*.md`)
then fail for that root where they pass today, and pass for the 19 that gain
one: the pages say both. `scripts/check_sbom_license.py` asks exactly one
declared licence: Pitloom's own root must keep one (a statement of its
`codemeta.json` that agrees shares the relationship).

**Needs:** 7.2a; questions 1, 4 and 9. **Frees:** 8.1c in part.

## 7.2c: a dependency concludes (about 450)

**Built** (2026-12-24):
[dependency-licence-conclusion.md](../../../implementation/dependency-licence-conclusion.md).

**What.** The same function for a dependency, from its installed metadata and
the PyPI record; on by default (D5). A licence header is no longer folded into
the file's entry (D7): it is a statement. Several classifiers stay one statement
joined by `AND`; the three headers one statement by `source-order`, a difference
among them said and recorded (question 2).

**Files.** `_deps_license_files.py` (`with_dist_license_files` gives statements;
`stated_text_agrees` goes), `deps_installed.py` (`_enrich_from_installed`),
`deps.py` (`_enrich_from_pypi`), `_core_metadata_license.py` (all three headers
handed on), `deps_license.py` (`_apply_license`, `WeakLicense`; the two-declared
mode goes), the branch's `_license_second.py` and the `narrowed=` note of
`build_license_relationship` (no caller is left for a package).

**Before and after.** colorama 0.4.6 (classifier `BSD License`, a BSD-3-Clause
file). **Run:**

```text
hasDeclaredLicense -> LicenseRef-loom-text-170c0f4cee6fc262   (BSD License)
hasDeclaredLicense -> BSD-3-Clause
conflict/1 on the package: "BSD License" (declared), BSD-3-Clause (declared)
```

On the branch (read in `deps_license.py`, not run): the same two declared, no
conflict, and a `hasConcludedLicense` to `BSD-3-Clause` whose own entry ends
with `Narrowed-From: BSD License`. So after its merge 7.2c changes for
colorama only where the note sits.

**Expected:** the same two declared, no conflict, and

```text
hasConcludedLicense -> BSD-3-Clause
Asserter: sbom-tool | Method: synthesized | Basis: inferred | Rule: narrowed | Value: BSD-3-Clause
```

packaging (`License-Expression: Apache-2.0 OR BSD-2-Clause`): **run**, one
declared; **expected**, the same and concluded by `sole-statement`, no file
read. mccabe (`License: Expat license`, a MIT file): **run**, a custom text and
`MIT` declared, a conflict; **expected**, `MIT` declared and concluded, no
`LicenseRef-` (ruled 2026-12-08).

**Messages.** The difference among three headers is a `WARNING:`:
`license-conflict` if its condition can name two headers, else a variant.

**Docs and skills.** `docs/dependency-sources.md`,
`docs/metadata-provenance-dependencies.md`, and in `skills/sbom-enrich` the
pages `minimum-elements.md` and `minimum-elements-bsi.md`: read them for what
they say of a dependency's concluded licence.

**Tests.** One per kind of statement; `loom env` and a project give one package
the same licences; a package found in the installed metadata and on PyPI has one
statement each, never one counted twice; fickling and ply as built fixtures, not
as installed packages. Sweep: **no dependency loses its last licence record** is
a check that fails the run. From the run of 2026-12-23: 142 of 143 installed
distributions conclude, ply does not.

Also tested: a project's SBOM made by the CLI, the hook and the library names
the same licences for one dependency; a dependency whose statements differ has
no concluded licence and the BSI page says what to do then (D5 was ruled for
that check); a phantom dependency and a weak licence (`emit_weak_license`)
conclude nothing.

**Risks.** One relationship and one entry more for each package (question 3).
Most conclusions rest on a single statement; the rule name says so. A
dependency's stated value passed over (mccabe's `Expat license`) has no record
until 7.3c; if its `INFO:` is said only with `-v`, as the per-file line of a
dependency is, the sweep's list is the one trace.

**Needs:** 7.2b; question 2. **Meets:** what is left of step 5.

## 7.2d: the settings (about 300)

**What.** D1, the variant nothing states (`only`, `or-later`, `none`; the
concluded licence only), and D11, a dependency's licence files read beside a
stated SPDX licence (off by default). Names: question 5.

**Files.** `core/_config_keys.py`, `_config_types.py`, `_config_parse.py`,
`config.py`, `config_cascade.py`, `core/run_settings.py` (both in the run
record; neither is a limit, so `setting_reason` refuses both as it refuses
`model_reader`), `cli/options.py`, the hook, the library entry points,
`conclude(convention=)`, `_deps_license_files.py`. The Action gets no new
input: its `args` and `config` inputs carry both.

**Before and after.** `GPL-2.0` stated: **expected** concluded `GPL-2.0-only`,
`GPL-2.0-or-later`, or `GPL-2.0` by `sole-statement`, for the three values. h5py
with D11 on: **expected** four distinct licences declared and none concluded
(`differs`), where the default concludes `BSD-3-Clause`.

**Messages.** None new; the `INFO:` of LicenseID "variant not stated ... using
..." names the variant used and must follow the setting.

**Docs and skills.** `docs/configuration*.md`, `docs/cli*.md`,
`docs/github-action.md` (an example through `args`), the options in
`skills/sbom-generate/SKILL.md`; an entry for each in
`scripts/manual_cli_checks/_matrix_plan.py` (`M/completeness` fails without).

**Tests.** CLI over `pyproject.toml` over default, for both, on the CLI, the
hook and the library; every subcommand that makes an SBOM takes both or says
why not; an unknown value; D11 reads no file outside `.dist-info`
and makes no request; a target with no dependencies says that the flag has no
effect, as other options do.

**Risks.** With D11 on, 11 of 143 packages here lose their conclusion: a path
does not tell a bundled part's licence file (numpy, ml_dtypes), and no rule is
made here.

**Needs:** 7.2c. Can be split in two along D1 and D11.

**Built** (2026-12-24), as planned, with the names `license-variant` and
`read-dependency-license-files`. The two travel as one `LicenceSettings`
(`core/licence_settings.py`), from `PitloomConfig.assemble_options` to
`build()` and `build_deployed()`. What the plan did not say:

- The `INFO:` "variant not stated" is said after the conclusion
  (`say_open_variants` in `_license_root_variant.py`), not when a text is read:
  a manifest's text is read before the settings are known. So it names the
  licence concluded, also when a stated variant decides (`GPL-2.0-or-later`
  beside the GPL 2.0 text said "using GPL-2.0-only"), and names none when none
  is concluded.
- A Hub model's licence does not follow the setting: it is declared, and none
  is concluded (`variant-default` of `read_license_text`, LicenseID's own
  guess). Both flags have no effect on a model and on `enrich`.
- In the run record `license_variant` is written as configured, and
  `read_dependency_license_files` is an optional step: `off` for a model.
- h5py (3.16.0) with D11 on still concludes `BSD-3-Clause`, not `differs` as
  expected above: since 7.2c only its top `LICENSE` counts, not those in its
  other folders. Measured on 144 installed packages: 142 conclude by default,
  134 with D11 on (lost: auditwheel, librt, ml-dtypes, mypy, numpy,
  types-pyyaml, types-setuptools, typing-extensions).

## 7.2e: what each licence file gave (about 450)

**What.** One `INFO:` line for each licence file read for the root, with what it
gave; a notice, a tie and a near miss are cases of it. A file named as a licence
file that matches nothing is a declared custom text. A Git LFS pointer in its
place is said. One rule for file names on both routes, so that `LICENSE-MIT` and
`LICENSE-APACHE` at a root are read (ruled in the plan inputs; not placed until
now).

**Files.** `_license_detect.py` (`pick_license_names`, `read_license_file`),
`_license_notice.py` (`is_licence_file_name`), `_license_claims.py` (`UNMAPPED`
loses the custom text), `_license_text_match.py` (`say_reading`),
`messages/_license_expression.py`, `_license_say.py`, `_lfs_pointer.py`.

**Before and after.** A `LICENSE` of the company's own words: today nothing;
**expected** `hasDeclaredLicense` to `LicenseRef-loom-text-<16 hex>` and no
conclusion. A several-texts file, **run**:

```text
INFO: FILE=LICENSE: holds several licences (BSD-3-Clause, MIT); none concluded from it [license-ambiguous/several-texts]
```

stays. The new line, by hand, wording open:

```text
INFO: FILE=LICENSE: read as MIT [license-file/read]
INFO: FILE=LICENSE: is a Git LFS pointer, not the licence text; run 'git lfs pull' and generate again [lfs-pointer/license-file]
```

**Messages.** Two or three codes: the per-file line, its custom-text case, the
pointer (the family exists). `license-ambiguous/tie` as reconcile D8b names it.
For a dependency the line only with `-v` (agreed 2026-12-05). Generated
reference, `skills/` quotes and `scripts.message_inventory` together.

**Tests.** `AUTHORS` and `NOTICE` never become a custom text; a dual
`LICENSE-MIT`, `LICENSE-APACHE` beside `MIT OR Apache-2.0` corroborates (D6),
alone gives two declared and none concluded; a directory named `LICENSE` is
silent; each line once per file.

**Risks.** The name rule is the part that moves most declared licences; if the
slice grows, it goes alone. New `INFO:` lines on every run.

**Built**, with the review rulings: [licence-file-outcomes.md](licence-file-outcomes.md).

**Needs:** 7.2b.

## 7.2f: a wheel and a model folder (about 400)

**What.** A wheel's own licence files give statements beside its `METADATA`; so
do the licence files at the root of a model folder that is the target. A single
model file: none (ruled).

**Files.** `extract/wheel.py` (`_license_members` has the bytes, for the
copyright text), chosen by `License-File:` first, then by name, as
`dist_license_files` does; `_embed_overlay.py` (the wheel's file and the
project's are one source when their text is equal); the folder's reader and
`assemble/spdx3/_document_model.py`, `ai.py` (`add_model_license` takes a
reading); a model file's own licence key is one more statement.

**Before and after.** A wheel with the MIT text and a silent `METADATA`: no
licence today (recorded in the plan inputs, not run again); **expected**
declared `MIT`, `sole-statement`. A folder with a GGUF file stating `apache-2.0`
and the Apache text: **expected** `statements-agree`.

**The wheel: built.** Rulings (2026-12-30): the files right in
`.dist-info/licenses/` or `.dist-info` that have a licence file's name, or that
`License-File` lists; none in a sub-folder. A file of another licence beside one
that agrees: both declared, none concluded, one `WARNING:`, as in a project
folder. One file with the text of every licence stated and texts of bundled code
agrees, on every route. The model folder is next: when the target is in a Git
repository, only the folder named is read.

**Messages.** The per-file line of 7.2e. **Settings:** none. **Docs and
skills:** `docs/licence-decision-rules.md`, the wheel and model pages, the model
part of `skills/sbom-generate/references/`, and
`skills/sbom-enrich/references/minimum-elements-g7.md` (the model licence row:
a `hasDeclaredLicense` on the AI package; a model whose statements differ
keeps two, so the row still passes; `scripts/g7_coverage_report.py` before
and after).

**Tests.** The project's SBOM and its wheel's SBOM name the same licences for
one fixture; a wheel that bundles a second `.dist-info`; an over-cap member; a
folder with two models has one licence statement for each.

**Risks.** `loom wheel` can now show a file that differs from `METADATA`.
`embed-wheel` run twice on one wheel must give the same bytes: tested.

**Needs:** 7.2b; 7.2e for the name rule.

## 7.2g: a Hub model's licence files (about 350)

**What.** The licence files are read beside a card that states a licence; today
only when the card is silent or vague. A file that cannot be fetched leaves the
card's licence standing, with a `WARNING:`.

**Files.** `extract/remote/huggingface_fetch.py` (`_resolve_license`,
`_detect_license_from_hf_files`; 462 lines, so the licence part becomes
`_hub_licence.py`), `huggingface.py`, `ai.py`.

**Before and after.** Card `license: mit`, a root `LICENSE` of the MIT text:
today declared `MIT` from the card, the file not fetched (read in the code);
**expected** declared and concluded `MIT`, `statements-agree`. Card `license:
other` with a file of the company's text: **expected** the custom text declared.

**Messages.** The fetch warnings exist (`Hub` family); the per-file line of
7.2e. **Settings:** none; `--offline` reads no file and says so as today.

**Docs and skills.** `docs/ai-model-formats-hugging-face.md`, the Hub notes in
`skills/sbom-generate`.

**Tests.** The remote fakes of `scripts/content_sweep` (`_cs_remote_hub.py`) get
a repository with a licence file; card and file that agree, differ, and a
refused file; the ten names, at the root only (Q6). The licence sweep has no Hub
case; one is added on the same fake.

**Risks.** One or more requests for each Hub model, under the run's fetch
limits; a gated repository answers its card and refuses its files.

**Needs:** 7.2b, 7.2e. **Meets:** PR 6.3.
