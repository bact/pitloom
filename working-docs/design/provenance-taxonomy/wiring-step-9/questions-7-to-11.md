---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 9: questions 7 to 11

See also: [questions.md](questions.md) (the header, Q1 to Q6),
[questions-12-to-19.md](questions-12-to-19.md) (Q12 to Q18, what is
settled by a page, what was not checked),
[final-switch.md](final-switch.md) (the plan),
[pull-requests.md](pull-requests.md), [deferred.md](deferred.md).

## Q7. The document id seeded from typed facts only

Blocks 9.4a.

Facts: ruled 2026-11-28 (hazard 1, step (b)): "built in the code
stage", ids "change once, in the release of the code stage". Read:
`compute_doc_uuid` still takes a seed text
(`core/models.py:164-202`). No step page plans (b). Ruled since
(2026-12-08, step 4, Q4): the `"unknown"` version "that feeds the
document id stays".

Options: A. in step 9, before the release (ids move once, with the
release that already moves the provenance); B. after the release (ids
move in a second release). Pick: A, as ruled. Asked with it: does the
seed of a library caller who set the `locked_dependencies` provenance
text by hand stop counting, as (b) says ("whoever wrote the text")?
Pick: yes.

**Ruled (owner, 2026-12-09): "accept"**, A and the pick on the hand-set
text. Not chosen: B.

- a. The document id seed moves to typed facts in step 9, before the
  release, so ids move once.
- b. The seed uses typed facts of the lock source (its kind and label),
  not a formatted provenance line. The exact fields are shown to the
  owner, with before/after ids, in the PR (so they are not ruled yet).
- c. A library caller's hand-set provenance text no longer counts in
  the seed.

Tests wanted, per pair: no lock against an empty lock; `pylock.toml`
against `poetry.lock`; the same lock with a different resolved set. Also
a check that the registry-pinned element ids hold (to verify, not
asserted). Not built.

## Q8. The open points of the run record and the lookup

Blocks gate RG-N5; some block 9.5b.

P1 to P12 of [deferred.md](deferred.md#open-points-no-step-holds).
Step 8's Q6 is ruled since (owner, 2026-12-09): an
element lies in at most one run-record scope, and in two differing
scopes its entries are written out, with an `INFO:` line. This plan
reads no P point as answered by it; P9's pick below follows its
manner. Picks, each one line:

| Point | Pick |
| --- | --- |
| P1, no run record from the loom library | its fragment gets a run record on a document element of its own, or its measured hash gets its own entry; the second is smaller and needs no new element: pick the entry |
| P2, a merge's record lists settings it did not use | keep (O-5: "listed all the same, with what was in force") |
| P3, no bound on a scope's `element` list | no cap on what is written (a cap bounds reading, never reporting); a `WARNING:` over a size, not now |
| P4, a stated number over the limit with no entry | an entry `not-measured`, `over-size-number-limit`, as a measured one has |
| P5 to P8, the checks per default | fixed in the PR that adds the second default (5.2 or 6.2); a gate here that they are |
| P9, a fold that changes another field | with the second default, as P5; the element's entry for that field is written out, as Q6 of step 8 rules for two scopes |
| P10, per field or per value | per field, except where a ruling says per value (the hash, RR-8) |
| P11, P12, the comment line and the consumer's lookup | the user page says it (gate RG-D2); no code |

**Ruled (owner, 2026-12-09): "accept all picks and don't forget to pass
good briefs to relevant items".** P1 to P12 as the picks of the table.
Said by the session with the picks, and accepted by the owner (not the
owner's own words): the checks of P5 to P8 are written into the brief
of the PR that adds the second default (5.2 or 6.2), and a step 9 gate
verifies them. The gate, RG-N6, is this plan's own. Not built.

## Q9. The release: its number, and what comes before the tag

Does not block a PR; blocks 9.7's list.

Facts (read): six catalogue lines say `since="0.26.0"`; the version is
`0.25.2` (`src/pitloom/__about__.py:8`). The roadmap puts the mutation
backfill after "the provenance taxonomy code stage lands".

| Point | Options | Pick |
| --- | --- | --- |
| a. The number | 0.26.0; another | 0.26.0 |
| b. The mutation backfill | A. after the tag, as its own work, with gate RG-R3 (the frozen modules only) before it; B. all of it before the tag | A |
| c. A release candidate on PyPI first | A. none (private alpha); B. `0.26.0rc1` | A |

**Ruled (owner, 2026-12-09): "accept all. no rc."** a. The number is
0.26.0. b. The mutation backfill comes after the tag, with a mutation
pass on the frozen modules before it (gate RG-R3). c. No release
candidate. Not chosen: another number; B of b and c. The owner ruled only "no rc". This plan's own
reading (not ruled): where it says "release candidate" it means the
commit that is tagged (see 9.7 in [pull-requests.md](pull-requests.md));
nothing is published before the tag.

## Q10. Renames outside the SBOM: when, and which flags beyond the ruled one

Does not block a PR; decides whether 9.2c is before the tag.

Ruled 2026-11-23 (renames-and-migration.md:41-47, "the three words
stand"): `DatasetReference.role` becomes `relationship_type`, the
fragment key `role` (`ROLE=`) becomes `describes`, and
`--content-type-method` becomes `--content-type-detector`. No step
holds them (inventory X1 to X3). Ruled 2026-12-08 (RR-7): a flag "may
later be renamed to match its setting's name"; "not decided per flag
yet".

| Point | Options | Pick |
| --- | --- | --- |
| a. The three ruled renames | A. in this release (9.2c), while the release already changes what a user reads; B. a later release | A: they are ruled, and "the project keeps no backward compatibility yet" (the same page) |
| b. The flags with no ruling, as `--max-dataset-hash-bytes` beside the setting `dataset_hash_size` | A. none in this release, filed on the roadmap; B. renamed now | A: a flag is no term of the SBOM, and B costs the option matrix and every skill that names a flag |

**Ruled (owner, 2026-12-09).** a. The three renames ruled 2026-11-23
ship in this release (PR 9.2c: ruled; being built in its own PR, not
merged). b. Flags with no ruling
are not renamed now; they go on the roadmap. Not chosen: B of each.

## Q11. "After step 9": after the release?

Does not block. "High signal" for `minimal` is "decided after step 9"
(2026-12-09). This plan reads it as after the release: the release
ships the amended R-3 rule (an area may keep more, never fewer).
Options: A. so; B. decided inside step 9. Pick: A. The detail level
is a setting, not a term; changing what it keeps later renames
nothing.

**Ruled (owner, 2026-12-09): A.** "After step 9" means after the
release. Not chosen: B.
