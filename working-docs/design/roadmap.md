---
Created: 2026-04-14
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Roadmap

> README.md and other docs point here rather than maintaining their own lists.

How to read it: [Done](#done) lists what shipped; [Next](#next-release-plan)
the committed releases, open items first; the
[`loom` SDK](#loom-sdk-code-model-dataset-annotation) track;
[Backlog](roadmap-backlog.md#backlog-designed-not-scheduled), designed work in
priority order; [To design](roadmap-backlog.md#to-design), questions needing a
decision before code;
[Needs systematic rules](roadmap-backlog.md#needs-systematic-rules), rule sets
that must apply identically on every surface;
[Open follow-ups by area](roadmap-backlog.md#open-follow-ups-by-area),
recorded findings; [Medium-term](roadmap-backlog.md#medium-term) and
[Long-term](roadmap-backlog.md#long-term) ideas;
[Open GitHub issues](#open-github-issues), each issue's status. Bugs with a
target release: [known-bugs.md](known-bugs.md). Each bullet stays one or two
lines plus a link; detail lives in the linked doc.
Every open item was held against `main` on 2026-12-09:
[roadmap-reassessment-2026-12.md](../implementation/roadmap-reassessment-2026-12.md);
status lines refreshed on 2026-12-21 for the pull requests merged since
(#726 to #774), not every item held again.

## Done

[roadmap-completed.md](../implementation/roadmap-completed.md): everything
shipped up to 0.26.0 (0.20.0 #226-#286 on 2026-10-05, 0.20.1 on 2026-10-07,
0.20.2 on 2026-10-09, 0.21.0 #300-#361 and 0.21.1 #364-#366 on 2026-10-28,
0.22.0 #374-#408 on 2026-10-30, 0.22.1 #413-#433 on 2026-11-03, 0.23.0
#434-#449 on 2026-11-05, 0.23.1 #450-#456 and 0.23.2 #457-#459 on 2026-11-07,
0.23.3 #461 and 0.23.4 #462, #464 and #465 on 2026-11-09, 0.24.0 #468, #469
and #471 on 2026-11-11, 0.25.0 on 2026-11-27, 0.25.1 #566-#576 on 2026-11-28,
0.25.2 #577-#654 on 2026-12-03, 0.26.0 #655-#1006 on 2026-12-30), with each release's highlights and
requirements.
User-facing documentation is in `docs/` ([index](../../docs/index.md)).

## Next: release plan

Order (2026-11-04): 0.21.0 -> 0.21.1 -> 0.22.0 -> 0.22.1 -> 0.23.0 -> 0.24.0 ->
1.0; 0.25.0 was added for the catalogue work. Every release up to 0.24.0
(2026-11-11) has shipped, 0.25.0 too (2026-11-27), 0.25.1 (2026-11-28:
#566 to #576, a hardening release, with LicenseID 0.10.0), 0.25.2
(2026-12-03: #577 to #654, a fix release, with LicenseID 0.10.1) and 0.26.0
(2026-12-30: #655 to #1006, with LicenseID 0.11.1); what each built, and what it requires, is in
[roadmap-completed.md](../implementation/roadmap-completed.md), the procedure
in [release-checklist.md](../implementation/release-checklist.md). What is
next is under "After 0.25.2" (in order: the provenance taxonomy, then the
mutation backfill); what is left of the catalogue and licence provenance work
is under "After 0.24.0" below. No date for 1.0.

**Process (decided 2026-10-30):** two test gates per PR and a pre-release
review before each release tag. See
[testing-and-review-policy.md](../implementation/testing-and-review-policy.md).

**Scope (owner, 2026-12-29):** 0.26.1 takes the rest of the
provenance work and of security, 0.26.2 performance and resources, 0.26.3
reorganisation and the foundation for more metadata extraction.
See [releases-after-0-26-0.md](releases-after-0-26-0.md).
0.26.1 reads no licence from a text with a word of its terms changed:
see [changed-licence-words-plan.md](changed-licence-words-plan.md).

### After 0.25.2

- [ ] **Provenance taxonomy, first** (the claim model: design agreed, wired
  area by area in steps 2 to 9, no release from `main` in between). On
  `main` (a90a028e, 2026-12-21): steps 2 and 4 done; step 3 done (#717
  claim form, #726 type only when observed, #728 limits and failures);
  step 5's output change (#721, the tree included; #739 drops the
  attribution note of a text not fetched; the rulings of 2026-12-23 on a
  library's edge, a pin's marker and the authors fetch built) and the hash
  entries done; the run-record default for packages and a pin's claim when
  `setup.py` and `setup.cfg` both state requirements left; step 6's output change (#715) and sweep (#724), 6.3
  (a Git address's commit and ref) built; step 7 writers typed, same
  output (#709, #719), output change 7.2a to 7.2e built (#846, #864, #910),
  then 7.3a and 7.3b; 7.3c and 7.3d left, and 7.2f and 7.2g after 0.26.0
  ([output-plan.md](provenance-taxonomy/wiring-step-7/output-plan.md)); step 8 typed records
  8.1a (#725) and 8.1b (#731), Q15 for the project's version (#732), the
  candidate's role from its claim (#775), the rest left; step 9's
  schema and term-page generator (#723), 9.2b, a `|` or `\` escaped
  and notes a list (#736), and the old form removed (#991: 0.26.0 reads nothing 0.25.2 or earlier wrote;
  such a fragment is generated again), the rest left. Since: a `Source` path is
  project-relative, NFC, with `Listed` when the disk spells it otherwise
  (#740, #744); a derived value's basis is its weakest input's (#756);
  model provenance words (#750, #757). Findings of the combined review
  of c6f17f99, fixed in #733, #734, #737, #739, the rest open with the
  owner questions:
  [combined-review-2026-12-09](../implementation/combined-review-2026-12-09/README.md).
  The model on one page:
  [summary.md](provenance-taxonomy/summary.md). Start from
  [content-facts.md](provenance-taxonomy/wiring-step-2/content-facts.md)
  (the step table), then
  [handover-0-25-2.md](provenance-taxonomy/handover-0-25-2.md); ids change
  once (hazard 1 of
  [renames-and-migration.md](provenance-taxonomy/renames-and-migration.md)).
- [ ] **Wiring step 8, the conflict record and the other statement kinds** (planned 2026-12-09; the 12 questions ruled 2026-12-09; built: #702, #703, #714, #725, #731, #732, #775; Q14, Q16 to Q18 ruled 2026-12-21; Q16 built by #795, the others in progress; the "UNKNOWN never conflicts" ruling of 2026-12-22 built by #796, user docs `docs/stated-values.md` by #797).
  What is left, in slices: [steps-8-and-9-remaining.md](provenance-taxonomy/steps-8-and-9-remaining.md). See [wiring-step-8/conflicts.md](provenance-taxonomy/wiring-step-8/conflicts.md).
- [ ] **Wiring step 9, the final switch and the release** (planned 2026-12-09, #704; 18 questions ruled 2026-12-09, Q19 ruled 2026-12-21 (B); built: #712, #716, #723, #736 (9.2b), #991 (old form removed); 56 items measured).
  What is left: [the same page](provenance-taxonomy/steps-8-and-9-remaining.md). See [wiring-step-9/final-switch.md](provenance-taxonomy/wiring-step-9/final-switch.md).
- [ ] **Model provenance replayed on the claim model** (#79; owner, 2026-12-15): the work of #589 and #618 to #621, re-applied
  in slices; its rulings extend and adjust how claims are recorded. Built: #750, #755, #757 to #766, #776. See
  [model-claims-replay/README.md](../implementation/model-claims-replay/README.md).
  Every open owner ruling of this area is on one page:
  [open-rulings.md](../implementation/model-claims-replay/open-rulings.md).
  Before 0.26.0: Core ML bundles, [coreml-mlpackage-reader.md](coreml-mlpackage-reader.md) (slices 0 and 1). After 0.26.0: a check on model type words, [model-family-check.md](model-family-check.md) (study: [model-family-list.md](model-family-list.md)).
- [ ] **Magika 2.0** (owner, 2026-12-29; 0.26.3, once it is final): it tells GGUF, Safetensors, Keras, TensorFlow Lite, CatBoost, skops and more by content.
  See [magika-2-adoption.md](magika-2-adoption.md).
- [ ] **A lock hash compared with the index's** (planned 2026-12-09): a wrong one passed silently in a network run; the index's answer is already fetched;
  needs a digest-against-set rule, online only, each side picks one file from another list. See [hashes.md](provenance-taxonomy/wiring-step-5/hashes.md).
- [ ] **A download location that names a repository or home page** (planned 2026-12-09; ruled only for the PyPI address route, the file URL fetched):
  review the main package's `Source`/`Homepage` mapping, a dependency's and a dataset's; `Source` may become an `externalRef` `vcs`. See [sbom-format-gaps-provenance.md](sbom-format-gaps-provenance.md) (FG-23).
- [ ] **A file of several texts gives the licence its own name declares**
  (ruled 2026-12-03), when a text in it matches.
  See [licenseid-0-10-1-adoption.md](licenseid-0-10-1-adoption.md).
- [ ] **Adopt LicenseID 0.10.2 and later**: the families are built and the floor is 0.11.1
  ([licence-families-built.md](../implementation/licenseid/licence-families-built.md)). Open: an exception text beside a licence text now gives no licence and
  no message (read `exceptions`, say it, record `EXCEPTIONS`). Certifi stays unanswered. See [licenseid-0-10-2-adoption.md](licenseid-0-10-2-adoption.md).
- [ ] **Unify datasets across fragments in `loom merge`** (by name or purl):
  merging matches datasets only by spdxId or hash, and each document numbers
  its own dataset ids. So a README location that `--enrich` fills into a GGUF
  dataset cannot travel in a `loom enrich` fragment (#650). See
  [ai-model-formats-hugging-face.md](../../docs/ai-model-formats-hugging-face.md).
- [ ] **One table for how a list of licences is read** (owner, 2026-12-24), the user's page generated from it. See [licence-lists.md](licence-lists.md).
- [ ] **One review of every `ERROR:`, `WARNING:` and `INFO:` message** (owner, 2026-12-25; before 0.26.0, once its last feature PR has merged): the level, code and topic group are right, the condition is true at each place that emits it, it is emitted once and at the expected moment on the CLI, hook, library and Action, and the exit code and files written are as the entry says.
- [ ] **A model card's `license: other` in a list, declared under its `license_name`** (owner, 2026-12-24; after 0.26.0, with 7.3b): today it is left out with an `INFO:`. See [licence-lists-as-built.md](../implementation/licence-lists-as-built.md).
- [ ] **REUSE** (owner, 2026-12-25; after 0.26.0): this repository follows it (`LICENSES/`, `REUSE.toml`, `reuse lint` in CI), then a design for
  reading it in a project: today a licence text only in `LICENSES/` gives no licence. See [reuse.md](reuse.md).
- [x] **An installed `.dist-info` whose `METADATA` names another package**: built
  for 0.26.1. Ruled (owner, 2026-12-30): neither name is chosen, with a warning; a
  version the folder and `METADATA` both give is used. See
  [installed-folder-of-two-names.md](../implementation/installed-folder-of-two-names.md).
- [x] **An installed version beside a lock that holds several** (owner,
  2026-12-30): used only if it is a locked one. See
  [lock-of-several-versions.md](../implementation/lock-of-several-versions.md).
- [x] **A concluded licence for dependencies** (BSI TR-03183-2 v2.1.0 asks
  one for every component; D5, ruled 2026-12-04: by default, by the main
  package's rules): built (#864, wiring step 7, 7.2c). See
  [licences.md](provenance-taxonomy/wiring-step-7/licences.md).
- [x] **Two licence settings**: `read-dependency-license-files` (D11; owner,
  2026-12-24) and `license-variant` (D1, ruled 2026-12-04): built, slice 7.2d.
  See [output-plan-reading.md](provenance-taxonomy/wiring-step-7/output-plan-reading.md).
- [ ] **Licence files read beside a stated licence** (D11): built for the
  main package (#846, 7.2b); a dependency's by the option above
  ([licences.md](provenance-taxonomy/wiring-step-7/licences.md)). Left
  here, for later: a local cache of the stated id and the licence files by
  package and version, so that network access for dependencies can be
  managed.
- [ ] **Open findings of the 0.25.0 and 0.25.2 pre-release reviews**: 0.25.2's
  pre-existing bugs and 0.25.0's deferred findings, in
  [known-bugs.md](known-bugs.md) ("Found in review rounds"); 0.25.0's
  rechecked against `main` on 2026-12-10 (#656): one fixed, two changed.
- [ ] **Escape statements a fragment brings**: a merge escapes an
  `Annotation`'s `creationInfo` only, so a fragment's `conflict` and
  `fields` statements pass raw (test in #702); its own PR.
- [ ] **Mutation backfill, second PR**: `export/_spdx3_credentials` (32
  survivors untriaged), then the `id_registry` modules and the rest changed
  since `v0.24.0` with no pass; tests only. Starts after the provenance
  taxonomy code stage lands (owner, 2026-12-03), one at a time, so it covers
  the licence and provenance modules as that stage leaves them. See
  [mutation-backfill.md](../implementation/mutation-backfill.md#backlog).
- [ ] **`--provenance-report`** (read a Model Provenance Kit report from a
  file; not built, owner 2026-12-21): first study the kit's report format
  spec, then decide whose claim such a report is.
- [ ] **`config_inconsistent` as a conflict record**: a `WARNING:` only
  today (owner, 2026-12-21); revisit once Pitloom records its own claim of
  the same field (a layer count it reads from the weights), so both sides
  are claims. See FG-42 in
  [sbom-format-gaps-model-provenance.md](sbom-format-gaps-model-provenance.md).
- [ ] **Seed the namespace of a stand-in-named directory project**: two
  unrelated directory projects stated as `UNKNOWN`, at one version and
  file set, share one document namespace (also before the placeholder
  name became the stand-in). Decide a seed that is the project's, not its
  checkout folder's. See
  [value-strength.md](provenance-taxonomy/value-strength.md).

### Carried over from 0.21.0

Not built in 0.21.0 (decided 2026-10-23):

- [ ] **A fragment value beats a value read from the file** (generated case
  built, #349): a **catalogue** or fragment value must win over a value read
  from the model; today the earlier element wins ([#150](https://github.com/bact/pitloom/issues/150)).
  A losing fragment's `generated` claim: [known-bugs.md](known-bugs/extraction-and-fragments.md#fixed-p0-in-0210).
- [ ] **Canonical output, next steps**: LF in text values (plan first), stable
  `CreationInfo` IRIs. See
  [canonical-output-followups.md](canonical-output-followups.md),
  [creation-info-iri.md](creation-info-iri.md).
- [ ] **Per-lock "reaching path"**: tell a lock-only package reached only
  through an extra from a required one (today `runtime`); only `uv.lock` has a
  root walk; build with `pylock.toml`. See [extras-parity.md](../implementation/extras-parity.md#open-questions).
- [ ] **Optional lifecycle scope for extras** (a `[tool.pitloom]` mapping the
  project states; never guessed from a name). See
  [extra-lifecycle-scope.md](extra-lifecycle-scope.md).
- [ ] **Hardening from the #294 reviews** (Hangul fillers, ZWJ in prose,
  cross-format label counts; the fastText label cap is built, #426):
  [known-bugs.md](known-bugs/ai-models-readers-and-metadata.md#p3-after-0200).
- [ ] **Registry layouts beyond `src/` and `lib/`** (`python/`, `packages/`):
  no alias today; add only on demand. See [id-registry-followups-path-keys.md](id-registry-followups-path-keys.md).
- [ ] **Git URL ingestion, open follow-ups**: DNS rebinding, imperative
  `setup.py` reader, CLI clone cap. See
  [remote-git-ingestion.md](../implementation/remote-git-ingestion.md#not-built).
  The commit and URL in the SBOM: built, wiring step 6, PR 6.3
  ([git-state.md](provenance-taxonomy/wiring-step-6/git-state.md)).
- [ ] **A model file from a Git URL: recursive discovery, a gated read of the
  native-library formats** (model SBOM built for 0.23.4: a folder is read
  non-recursively; fastText, GGUF, HDF5, ONNX and PyTorch are listed
  unread; the commit and URL are in the SBOM, above). See
  [model-sbom-from-git.md](../implementation/model-sbom-from-git.md).
- [ ] **A wheel's own licence files, and a model folder's, give no licence**
  (slice 7.2f; after 0.26.0, decided 2026-12-25). See
  [output-plan-reading.md](provenance-taxonomy/wiring-step-7/output-plan-reading.md#72f-a-wheel-and-a-model-folder-about-400).
- [ ] **A Hub model's licence files are not read beside its card** (slice
  7.2g; after 0.26.0, decided 2026-12-25). See
  [output-plan-reading.md](provenance-taxonomy/wiring-step-7/output-plan-reading.md#72g-a-hub-models-licence-files-about-350).
- [ ] **Metadata-only AI model readers**: bounded pure-Python header readers
  replacing library reads, parity-tested; HDF5 last. TensorFlow Lite (#764)
  and Core ML (#765) are read this way from the start. See
  [model-metadata-readers.md](model-metadata-readers.md); order of
  work: [model-readers-plan.md](model-readers-plan.md).
- [ ] **#514 leftovers** (built in #517): the open items of
  [model-reader-onnx-defaults-gguf-tokeniser.md](../implementation/model-reader-onnx-defaults-gguf-tokeniser.md),
  "Still open".

### Carried over from 0.23.0

Not built in 0.23.0:

- [ ] **#7 `loom` SDK**: dataset provenance and training-properties capture.
  See the [`loom` SDK](#loom-sdk-code-model-dataset-annotation) section and
  [loom-sdk-expansion.md](loom-sdk-expansion.md).
- [ ] **One target resolver with Package-URL targets** (`pkg:git`, `github`,
  `bitbucket`, `huggingface`, `pypi`; later `conda`, `mlflow`): see
  [target-resolution-and-purl.md](target-resolution-and-purl.md). A Git
  target's commit as a `pkg:git` identifier (decided 2026-10-23) is not
  built; step 6 writes the commit as an `swhid` and in the download
  location (Q8, ruled 2026-12-09), and no page says the first still holds.
- [ ] **Support-tier gaps past their target** (2026-10-19, missed): a Hub
  model's file hash, dataset provenance and statistics from the Hub, tier 2
  beyond keeping it working. See [support-tiers-and-demo-scope.md](support-tiers-and-demo-scope.md).
- [ ] **A `contentIdentifier` (gitoid)** beside the PURLs (the identifiers
  item, done: [roadmap-completed.md](../implementation/roadmap-completed.md);
  nothing under `src/pitloom` sets a `contentIdentifier`).

### After 0.24.0: message catalogue and licence provenance

Planned for 0.24.0 (ruling of 2026-11-04), not built when it was cut; the
target became 0.25.0 (user, 2026-11-16), cut 2026-11-27 with what was
merged (now in roadmap-completed.md). Each item is its own PR; the order
and counts are in
[message-catalogue-migration-plan.md](message-catalogue-migration-plan.md).

- [ ] **LLMSC 2027 paper camera-ready** (user, 2026-11-23): keep its structure,
  update only the data. After 0.26.1 and 0.26.2 are finished (user,
  2026-12-30): run SBOM-MinBench and its header probe again with 0.26.2, and use
  the numbers here and in the MSR idea. Steps:
  [model-metadata-mining-paper.md](model-metadata-mining-paper.md#data-after-0260).
- [ ] **Message review before 0.26.0**: inputs with a known problem, their
  lines and records against the docs. See [message-review.md](message-review.md).
- [ ] **Review follow-ups** (the #492 and #480-#494 reviews): the open
  catalogue, code-shape, docs and size items are listed in
  [message-catalogue-review-rounds.md](../implementation/message-catalogue-review-rounds.md);
  also a NUL byte in a library registry path raises a bare `ValueError`
  (`IdRegistry.load()`, `save()`; checked 2026-11-27). The timing tests
  that flaked on CI runners now size their input by measurement and time
  a growth ratio (#727, #738, #741, #749, #773).
- [ ] **PR 14a follow-ups** (round 5): the PDM
  discoverer's build directory is now Pitloom's own, removed after the
  SBOM is written (ruling A, 2026-12-21; #788). See
  [pdm-build-dir-cleanup.md](../implementation/pdm-build-dir-cleanup.md).
  Open: a
  signal test depends on the child's inherited SIGINT disposition (a
  backgrounded shell ignores it).
- [ ] **Unexplained CI hang** (2026-11-21, PR #507's first 3.14 ubuntu run):
  the first test was fixed in #538; the second is unexplained. See
  [ci-hang-link-loop-guard.md](../implementation/ci-hang-link-loop-guard.md#roadmap-entry-moved-2026-11-26).
- [ ] **Honour a Hub URL's revision** (user, 2026-11-28): a model URL naming
  a revision (`/tree/<rev>`, `/blob/<rev>/<file>`, `/commit/<sha>`) is read
  at the default branch and warned of (`hub-revision-unpinned/url`, 0.25.1);
  read it at that revision instead (`model_info(revision=)` and the file
  downloads), then drop the warning.
  Until then the run record's `asked` keeps the revision asked for (step 6,
  PR 6.3).
- [x] **The hook accepts an `sbom-basename` that cannot be a file on Windows**:
  `"<>|?*` refused where it is read (#784). Left: the refusal still says
  "a file name, not a path" for these characters.
- [ ] **Hub API calls bypass the fetch policy**: `model_info()` and
  `dataset_info()` carry a 30 s socket timeout (#507) but no total deadline,
  no response cap, and `huggingface_hub` follows redirects unchecked. Replace
  them with `fetch_json` through `HubFiles`. See
  [remote-fetch-policy.md](../implementation/remote-fetch-policy.md).
- [ ] **Licence provenance mapping** (T14): no longer an item (owner,
  2026-12-09), absorbed by wiring step 7
  ([licences.md](provenance-taxonomy/wiring-step-7/licences.md)), its
  per-operand rules included. Left over: `licenseListVersion`, in the
  [Backlog](roadmap-backlog.md#backlog-designed-not-scheduled).
- [ ] **Licence variants** (`-only` / `-or-later`; option G ruled 2026-11-19):
  declared as read, a variant concluded only on evidence (#502, #551); 0.25.2
  keeps LicenseID's guess as rule `variant-default` (see "Two licence
  settings" above); later, an opt-in scan of grant
  text in repository files for more evidence. See
  [licence-variant-evidence.md](licence-variant-evidence.md).
- [ ] **Source-metadata flag** (decided 2026-11-05: verbatim source metadata
  off by default, behind a flag; not ruled again). The provenance half is
  withdrawn: provenance off by default no longer holds (owner, 2026-12-09).
  See [provenance-off-by-default.md](provenance-off-by-default.md).
- [ ] **Creator-supplied known values** ([#570](https://github.com/bact/pitloom/issues/570),
  to design): a way for the SBOM creator to state values it knows for a
  package (a data file or `pyproject.toml`, beside the creation info there
  today), such as a dependency's licence where its files do not decide it
  or its supplier.
  Related: a fragment value beating a read one (#349, above). A
  creator-stated licence is `sbom-author`, so `hasConcludedLicense`; since
  D5 (2026-12-04) no longer the only way to one: see
  [asserter-licence.md](provenance-taxonomy/asserter-licence.md#notes-2026-11-28-declared-concluded-and-the-sbom-creator-570).
- [ ] **Action builds the LicenseID database** (to decide): the Action
  installs only Pitloom, so a fresh runner matches no `LICENSE` text (a
  declared licence is still read). `pitloom-install.sh` could run
  `licenseid update --source packaged` (offline, seconds); CHANGELOG
  "Changed": `LICENSE` text matched by default.
- [ ] **`--report` (JSON Lines), then SARIF 2.1.0**, once most families have
  codes. See [sarif-output.md](sarif-output.md).

### Follow-ups from the 0.25.0 wheel SBOM (user, 2026-11-27)

Seen in Pitloom's own published wheel SBOM. The first two are priority.

- [x] **Priority: a dependency's licence is declared, not concluded**: done
  in #569 (2026-11-28): PyPI, the installed copy and its licence files are
  the originator's claims (`hasDeclaredLicense`); Pitloom concludes nothing
  about a dependency. The project's own G2 path and a licence with no source
  are not changed: separate follow-ups, the next bullet and the ledger entry
  "A licence with no source is concluded"
  ([licences-and-licenseid.md](known-bugs/licences-and-licenseid.md)). See
  [asserter-licence.md](provenance-taxonomy/asserter-licence.md).
- [x] **The project's own licence file is declared, not concluded** (follow-up
  of #569): built (#846, wiring step 7, 7.2b); the concluded
  licence becomes Pitloom's conclusion (D5), so the project keeps one. See
  [licences.md](provenance-taxonomy/wiring-step-7/licences.md),
  [asserter-licence.md](provenance-taxonomy/asserter-licence.md).
- [x] **A shared licence element names one package** (the `MIT` element of
  13 dependencies says `Package: auditwheel`): fixed by 7.3a and 7.3b; a
  licence claim sits on the element that has the licence (Q1, ruled
  2026-12-09). See
  [questions.md](provenance-taxonomy/wiring-step-7/questions.md).
- [ ] **A Hub model with every request refused still gets an SBOM** (seen
  in the 0.25.1 verification): `loom model https://huggingface.co/a/b` with
  no network gives six `[download-network-failed]` warnings and a
  7-element SBOM, exit 0, for an id that may not exist. Documented
  warnings; decide whether "nothing read" should refuse. Since 0.26.0 an id
  (not a URL) that reads as a path is refused then.
- [ ] **Priority: author typing (#170)**: an exact known list of
  organisation names and addresses gives `Organization`; an author not
  typed by it is `Agent`, not `Person` (decided 2026-11-27). See
  [author-entity-recognition.md](author-entity-recognition.md#decided-2026-11-27-known-list-agent-when-unsure).
- [ ] **Marker-conditional dependencies**: `tomli` (`python_version <
  "3.11"`) and `auditwheel` (Linux only) are recorded as plain `dependsOn`
  runtime dependencies; the environment marker is lost.
- [ ] **Uninstalled optional dependencies** (version `unknown`, yet licence
  and authors of the latest PyPI release): absorbed by wiring step 5, PR
  5.2, not built; no version, each claim names its release. See
  [versions.md](provenance-taxonomy/wiring-step-5/versions.md).

### 1.0

- [ ] **G7 SBOM for AI field coverage** (the headline,
  [#77](https://github.com/bact/pitloom/issues/77)): breakdown in
  [g7-ai-sbom-coverage.md](g7-ai-sbom-coverage.md). **Scope split (decided
  2026-09-17):** deterministic field population belongs in core; fuzzy mapping
  (a free-text "producer" to a `Person`/`Organization`) stays with the
  `sbom-enrich` Skill.
- [ ] **Versioning and compatibility policy** (decision, not code): does
  1.0 commit to SemVer stability, replacing "no backward compat needed
  yet"? Which surfaces (CLI flags and output, library API,
  `[tool.pitloom]` schema, Action inputs, Skills), all at once or
  staggered? Any breaking cleanup to land before 1.0 while it is free?
- [ ] **Pre-release review harness** (golden snapshots, invariants, a seeded
  hostile-input generator): skipped for 0.25.0 by the user's ruling. See
  [testing-and-review-policy.md](../implementation/testing-and-review-policy.md#pre-release-review),
  step 3.
- GitHub milestone `1.0.0` exists (no issues attached, no due date).

**Cut from 1.0** (stay on this roadmap, none block it): OSV.dev lookup,
CycloneDX and other output formats, `pixi.lock`/`conda-lock.yml`,
MLflow/W&B Weave/DVC extractors and fragment Phases 2-4, SARIF, SCITT,
PEP 740, remote ingestion, codename retirement, `loom fragment sign`,
generic multi-candidate fields, JAX/Orbax (first in the
[Backlog](roadmap-backlog.md#backlog-designed-not-scheduled); TensorFlow
Lite is read since #764).

## `loom` SDK (code-model-dataset annotation)

`pitloom.loom` lets a training, preprocessing or evaluation script declare
its model and datasets; the fragment it writes is merged into the project
SBOM. What it records today, verified against the code, and what to add, tied
to G7 elements: [loom-sdk-expansion.md](loom-sdk-expansion.md).

- [x] **Built**: `loom.run` context manager and decorator; `set_model`,
  `use_model`, hyperparameters, four dataset roles, Croissant and card
  readers, `trainedOn`/`testedOn`/`descendantOf`/`generates` edges, registry ids.
- [ ] **Dataset provenance arguments** (collection method, sensitivity, bias,
  intended use, preprocessing on any dataset; G7 DP-006/DP-008): wiring onto
  existing `DatasetMetadata` fields. Section B1.
- [ ] **Training properties, metrics, energy, lineage, producer** (G7 MDL-011,
  MDL-006, KPI; `ai_informationAboutTraining`, `ai_metric`, `descendantOf`).
  Sections B2, B3.
- [ ] **Several models per run**: only the last declared model gets the run's
  relationships. Section B4.
- [ ] **Stable ids without a registry** (each run mints under a fresh UUID4)
  and a docs line that a model without `path=` stays a separate package after
  the merge (the sentimentdemo case). Sections B4, C1.
- [ ] **An unreadable dataset declared twice in one run says its line twice**:
  a said-once key per path and run has to pass through `core/dataset_hash.py`.
- [ ] **Notebook sessions, `log_*` API, IPython magic**: earlier sketch in
  [loom-sdk-and-notebooks.md](sbom-fragments/loom-sdk-and-notebooks.md).

## Backlog, open design and follow-ups

Moved to [roadmap-backlog.md](roadmap-backlog.md): Backlog (designed, not
scheduled), To design, Needs systematic rules, Open follow-ups by area,
Medium-term and Long-term.

## Open GitHub issues

The 26 open issues, triaged 2026-10-23: two are closable
([#62](https://github.com/bact/pitloom/issues/62),
[#97](https://github.com/bact/pitloom/issues/97)); the others are linked from
the items above or are research notes. Status and evidence per issue:
[github-issues-triage.md](github-issues-triage.md).
