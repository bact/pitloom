---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# One relationship per edge: the fold of duplicate relationships

See also: `src/pitloom/assemble/spdx3/_relationships_fold.py` (the code),
`tests/assemble/test_relationships_fold.py` (the regression tests),
[recurring-bug-patterns.md](recurring-bug-patterns.md) ("Every route that
builds one entity shares its identity rule").

## What was wrong

`fragments._dedupe_relationships` keyed a relationship on
`(from, relationshipType, frozenset(to))` and dropped every later one with no
line. The survivor was the first in `_canonical_merge_key` order (class name,
then `spdxId`), so the lowest id won with *its* fields only:

- a `comment`, `scope`, `completeness`, `startTime`/`endTime` or the class
  (`Relationship` vs `LifecycleScopedRelationship`) of the other was lost,
  silently;
- which fields survived depended on which edge got the lower id: in a build,
  ids are minted in creation order, so on input order;
- a reference to the dropped edge (an `Annotation` subject) dangled. The
  dangling-reference check missed it: the removal went round the object set's
  index, which still held the removed id;
- it ran only in `merge_fragments()` (CLI directory build, Hatchling hook,
  `loom merge`); `build()` (library, sdist/wheel targets) did not fold.

## Inventory of producers (probed 2026-12-21)

A probe built each case through `build()` or merged two fragments and listed
the groups of one `(from, type, to)`.

| Producer | Same edge twice? | Fields that differ |
| --- | --- | --- |
| `dataset.py` model -> dataset, two roles with no SPDX 3.0.1 type (`finetunedOn`, `validatedOn`) | yes (PR #767 removes it) | `comment` |
| `ai.py` script `hasDataFile` model, a library caller's two `usage_files` entries for one script | yes (the scanner merges them first) | `comment` (`read access`, `write access`) |
| `_ai_base_model.py` `descendantOf`, a base model in two spellings or listed twice | no: folded by identity upstream | - |
| `deps.py` `dependsOn`, one dependency in two spellings, markers, URLs, direct and locked | no: canonical dependencies first | - |
| dataset licence stated by two references of one dataset | no | - |
| loom SDK (`_loom_active_run.py`) | no within a run (`dict.fromkeys`); across runs only identical edges | - |
| a fragment restating an edge of the build or of another fragment | yes | any: `comment` (a `base_model_relation:` comment vs none), class, `scope`, `completeness`, times, `description` |

## Decision per field

| Field | Decision | Why |
| --- | --- | --- |
| class, `scope` | in the key: two edges kept | a runtime and a development `dependsOn` are two facts; folding would drop one or invent a scope |
| `completeness` | in the key | `complete` vs `noAssertion` of one `to` set is a conflict between two sources; keeping both loses nothing, picking one needs a rule nobody has ruled on |
| `startTime`, `endTime` | in the key | two intervals are two statements |
| `comment` | folded: joined (`_merge_comment`), in content order | both texts stay; nothing to warn about |
| list properties (`externalIdentifier`, `externalRef`, `verifiedUsing`, `extension`) | folded: united (`_merge_list`) | lossless |
| `name`, `summary`, `description` | folded: first in content order kept, `fragment-conflict` `WARNING:` for the other | the existing conflict line and code (no new code) |
| `creationInfo`, `spdxId` | the kept edge's own | |

The kept edge is the one of the lowest `spdxId` (fixed in a fragment, so the
fragment order does not matter). Its folded fields are computed by folding
every edge of the group, in content order (`_signature`, then id), into a
blank of its class: the result does not depend on which edge held the lowest
id. Every reference to a dropped edge is rewritten to the kept one
(`_fragments_unify.rewrite_references`), then the index is rebuilt.

`build()` calls the same function last, so every surface folds alike;
`merge_fragments()` calls it again after the fragments are in.

A fold that loses nothing is a `DEBUG` line only, as an element unified by id
is; no unification annotation records the dropped relationship ids
(candidate follow-up if a consumer needs the old ids).

## Rejected

- Survivor chosen by content (first `_signature`): then the kept id moves
  when a build mints ids in another order, though the content is stable.
- Merging `completeness` by rank (`complete` > `incomplete` > `noAssertion`):
  a rule not ruled on; reconsider with the owner if two-edge output proves
  noisy.
