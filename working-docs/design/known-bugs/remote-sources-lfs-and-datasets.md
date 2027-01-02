---
Created: 2026-11-02
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Known bugs: remote sources, Git LFS and datasets

See also: [known-bugs.md](../known-bugs.md) (index, severity scale,
rules for adding an entry), [roadmap.md](../roadmap.md),
[git-lfs-pointers.md](../../implementation/git-lfs-pointers.md),
[target-resolution-and-purl.md](../target-resolution-and-purl.md).

Git and Hugging Face sources, Git LFS pointers, dataset size and hashing, and
the size ceilings and clone cap. Entries are ranked by priority tier, then by
size tag; see the severity scale in the index. Open entries come first; those
fixed for the release in progress are in the last section.

## Open

### Found in review rounds, not yet prioritised

- [ ] **A loom dataset package over a pointer differs from the main
  document's (S).** Its Merkle root takes the `oid`; the hook's package root
  takes the text's digest.
  *Found 2026-10-29, Git LFS pointer work.*
- [ ] **A dataset's identity can change from a hash to omitted after a pull
  (S).** A pointer-based dataset is hashed from the `oid`s; once pulled, stated
  sizes above the ceiling mean no hash. The SHA-256 is otherwise unchanged.
  *Found 2026-10-29, Git LFS pointer work.*
- [ ] **The hook's and `loom project`'s document ids differ for a project
  with Git LFS pointers (S, decided: kept).** The Merkle leaf of a pointer is
  the pointer text's digest in the hook (it matches `RECORD`) and the `oid` in
  `loom project`; file ids are shared (the registry holds the `oid`).
  *Found 2026-10-29, Git LFS pointer work.*
- [ ] **A dataset member that disappears mid-walk is silent and leaves no hash
  (S), decided 2026-10-30: later (not done in 0.22.x or 0.23.0).** The
  current behaviour is kept (absent is quiet, no root); skipping the member
  and hashing the rest was not chosen.
  *Found 2026-10-29, Opus review of the provenance code against evidence-levels.md.*
- [ ] **A card that gave nothing for another reason has no source outcome (S).**
  A model card beside a local model that the system refuses, that is over the
  cap or a link out of the folder, and any card of a `loom.add_dataset`
  directory: a `WARNING:` alone. A card that is not valid YAML has one.
  *Found 2026-12-26, with the outcome of a malformed card.*
- [ ] **The git call's kill path may leave a child holding the output pipe
  (S).** In `test_git_hardening.py`, the `running` case of
  `test_a_call_that_writes_more_than_the_cap_is_stopped`, an unstopped
  call ran 60.2 s (the test's own `sleep 60`) once on macOS.
  Suspected: `_kill` swallows `PermissionError` from `os.killpg`, so `sh` dies
  while `sleep` keeps the pipe open. Intermittent. Smallest fix: on
  `PermissionError` also call `proc.kill()`. Not reproduced since the test was
  changed to a 120 s sleep and a < 100 s bound (#421); watch for a `[running]`
  run near 60 s.
  *Found 2026-11-02, macOS CI leg.*
- [ ] **Ctrl-C in the instant `git` is being started leaves it running (S).**
  An interrupt that comes inside `subprocess.Popen()`, before the caller holds
  the process, finds nothing to kill (`extract/remote/_git_run.py`; any other
  program Pitloom starts too). `git` then ends by itself.
  *Found 2026-12-28, macOS CI leg of #968.*
- [ ] **A pulled file merged with its LFS pointer has a SHA-512 with no
  entry (S).** The pointer's SBOM has the SHA-256 and a `verified_using` entry
  of the `oid`; the pulled file's adds a measured SHA-512, but the element
  keeps the first entry only, so nothing says where that hash is from.
  *Found 2026-12-24, review of #871.*
- [ ] **`--allow-lfs-fetch` (idea).** Fetching LFS content contacts a second
  server the Git URL guard does not cover; reuse the clone cap (`--max-download-bytes`).
  *Found 2026-10-29, Git LFS pointer work.*

See [target-resolution-and-purl.md](../target-resolution-and-purl.md) for the
Bitbucket and SourceHut findings of 2026-10-23.

- [ ] **A one-line `License: version https://git-lfs.github.com/spec/v1` in a
  wheel or sdist header is recorded as licence text (S, decision needed).**
  Only a whole pointer (version line, `oid` and `size`) counts as one
  (`is_pointer_text`, `_core_metadata.py`); a `License:` header that holds
  just the `version` line, as an unpulled file cut short might, is kept as
  the text. Decide whether a lone `version` line of the Git LFS spec also
  stands for "not pulled".
  *Found 2026-11-03, review of the 0.22.1 release.*

- [ ] **Some build file lists of a clone are still walked before the outside
  check (S).** MANIFEST.in `graft ../..`, PDM `includes`/`package-dir`, Poetry
  `include`/`from` and Flit entries are not filtered before discovery; the
  count-only safety net drops what they list outside the repository, but the
  walk still happens.
  *Found 2026-11-09, review of #464.*
- [ ] **Dropping a setuptools `package-dir` that a listed package needs makes
  setuptools discovery fail (S).** It falls back to the Hatchling heuristic,
  with warnings, so the file list can differ from a real build.
  *Found 2026-11-09, review of #464.*
- [ ] **Setuptools in a clone relies on private pieces (S).**
  `pyprojecttoml._apply`, `Distribution._finalize_license_files`,
  `_finalize_requires` and distutils `parse_config_files`: a setuptools release
  can change them with no signal short of a test.
  *Found 2026-11-09, review of #464.*
- [ ] **A named file is checked by path and opened by path (low).** A
  time-of-check to time-of-use gap; not exploitable today, as nothing writes
  into the clone.
  *Found 2026-11-09, review of #464.*
- [ ] **Residuals of round 4 (S).** Where file discovery has no process of its
  own (it did not start), the time limit cannot stop a call blocked in C, and
  code that swallows it goes on until it starts a module or a program. A licence
  file pointing into `.git` now fails to read.
  `fetch_git_project(file:///C:/...)` is untested on Windows.
- [ ] **A base model is matched to the model itself by name alone (S).**
  `_add_base_model_lineage` (`assemble/spdx3/_ai_base_model.py`) reads a base
  whose key is the model's own name as the model itself
  (`model-field-invalid/own-base`, no `descendantOf`). Two false matches: a
  library caller's `AiModelMetadata(name="gpt2", base_model="gpt2")` for a
  local file that is not the Hub's `gpt2`; and a one-part organisation URL
  (`https://huggingface.co/acme`), read as the one-part model id `acme`, for
  a model named `acme`. The catalogue summary says the match is by name. A
  fix needs the model's own source (a Hub id against a file path) at the
  match. Since #632 the match folds the case of a Hub id
  (`core/hub_repo_id.hub_repo_key`; that part is fixed, see
  [id-registry-and-identity.md](id-registry-and-identity.md)), so the two
  false matches hold in any letter case (`name="GPT2"`, `base_model="gpt2"`).
  *Found 2026-12-02, round-3 review of #604; case point from its round 4.*
- [ ] **A Hub dataset is named as the card spells it (S).** A model is named
  by the id `model_info()` gives (#632); a card's dataset keeps the card's
  spelling (`dataset_info()`'s `id` is not read:
  `extract/remote/huggingface_dataset.py`). One document folds two spellings
  into the first (`dataset_key`), but two cards' `Org/Data` and `org/data`
  give two names, and `id import` keys the dataset by the name as spelt, so a
  `loom.Run` dataset `org/data` misses the entry `Org/Data` (the registry key
  of a dataset is its first spelling, not folded as a model's is). Fix: name
  it by the Hub's id where it is asked, and key a dataset name through
  `hub_repo_key` on every route, with the `registry-conflict/spelling`
  warning reworked.
  *Found 2026-12-02, Hub id case work (#632).*
- [ ] **A base model URL with a revision loses it in the stub (S).** A card's
  `base_model: https://huggingface.co/o/m/tree/v1` gives the stub `o/m` with
  the locator `https://huggingface.co/o/m`: no `packageVersion`, no revision
  in the locator; `v1` stays only in the source-metadata blob. Two revisions
  of one base share one stub.
  *Found 2026-12-02, round-3 review of #604.*
- [ ] **A base model listed after its finetune is not reused (S).** `[t with
  base o/m, then model o/m]` gives a stub `o/m` plus the real package:
  `_find_or_create_base_pkg` (`assemble/spdx3/_ai_base_model.py`) sees only
  packages added before it.
  *Found 2026-12-02, round-2 review of #604.*

- [ ] **A Hub URL ending in `.whl` is taken for a wheel (S).** Found in the
  0.25.2 pre-release review. `_classify_target` (`assemble/__init__.py`) checks
  `looks_like_wheel_path` before `is_huggingface_source`, so `generate` says
  the wheel file is not found, `model` reads it as a Hub model and `project`
  gives a wrong-format error. Check the Hub first. `loom project` is right now
  (`target-wrong-format`, "a Hugging Face model"); `generate` and `wheel` still
  look for a file. *Rechecked 2027-01-01, run.*
- [ ] **A Hub URL without its scheme is read as a model id (S).** Found in
  the 0.25.0 pre-release review (Hub follow-up). `loom model
  huggingface.co/gpt2` is named `https://huggingface.co/huggingface.co/gpt2`
  with no hint. Refuse a host-shaped owner with a hint to add `https://`.
  Related, left as ruled with #561: `https://huggingface.co/gpt2/discussions`
  reads as the model `gpt2/discussions` (`hub-response-invalid`, an SBOM,
  exit 0), since a page kind with nothing after it is a valid model name.
  *Rechecked 2026-12-10 on `main`: still open, run for the id reading
  (`parse_hf_model_id("huggingface.co/gpt2")` returns it as the model id;
  `is_huggingface_source` is true for both inputs); the fetch itself needs
  the network and was not run.*

## Fixed

Fixed for the release in progress, with the PR. Those of a release that is out are
in [roadmap-completed-bugs.md](../../implementation/roadmap-completed-bugs.md).

- [x] **A wheel gives no `[lfs-pointer]` warning for a pointer
  `dist-info/licenses/LICENSE` (S).** Fixed in 0.26.1 (#1042): the licence files
  of a wheel are read, and a pointer has its `WARNING:` (`license-lfs-pointer`).
  *Found 2026-11-03, review of the merges #426 to #429; seen fixed 2027-01-01.*
- [x] **A Hub file that times out has no source outcome (low).** Its `WARNING:` was
  said; the SBOM did not record why the file was not read. Fixed by #1102: one network
  step past its time is `over-hub-timeout`, the whole file past its own
  `over-hub-fetch-limit`. *Found 2026-12-31, read of the Hub reads.*
