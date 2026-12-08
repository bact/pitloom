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

Status (2026-12-09): built in one pull request, not merged. No output
changes: proved by run, below.

## What was built

Groundwork (PR 7.0 of the plan):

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

The writers (PR 7.1 of the plan), each building a claim and printing
today's string:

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
`stated_licence_entry`, `matched_licence_entry`).

## The proof, run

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
6. `licenseid_tool()` reads the installed version where a claim is
   built; `_with_tool_tag` (the string front) still leaves `Tool` out
   when LicenseID's version cannot be read.

## Shared files touched

- `core/legacy_entry.py`: `legacy_claim_source` added, and its name in
  `__all__`; nothing else.
- `core/claim/_legacy.py`: one row added (above).
- `tests/core/claim/test_legacy_methods.py`,
  `tests/test_provenance_method_rows.py`: the new printer module in the
  list of files whose `Method` the scan cannot read; the new variant.
- `tests/test_provenance_builders_lint.py`: `member_source` removed
  from the approved builders (the function is gone).
