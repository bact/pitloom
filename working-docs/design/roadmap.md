---
Created: 2026-04-14
Last-Modified: 2027-01-02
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
[Open GitHub issues](#open-github-issues), each issue's status. Bugs:
[known-bugs.md](known-bugs.md). Each bullet stays one or two
lines plus a link; detail lives in the linked doc.
Every open item was held against `main` on 2026-12-09
([roadmap-reassessment-2026-12.md](../implementation/roadmap-reassessment-2026-12.md));
what is done was taken out again on 2027-01-01, not every item held again.

## Done

[roadmap-completed.md](../implementation/roadmap-completed.md): what each release
up to 0.26.0 (2026-12-30) built, with its date, pull requests and requirements;
[roadmap-completed-bugs.md](../implementation/roadmap-completed-bugs.md): the
bugs it fixed. User-facing documentation is in `docs/`
([index](../../docs/index.md)).

## Next: release plan

| Release | What it takes | State |
| - | - | - |
| 0.26.2 | Performance and resources; licence values that are misread | Next |
| 0.26.3 | Reorganisation; the foundation for more metadata; one time limit for a whole run | After it |
| 0.27.0 | Own readers for ONNX and fastText; Core ML and OpenVINO; perhaps [network access](network-access.md) | After 0.26.3 |
| 1.0 | [G7 coverage, openness checks and a compatibility policy](#10) | No date |

0.26.1 was released on 2027-01-01. The items of 0.26.1 to 0.27.0 (owner, 2026-12-29,
2027-01-02) are in
[releases-after-0-26-0.md](releases-after-0-26-0.md), and only there when nothing
more is to be said. The procedure is in
[release-checklist.md](../implementation/release-checklist.md).

**Process (decided 2026-10-30):** two test gates per PR and a pre-release
review before each release tag. See
[testing-and-review-policy.md](../implementation/testing-and-review-policy.md).

### After 0.25.2

Planned after 0.25.2 and still open, whatever the release.

- [x] **Provenance taxonomy** (the claim model, wiring steps 2 to 9): built in 0.26.0,
  the last of step 8 in 0.26.1. On one page:
  [summary.md](provenance-taxonomy/summary.md).
- [ ] **What the taxonomy left**: small points of steps 8 and 9, each with its state, in
  [steps-8-and-9-remaining.md](provenance-taxonomy/steps-8-and-9-remaining.md); the
  findings left to the owner in
  [combined-review-2026-12-09](../implementation/combined-review-2026-12-09/README.md).
- [x] **Model provenance replayed on the claim model** (#79): built in 0.26.0
  ([model-claims-replay/README.md](../implementation/model-claims-replay/README.md));
  rulings still open: [open-rulings.md](../implementation/model-claims-replay/open-rulings.md).
- [ ] **A check on model type words** (0.26.3):
  [model-family-check.md](model-family-check.md), study:
  [model-family-list.md](model-family-list.md).
- [ ] **Magika 2.0** (0.26.3, once it is final): it tells more model formats by
  content. See [magika-2-adoption.md](magika-2-adoption.md).
- [ ] **A lock hash compared with the index's** (planned 2026-12-09): it
  needs a rule for one digest against a set, online only. See
  [hashes.md](provenance-taxonomy/wiring-step-5/hashes.md).
- [ ] **A download location that names a repository or home page** (planned
  2026-12-09): `Source` may become an `externalRef` `vcs`. See
  [sbom-format-gaps-provenance.md](sbom-format-gaps-provenance.md) (FG-23).
- [ ] **A file of several texts gives the licence its own name declares** (ruled
  2026-12-03), when a text in it matches. See
  [licenseid-0-10-1-adoption.md](licenseid-0-10-1-adoption.md).
- [ ] **An exception text beside a licence text**: read LicenseID's `exceptions` and name
  the exception; today the text is declared as a custom one. See
  [licenseid-0-10-2-adoption.md](licenseid-0-10-2-adoption.md).
- [ ] **Named add-on clauses** ("Commons Clause"; owner, 2027-01-01): a licence file that names one is read as no listed licence.
  Left: name the clause in the message, once LicenseID tells which one a text holds.
- [ ] **The PSF-2.0 text with another holder's name is PSF-2.0** (matplotlib; owner, 2027-01-01): a rule of Pitloom's in 0.26.2, LicenseID's once it can be asked.
- [ ] **Unify datasets across fragments in `loom merge`** by name or purl, not only by
  `spdxId` or hash (#650). See
  [ai-model-formats-hugging-face.md](../../docs/ai-model-formats-hugging-face.md).
- [ ] **One table for how a list of licences is read** (owner, 2026-12-24), the user's
  page generated from it: slices A and B are built. See
  [licence-lists.md](licence-lists.md).
- [ ] **REUSE**: this repository follows it (0.26.2, last), then a design for reading it in a
  project. See [reuse.md](reuse.md).
- [ ] **A local cache of licences by package and version** (the stated id and the licence
  files), so that network access for dependencies can be managed. See
  [licences.md](provenance-taxonomy/wiring-step-7/licences.md).
- [ ] **Open findings of the pre-release reviews**: [known-bugs.md](known-bugs.md)
  ("Found in review rounds").
- [ ] **Escape statements a fragment brings**: a merge escapes an
  `Annotation`'s `creationInfo` only, so a fragment's `conflict` and
  `fields` statements pass raw (test in #702); its own PR.
- [ ] **Mutation backfill, second PR** (tests only; 0.26.3, before code moves):
  `export/_spdx3_credentials`, then the `id_registry` modules and the rest. See
  [mutation-backfill.md](../implementation/mutation-backfill.md#backlog).
- [ ] **`--provenance-report`** (read a Model Provenance Kit report from a
  file; not built, owner 2026-12-21): first study the kit's report format
  spec, then decide whose claim such a report is.
- [ ] **`config_inconsistent` as a conflict record**, once Pitloom has its own claim of
  the same field (owner, 2026-12-21). See FG-42 in
  [sbom-format-gaps-model-provenance.md](sbom-format-gaps-model-provenance.md).
- [ ] **The namespace of a project stated as `UNKNOWN`**: two unrelated ones of one
  version and file set share it; decide a seed that is the project's. See
  [value-strength.md](provenance-taxonomy/value-strength.md).

### Carried over from 0.21.0

Not built in 0.21.0 (decided 2026-10-23):

- [ ] **A fragment value beats a value read from the file** (generated case
  built, #349): a **catalogue** or fragment value must win over a value read
  from the model; today the earlier element wins ([#150](https://github.com/bact/pitloom/issues/150)).
  A losing fragment's `generated` claim:
  [roadmap-completed-bugs.md](../implementation/roadmap-completed-bugs.md#extraction-fragments-and-merge).
- [ ] **Canonical output, next steps**: LF in text values (plan first), stable
  `CreationInfo` IRIs. See
  [canonical-output-followups.md](canonical-output-followups.md),
  [creation-info-iri.md](creation-info-iri.md).
- [ ] **Per-lock "reaching path"**: tell a lock-only package reached only
  through an extra from a required one (today `runtime`); only `uv.lock` has a
  root walk; build with `pylock.toml`. See
  [extras-parity.md](../implementation/extras-parity.md#open-questions).
- [ ] **Optional lifecycle scope for extras** (a `[tool.pitloom]` mapping the
  project states; never guessed from a name). See
  [extra-lifecycle-scope.md](extra-lifecycle-scope.md).
- [ ] **Hardening from the #294 reviews** (Hangul fillers, ZWJ in prose,
  cross-format label counts; the fastText label cap is built, #426):
  [known-bugs.md](known-bugs/ai-models-readers-and-metadata.md#p3-after-0200).
- [ ] **Registry layouts beyond `src/` and `lib/`** (`python/`, `packages/`):
  no alias today; add only on demand. See [id-registry-followups-path-keys.md](id-registry-followups-path-keys.md).
- [ ] **Git URL ingestion, open follow-ups**: DNS rebinding, imperative
  `setup.py` reader. See
  [remote-git-ingestion.md](../implementation/remote-git-ingestion.md#not-built).
- [ ] **A model file from a Git URL: recursive discovery, a gated read of the
  native-library formats** (model SBOM built for 0.23.4: a folder is read
  non-recursively; fastText, GGUF, HDF5, ONNX and PyTorch are listed
  unread). See
  [model-sbom-from-git.md](../implementation/model-sbom-from-git.md).
- [ ] **Metadata-only AI model readers**: bounded pure-Python header readers
  replacing library reads, parity-tested; HDF5 last. TensorFlow Lite (#764)
  and Core ML (#765) are read this way from the start; the rest from 0.26.3 on. See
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

Planned for 0.24.0 or 0.25.0 and still open; what was built is in
[roadmap-completed.md](../implementation/roadmap-completed.md), the order of the
catalogue work in
[message-catalogue-migration-plan.md](message-catalogue-migration-plan.md).

- [ ] **LLMSC 2027 paper camera-ready** (user, 2026-11-23): keep its structure,
  update only the data. After 0.26.1 and 0.26.2 are finished (user,
  2026-12-30): run SBOM-MinBench and its header probe again with 0.26.2, and use
  the numbers here and in the MSR idea. Steps:
  [model-metadata-mining-paper.md](model-metadata-mining-paper.md#data-after-0260).
  Cases to add to SBOM-MinBench, and a finding for the paper: the terms added to the
  licences of AI models. See
  [ai-model-licence-clauses.md](../implementation/sbom-generator-field-notes/ai-model-licence-clauses.md).
- [ ] **Message review**: built and run for 0.26.0; run it again before each release.
  See [message-review.md](message-review.md).
- [ ] **One review of every message at each place that emits it** (owner,
  2026-12-25): level, code and topic group, once and at the expected moment on
  each surface, with the exit code and files its entry states.
- [ ] **Review follow-ups** of the catalogue (#480 to #494): see
  [message-catalogue-review-rounds.md](../implementation/message-catalogue-review-rounds.md);
  also, a NUL character in the library's registry path is a `ValueError` with no code
  (`IdRegistry.load()`, run 2027-01-01).
- [ ] **A signal test depends on the child's inherited SIGINT disposition** (a shell in
  the background ignores it). See
  [pdm-build-dir-cleanup.md](../implementation/pdm-build-dir-cleanup.md).
- [ ] **Unexplained CI hang** (2026-11-21, PR #507's first 3.14 ubuntu run):
  the first test was fixed in #538; the second is unexplained. See
  [ci-hang-link-loop-guard.md](../implementation/ci-hang-link-loop-guard.md#roadmap-entry-moved-2026-11-26).
- [ ] **Honour a Hub URL's revision** (user, 2026-11-28): one with `/tree/<rev>`,
  `/blob/<rev>/` or `/commit/<sha>` is read at the default branch, with a warning
  (`hub-revision-unpinned/url`); read it at that revision.
- [ ] **Hub API calls bypass the fetch policy**: `model_info()` and
  `dataset_info()` carry a 30 s socket timeout (#507) but no total deadline,
  no response cap, and `huggingface_hub` follows redirects unchecked. Replace
  them with `fetch_json` through `HubFiles`. See
  [remote-fetch-policy.md](../implementation/remote-fetch-policy.md).
- [ ] **Licence variants** (`-only` or `-or-later`): `--license-variant` is built; later,
  an opt-in scan of grant text in repository files. See
  [licence-variant-evidence.md](../implementation/licence-variant-evidence.md).
- [ ] **Source-metadata flag** (decided 2026-11-05: verbatim source metadata off by
  default). Provenance stays on (owner, 2026-12-09). See
  [provenance-off-by-default.md](../archive/provenance-off-by-default.md).
- [ ] **Creator-supplied known values**
  ([#570](https://github.com/bact/pitloom/issues/570), to design): a way for the
  SBOM's creator to state a package's licence or supplier. See
  [asserter-licence.md](provenance-taxonomy/asserter-licence.md#notes-2026-11-28-declared-concluded-and-the-sbom-creator-570).
- [ ] **Action builds the LicenseID database** (to decide): the Action installs only
  Pitloom, so a fresh runner matches no `LICENSE` text; `pitloom-install.sh` could
  run `licenseid update --source packaged`.
- [ ] **`--report` (JSON Lines), then SARIF 2.1.0**. See
  [sarif-output.md](sarif-output.md).

### Follow-ups from the 0.25.0 wheel SBOM (user, 2026-11-27)

Seen in Pitloom's own published wheel SBOM. The licence items are built (#569,
#846); author typing has priority.

- [ ] **A Hub model with every request refused still gets an SBOM**, with warnings
  and exit 0, for an id that may not exist; decide whether "nothing read" should
  refuse.
- [ ] **Priority: author typing (#170)**: an exact known list of
  organisation names and addresses gives `Organization`; an author not
  typed by it is `Agent`, not `Person` (decided 2026-11-27). See
  [author-entity-recognition.md](author-entity-recognition.md#decided-2026-11-27-known-list-agent-when-unsure).
- [ ] **Marker-conditional dependencies**: `tomli` (`python_version <
  "3.11"`) and `auditwheel` (Linux only) are recorded as plain `dependsOn`
  runtime dependencies; the environment marker is lost.
- [ ] **Uninstalled optional dependencies** (version `unknown`, yet licence and authors
  of the latest PyPI release): check what wiring step 5 left. See
  [versions.md](provenance-taxonomy/wiring-step-5/versions.md).

### 1.0

- [ ] **G7 SBOM for AI field coverage** (the headline,
  [#77](https://github.com/bact/pitloom/issues/77)): breakdown in
  [g7-ai-sbom-coverage.md](g7-ai-sbom-coverage.md). **Scope split (decided
  2026-09-17):** deterministic field population belongs in core; fuzzy mapping
  (a free-text "producer" to a `Person`/`Organization`) stays with the
  `sbom-enrich` Skill.
- [ ] **An SBOM that lets the Model Openness Framework be checked** (owner, 2027-01-02):
  to be designed; it needs relationships from a model to other models, software,
  documentation and datasets. See
  [model-openness-framework.md](model-openness-framework.md).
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
