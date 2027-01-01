---
Created: 2026-12-08
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 7: a reading that leaves no record today

See also: [licences.md](licences.md) (the step plan),
[writers.md](writers.md), [typed-run.md](typed-run.md),
[agreement-conflict.md](agreement-conflict.md),
[reason.md](../reason.md#found-and-ruled-2026-12-08-a-reading-that-gives-no-claim)
(the ruling this page applies).

Status (2026-12-08): each case was run once on `main` at 00c1801
(LicenseID 0.10.1, list 3.29.0, Linux) with

```text
SOURCE_DATE_EPOCH=1767225600 loom project <dir> --offline \
    --config <format = "annotation", detail = "full"> -o out.json
```

and its statements were then passed through the typed modules by the
scratch script of [typed-run.md](typed-run.md#how-it-was-run).

## How a case was made

One real fixture of the project route shows a case as it stands
(sniffio, case 5). For the others no project fixture has the input, so
a case is a directory of two files, kept out of the repository: a
`pyproject.toml` (name, version, and a `license` key where the row
says "stated") and one real file copied as `LICENSE`. The page names
the file copied. Where no real file has the input the row says
"built" and names what it was built from.

"Today" is what `main` writes. "Typed" is what the typed modules
return for the same statements; nothing in `src` calls them yet.

## The cases

| # | Case | Input | Stderr today (code) | The SBOM today |
| --- | --- | --- | --- | --- |
| 1 | several texts | `tests/fixtures/license-texts/numpy-2.5.5-LICENSE` | `INFO: FILE=LICENSE: holds several licences (BSD-3-Clause, BSD-3-Clause-Open-MPI, GPL-3.0-only); none concluded from it [license-ambiguous/several-texts]` | no licence; with `BSD-3-Clause` stated: the declared licence only |
| 2 | a notice that is the whole file | member `pipenv/patched/pip/COPYING` (612 characters) of the pipenv-2026.8.0 sdist | `INFO: FILE=LICENSE: only a notice or fragment of Apache-2.0; not concluded without a stated licence that agrees [license-ambiguous/notice]` | no licence; with `MIT` stated: declared `MIT` only, the same line |
| 3 | part of a text | built: the first 11 lines of `six-1.17.0-LICENSE` | the same line, for `MIT` | no licence; with `MIT` stated: declared and concluded `MIT` (`stated-agrees`), no line |
| 4 | a header that names a licence | built: the GPL-3 header of the sweep (`TIE_PROBES["gpl-3-header"]`) | none | no licence; with `GPL-3.0-or-later` stated: the declared licence only |
| 5 | a licence file that matches nothing | `real-world-projects/setuptools/sniffio-1.3.1`, its root `LICENSE` (184 characters) | none | declared `Apache-2.0 OR MIT` from `PKG-INFO`; nothing says the file was read |
| 6 | the manifest names no licence | built: classifier `License :: OSI Approved :: BSD License` and no `license` key | none | declared: a `SimpleLicensingText` "BSD License", `Source: pyproject.toml \| Field: project.classifiers` |
| 6b | the same, beside a licence file | the above and mousebender's `LICENSE` | none | declared: the text; concluded `BSD-3-Clause` (`single-text`); a `conflict/1` Annotation |
| 7a | not read: a link out of the project | `LICENSE` a symbolic link to a file outside | `WARNING: FILE=LICENSE: could not read for license files; outside the project directory [file-unreadable/outside-project]` | no licence, no record |
| 7b | not read: over the cap | `LICENSE` of more than 1048576 bytes | `WARNING: FILE=LICENSE: larger than the 1048576-byte license-detection cap; not read, so Pitloom concludes no licence [over-cap]` | no licence, no record |
| 7c | not read: a Git LFS pointer | `LICENSE` holding a pointer | none (a `DEBUG` line only) | no licence, no record |
| 7d | not read: a directory named `LICENSE` | - | none | no licence, no record |

Not produced:

- **a near miss** (best score between 0.8 and the gate 0.85): no file
  in `tests/fixtures/license-texts`, in the sdist fixtures read, or in
  the 78 licence files of the 42 distributions installed here scores
  there. The earlier sweep found 6 in 233 files
  ([reason.md](../reason.md#found-and-ruled-2026-12-08-a-reading-that-gives-no-claim));
  those files are not in this environment.
- **a tie**: "No real file ties at the top"
  ([licence-sweep-thresholds.md](../../../implementation/licence-sweep-thresholds.md));
  the built header of case 4 does not tie under rule X either.
- **a permission error**: the environment runs as root, and a mode
  change does not stop root from reading.

## What the rulings give

The ruling of 2026-12-08 (reason.md, "Found and ruled 2026-12-08"):
a reading that ends without a value is the outcome `inconclusive` in
the list `sources`, with one of six reasons; for the root it is
recorded always. A candidate it found goes to the conflict record as
`passed-over`.

| # | Typed today (run) | The record the rulings give | Ruling |
| --- | --- | --- | --- |
| 1 | outcome `inconclusive`, `several-texts`; nothing concluded; a conflict record lists the three ids as `passed-over` (`sbom-tool`, `detected`, `matched`) | the same; `Source: LICENSE \| Kind: package-file \| Outcome: inconclusive \| Reason: several-texts` | reason.md, 2026-12-08; conflict.md, "Candidate status" |
| 2 | rule X: the whole file is a notice (similarity 1.0, coverage 0.0539); declared `Apache-2.0`, concluded by `sole-statement`. With `MIT` stated: two declared licences, nothing concluded (`differs`), grade `compatible` | a claim, not an outcome: the file declares what its notice names | D8a; plan-inputs, "Rule X" |
| 3 | outcome `inconclusive`, `partial-notice`; nothing concluded (`notice-not-agreed`). With `MIT` stated: concluded `MIT`, `stated-agrees` | the outcome when alone; the stated claim with `Agrees: LICENSE` when it agrees | D8a; reason.md, 2026-12-08 |
| 4 | rule X: declared `GPL-3.0-or-later`, concluded by `sole-statement` | a claim; today the file is silent and leaves nothing | D8a |
| 5 | `no-match` for a file named as a licence file; the adapter has no record for it (`UNMAPPED`) | a custom text: "the file is named as a licence file" is the second condition, so a `LicenseRef-loom-text-<16 hex>` is declared. Its outcome is reason `no-match` only when the name does not say licence | plan-inputs, "Matches nothing needs a second condition" |
| 6 | outcome `inconclusive`, `names-no-license`; the value is left out of the relation | the outcome; no licence relationship, no `LicenseRef-` for "BSD License" | plan-inputs, "A value that names no licence" (2026-12-08) |
| 6b | declared `BSD-3-Clause` (the file), concluded by `sole-statement`; a conflict record holds "BSD License" as `passed-over`, rule `not-comparable` | the same | conflict.md, "Candidate status" |
| 7a | no statement: the reader returns before one exists | `Outcome: refused \| Reason: outside-project` (the reason comes back to the code with this writer: R-76, 2026-12-23) | basis.md, "Outcome of a source" (`refused`: "one record for the source, with its reason") |
| 7b | no statement | `Outcome: refused`, reason `over-<setting>` (the setting's name is not fixed for this cap) | the same; the form `over-<setting>` is ruled in wiring-step-2/flip.md (rulings table, RN, O-7 to O-9) and not built: the code maps to `over-cap` |
| 7c | no statement | `Source: LICENSE \| Kind: pointer \| Outcome: refused \| Reason: lfs-pointer`, and an `INFO:` line with a code that says to run `git lfs pull` and generate again; the pointer is not followed | ruled 2026-12-09 (relayed; [questions.md](questions.md), Q3) |
| 7d | no statement | nothing: no licence file is there (`unavailable`, silent) | ruled 2026-12-09 (relayed; [questions.md](questions.md), Q3) |

Three things follow for the plan:

1. **Cases 2, 4 and 6b change a licence value or a relationship.**
   Case 2 with `MIT` stated moves from "declared `MIT`, one `INFO`
   line" to two declared licences and a conflict record. Case 6b moves
   the declared licence from a text to `BSD-3-Clause` and drops the
   `LicenseRef-`. These belong to the PR that switches the reading
   ([licences.md](licences.md), PR 7.2), with a reversed-reading sweep.
2. **Case 5 has no typed writer.** `_license_claims.UNMAPPED` lists
   `licence-file-outcome: no-match` as "a custom text, not built".
   The custom text element exists today for a stated text that matches
   nothing (`_get_or_create_text_body`); the licence-file route never
   reaches it. PR 7.2 builds it.
3. **Cases 7a to 7d have no statement at all.** The file reader
   (`pitloom.extract._license_detect.read_license_file`) returns `None`
   after the message, so the typed modules never see the file. A
   source outcome for them needs a writer at the reader, fed by the
   message code: `CATALOGUE_TO_REASON` (`core/claim/_reasons.py`)
   already maps `over-cap`, `lfs-pointer`, `file-unreadable` and
   `file-unreadable/outside-project`. Case 7c has no catalogue line
   above `DEBUG` to map from: its `INFO:` line and code are new.

In case 1 the stated `BSD-3-Clause` is also one of the three ids the
file holds. The run lists it as `passed-over` beside a standing claim
of the same value. That is the ruled form: "beside a concluded
licence the record lists it too" (conflict.md, "Candidate status").

## The detection entries without a `Rule`

The earlier page counts "2 `licenseid_detection` entries without a
`Rule`, one package"
([wiring-steps-7-to-9-measured.md](../wiring-steps-7-to-9-measured.md#a-second-look-at-conflicts-and-licences)).
Found in this run: 8 entries, 4 manifests (a package entry and a
licence-element entry each).

| Fixture | Manifest key |
| --- | --- |
| `real-world-locks/pylock/snowflake-cli-3.26.0` | `license = {file = "LICENSE"}` |
| `real-world-extras/flit/etils-1.14.0` | `license = {file = "LICENSE"}` |
| `real-world-extras/flit/mousebender-2025.1` | `license = {file = "LICENSE"}` |
| `real-world-extras/hatchling/dinglehopper-0.11.0` | `license = {file = "LICENSE"}` |

The earlier 2 are snowflake-cli; the other 6 are in
`real-world-extras`, which the earlier corpus appears not to have
held ([writers.md](writers.md#counted-in-a-run)).

### The path

1. `pyproject-metadata` (and Hatchling) read a `file` table's file and
   hand its text on as `license.text`. `_resolve_license_hint` so
   keeps the field name `project.license`.
2. `pitloom.extract._license.stated_license` (line 224) takes the text
   as the hint. A hint that is no expression goes to
   `detect_license_from_text(hint)`.
3. `detect_license_from_text` (`_license_text_match.py`) calls
   `read_license_text` and returns its `.expression` only. The
   `LicenseTextReading`, with its `.rule`, is dropped here.
4. `stated_license` then writes the entry by hand:
   `"<hint source> | Method: licenseid_detection"`, plus the tool tag.

The entry (mousebender, run):

```text
Source: pyproject.toml | Field: project.license | Method: licenseid_detection | Tool: licenseid==0.10.1
```

A licence file on the candidate route goes through
`license_from_candidates` (line 99), which keeps the reading and
writes `reading.provenance(source)`: the same match with
`Rule: single-text`. A `text` table whose text is a licence body takes
the path above too; no fixture of this run has one.

### The fix, and the PR that carries it

By D2 a `Rule` stays on a conclusion only: the match of a text is a
claim with `Method: matched | Technique: license-text | Basis:
declared`, and it has no rule. So the fix is not to add
`Rule: single-text` to this entry; it is that no matched statement
carries one. The typed claim for mousebender (run; its `Tool` in the
ruled space form, where the printed entry above keeps `==`):

```text
Source: pyproject.toml | Kind: manifest | Location: project.license | Asserter: originator | Method: matched | Technique: license-text | Tool: licenseid 0.10.1 | Basis: declared | Value: BSD-3-Clause
```

- PR 7.1 (output-neutral) keeps today's entry byte for byte: the
  legacy form of this writer has no rule, and the sweep would show a
  rule added there as a difference.
- PR 7.2 (the reading) carries the fix: `stated_license` and
  `license_from_candidates` both go through `read_statement`, so one
  function reads a text whichever key named it, and the reading is no
  longer dropped at step 3.
- A wish for `Rule: single-text` on this entry before then (one line
  in `stated_license`, through `read_license_text`) would be an output
  change with no ruling behind it and is not planned.

Ruled 2026-12-09 ([questions.md](questions.md), Q4): the location
is `project.license.file`, and the table is one source: the file it
names is not counted again, so the licence is concluded by
`sole-statement`. The claim above is the typed modules' output of the
run, which still has `Location: project.license`.
