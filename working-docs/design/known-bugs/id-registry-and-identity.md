---
Created: 2026-11-02
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: ID registry and identity

See also: [known-bugs.md](../known-bugs.md) (index, severity scale,
rules for adding an entry), [roadmap.md](../roadmap.md),
[id-registry-followups.md](../id-registry-followups.md),
[id-registry-v3.md](../../implementation/id-registry-v3.md).

Stable ids: ID registry keys, harvest and lookup, document and entity
identity, `Agent` elements. Entries are ranked by priority tier, then by size
tag; see the severity scale in the index. Open entries come first; those
fixed for the release in progress are in the last section.

## Open

### P1: registry v3 in 0.21.0 (some built, some not)

- [ ] **Two files whose paths differ in `\` and `/` only share one
  `software_File` name on Linux and macOS (S).** `c\d.py` (a legal name there)
  and `c/d.py` are both written `demo/c/d.py`; the ids stay two. A backslash is
  taken for a Windows separator whatever the system. Reproduced with `loom
  project`. *Found 2026-12-25, docs pass for 0.26.0.* For a setuptools project
  one of the two is now left out, with a `WARNING:`
  (`file-discovery-conflict`). *Rechecked 2027-01-01, run.*
- [ ] **Remote entries are keyed by bare name, never pinned (M, own PR).** A
  Hugging Face model or dataset and a URL dataset (`loom.use_model`,
  `add_*_dataset`) keep one id whatever the revision. Plan: a remote-shaped
  key (`huggingface.co/<id>@<sha40>`, else the sanitised https URL), entry
  fields `remote` and `iri`, `revision=` on `loom.use_model` and
  `add_*_dataset`; an unpinned one keeps the bare key with one `INFO:`, never
  aliasing a pinned key. Git sources wait for `pkg:git`.

### Found in review rounds, not yet prioritised

- [ ] **`embed-wheel --project-dir` seeds the document id with the wheel's
  version, `loom project` with the project's as written (S).** A project of
  version `2024.01.05`, `1.0.0-rc1`, `v1.0` or `1.0-1` has other ids in the two
  (the wheel says `2024.1.5`), so a fragment of the project's SBOM fails to
  merge, `reference-not-found`, with `use-lockfile = false` too. The build hook
  takes the project's version and merges. Fix: seed both with the PEP 440
  normal form; the ids of such projects then change once. A wheel that holds a
  file `loom project` does not list (made by a build hook; for `embed-wheel`
  also shared data) has other ids as well, by the file list: that is by design,
  and the way out is `embed-wheel --sbom`. *Found 2026-12-25, #914.* Left for a
  version in `setup.cfg` or `[tool.poetry]`: one in `[project]` is normalised
  first, and both give one id. *Rechecked 2027-01-01, run with `1.0-1`.*
- [ ] **Two models whose weights are in a second file share one id (S-M).**
  The id of a model file's own SBOM takes the SHA-256 of the file named only.
  Repro: two folders with one `m.onnx` (external data) and other `m.onnx.data`:
  `loom model a/m.onnx`, `loom enrich b/m.onnx` and a merge of both end with
  b's facts on a, exit 0, no line. The same for OpenVINO `.xml` and `.bin`,
  and for a sharded model whose first shard is the same.
  Fix: add the sorted digests of the companion files to the seed; `enrich`
  reads the model ungrouped, so it would have to find them too. It changes the
  ids of those models once more. The SBOM of an ONNX model does not list its
  external data file at all, with no line: list and hash it first, its name kept
  inside the model's folder. *Found 2026-12-25, identity review.*
- [ ] **A registry entry found by a model's name is used for other bytes (S).**
  A model outside the registry's root has no path key and is looked up by its
  stem with no SHA-256 (`_package_hit`), though an imported entry records one.
  Repro: `loom id import` an SBOM of `a/m.safetensors` into `root/r.json`, then
  `loom model elsewhere/b/m.safetensors --id-registry root/r.json`: the id of
  a, with only the `INFO:` `keyed by its name`. Against D3 and
  `docs/id-registry-keys.md`, "Content gates". Fix: refuse a recorded hash that
  differs. *Found 2026-12-25, identity review.*
- [ ] **A loom fragment's pointer does not unify with the hook's or an
  `--allow-build` run's (S-M).** The fragment's element states the `oid`,
  the archive's the text's digest: the merge keeps two `software_File`
  elements for one path. Harvest no longer loses the id over it (#378: the
  fragment's element is the pointer's twin, never written; before, the key
  was ambiguous, nothing was recorded, and the next checkout minted).
  Long-term fix: fold the two in the merge by the registry hash
  (`_MergeIndex` indexing a document file under its `registry_hashes`
  entry). Not done: it changes SBOM output, and the survivor's hash list
  must not take the `oid`, which is not the digest of the shipped bytes
  (`RECORD`), nor drop the fragment's provenance.
  *Found 2026-10-29, Git LFS pointer work.*
- [ ] **A dynamic-version `project` run and a wheel or hook run give two
  main-package ids (S-M, decided: kept).** The first states `unknown` and keys
  the package bare; the second states the real version (D3 in
  [id-registry-v3.md](../../implementation/id-registry-v3.md)).
  *Found 2026-10-30, from #407 (registry package key).*
- [ ] **Refusing a registry version 3 file discards every file, model and
  dataset id (S-M, design).** Version 4 (#407) differs from version 3 only in
  the `software_Package` keys, but the refusal tells the user to delete the
  file and regenerate, which throws away all the stable non-package ids.
  `project`, `generate`, `id generate`, `id import`, `id generate -e
  <x>:software_Package` and `env` all refuse it with `ERROR: ... version 3,
  expected 4 (no migration support ...)` and leave the file unchanged. This
  reverses #407's choice that a version 3 file is never migrated. Option:
  accept version 3, drop its `software_Package` section (a bare version 3 key
  now means "states no version"), emit one `WARNING:` with the count dropped
  and save as version 4. Suggested for 0.23.0; not done in it.
  *Found 2026-11-02, cold review of the merges since 0.22.0.*
- [ ] **`id import` of a wheel or sdist SBOM holds the text's digest (S,
  decided: kept).** `id import` records what an SBOM states; the next run
  misses once for each pointer (a new id), then holds.
  *Found 2026-10-29, Git LFS pointer work.*
- [ ] **The `Tool`/`SoftwareAgent` "Pitloom" registry entries churn (S).**
  Their id's document-uuid part flips on each project-then-wheel
  alternation, so the registry is rewritten each run (not pointer-specific;
  tracked in
  [id-registry-followups.md](../id-registry-followups.md#harvest-rewrites-per-document-entities-env-root-is-never-looked-up),
  allow-listed in the order checks).
  *Found 2026-10-29, Git LFS pointer work.*
- [ ] **A loom fragment's document namespace is a random `uuid4` per run (S).**
  `_ActiveRun` sets `doc_uuid = str(uuid4())` (`_loom_active_run.py`), so the
  same script gives different `spdxId`s each run unless an ID registry pins
  them; the idempotence rule (no random UUIDs) holds only with a registry.
  Found while testing the dataset-size fix: the determinism test sits on
  `build_model`, not on `loom.run`.
  *Found 2026-10-29, Git LFS pointer work.*
- [ ] **The example registry holds this Linux platform's fastText model hash
  (S).** On another platform the model gets a new id once, unless the registry
  is regenerated there.
  *Found 2026-10-30, from #407 (registry package key).*
- [ ] **The registry key and the dependency grouping disagree on a
  placeholder version's spelling (S).** `package_version_key` treats blank,
  `unknown` and `NOASSERTION` as "no version", but `is_same_version`
  compares unparsable text exactly. `group_dependencies(['foo>=1',
  'foo===UNKNOWN', 'foo===unknown'], 'demo')` gives two `foo` groups
  (`unknown` and `UNKNOWN`) with one key `foo`: the second package gets the
  claim `WARNING:`, and harvest treats the key as ambiguous and never writes
  it. Share one placeholder predicate between the key and the grouping.
  `none` and `n/a` stay real versions (decided 2026-11-02).
  Suggested for 0.23.0; not done in it.
  *Found 2026-11-02, cold review of the merges since 0.22.0.*
- [ ] **`package_key` is not idempotent (low).** `package_key('x', '4+K')`
  (Kelvin sign) returns `x@4+K`; keying that again gives `x@4+k`, because NFC
  turns the sign into ASCII `K` after the version is parsed (200,000-case
  fuzz; the only failure). Masked today, as `_element_key` normalises again on
  every store and lookup, and an end-to-end run with `qux===4+K` was stable
  under `qux@4+k`; but the `_element_key` docstring claims idempotence.
  Apply NFC before `parse_version` in `package_version_key`. Suggested for
  0.23.0; not done in it.
  *Found 2026-11-02, cold review of the merges since 0.22.0.*
- [ ] **A nameless archive drops a dependency called `unknown` (S-L).** An
  sdist or wheel that states no name and has `Requires-Dist: unknown` emits
  no package for it: the self-name filters (`_package_ids.py` seeding
  `seen`, `_dep_scope.py`) compare with the placeholder
  `doc.project.name`. Same before #612. Fix: filter only when
  `doc.identity_known`.
  *Found 2026-12-02, review of #612.*
- [ ] **`loom id generate` and the scan name a model file differently (S).**
  `_is_model` (`id_registry/_generate.py`) passes the physical name to the
  suffix filter and to `detect_ai_model_format`; the scan
  (`scanner.sniff_model_format`) uses the distribution path. A force-include
  rename that changes the suffix (`weights.dat` shipped as `weights.gguf`)
  makes them disagree: for the suffix filter in general, and since #613 for
  a header that passes the magic and fails the second check (GGUF version,
  CRFsuite `FOMC`), which is a model only under its own suffix. The registry
  then indexes an `ai_AIPackage` key the scan never asks for, or misses one.
  Fix: give both checks the file's distribution path (the registry key is
  the physical one, so it needs the build's rename map).
  *Found 2026-12-02, review of #613.*

- [ ] **A held id is renumbered for a name with an invisible control (S).**
  Found in the 0.25.2 pre-release review. `model_dataset_keys()` and
  `_unlooked_keys` (`assemble/spdx3/_reserved_ids.py`) build the
  reservation-exempt keys from the raw name, while `id import` stores the
  escaped spelling, so the element's own id is reserved against it and the
  rebuild renumbers it and later ids. Build both from one key helper.
- [ ] **`id generate` refuses a path in another letter case on macOS (S).**
  Found in the 0.25.0 pre-release review (REG-4). `loom id generate
  <dir>/PTH/src --project-dir <dir>/pth` is `outside --project-dir
  [option-invalid]`: `_resolve_id_generate_path` (`cli/id.py:106-136`) uses
  `relative_to` then `realpath`, neither folds case. Fall back to an
  `(st_dev, st_ino)` ancestor match, as `path_key` does.
  *Rechecked 2026-12-10 on `main`: still open, run.*
- [ ] **An over-cap dataset pin is an `INFO:` with an absolute path (S).**
  Found in the 0.25.0 pre-release review (REG-5). `loom id generate .
  --max-dataset-hash-bytes 3 -e data/train.csv:dataset_DatasetPackage` says
  `INFO: ... FILE=<absolute>: larger than the 3-byte max-dataset-hash-bytes
  cap ... [registry-hash-missing]` (`cli/_id_entity.py:138-158`): the
  run's `over-cap` `WARNING:` is lost, and it names the key, not the flag.
  *Rechecked 2026-12-10 on `main`: still open, run (the `INFO:` with the
  absolute `FILE=` is still said).*
- [ ] **`registry-wrong-format` shows a Python repr and no action (S).**
  Found in the 0.25.0 pre-release review (REG-6, TRY-9a). A registry with
  `"version": null` or `true` gives `version None` / `version True, expected
  4 (no migration support)` (`id_registry/_format.py:183`,
  `messages/_registry_file.py:191`). Show the JSON value; add the remedy the
  docs give (delete, then `loom id import` the last SBOM).
  *Rechecked 2026-12-10 on `main`: still open, run (`version None`, `version
  True`).*
- [ ] **A UTF-16 BOM registry is "not valid JSON" (S).** Found in the
  0.25.0 pre-release review (CLI-11). A registry starting `FF FE` that does
  not decode (`FF FE 00`) gives `json-malformed` (`'utf-16-le' codec can't
  decode ...`): `json.loads(bytes)` (`id_registry/_format.py:144`) detects
  UTF-16, and a well-formed UTF-16 registry is read; `--config` says
  `file-unreadable/not-utf8`. The code comment there chooses this ("not
  UTF-8 would be untrue"), so the open question is whether the registry and
  the config reader should agree: check UTF-8 first, as the config reader
  does, or document the difference. *Rechecked 2026-12-10 on `main`:
  changed, run (a valid UTF-16 registry loads).*
- [ ] **`IdRegistry` takes a wrong-type argument with a bare error (S).**
  Found in the 0.25.0 pre-release review (deferred).
  `IdRegistry.new(1)` and `IdRegistry(1)` raise an uncoded `TypeError`;
  `lookup`, `get`, `has_name`, `reserve_id`, `promote_alias` and
  `require_project_root` check no type. Check each public entry with the
  shared argument helper. *Rechecked 2026-12-10 on `main`: still open, run
  (`IdRegistry.new(1)`: `TypeError normalize() argument 2 must be str`;
  `IdRegistry(1)`: `argument of type 'int' is not iterable`).*

- [ ] **A merge keeps an annotation twice when the file that links two ids
  comes late (S).** `O` annotates `s#P`, `S` holds `s#P`, `R` restates the
  annotation about `n#P`, and `N` holds `n#P`, the same bytes. In the orders
  `O`, `S`, `R`, `N` and `O`, `R`, `S`, `N` the merge learns too late that
  the subjects are one element: both annotations stay, each about the right
  element. A relationship restated so is one, but `WARNING: ... from differs`
  (or for `descendantOf` `INFO: ... both kept`, and a new id) is said of it.
  Fix: resolve ids by digest over all fragments before the first fold.
  *Found 2026-12-24, reviews of the dangling-reference fix; before it, most
  such merges failed.*
- [ ] **A stub with no hash hides that two packages are one (S).** `S` and
  `N` hold one file as `s#P` and `n#P`; an overlay `O` restates `n#P` with
  no hash. In the orders `S O N`, `O S N` and `S S N O` the result has both
  `s#P` and `n#P`, in others one package. The same fix.
  *Found 2026-12-24, the same reviews; older than that fix.*

- [ ] **The line `fragment-id-conflict/reference` can be missing, or said for
  nothing, through the library (S).** `merge_fragments()` with a base that has
  two elements with no `spdxId`: only the references of one of them are read
  (`IdOwners.say`). With `adopt_fragment_roots=True` and a base with no
  `SpdxDocument`, a root is said though none is written. The merged elements
  are right in both. `loom merge` and `loom project` always write a document
  and refuse an element with no id.
  *Found 2026-12-24, review of #876.*
- [ ] **A reference that two inputs give one element in one field is not told
  apart (S).** When the kept element itself names the id in doubt in the field
  in which a folded copy names it too, `fragment-id-conflict/reference` speaks
  of the kept one's. *Found 2026-12-24, review of #876.*
- [ ] **A merge of project metadata can give a caller's locked dependencies
  another source's origin (S).** `merge_project_metadata` fills field by field:
  a primary with `locked_dependencies` and no origin, a secondary read from
  `uv.lock`: the result holds the primary's list with the origin and the
  provenance entry of `uv.lock`, which also seed the document id. Library
  callers only; the two readers that merge give both or neither. Plan: the
  list, its hashes, origin and entry move as one.

- [ ] **A merge can keep one release under one id as two packages (S).** `P`
  version 1 with a purl and a SHA-256, `P` version 2 with the same SHA-256 and
  no purl, `P` version 1 with a SHA-512 alone and no purl: the last stays its
  own, in every order, as the digests of a release are gathered by its version
  and purl together (`_Group.one_release`). It needs two versions that share a
  digest. Nothing is lost, and `fragment-id-conflict` is said.
  *Found 2026-12-25, review of #931.*

### Leads to verify

Seen in a review, not reproduced on current `main`:

- A phantom dependency that is another release of a declared dependency never
  looks up (S-M, from reading the code only). `_resolve_phantom_ids` skips
  any phantom whose name is in `seen`, which holds the dependency groups'
  canonical names. Keys now include versions, so phantom `foo 2.0` and
  dependency `foo 1.0` no longer share a key; yet the phantom mints a fresh
  id, counts as a non-reader and is left out of harvest, so it never gets a
  stable id. Fix: skip a phantom only when its claimed `package_key` is
  already taken, and keep the by-name rule for the project's non-PEP 508
  fallback only; a characterisation test first. Suggested for 0.23.0; not done
  in it.

## Fixed

Fixed for the release in progress, with the PR. Those of a release that is out are
in [roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md).

### Fixed, P0: in 0.21.0

In
[roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md#id-registry-and-identity).

### Fixed, Found in review rounds, not yet prioritised

- [x] **`registry_base_dir("")` and `registry_key_for_path(registry, "")` answer
  an empty path (S).** They give `''` and `'.'`; the other functions of the
  library refuse one (`option-invalid`). For 0.26.1.
  Fixed by #1036: `option-invalid` for both, and for what is no path.
  *Found 2026-12-29, reading of the user pages.*
