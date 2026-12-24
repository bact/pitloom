---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# 9.4a built, 9.4b prepared: the ids that move, once (slice 13)

See also: [questions-7-to-11.md](questions-7-to-11.md) (Q7, the document id),
[questions-12-to-18.md](questions-12-to-18.md) (Q14, the record ids),
[what is left](../steps-8-and-9-remaining.md) (row 13) and its
[question 3](../steps-8-and-9-remaining/questions.md).

9.4a is built: the document id takes `lock_seed_facts` (`core/lock_origin.py`).
9.4b is not: `core/annotation_id.py` (the record ids) is built and not called.
`tests/test_annotation_id_sites.py` lists the places that mint another form
(one stays: `_fragments_ids.py`, for another tool's Annotation), and holds a
strict `xfail` test that passes once the record ids move. Slice 10 comes
before 9.4b.

## What moves

| Record | Today | After | Where |
| --- | --- | --- | --- |
| `fields` | `Annotation-<n>` | `Annotation-fields-<n>` | `provenance.py` |
| `fields` of the loom library (Q14 d: read, it is `fields`) | `Annotation-<n>` | `Annotation-fields-<n>` | `_loom_dataset.py` |
| `fields` a merge writes out (question 3 A) | `VerifiedUsing-<16 hex>` | `Annotation-fields-<16 hex>` | `_run_record_write_out.py` |
| `run` | `RunRecord-<n>` | `Annotation-run-<n>` | `_run_record.py` |
| `run` a merge moves | `RunRecord-<16 hex>` | `Annotation-run-<16 hex>` | `_run_record_merge.py` |
| `enrichment` | `Annotation-<n>` | `Annotation-enrichment-<n>` | `ai.py`, `_document_model.py`, `_document_enrichment.py` |
| `artifact-metadata` | `Annotation-<n>` | `Annotation-artifact-metadata-<n>` | `_provenance_artifact_metadata.py` |
| `conflict/1`: licence (dependency and base model: done, #878, #877) | `Annotation-<n>` | `Annotation-conflict-<n>` | with `conflict/2`: slice 10 |
| any of these a merge gives a new id | `Annotation-<n>` | the kind's, by `statement_kind` | `_fragments_ids.py`, `rename_id_clash` |
| `conflict/2` of a build or a merge | `Annotation-conflict-<n>` | the same | `_document_conflicts.py`, `_fragments_conflicts.py` |
| `unification` | `Annotation-unification-<n>` | the same | `fragments.py` |
| another tool's Annotation a merge gives a new id | `Annotation-<n>` | the same | `_fragments_ids.py` |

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
ids holds each record but the run's twice: the merge finds an equal record under
another number only when the two number the same ids differently. Two SBOMs
of one form merge as today. Fits Q1 (a merge reads no old form); it belongs
in the release notes.

## For 9.4b

- Two PRs, merged back to back: 9.4a, then 9.4b, the record ids (Q14 a), with
  one joint report of the ids that move. So 9.4a waits for slice 10, or 9.4b
  goes first for the licence records: asked, not ruled.
- A fragment's statement whose `schema` and `kind` do not fit together takes
  the id of its `kind` (`statement_kind`): settle it there.
- The content sweep reads the bare form
  (`_ANNOTATION_ID` in `scripts/content_sweep/_cs_remote_records.py` and
  `_cs_project_records.py`; the renumbering rule of
  `_cs_project_classify.py`). `docs/metadata-provenance-project.md`,
  `docs/metadata-provenance-run-record.md`,
  `docs/metadata-provenance-changes.md` and the docstrings of
  `_run_record.py` and `_run_record_merge.py` name ids.

- Tests that name a moved record id, from the whole suite on the trial copy:
  25 in `test_fragments_annotations.py`, 13 in `test_fragments_outcomes.py`,
  12 in `test_fragments_annotations_subjects.py`, some in other files, and the
  `xfail` case, which then passes. Most merge fixtures number their
  Annotations by hand in the bare form: give them the kind's id.

- `_run_record_write_out.py` passes the element's id, as today, not the
  statement, to `content_annotation_id`: two elements may have equal ones.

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
