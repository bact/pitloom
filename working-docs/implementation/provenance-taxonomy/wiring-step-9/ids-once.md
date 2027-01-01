---
Created: 2026-12-24
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# 9.4a and 9.4b, built: the ids that move, once (slice 13)

See also: [questions-7-to-11.md](../../../design/provenance-taxonomy/wiring-step-9/questions-7-to-11.md) (Q7, the document id),
[questions-12-to-18.md](../../../design/provenance-taxonomy/wiring-step-9/questions-12-to-18.md) (Q14, the record ids),
[what is left](../../../design/provenance-taxonomy/steps-8-and-9-remaining.md) (row 13) and its
[question 3](../../../design/provenance-taxonomy/steps-8-and-9-remaining/questions.md).

9.4a is built: the document id takes `lock_seed_facts` (`core/lock_origin.py`).
9.4b is built: every record id comes from `core/annotation_id.py`.
`tests/test_annotation_id_sites.py` holds that; one place mints the bare form,
`_fragments_ids.py`, for an Annotation that is no such record: another
tool's, or one of 0.25.x (its schema is under `https://pitloom.dev/`).

## What moves

| Record | Before | After | Where |
| --- | --- | --- | --- |
| `fields` | `Annotation-<n>` | `Annotation-fields-<n>` | `provenance.py` |
| `fields` of the loom library (Q14 d: read, it is `fields`) | `Annotation-<n>` | `Annotation-fields-<n>` | `_loom_dataset.py` |
| `fields` a merge writes out (question 3 A) | `VerifiedUsing-<16 hex>` | `Annotation-fields-<16 hex>` | `_run_record_write_out.py` |
| `run` | `RunRecord-<n>` | `Annotation-run-<n>` | `_run_record.py` |
| `run` a merge moves | `RunRecord-<16 hex>` | `Annotation-run-<16 hex>` | `_run_record_merge.py` |
| `enrichment` | `Annotation-<n>` | `Annotation-enrichment-<n>` | `ai.py`, `_document_model.py`, `_document_enrichment.py` |
| `artifact-metadata` | `Annotation-<n>` | `Annotation-artifact-metadata-<n>` | `_provenance_artifact_metadata.py` |
| `conflict/1`: licence (its content stays until slice 10) | `Annotation-<n>` | `Annotation-conflict-<n>` | `_document_conflicts.py`, `_license_conclusion.py` |
| any of these a merge gives a new id | `Annotation-<n>` | the kind's, by `statement_kind` | `_fragments_ids.py`, `rename_id_clash` |
| `conflict/2` of a build or a merge | `Annotation-conflict-<n>` | the same | `_document_conflicts.py`, `_fragments_conflicts.py` |
| `unification` | `Annotation-unification-<n>` | the same | `fragments.py` |
| an Annotation of another tool, or of 0.25.x, that a merge gives a new id | `Annotation-<n>` | the same | `_fragments_ids.py` |

The document id moves only where there is a lock or pin file; every id under
it moves with it. The seed takes `lock-source`, the kind and the label
(`lock-file`, `uv.lock`), in place of the text `Source: uv.lock | Method:
resolved_lockfile | Note: supersedes poetry.lock`.

## 9.4a: the seed, and the ids before and after (Q7 b)

The seed of a document with a lock is name, version, dependencies, an empty
part and the mark `locked-dependencies`, the locked dependencies, then these facts, then the
package's Merkle root (and, for an archive of unknown identity, its file
name), joined by NUL. The mark is new: without it, `a` and `b` declared gave
the id of `a` declared with `b` locked.

| Fact | Values |
| --- | --- |
| the word `lock-source` | fixed |
| the kind | `lock-file`; `pin-file` for `requirements.txt` |
| the label | `pylock.toml`, `uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock`, `requirements.txt` |

The projects of `tests/core/test_lock_origin.py` and `test_models.py`, one per
reader:

| Lock | Before | After |
| --- | --- | --- |
| `uv.lock` | `demo-3ed4d0cf-033c-5718-a6ac-0a53528fe7ee` | `demo-061d6634-31e5-50c9-827a-8bf80e3b9dc6` |
| `uv.lock` that replaced a `poetry.lock` (`[tool.poetry]` only) | `demo-32d2192f-7005-5339-8565-243b894357bc` | the same as without it |
| `pdm.lock` | `demo-588c2071-b5a0-5883-8de3-52c57bb46b22` | `demo-025193c9-0061-53a3-bb00-d9734635e4ef` |
| `Pipfile.lock` | `demo-50cac38e-f151-5cb3-a617-6e4cc775d2d4` | `demo-85688359-7054-5a14-9069-2f22ed3b5905` |
| `requirements.txt` | `demo-f154939d-ad63-5c6c-b3a5-1ee96752cde5` | `demo-ebb16232-f565-5b59-a8e5-db7dc6050f0f` |
| `pylock.toml` | `locked-app-e3a81b9b-c82a-5658-ad0a-9f82a2758350` | `locked-app-5c3990b5-2218-5be2-9e6a-4067dacf8d9e` |
| `poetry.lock` | `poetry-app-19c9284a-4a45-5dc9-a4d7-507d9655d956` | `poetry-app-a8114d83-36bd-5109-8ec0-df50c127441a` |

A document with no lock and no pin file keeps its id.

A fragment that `loom enrich --project-dir` wrote before the change names the
old ids: merged into a new SBOM of a project with a lock, it fails with
`reference-not-found`, whose message says to run the enrichment again. The
CHANGELOG says it too.

## Measured, with both switches made in a throwaway copy

`loom project --offline` on the 23 projects of `tests/fixtures/projects` that
give an SBOM: the document id moves in 2 (the two with a lock), the record
ids in all, and with the ids taken out every element is equal in all 23.

The ids a registry holds stay (Q7): `sampleproject-poetry` with a registry
harvested before the switch keeps the ids of its 50 packages; what no
registry holds moves with the document id: the creator, the agent, the
tool, the SBOM, the relationships and the Annotations.

An SBOM with the old ids merged with one of the same document with the new
ids may hold each record but the run's twice: the merge finds an equal record
under another number only when some id of the two says two different things. So
a model's SBOM holds them twice; a project's with a licence and a version
conflict holds each once, as `Annotation-conflict-1` is another record in each. Two SBOMs
of one form merge as today. Fits Q1 (a merge reads no old form);
`docs/fragments.md` says it.

## 9.4b, as built

- Two PRs, merged back to back: 9.4a, then this one (Q14 a). A licence
  conflict gets its new id now, and `conflict/2` content in slice 10, so its
  id moves once (coordinator, 2026-12-24).
- A fragment's statement whose `schema` is of another kind than its `kind`
  (`run/1` with `fields`), or has no version, is no record of Pitloom's: a
  merge that renames it writes `Annotation-<n>`.
- `_run_record_write_out.py` passes the element's id, not the
  statement, to `content_annotation_id`: two elements may have equal ones. An
  id with a lone surrogate has a digest too.
- The content sweep (`scripts/content_sweep/`) reads both forms, and calls a
  move to a kind's count a renumbering.

Measured before and after this part: the SBOMs of the 23 fixture projects and
22 merges of two of them are equal with the Annotation ids taken out. A merged
SBOM's own document id is made from its input files, so it moves when they are
generated again.

## Taken, owner to confirm

1. The file a lock replaced (`supersedes`) is no longer part of the document
   id: Q7 b names the kind and the label only; the
   ruling of 2026-11-28 it builds on listed "which lock, which method, which
   lock it supersedes". A stale `poetry.lock` beside
   a `uv.lock` then moves no id (it did in a `[tool.poetry]` project), and two
   SBOMs that differ only in `Note: supersedes poetry.lock` share an id. The
   other choice keeps it as a third fact.
2. A document whose locked dependencies a library caller sets with no origin
   is seeded by those dependencies alone (Q7 c). A recorded origin seeds
   whatever becomes of the text; a caller who drops the lock sets
   `locked_dependencies_origin` to `None` too.
3. A record renamed in a merge keeps its kind in the new id; no page says so.
4. The mark before the locked dependencies: Q7 names the lock facts only. It
   moves no id that does not move anyway, but for a library caller's locked
   dependencies with no source.
