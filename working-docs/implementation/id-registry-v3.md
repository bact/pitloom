---
Created: 2026-09-30
Last-Modified: 2026-12-03
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Loom ID registry v3: one typed table, content gate chosen at lookup

See also: [id-registry-v3-build-notes.md](id-registry-v3-build-notes.md)
(what changed during the build), [id-registry-v3-rollout.md](id-registry-v3-rollout.md) (surfaces,
messages, commits, verification, out of scope; sections 10-14 continue
this file's numbering),
[id-registry-autosync.md](id-registry-autosync.md)
(v2 as built: harvest, stale-key release, ambiguity, claims),
[id-registry-followups.md](../design/id-registry-followups.md) (items v3 leaves
open), [ai-model-id-stability.md](../design/ai-model-id-stability.md),
[g7-ai-sbom-coverage.md](../design/g7-ai-sbom-coverage.md) (G7 #3 builds on this),
[id-registry-v3-loom.md](id-registry-v3-loom.md) (section 8),
[roadmap.md](../design/roadmap.md).

**Amended 2026-10-16 by [id-registry-path-keys.md](id-registry-path-keys.md):**
keys are path keys for anything with a file below the root (D3, D9, D16, I3,
I4 and the lookup table of section 7 are amended in place below); the file
shape is unchanged.

**Amended 2026-10-30 (#407, file version 4):** a `software_Package` key holds
the package's version (Q-D, [section 6.1](id-registry-v3-file-format.md#61-package-keys-q-d-version-4)); D10,
section 4 and the package row of section 7 are amended in place.

**Status: built (PR #305, 2026-10-15).** The body below is the design as
agreed (user, 2026-09-30; D10 and the ceiling key confirmed 2026-10-14);
[id-registry-v3-build-notes.md](id-registry-v3-build-notes.md) records where
the code differs. The `file:line` anchors and "does not exist yet" remarks
were written against `5962a968` (post-#300), before the build: the code is
the authority. Registry v3 is its own PR, independent of G7 (order and base
branch: rollout, top). Lessons for the paper:
[id-registry-v3-lessons.md](sbom-generator-field-notes/id-registry-v3-lessons.md).

Split for size, numbering kept: sections 4-5 (model, invariants, API) are in
[id-registry-v3-model-and-api.md](id-registry-v3-model-and-api.md);
sections 6-7 (file format, package keys, lookup table) are in
[id-registry-v3-file-format.md](id-registry-v3-file-format.md).

## 0. Revisions to the first draft (user, 2026-09-30)

The body reads as final. Moved since the first draft: D3 (the model sha256
is a gate), D12 (`register()` is uniform), D13 (loom resolves models at run
exit and **writes the registry**), D14 (`loom.Run(pitloom_config=)`), D15
(hashed AIPackages are auto-harvested). Decided: D10, the ceiling key, the
directory `Hash.comment` (8.2), and commit 2 fixing the ignored-name
check (rollout section 12).

## 1. Why

G7 #3 gives `ai_AIPackage` a `verifiedUsing` hash. v2's harvest then files
it under `files`, while every model lookup reads `entities`. As a result,
`loom id import` loses the model's id.

The narrower fix, "only a hashed `software_File` is a file", moves the
bug rather than removing it. A loom dataset is a hashed
`dataset_DatasetPackage` whose lookup reads `files`. The cause is
structural: harvest guesses an element's table from its shape, but only
the lookup side knows which table it reads.

## 2. v2 as it is

| | `files` | `entities` |
| --- | --- | --- |
| Key | `path` (no type) | `(compact type, name)`; PEP 503 name for `software_Package` (`_types._entity_key`) |
| Entry | `spdxId`, `sha256` | `spdxId` |
| Lookup | `lookup_file(path, sha256)`: hits only if the hash matches | `lookup_entity(name, type)` |
| Session | `IdRegistrySession.file_id(claimant, paths, sha256)` | `entity_id(claimant, names, type)` |
| Writers | `register_file` (`id generate`), harvest | `register_entity` (`id generate` model stems, `--entity`), harvest |

Harvest (`_harvest._import_sbom_element`) puts an element in `files` when
it is hashed and is not a `software_Package`, and in `entities`
otherwise. Its docstring says a key already mapped to a different id
"keeps its own entry"; the code overwrites it. v3 keeps the code's
behaviour (the harvested id wins) and fixes the docstring.

Problems:

1. **Misfiling by shape.** No shape rule is right for every caller: a
   hashed AIPackage needs `entities`, a hashed loom dataset needs `files`.
2. **Ids cross types.** `files` has no type in its key, so loom reuses
   `id generate`'s `#File-N` id for a `dataset_DatasetPackage` (see
   `tests/id_registry/shared.py`). One merged document can then
   hold two elements of different types under one id.
3. **One fact per entry.** An entry is either name-keyed or content-gated,
   so an AIPackage's hash cannot be kept.
4. **Ambiguity covers `entities` only.** `_ambiguous_entity_keys` never
   counts two elements with the same `files` path.
5. **Two identical sha256 extractors.** `_types._sha256_from_verified_using`
   and `_fragments_unify._sha256_hash`.
6. **Loom keys a file by the path the caller passed**, relative to the
   process cwd, while `id generate` keys files relative to the project
   root. A dataset path pinned by `id generate` only matches when the
   script happens to run from the project root.
7. **A directory dataset gets no hash and no registry lookup.**
   `_loom_caller._hash_and_registry_lookup` returns `(None, None)` when
   `Path(name).is_file()` is false.
8. **Namespace.** `IdRegistry.new` mints a random UUID4 namespace
   (`IdRegistry.new`).
9. **Fragment merge by id ignores type** (`_MergeIndex.find_by_id`). A loom
   DatasetPackage and a project `software_File` that both hit `files[path]`
   fold together: `dataset_datasetType`/`dataset_dataPreprocessing` are
   lost, `trainedOn` points at a `software_File`, and the survivor depends
   on merge order.
10. **Loom probes with `Path.is_file()`, not `path_probe.is_regular_file`**,
    so a permission error differs per Python version (AGENTS.md).
11. **Loom's fallback ids are never stable.** Without a registry a loom id
    is `generate_spdx_id("DatasetPackage", name, doc_uuid)`: the name
    becomes the *document* name, and `doc_uuid` is a fresh UUID4 per run.
    Out of scope; recorded for the loom SDK work (G7 #7).

## 3. Decisions (user, 2026-09-30)

Each decision gives its reason; rejected alternatives follow "Rejected".

- **D1: one table, typed keys.** Key `(compact type, name)`, where the
  name is the path for a file or directory; entry `{spdxId, sha256?}`.
  Harvest never classifies; each lookup decides whether the content has
  to match. Why: only the lookup side knows which gate it needs (section
  1).
- **D2: ids are typed.** Inside our own namespace, an spdxId's fragment
  prefix equals the element's type prefix (`type_id_prefix` in
  `id_registry/_types.py`: `File`, `Package`, `AIPackage`,
  `DatasetPackage`). The registry never hands an id to another type. A
  drift test covers our namespace only; imported or foreign ids are
  exempt.
- **D3 (revised; amended by path keys: the entry is keyed by the model
  file's path key, not the stem, and no stem entry exists): `id generate`
  records the model file's sha256 on the `ai_AIPackage` entry, and the sha is
  a gate once recorded.** A
  retrained, re-exported or re-quantised model (different bytes) is a new
  model with a new id. Only a model with no single hashable file
  (sharded directory, remote, declared without `path=`) falls back to a
  name-only entry. Why (user): a retrained model is a new model.
  Rejected: the first draft's "record only, never a gate", which kept the
  id across retrains (the open question in
  [ai-model-id-stability.md](../design/ai-model-id-stability.md)). Owner
  ruling, 2026-12-25: from 0.26.0 it holds with no registry too: the file's
  SHA-256 is in the seed of a `loom model` document's id
  (`_ai_model_identity`). Rejected: keeping the ids and telling the reader to
  use a registry. A stem
  several model files share has no one file to stand for it: `id generate`
  registered it with no hash (user ruling, 2026-10-15, per D12). Superseded:
  two models with one stem now have two path keys and two ids.
- **D4: one count in the log line:** `added N new id(s)`, where N counts
  distinct ids (a src-layout alias adds a key, not an id). logfmt quoting
  of `KEY=VALUE` lines is a separate PR (P1).
- **D5: loom datasets become packages that contain files.** See 8.1.
- **D6: directory dataset.** Emit only the DatasetPackage, with a
  path-aware Merkle root; per-member `software_File`s are a later opt-in.
  The hashing ceiling is a new config key, `max-dataset-hash-bytes`
  (8.2).
- **D7: the resolved registry file is excluded** from project file
  discovery and from `id generate` indexing, at every discovery site
  (rollout commit 2). Why: an in-tree registry otherwise rewrites the SBOM
  and itself on every run.
- **D8: the namespace for `id generate`.** Keep a UUID4 minted once at
  creation, and add `--namespace IRI`. See section 9.
- **D9: loom path base.** The registry stores `project_root`; loom keys
  a file relative to it. See 8.3.
- **D10: no migration.** A v2 file, and since version 4 a v3 one, fails to
  load with one `ERROR:` telling the user to delete it and re-run `loom id
  generate` or `loom id import`; the file is left as it is. Why: private
  alpha, no compatibility code. Rejected for v3 (2026-10-30): loading a v3
  file and dropping its package entries with one `INFO:` (a silent loss of
  pins, and a second load path to keep).
- **D11: merge by id requires the same type (problem 9).** A fragment
  element whose id matches an existing element of another type logs one
  `WARNING:` and gets a freshly minted id in the main document's
  namespace; it is never folded in. Why: a WARNING plus a remap matches
  the registry's claim-collision rule (`warn_claim_collision`), loses no
  data, and never leaves two elements with one id. Under D2 this happens
  only with foreign ids or pre-v3 registries. Hash merge is already
  type-scoped (`(type, sha256)` index) and does not change.
- **D12: `register()` is uniform** (the full table is in section 5). No
  entry: mint. No sha on either side, or an equal sha: reuse. A differing
  sha, **including a sha-less entry receiving a sha**: INFO `content
  changed`, then mint and replace. An ungated registration never erases a
  recorded sha. No per-type exception. Why: one rule, and "no sha" is no
  evidence the bytes are the same. Trade-off: a user who pinned `-e
  m:ai_AIPackage` and then declares `path=` gets one new id, once, with the
  INFO; docs tell users to declare `path=` wherever a file exists and not
  to mix the two for one model. Rejected: keep the id and adopt the first
  sha (a special case that silently binds whichever file is present first
  to a long-standing id). Harvest keeps a recorded sha too, with one
  exception (user ruling, 2026-10-15): `id import` of an unhashed gated
  element whose id differs from a hashed entry writes the imported id with
  no sha, with one INFO `content gate dropped`; a run's harvest leaves such
  an entry as is. To revisit after G7 #3
  ([build notes](id-registry-v3-build-notes.md)).
- **D13: loom resolves models at run exit and records them.** See 8.4.
- **D14: loom takes an explicit config.** `loom.Run(pitloom_config=
  PitloomConfig | str | Path | None)`. A path is loaded like `--config`
  (relative to cwd; missing -> `ValueError`). Loom reads three keys from
  it: `max-dataset-hash-bytes`, `update-id-registry`, and `id-registry`
  when the `id_registry=` argument is not passed. An explicit argument
  wins (the cascade). Every other key is documented as not applying to
  loom (a config key a surface can't use is documented, never warned).
  Loom never reads an implicit `[tool.pitloom]`. `load_config_file` raises
  `FileNotFoundError`; loom converts it to `ValueError`. It resolves a
  relative `id-registry` against the config file's directory, so a
  config-sourced registry path is config-file-relative, while an
  `id_registry=` argument stays cwd-relative (document both). Loom never
  saved the registry before and has no `update-id-registry` notion: both
  are new behaviour (D13). Why: parity with the
  library API's `pitloom_config=`, and the ceiling needs a way in without
  a CLI. Rejected: removing `id_registry=` in favour of
  `PitloomConfig(id_registry=...)`; reading only the ceiling and
  `update-id-registry` and documenting `id-registry` as ignored.
- **D15: hashed `ai_AIPackage` elements are auto-harvested.** Why: under
  D3 a hashed AIPackage is content-gated, so harvesting it by name cannot
  hand its id to another model file. Unhashed AIPackages stay excluded
  (their name depends on extraction), and so does every
  `dataset_DatasetPackage` (a dataset id is pinned deliberately, by `id
  generate -e NAME:dataset_DatasetPackage` or `id import`, never from a
  run's fallback id). Loom `software_File` children in merged fragments
  are harvested.
- **D16: the other AIPackage lookups stayed ungated in this PR** (project,
  wheel, `loom model`, embed). Superseded 2026-10-16: every model lookup is
  gated by the model file's SHA-256 and `ai_AIPackage.verifiedUsing` is
  emitted (G7 #3 part 1).

Smaller decisions (user, 2026-09-30):

- **`id generate` into a registry whose `project_root` differs** from
  `--project-dir`: one `ERROR:`, exit 1. Mixing keys from two roots
  silently breaks loom keys. Rejected: WARNING and re-root (invalidates
  existing keys).
- **Unknown top-level key in a v3 file:** rejected at load. A v3 file
  carrying `files` is a botched hand edit that would silently lose pins.
- **`--namespace` on an existing registry with another namespace:** one
  `ERROR:` ("delete it to change the namespace"). The same namespace is a
  no-op. Silently keeping the old one would ignore an explicit flag.
- **DatasetPackage key and lookup scope** (amended 2026-10-16): the key is
  the dataset's path key when it exists below the root, else the caller's
  string (also its `.name`, which `input_datasets=` matching relies on); a
  remote or missing name stays a name key, so `-e imdb:dataset_DatasetPackage`
  pins a remote dataset. The lookup is content-gated by the hybrid rule: a pin
  with no SHA-256 hits any content, an entry with one is gated.
  With a registry loaded, each unpinned dataset logs one `untracked
  entity` WARNING.
- **The in-tree registry exclusion is a `WARNING:`**, once per run: it
  deviates from "list every packaged file".
- **The ceiling covers single-file datasets too**, not only directories.
- **Ignored directory names** (`build`, `dist`, `.venv`, VCS and cache
  names ...) are pruned inside a dataset directory too: one rule, shared
  with `id generate`, documented in `docs/python-api.md`. Rejected:
  pruning only VCS/cache names for datasets.
- **The "no `path=`" model WARNING fires only with a registry loaded.**
  Without one the hash only fills `verifiedUsing`, and a missing hash is
  normal absence (AGENTS.md "absent source data"), not a deviation.

## 8. Loom

Moved to [id-registry-v3-loom.md](id-registry-v3-loom.md), numbering kept:
8.1 single-file dataset (D5), 8.2 directory dataset (D6), 8.3 path base
for loom keys (D9), 8.4 loom models resolved at run exit (D3, D13).

## 9. Registry namespace (D8)

Today `IdRegistry.new` mints `doc_namespace(project, uuid4())`
(`IdRegistry.new`), and `id import` into an empty registry adopts the
imported document's namespace (unchanged).

- Keep the UUID4, minted once when the registry is created. The registry
  is an *input*: a committed registry gives bit-for-bit-identical SBOMs,
  so determinism holds.
- **Add `id generate --namespace IRI`** (and `IdRegistry.new(...,
  namespace=)` for library parity) for an explicit, reproducible
  namespace. It must be an absolute IRI with a scheme and no `#`,
  validated through a new `core/iri.require_namespace_iri`; an invalid
  value exits 2 like any bad argument. `id import` has no `--namespace`.
- Rejected: `uuid5(PITLOOM_NS, project_name)`. Two unrelated projects
  called `demo` would get the same ids, and SPDX ids must be globally
  unique. Record this rejection in the implementation doc.

## What changed during the build

Moved to [id-registry-v3-build-notes.md](id-registry-v3-build-notes.md), with
the rulings of the 2026-10-15 review round.
