---
Created: 2026-12-08
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring steps 7 to 9: what was measured

> `conflict/2` below is the record 0.26.0 writes as `conflict/1`.

See also: [wiring-steps-3-to-6-measured.md](wiring-steps-3-to-6-measured.md)
(the areas before these),
[wiring-step-2/content-facts.md](wiring-step-2/content-facts.md) (the
step plan).

Not built. The step page lists the steps (owner, 2026-12-08;
[wiring-step-2/content-facts.md](wiring-step-2/content-facts.md#how-steps-2-to-9-ship-owner-2026-12-08)):
step 7 licences, step 8 the conflict record with the other statement
kinds, step 9 the clean-up. These are the three areas measured here.

Measured on 2026-12-08 by one sub-agent, offline, not checked a second
time: 61 project SBOMs (from 64 sources: project fixtures, real source
distributions, lock fixtures), 27 model runs with `--enrich`, 4 merges;
Annotation form, detail `full`. A row marked "read" was read in the
code and not run. Not measured: the network routes, loom dataset
folders, Windows.

## Licences

| Finding | Number |
|---|---|
| Licence entries over the 61 runs | 204 |
| Entries with no method word (`license`) | 146 |
| `licenseid_detection` | 42 (40 with `Rule: single-text`, 2 with no rule) |
| `licenseid_resolution` | 15 |
| Concluded licence, `stated-in-file` | 1 |
| Rules named in `extract/_license_rules.py` | 7; 2 seen in the runs (`single-text`, `stated-in-file`) |
| Rules in `core/claim` (`CONCLUSION_RULES`) | 8 |
| Source labels with no row in the legacy mapping | `LICENSE` (23), `LICENSE.txt` (8), `LICENSE.md` (2), an `__init__.py` path (2) |
| Several texts, no licence found, a notice only, a candidate rejected | no entry; an `INFO:` line only (read) |
| Writing sites | project readers 8, concluded licence 2, `License-File` 1, licence elements 2, models and datasets about 12 (read) |

The typed licence modules (`_license_statement`, `_license_conclude`,
`_license_claims`) give a `Claim`, a `SourceOutcome` and a
`ConflictRecord`, and only `scripts/licence_sweep` uses them: nothing
in `src` writes from them.

## Conflict records

| Finding | Number |
|---|---|
| `conflict/1` Annotations over the 61 runs | 21, in 16 SBOMs |
| By field | licence of a dependency 16, licence of the main package 1, `version` 3, `requires_python` 1, `dependency_version` 0 |
| What a candidate holds | `value`, `role`, `source` (a whole old-form string), and `ref` for a licence |
| Roles written | `declared` 41, `detected` 1 |
| Not recorded | the winner, the rule applied, a rank, the evidence, that two sources agree |
| Writers | 3 sites and 2 producers, through one `build_conflict_annotation` (read) |
| `conflict/2` in `core/claim` | defined (a status, slot and rule per candidate, a grade per pair, `no_conclusion`); no writer (read) |

## Other statement kinds

| Kind | Written | Seen |
|---|---|---|
| `fields/1` | `_provenance_encoders.py` | 940 over the projects, 28 over the models |
| `artifact-metadata/2` | `provenance.py` | 27 of 27 models |
| `enrichment/1` | 4 sites; `changes` of field, before, after, role, source | 0 over the fixtures; 1 from a README made by hand |
| `unification/1` | `fragments.py`; `criterion`, `unified`, `fragments` | 1 over 4 merges (criterion `license`) |

## Reasons, outcomes, the `minimal` rule, the legacy mapping

| Finding | Number |
|---|---|
| Reasons with a writer | 3 (`over-cap`, `file-unreadable`, `dir-unlistable`), all in the dataset hash |
| Reasons defined with no writer | 7 of the 10 general ones, and the 6 for a licence with no conclusion |
| Source outcomes written | none of the 5 |
| Entries `minimal` keeps, projects | 1,387 of 2,159; every entry with a method word passes |
| Entries `minimal` keeps, models | 298 of 298 |
| The `minimal` rule for a claim | read only: no claim-form output exists yet |
| Legacy mapping | 107 values, 13 with no row |

The 13 with no row: seven that belong to no one area (`unknown`,
`Unknown source`, `SBOM author`, `AI agent`, the agent-with-vendor
label, `Version resolved: Project lock file`, `Phantom dependency
bundled in distribution artifact`), three of the model readers (`AI
model metadata`, `model file / Hugging Face Hub`, `Dataset metadata`),
and one each of dependencies (`lock file`), licences (`LICENSE`) and
project metadata (`setup.py, setup.cfg`).

A second look (2026-12-08, one sub-agent, 61 offline SBOMs, not checked
a second time; "read" is read in the code). Of the seven labels of no one area, none needs a
kind of its own from a run of today's code:

| Label | Where it comes from | Seen |
|---|---|---|
| `SBOM author`, `AI agent`, the agent-with-vendor label | no code in `src`; the enrichment skill writes them (read) | not run |
| `unknown` | only when the caller of the loom library cannot be found (read) | 0 |
| `Unknown source` | a default, only when a dependency has no provenance (read) | 0 |
| `Version resolved: Project lock file` | a note on the version, not a source | 80 entries (and 85 of the build-time text) |
| `Phantom dependency bundled in distribution artifact` | free text on a bundled dependency (read) | 0 |

The lookup of the legacy mapping matches the whole string only: it does
not use a row's pattern, nor the older spellings a technique lists.

The classes of reasons ([reason.md](reason.md)): fault, limit, policy,
denied, reference, not able. The page calls the class names
provisional. (Measured then: a class is not written in the SBOM, only
the reason. Ruled 2026-12-09, step 9 Q12: the class is written; not
built.)

## A second look at conflicts and licences

Measured 2026-12-08 (one sub-agent, 61 offline SBOMs, not checked a
second time; "read" is read in the code, not run). The rules of the
conflict record are in [conflict.md](conflict.md).

Where two sources are compared and agree, nothing is written at any
site:

| Site | What is compared | Agreed, in the runs |
|---|---|---|
| project metadata against the installed metadata | version, `requires_python`, licence | 4 fields, one fixture |
| declared against concluded licence | the licence id after classification | 30 of 61 SBOMs; seen only as two relationships to one licence element |
| a declared range or pin against the locked version | the version | 206 (40 pins, 166 ranges) |
| the PyPI index's hash against the downloaded file's | the digest | read; the route writes both entries |
| fragments with equal digests | the digest | read; recorded as a unification |

Not compared anywhere: a lock file's hash against the bytes, a wheel's
`RECORD` against the bytes, a model's licence in its file against its
card (a cascade: the card, else the file).

Other findings:

| Finding | Detail |
|---|---|
| Selections with no record, listed in [conflict.md](conflict.md) | all 17 sites still exist |
| Selections with no record, not listed there | 6: the order of lock files, pin over lock over environment, a fragment over a generated value, the first licence file that states a licence, the model card over the file for a licence, the first dataset field met |
| Sites that use a tie-break | 5; what each would lose under `no-rule`: a later dataset reference's value, a later fragment's value, all installed metadata of the project, a second file's element, ONNX's earlier values of a repeated key |
| The order of a format's library | ONNX keeps the last of a repeated key, as its library does, and names up to 3 keys in a warning; fragments are merged in the order of their file names |
| `registry-key-ambiguous` | a key of the ID registry shared by several things; what is lost is a key, not a value of a field; no claim record |
| The typed licence modules | build a conflict record when two or more candidates stand and nothing is concluded or one is passed over; a source outcome with one of six reasons when a file gives no licence; no record for a licence file that matches nothing, nor for a file not read |
| The 2 detection entries with no rule | one package (`license = {file = "LICENSE"}`): the text reaches a function that returns the expression only and drops the rule |
| `enrichment/1` | 3 writing sites; keys `field`, `before`, `after`, `role`, `source`; it has no asserter and no method; `before` has no place in a claim (a claim's change holds the source's wording, not an earlier value) |
| `unification/1` | criteria in the code: `id`, `license`, `sha256`, `structural`; only `license` and `sha256` are recorded |

Ruled (owner, 2026-12-08), from the first table: an agreement is
written on the claim that stands, in a key `agrees` that lists each
source that gave the same value (its label, kind, asserter and basis);
in the string form, `Agrees: <source>`. Of two that agree, the one with
the stronger basis stands (a measured hash over a stated one). This
gives [conflict.md](conflict.md) ("What is recorded", item 5: "recorded
once; the sources of an agreeing value may be listed") its form, and it
takes the place of the two entries the PyPI address route writes side by
side. Only what the code compares can be recorded so: today a licence, a
version against the installed one, a hash on that route. A declared
range that the locked version satisfies is not an agreement of two
values and is not part of this ruling. Not chosen: a record of its own
with a grade `equal`; two entries with no word that they were compared.

Not measured: the network routes, what the typed modules would write on
these 61 runs (no writer exists), Windows.

