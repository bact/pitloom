---
Created: 2026-11-02
Last-Modified: 2026-12-31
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
size tag; see the severity scale in the index. Open entries come first; fixed
entries stay in the last section for history.

## Open

### Found in review rounds, not yet prioritised

- [ ] **The clone cap is missing from `generate()`, the CLI, config and the
  Action (S-M),** and its over-cap message is outside the shared wording.
  Only the library's Git entry point takes `max_bytes=` (#339).
  *Found 2026-10-29, Git LFS pointer work.*
- [ ] **`loom project .` drops a `license = {file = ...}` that is a Git LFS
  pointer with no warning (S).** `read_license_file`
  (`extract/_license_detect.py`) logs the pointer at DEBUG only and relies on
  the run's one pointer warning, which never fires because the root `LICENSE`
  is not in the scanned file set; only the sdist route warns
  (`[lfs-pointer/shipped]`). The licence is correctly left unstated (#422),
  but a source that had an opinion and failed to deliver it should be visible.
  Fix: record a declared licence file that turns out to be a pointer in
  `UnreadPointers`, or reuse the existing pointer warning. Not fixed in 0.22.1
  or 0.23.0 (the messages were fenced for #413).
  *Found 2026-11-02, cold review of the merges since 0.22.0 (#422).*
- [ ] **A wheel gives no `[lfs-pointer]` warning for a pointer
  `dist-info/licenses/LICENSE` (S).** The wheel route lists payload files
  only, so a licence file shipped as a Git LFS pointer in `dist-info/licenses/`
  is never seen, while the sdist route warns (`[lfs-pointer/shipped]`). After
  #429 the licence is left unstated, so the loss is silent. Include
  `dist-info/licenses/` in the pointer check, or reuse the sdist warning.
  *Found 2026-11-03, review of the merges #426 to #429.*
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
- [x] **A `404` from the Hub looks like a failure (S).** Fixed: `HubFiles.read` tells
  them apart (#950), and a config file that is no JSON object is said and has a
  source outcome (`extract/remote/_hub_config.py`). `_safe_load_json` in
  `extract/remote/huggingface_fetch.py` cannot tell a 404 from a failed request
  and logs DEBUG only, so no `failed` entry is possible there without the 404
  check `huggingface_dataset.py` already has.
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
  server the Git URL guard does not cover; reuse the clone cap if built.
  *Found 2026-10-29, Git LFS pointer work.*
- See [target-resolution-and-purl.md](../target-resolution-and-purl.md) for the
  Bitbucket and SourceHut findings of the same day.
  *Found 2026-10-23.*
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
- [x] **A clone drops all Hatchling metadata hooks, installed plugins' too,
  while PDM keeps installed plugin hooks (S).** Neither runs without
  `--allow-build`, nor in a clone.
  *Found 2026-11-09, review of #464. Fixed 2026-12-29.*
- [ ] **Setuptools in a clone relies on private pieces (S).**
  `pyprojecttoml._apply`, `Distribution._finalize_license_files`,
  `_finalize_requires` and distutils `parse_config_files`: a setuptools release
  can change them with no signal short of a test.
  *Found 2026-11-09, review of #464.*
- [ ] **`loom project missingdir` prints an uncoded `ERROR: project directory
  not found` (low).** `cli/options_resolve.py` (about l.107) and
  `cli/commands/_embed_wheel_batch.py` (about l.115); a skill sees no `[code]`.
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
  0.25.2 pre-release review. `_classify_target` (`assemble/__init__.py`)
  checks `looks_like_wheel_path` before `is_huggingface_source`, so
  `generate` says the wheel file is not found, `model` reads it as a Hub
  model and `project` gives a wrong-format error. Check the Hub first.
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
- [ ] **A Hub file that times out has no source outcome (low).** Its `WARNING:` is
  said; the SBOM does not record why the file was not read. For 0.26.2.
  *Found 2026-12-31, read of the Hub reads.*

## Fixed

Kept for history, with the PR. A fixed entry moves to
[roadmap-completed.md](../../implementation/roadmap-completed.md) once its
release ships.

### Fixed, P0: in 0.21.0

- [x] **Git LFS pointers outside AI models (M), built for 0.22.0.** One
  detector, one summary `WARNING:` per SBOM, a checkout pointer listed by its
  `oid`, loom `path=` reuses it. See
  [git-lfs-pointers.md](../../implementation/git-lfs-pointers.md).

### Fixed, Found in review rounds, not yet prioritised

- [x] **A target on a reserved Hub name was read as a model id (S), fixed.**
  #604 keeps the reserved names (`core.hub_areas.HUB_NOT_OWNERS`) out of
  base-model and GGUF dataset links only. `parse_hf_model_id`
  (`extract/remote/huggingface.py`), so `loom model`, `loom project` and
  `generate()`, still reads `https://huggingface.co/docs/hub`,
  `https://huggingface.co/learn/x` or a bare `kernels/gemm`, `spaces/o` as
  the model id `docs/hub`, `learn/x`, ... and sends a Hub request that fails
  as a model not found. The mirror: a Hub Git-area URL short of its three
  segments (`https://huggingface.co/kernels/<org>`, `.../spaces`,
  `.../datasets/o`) is taken as a Git URL and fails at the clone
  (`git.clone-failed`), not as a malformed address. Fix: one check of the
  first segment against `HUB_NOT_OWNERS` in `parse_hf_model_id`
  (`hf-url-invalid`), and a segment count in `is_git_url`.
  *Found 2026-12-02, round-5 review of #604 (S3, N4).* Fixed in #636:
  `core.hub_areas.is_hub_model_id` keeps a reserved first part out of
  `parse_hf_model_id` (now `extract/remote/_hub_url.py`), so a site page's URL
  and a bare reserved id with no local path are `hf-url-invalid` (a line of
  its own each) on every surface before any request; `hub_area_url_short`
  refuses an area alone (`/spaces`) and a Space or kernel URL short of
  `<area>/<owner>/<name>` in `git._read_url` (`git.url-invalid`,
  `git-url-invalid`), before the redirect probe. `datasets/<name>` is still
  fetched: a legacy one-part dataset id (`datasets/squad`) is a Git
  repository (`git ls-remote` checked 2026-12-02), while `spaces/<name>`
  asks for credentials and `kernels/<org>` is an organisation page.
- [x] **`git.py` said the blob filter omits blobs over 10 MB (S), fixed.** The module
  docstring and `BLOB_LIMIT` comment (`extract/remote/git.py`) describe
  `--filter=blob:limit=10m` as leaving out large files. It leaves out only
  blobs the checkout does not need: the WP0 probe of the Git model URL work
  (2026-11-09, local smart HTTP) cloned a 12 MB file of the checked-out tree in full. Also `10m` is
  10 MiB. `docs/git-urls.md` and the `git.py` docstring now say 10 MiB and that only
  blobs the checkout does not need are left out.
  *Found 2026-11-09, Git model URL work.*
- [x] **FIXED (round 4 of #464): credentials, `[global]`, code execution,
  link loops.** A clone's `.git/config` no longer holds the URL's user
  information; setup.cfg `[global]` (`src_root`) is not applied; discovery no
  longer imports repository code through `sys.path`/the working directory;
  folder links are dropped and discovery stops at a time limit; Poetry `from` and
  other path entries are filtered; interleaved `fetch_git_project` blocks keep
  their own confinement.
- [x] **A Git URL with no repository path is cloned, not refused (S).**
  `loom model https://github.com/` prints `read as repository
  https://github.com` (`[target-ambiguous/git-page]`), runs `git clone`, and
  only `git`'s refusal stops it (`[git-repository-unusable]`, exit 1, no
  SBOM). `parse_git_page` (`extract/remote/git_url.py`) returns the URL as a
  repository when the path has no segment; the redirect probe and the clone
  both reach the network. Fix: refuse an empty path with `git.url-invalid`
  before any request. Open question: a server may serve a repository at the
  host root (`git http-backend`), so the refusal may need to apply only to
  known forges.
  *Found 2026-11-27, post-publish verification of 0.25.0.* Fixed in #571: a URL
  whose path has no segment is refused in `_read_url` (`extract/remote/git.py`)
  before the redirect probe, any host alike; one segment is the server's to
  judge.
- [x] **The blob-filter docs said "10 MB" (S).** Fixed 2026-11-09 in
  `docs/git-urls.md`, which now says 10 MiB and that only blobs the checkout
  does not need are left out (a large file of the checkout is fetched).
- [x] **`dataset_datasetSize` held a record count (M), fixed in #382.** A
  Croissant `totalItems` filled it, but SPDX defines it in bytes. `totalItems`
  is not Croissant, so it is no longer read; `DatasetMetadata.byte_size` (bytes,
  library callers only) replaces `dataset_size`. A count has no 3.0.1
  property: FG-12 in [sbom-format-gaps.md](../sbom-format-gaps.md).
  *Found 2026-10-29, Git LFS pointer work.*
- [x] **The two size ceilings have no flag (S-M), built in the ceilings PR.**
  `--max-model-extract-bytes` (every wheel surface, inert elsewhere; Action
  input) and `--max-dataset-hash-bytes` (`loom id generate`;
  `loom.Run(max_dataset_hash_bytes=)`; no Action input, since no Action step
  hashes a dataset); `0` stays an error.
  *Found 2026-10-29, Git LFS pointer work.*
- [x] **A Git URL's messages name the random temporary checkout (S).**
  Fixed in 0.22.0 (#375): `core.url_masking.mask_checkout`, called by
  `escape_controls` (so by `quote_source`, the stderr formatter and
  `print_error`), writes it `<checkout>` in every message; a path below it
  keeps its tail (`<checkout>/setup.cfg`). Only a directory of `tempfile`'s
  form (`pitloom-git-` and eight characters of `[a-z0-9_]`) is masked, never an
  address (`https://`, `git@host:`), and never stdout `KEY=VALUE` data (the Action reads
  `PITLOOM_SBOM_OUTPUT_PATH`); a local directory keeps its path.
  Known limit: a Windows path with a space before the temporary directory
  (`C:\Users\Jane Doe\...`) keeps the part before the space. Was:
  `Could not parse setup.cfg: '/tmp/pitloom-git-v6mrrlyz/setup.cfg' [metadata]
  ...` and `DEBUG: '/tmp/pitloom-git-82p252s_': setuptools stderr: ...` carry a
  different path each run. Git's own output is masked as `<checkout>`
  (`_git_run.py`), these messages are not. Show a checkout-relative path or
  the URL, through one helper.
  *Found 2026-10-27, combined review of #352 to #357.*
- [x] **A one-character Hub model name is a URL but not an id (S).**
  Fixed in #365: `_HF_ID_RE` takes a one-character name, as `_HF_URL_RE` does.
  `https://hf.co/o/m` logged "read as https://huggingface.co/o/m", then
  `loom model` hands `o/m` to a reader that treats it as a local file:
  `_HF_URL_RE` accepts a one-character name, `_HF_ID_RE` needs two.
  *Found 2026-10-28, 0.21.0 release review.*
- [x] **`loom id -e` ignored the project's dataset ceiling (S), fixed in the
  ceilings PR.** Flag, then the project's own key, then the default.
  *Found 2026-10-29, Git LFS pointer work.*
- [x] **The LFS-pointer `WARNING: FILE=...` line prints the path unquoted (S),
  decided: kept.** The path goes through `loggable`, as in every sibling
  `FILE=` line: a newline is escaped (one record), `|` is inert in a log
  line, and a bare space is family-wide. A quoted `FILE=` would be one PR for
  the whole family; characterised in `tests/core/test_lfs_pointer_warning.py`.
  *Found 2026-10-29, Opus review of the provenance code against evidence-levels.md.*
