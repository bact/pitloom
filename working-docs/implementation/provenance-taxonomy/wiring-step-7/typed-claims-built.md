---
Created: 2026-12-09
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: the groundwork and the typed claims, as built

See also: [typed-claims-rest-built.md](typed-claims-rest-built.md) (the
second pull request: the rest of the writers, `agrees`, the sweep),
[licences.md](../../../design/provenance-taxonomy/wiring-step-7/licences.md) (the plan: PR 7.0 and PR 7.1),
[writers.md](../../../design/provenance-taxonomy/wiring-step-7/writers.md) (W1 to W21),
[questions.md](../../../design/provenance-taxonomy/wiring-step-7/questions.md)
(Q4: the `file` table),
[../wiring-step-4/pull-requests.md](../../../design/provenance-taxonomy/wiring-step-4/pull-requests.md)
(the same kind of page for step 4).

Status (2026-12-09): this page's pull request is merged: part of
PR 7.0 and part of PR 7.1, listed below. A second pull request,
merged as #719, builds most of what [Deferred](#deferred) lists
([typed-claims-rest-built.md](typed-claims-rest-built.md)); the table
says what stays open after it. No output changes on the surfaces
compared, by run, below; the questions for the output change are
[open for the owner](#open-questions-for-the-owner).

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier), the
> credential check included
> ([removal](../../../design/provenance-taxonomy/wiring-step-9/removal.md)). "Today" and "old" below are of the
> tree the page was read on.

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

- the corpus of [writers.md](../../../design/provenance-taxonomy/wiring-step-7/writers.md#counted-in-a-run): 21 fixture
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

What this page's pull request left out, and where it stands after the
second one ([typed-claims-rest-built.md](typed-claims-rest-built.md),
merged as #719):

| What | Planned for | After the second pull request |
| --- | --- | --- |
| W1, W4, W5, W7, W21 | PR 7.1 | typed |
| W6 | PR 7.1 | typed already by step 4 (`SetupOption.claim`); a test holds its entry equal to the licence printer's |
| W13 | PR 7.1 | typed |
| W14 | PR 7.1 | not typed: two default literals with no source of their own (no claim to build) |
| W18, W19 | PR 7.1, the form only | not typed: another open pull request rewrites the Hub dataset code |
| W12, W15, W16, W17 | steps 6 and 3 | not this step's |
| `Claim.agrees` | PR 7.0, item 4 | built; no writer sets it yet (PR 7.3) |
| the sweep extension (`scripts/licence_sweep`) | PR 7.0, item 5 | built: the SBOM byte comparison and the corpus; the `fields/2` reader with 7.2a |
| a stable order of the candidates passed over; the stated value compared with the members of an expression by canonical id | PR 7.0, item 3 | built with 7.2a (2026-12-23): `ordered_conflict` and `holds_licence`, called by `_license_claims_conflict.py` |
| a claim per licence file for the copyright notices | PR 7.3 | not built: one entry of joined names today; two claims are an output change |
| the `file` table's facets printed (`project.license.file`) | PR 7.3 | not built: today's entry names `project.license`, or the file read; the claim holds the ruled place |
| `Tool` written `name==version`, not `name <version>` as a claim's `Tool` is (`pitloom.core.installed_tool.versioned_tool`): `assemble/spdx3/_document_files.py:195` (`magika==`, a content type's entry) | a follow-up | found in the review of PR #721 (step 5); the licence writers' three were moved to the space form by the second pull request, whose licence entry still prints `licenseid==<version>` on purpose (`core/legacy_licence_entry.py`) |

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
5. W3 on the Hatchling hook: in this page's pull request the hook gave
   its source as a string and used `stated_license`, which prints the
   same text without a claim. The second pull request gives it the
   claim route; the string front stays for a caller that holds a
   string, and a test holds the two fronts equal.
6. The `Tool` of a match, when LicenseID's version cannot be read (the
   lookup itself moved to `core/installed_tool.py` in the second pull
   request; what it does is unchanged).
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

## Open questions for the owner

All for the output change (PR 7.2 and PR 7.3). Nothing below is
applied: each point is as it is today, or as the claim holds it with
nothing printed. Each has the options seen and a pick; the pick is the
writer's, not a ruling.

1. **The `Tool` of a match when LicenseID's version cannot be read.**
   The legacy row of a matched text says "Tool is always written"
   (`core/claim/_legacy.py`), and [method.md](../../../design/provenance-taxonomy/method.md) that
   `matched` always carries `Tool`. Today such a match is written with
   no `Tool`, silently. Options:
   1. no `Tool`, as today: the rule of the claim then needs an
      exception;
   2. the tool's name with no version (`Tool: licenseid`), which is
      what the claim holds now;
   3. no match recorded: a LicenseID whose metadata cannot be read is
      a failure of the reading, said with a message;
   4. with 1 or 2, a `WARNING:` once per run (today nothing is said).

   Pick: 2 with 4. The tool is then always written, and an
   installation whose metadata cannot be read is said once. Beside it:
   a `METADATA` with a blank `Version:` gives the empty text, which is
   a version read: `Tool: licenseid==` today (read in the code; not run
   with a real blank `Version:`).
2. **The form of a tool.** Ruled: `<name> <version>` (a space). Since
   the second pull request's fix round every claim holds it
   (`versioned_tool`, the one writer, `backend_tool` included) and the
   licence printer alone rebuilds today's `licenseid==<version>`
   ([typed-claims-rest-built.md](typed-claims-rest-built.md#one-helper-for-tool-name-and-version)).
   Open: the lookups stay two, each as on `main` (LicenseID's lenient,
   fickling's and `backend_tool`'s strict); one lookup with the ruled
   `Tool: <name>` plus one `WARNING:` per tool per run is PR 7.3's.
3. **Where `Agrees` stands in a claim string.** Built: after `Basis`,
   before `Reason`, as the ruled example has it (Q7). Options: there;
   or last before `Value`. Pick: as built.
4. **Several agreeing sources in one string.** Built: one key, the
   labels joined by `, `; read back it is one label. Options: as
   built, the record being the form that keeps them apart; a key per
   source (`Agrees-1`, a new key name); a list escape in the string.
   Pick: as built.
5. **The facets of an agreeing source in the record.** The record of a
   run is made from the claim string, which holds the label alone, so
   `kind`, `asserter`, `basis` and the match facets of an entry do not
   reach the `fields/2` statement today. Options: the encoder takes
   claims, not strings, from PR 7.3 on; or the string grows keys for
   them. Pick: the encoder takes claims.
6. **What an agreeing entry must carry.** Q7 names `source`, `kind`,
   `asserter`, `basis` for every entry and `method`, `technique`,
   `tool` for a match. Built: only `source` is required, since an entry
   read from a string has nothing else. Options: as built; or the
   first four required once the record is made from claims (point 5).
   Pick: the second, in the pull request that makes point 5 true.
7. **`agrees` on a candidate of a conflict.** A candidate record does
   not take the key (`unknown-key`). Options: leave it so; or a
   candidate that lost may list who agreed with it. Pick: leave it;
   step 8 owns the conflict record.
8. **The `Tool` of the Hatchling hook's licence claim.** The hook's
   other claims carry `Tool: hatchling <version>`; its licence claim
   carries none, and a matched one carries LicenseID (a claim has one
   `Tool`). Options: none on a licence claim, as built; Hatchling on a
   stated one, LicenseID on a matched one; a second key for the reader
   of the source (a new key: the owner's). Pick: the second.
9. **The kind of the hook's licence source.** Built: `build-backend`,
   as the hook's other fields;
   [writers.md](../../../design/provenance-taxonomy/wiring-step-7/writers.md) says "as W1 to
   W3" (`manifest`). Pick: `build-backend`: the hook reads no file.
10. **The source of a dependency's stated licence.** Built: the source
    of its authors claim (label `installed metadata`, kind
    `environment`, no container), located at the header;
    [writers.md](../../../design/provenance-taxonomy/wiring-step-7/writers.md) gives W7 the kind `core-metadata` and the
    archive as container. Pick: as built for a dependency: one record,
    one source, whichever fact is read from it.
11. **A manifest read from an sdist.** The claim names the archive as
    its container; today's entry does not. Pick: print the container in
    PR 7.3, as the other fields of that manifest do.

## Shared files touched

- `core/legacy_entry.py`: `legacy_claim_source` added, and its name in
  `__all__`; nothing else.
- `core/claim/_legacy.py`: one row added (above); a second one by the
  second pull request (`build-backend`).
- `tests/core/claim/test_legacy_methods.py`,
  `tests/test_provenance_method_rows.py`: the new printer module in the
  list of files whose `Method` the scan cannot read; the new variant.
- `tests/test_provenance_builders_lint.py`: `member_source` removed
  from the approved builders (the function is gone).
- `tests/conftest.py`: the version read by `licenseid_version` is
  forgotten before each test, beside the two caches already cleared.
