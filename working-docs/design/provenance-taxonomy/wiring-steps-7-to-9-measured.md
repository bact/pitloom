---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring steps 7 to 9: what was measured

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
