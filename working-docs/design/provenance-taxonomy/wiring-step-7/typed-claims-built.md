---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the groundwork and the typed claims, as built

See also: [licences.md](licences.md) (the plan: PR 7.0 and PR 7.1),
[writers.md](writers.md) (W1 to W21), [questions.md](questions.md)
(Q4: the `file` table),
[../wiring-step-4/pull-requests.md](../wiring-step-4/pull-requests.md)
(the same kind of page for step 4).

Status (2026-12-09): built in one pull request, not merged: part of
PR 7.0 and part of PR 7.1, listed below and in [Deferred](#deferred).
No output changes on the surfaces compared, by run, below; one
question is [open for the owner](#open-question-for-the-owner).

## What was built

Groundwork (PR 7.0 of the plan: items 1 and 2, and of item 3 the
statement's path only):

- `core/legacy_licence_entry.py`: the printer of a licence claim.
  `LicenceForm` holds what the facets do not give back (the old
  `Method` word, `Field`, `Rule`, a `Source` label, a `File` after
  `Package`, a `Normalized-From` and a `Tool` of a change of form
  only); `legacy_licence_entry` prints `Source`, `File`, `Package`,
  `File`, `Field`, `Method`, `Rule`, `Tool`, then the change keys;
  `legacy_change_notes` prints the change keys alone
  (`Normalized-From`, `Method: licenseid_resolution`,
  `Resolution-<n>`, `Expansion-<n>`, `Tool`, `Deprecated-License-Id`).
  It checks a claim as `legacy_claim_entry` does, through the new
  public `legacy_claim_source` of `core/legacy_entry.py`.
- `_license_claims.py` is split: the conflict part is
  `extract/_license_claims_conflict.py` (`conclusion_claims`).
- The typed result carries LicenseID's reading: `DeclaredResolution`
  has `operands` (`ResolvedOperand`, in the order written),
  `ClassifiedLicense.resolution` and `LicenseStatement.resolution`
  hold the answer that made the value. No writer makes a second
  `resolve_value` call for the same written value: `_change` of
  `_license_claims.py` and the element builder read the carried one.
- A statement's path goes through `project_relative_or_fallback`
  (`statement_source`).
- One legacy row: `licenseid_detection` with kind `manifest`
  (originator, declared, matched), for a `text` or `file` table (Q4).

The writers (PR 7.1 of the plan: 7 of this step's 15, W2, W3, W8, W9,
W10, W11 and W20, and the copyright notices), each building a claim and
printing today's string:

| Writer | Where | Claim |
| --- | --- | --- |
| W2 | `_pyproject_license.py` (`text` table, id stripped, classifier) | originator, declared, read; `manifest`, location the key |
| W3 | `stated_license_entry` of `extract/_license.py`, from `_pyproject_license.py` | originator, declared, `matched`, `license-text`, the tool; `manifest`; a `file` table at `project.license.file` (Q4) |
| W8 | `license_from_candidates` (a text) | originator, declared, `matched`, `license-text`, the tool; `package-file`, container the archive |
| W9 | `license_from_candidates` (a stated id) | originator, declared, read; `package-file`, location `license` |
| W10 | `_deps_license_files.py` (`dist_file_origin`) | as W8, with `Package`; the source is the `RECORD` entry |
| W11 | `tag_license_normalization`, `tag_deprecated_license_ids` | the change facets alone (`ValueChange` of `extract/_license_change.py`): the entry it appends to is a string made elsewhere |
| W20 | through W8 and W9 | theirs |
| the copyright notices | `copyright_notices.py` (`copyright_claim`) | originator, declared, `parsed`, `copyright-lines`; `package-file`; several files one source under their joined names |

The claims and their entries are in `extract/_license_entries.py`
(`LicenceOrigin`, `stated_claim`, `matched_claim`,
`stated_licence_entry`, `matched_licence_entry`). The `Tool` of a
match is in `extract/_licenseid_tool.py` (difference 6).
`LicenseCandidate.source` is removed: after this change only tests
read it; they call `stated_licence_entry(candidate.origin)`.

## The proof, run

Which surfaces were compared with `main`, and which not:

| Surface | Compared | How |
| --- | --- | --- |
| CLI `project` (a directory, an sdist), CLI `env` | yes, before the fix round | 258 pairs, below; not run again after the fix round |
| library `generate_project_sbom` (a directory, an sdist) | yes, after the fix round | 84 pairs, below |
| library `generate_wheel_sbom` | yes, after the fix round, on three wheels written by hand (no wheel was found among `tests/fixtures/projects` and `real-world-*`) | 9 pairs, below |
| library `generate_env_sbom` | yes, after the fix round | 2 pairs, below |
| the Hatchling hook | not by a run of both trees | its in-process tests, which this pull request does not change, pass on the tree (`test_hatch_hook_metadata.py`, `test_hatch_hook_metadata_parity.py`); no build was run |
| CLI `wheel`, `model`, `merge`, `embed-wheel`; the GitHub Action | no | |
| a Git URL, a PyPI URL, a Hub model, a model file or folder | no (network, or not this step's writers) | |
| `--allow-build`, a lock-file read online | no | |

### The CLI

The offline CLI (`project`, and `env`) on `main` (`2180269`, from
`git archive origin/main src`; run before on `c0b3511` too, with the
same result) and on the tree, `PYTHONPATH` naming
each, `SOURCE_DATE_EPOCH=1767225600`, three configurations
(`annotation` with `detail = "full"`, `comment` with `full`, `both`
with `minimal`), each input copied out of the checkout first, none
built or installed:

- the corpus of [writers.md](writers.md#counted-in-a-run): 21 fixture
  projects, 21 sdists of `real-world-projects`, 9 of
  `real-world-extras`, 22 of `real-world-locks`, and `env --offline`;
- 12 scratch projects written for the keys no fixture reaches (a
  `file` table read and matched, one not matched, one that states an
  id, one missing; a `text` table, one with a separator in it; a
  classifier alone; `GPL-2.0+`, `GPL-2.0`, a mixed expression;
  `license-files`; no licence).

Result: 258 pairs (86 inputs, three configurations), no difference in
SBOM bytes, stdout, stderr or exit code; 249 pairs with an SBOM; three
inputs end in an error in both trees (`sampleproject-hatchling-dynver`,
`requests-html-0.10.0`, the scratch project whose licence file is
missing). `pitloom.__file__` of each run named its own tree. Counted
in the 249 SBOMs of each tree, the same in both: 240 entries with
`Method: licenseid_detection` (166 of them a dependency's file, with
`Package` and `File`), 4 with `Rule: stated-in-file`, 23 at
`project.license.text`, 4 at `project.classifiers`, 102 with
`Normalized-From`, 74 with `Resolution-1`, 4 with `Expansion-1`, 7
with `Deprecated-License-Id`, 76 with `Method: copyright_notice_lines`.

### The library, after the fix round

`main` at `c25f7dd` (`git archive origin/main src`) and the tree,
`PYTHONPATH` naming each (`pitloom.__file__` of each run named its own
tree), `SOURCE_DATE_EPOCH=1767225600`, `offline=True`, three
configurations (`annotation` with `full`, `comment` with `full`, `both`
with `minimal`), the same copies of the inputs for both trees, made
outside the checkout, none built or installed:

- `generate_project_sbom`: 7 fixture projects (`sampleproject-flit`,
  `-hatchling`, `-pdm`, `-poetry`, `-poetry-src`, `-setuptools`,
  `-setuptools-license-dotted`) and the 21 sdists of
  `real-world-projects`: 84 pairs;
- `generate_wheel_sbom`: three wheels written by hand as zip files
  (a licence file alone; `License-Expression: MIT` beside it;
  `License: Apache2` beside it): 9 pairs;
- `generate_env_sbom` of the environment the run used, two
  configurations: 2 pairs.

Result: 95 pairs, no difference in the SBOM returned or in the lines
logged; none raised; the inputs were unchanged after both runs. In the
93 SBOMs of the first two rows, the same in both trees: 58 entries with
`Method: licenseid_detection`, 2 with `Rule: stated-in-file`, 14 with
`Normalized-From`, 10 with `Resolution-1`, 68 with
`Method: copyright_notice_lines`.

LicenseID's version made unreadable (`importlib.metadata.version`
raising `PackageNotFoundError` for it before Pitloom is imported), by a
script on three trees: `main` and the tree print the same entry of a
project's licence file, of a `text` table and of the string front, with
no `Tool`; the pull request before the fix round raised
`PackageNotFoundError` for the first two.

### The tests

Writers no run reaches are held by literal strings in
`tests/assemble/test_licence_entry_strings.py`, which uses only calls
whose shape did not change: it passes unchanged on the base tree (25
tests) and on this tree. The facets tests read the claim where the
real writer hands it to the printer (`tests/extract/test_license_entries.py`,
`tests/assemble/test_licence_writer_claims.py`); with `matched_claim`
changed to `sbom-tool` and `detected` (a slip the printed string of a
project file does not show) 12 of them fail.

## Deferred

| What | Planned for | Why not here |
| --- | --- | --- |
| W1, W4, W5, W6, W7, W21 | PR 7.1 | their code is in files step 4 holds (`_pyproject_fields.py`, `hatchling.py`, `poetry.py`, `_setuptools_options.py`, `_sdist_pyproject.py`, `extract/_core_metadata.py`); the Hatchling hook keeps the string front `stated_license` |
| W13 | PR 7.1 | the entry is `Field` appended to the string of the file's own source, made by the file writer: the claim needs that writer's `SourceRef` |
| W14 | PR 7.1 | a default literal with no source (no claim to build), in `deps_license.py`, which another change holds |
| W18, W19 | PR 7.1, the form only | `field_provenance` of `extract/dataset/licence.py` is every dataset field's writer, used by the remote route step 6 holds; the helper does not know the kind of its source |
| W12, W15, W16, W17 | steps 6 and 3 | not this step's |
| `Claim.agrees` | PR 7.0, item 4 | left out of this pull request by its brief; needed first in PR 7.3 |
| the sweep extension (`scripts/licence_sweep`) | PR 7.0, item 5 | the byte comparison above was run in its place; the sweep is needed for PR 7.2, whose output changes |
| a stable order of the candidates passed over; the stated value compared with the members of an expression by canonical id | PR 7.0, item 3 | both are in the conflict part of the typed modules, which nothing wired reads yet: they go with the reading (PR 7.2) |
| a claim per licence file for the copyright notices | PR 7.3 | one entry of joined names today: two claims are an output change |
| the `file` table's facets printed (`project.license.file`) | PR 7.3 | today's entry names `project.license`, or the file read; the claim holds the ruled place |
| `Tool` written `name==version`, not `name <version>` as `loom env` writes it: `core/installed_tool.py:19`, `extract/_licenseid_tool.py:81`, `extract/_license_resolve.py:224` | a step 7 follow-up | found in the review of PR #721 (step 5), not that PR's; one form for every `Tool` is an output change |

## Where the plan and the code differ

1. The plan says `claim_entry` and `LegacyForm` learn the licence keys.
   The printer of the other areas is `legacy_claim_entry` now, and the
   licence keys are in a module of their own
   (`core/legacy_licence_entry.py`) with their own form: no other area
   has these keys, and `core/legacy_entry.py` is edited by another
   open pull request. The one change there is additive
   (`legacy_claim_source`).
2. The plan takes each key "from the claim (`rule`, `tool`,
   `container`, the change steps)". The old `Rule` words
   (`single-text`, `stated-in-file`) are not rules of the registry, so
   `Rule` is a form hint; a dependency's file is `File` after `Package`
   under the label of the metadata record, which the claim (source: the
   `RECORD` entry) does not give back, so label and file are form hints
   too.
3. A licence claim holds no `value` here: no licence entry has a
   `Value` key, and the writers hand the value on beside the string.
4. `Deprecated-License-Id` is read from the recorded expression, in
   its canonical order, as today. The `superseded` facet of a
   statement's claim (`_change`) is in the order written. The two
   orders differ for an expression LicenseID reorders; the printed one
   is today's.
5. W3 on the Hatchling hook: the hook gives its source as a string
   (step 4's file), so it uses `stated_license`, which prints the same
   text without a claim; a test holds the two fronts equal.
6. The `Tool` of a match, when LicenseID's version cannot be read.
   `main` reads the version once, when `extract/_license.py` is
   imported, and catches `PackageNotFoundError` alone: the entry of a
   match then has no `Tool`, and nothing is said. Here the lookup is
   `licenseid_version` of `extract/_licenseid_tool.py`, which both
   fronts read (the string front through `with_tool`, the claim route
   through `licenseid_tool` and `names_version`): the same entry as
   `main`, no `Tool`, nothing said, nothing raised. Three things
   differ from `main`, none of them in the output of a run that reads
   the version:
   - the claim of such a match holds the tool's name alone
     (`licenseid`), since a `matched` claim without a tool breaks a
     rule of the claim; the form says not to write it
     (`LicenceForm.tool_written`). Nothing prints that claim yet;
   - the lookup is made at the first match, not at import, and a
     version read is kept; a failure is not kept, so it is looked up
     again at the next match;
   - what counts as "cannot be read". Measured by a later look, with
     dist-info really broken, on Python 3.10 to 3.14 (not run again
     here): `importlib.metadata.version` raises `PackageNotFoundError`
     (no distribution) and `UnicodeDecodeError` (a `METADATA` that is
     not UTF-8); for a `METADATA` that is missing, empty, a directory
     or not opened, and for one with no `Version`, it returns `None`,
     on 3.12 to 3.14 with a `DeprecationWarning`. `main` catches
     `PackageNotFoundError` and takes `None` as no `Tool`; here the
     same, and `UnicodeDecodeError` is no `Tool` too, where on `main`
     it ends the import of `extract/_license.py` (read in the code,
     not run). `KeyError` and `OSError` are caught by name as cover
     for a later Python; neither was seen raised. Under
     `-W error` the `DeprecationWarning` is raised on `main` and here
     alike (not run).

## Open question for the owner

For the output change (PR 7.3). The legacy row of a matched text says
"Tool is always written" (`core/claim/_legacy.py`), and
[method.md](../method.md) that `matched` always carries `Tool`. Today,
and after this pull request, a match made while LicenseID's version
cannot be read is written with no `Tool`, silently. What is written
then, once the facets are printed? The options seen, none picked:

1. no `Tool`, as today: the rule of the claim then needs an exception;
2. the tool's name with no version (`Tool: licenseid`), which is what
   the claim holds in this pull request;
3. no match recorded: a LicenseID whose metadata cannot be read is
   taken as a failure of the reading, said with a message;
4. with 1 or 2, a `WARNING:` once per run (today nothing is said).

Beside it: a `METADATA` with a blank `Version:` gives the empty text,
which is a version read: `Tool: licenseid==` on `main` and here alike
(read in the code of both; not run with a real blank `Version:`).

## Shared files touched

- `core/legacy_entry.py`: `legacy_claim_source` added, and its name in
  `__all__`; nothing else.
- `core/claim/_legacy.py`: one row added (above).
- `tests/core/claim/test_legacy_methods.py`,
  `tests/test_provenance_method_rows.py`: the new printer module in the
  list of files whose `Method` the scan cannot read; the new variant.
- `tests/test_provenance_builders_lint.py`: `member_source` removed
  from the approved builders (the function is gone).
- `tests/conftest.py`: the version read by `licenseid_version` is
  forgotten before each test, beside the two caches already cleared.
