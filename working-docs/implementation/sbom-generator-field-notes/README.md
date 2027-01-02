---
Created: 2026-10-02
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes for building an SBOM generator

See also:
[ai-model-scan-security-lessons.md](../ai-model-scan-security-lessons.md)
(the AI-model half of the same paper notes: hostile model files, archive
bombs, Git LFS pointers),
[recurring-bug-patterns.md](../recurring-bug-patterns.md) and
[recurring-bug-patterns-platform.md](../recurring-bug-patterns-platform.md) and
[recurring-bug-patterns-test-harness.md](../recurring-bug-patterns-test-harness.md)
(the full war stories behind many items here).

Small, concrete, non-obvious details for anyone starting an SBOM
generator, in any language or ecosystem. The evidence is Pitloom's: Python
packages (sdists, wheels, Hatchling and other PEP 517 backends, five
lock-file formats plus pinned `requirements.txt`), SPDX 3 JSON-LD output. Each
item gives the exact format, byte value, version or measured number; the PR
that found or fixed it; and one "Do:" rule. Items the AI-model notes already
cover are linked, not repeated. Every claim was checked against the current
code, a repository fixture, a live interpreter or the cited PR's own record on
the day it was added (2026-10-02 to 2027-01-01), unless the item says otherwise.

## Files

- [identity-and-archives.md](identity-and-archives.md): package
  identity; ZIP and tar realities; registry ids and file keys; what an
  SBOM counts as inside the package.
- [id-registry-v3-lessons.md](id-registry-v3-lessons.md): a typed,
  content-gated id registry; Merkle leaves that bind the path; deferring
  work to run exit; harvest churn; what a fresh reviewer found after
  the tests passed.
- [path-keys-lessons.md](path-keys-lessons.md): path key versus name key for
  an AI-BOM identity; one helper per cross-cutting choice; a loose alias
  rule narrowed after review; a gate that meets a pin made before the data
  exists; an `INFO:` for every deviation.
- [determinism-and-parsing.md](determinism-and-parsing.md): same input,
  same bytes; parsing traps; lock-file and environment sources.
- [platform-and-toolchain.md](platform-and-toolchain.md): OS and
  Python-version traps; build tools and CI; the first test-harness items.
- [testing-traps.md](testing-traps.md): ways a test passes, fails or
  floods the log for the wrong reason.
- [spdx-modelling.md](spdx-modelling.md): SPDX 3 identity, integrity,
  claims, profiles, completeness and licences; dependency scope for extras;
  author strings; a conversion that is both a variant and a descendant.
- [remote-metadata.md](remote-metadata.md): what core metadata and
  PyPI-style sources actually contain.
- [model-file-metadata.md](model-file-metadata.md): what AI model files
  carry and what their fields mean (ONNX `domain`, exporter-default names,
  packed versions, standard keys, parameter-count shapes, a pickle's root
  class, licence placeholders, a trainer's parent-model key, fixture
  descriptions that drift, a GGUF header's base models one generation
  up, two card fields that corroborate rather than conflict).
- [messages-and-surfaces.md](messages-and-surfaces.md): absent vs
  failed; one message per event; surfaces that drift apart.
- [datasets-and-reproducible-results.md](datasets-and-reproducible-results.md):
  one dataset under several names and capture routes; a version in a
  dataset's identity (#509); who made the SBOM versus
  who supplies the component; conformance counts that depend on the machine;
  what a CI matrix found; review rounds of PR #311 to #315.
- [remote-git-sources.md](remote-git-sources.md): a Git URL on any forge:
  GitLab's 301, page-URL syntax per platform, ref versus folder, measured
  platforms; git-lfs, forged log lines and symlinks from an untrusted
  repository; where the logic should live; rejections said once; test traps.
- [pypi-url-sources.md](pypi-url-sources.md): an SBOM from a PyPI URL: the
  measured and the declared digest as two entries; the package hash is not the
  archive hash; a wheel picked for the asking machine; release first, file
  second; a recogniser for a family of hosts (a file-host link still goes to
  Git); a deadline made of a socket shutdown (#468).
- [remote-fetch-hardening.md](remote-fetch-hardening.md): one fetch policy
  (cap, offline, URL check) for the Git, PyPI and Hugging Face routes; a
  library that fetches outside it; host families as DNS names; classifying
  a failure from the tool's own lines; cleanup when the normal exit never
  runs; what area-split reviews found after green CI (#468).
- [git-commit-in-sbom.md](git-commit-in-sbom.md),
  [credential-check-lessons.md](credential-check-lessons.md) and
  [build-backend-runs-project-code.md](build-backend-runs-project-code.md):
  where SPDX 3 can hold a Git commit, and what was asked for against what was
  read; finding a credential in an SBOM without rewriting it, and keeping that
  check linear; why asking a build backend for a file list runs the scanned
  project's code (0.26.0).
- [evidence-levels-and-provenance-of-absence.md](evidence-levels-and-provenance-of-absence.md):
  caps bound reading, never reporting; five evidence levels; recording why a
  value is missing; a record count in a bytes property.
- [provenance-injection-and-message-contract.md](provenance-injection-and-message-contract.md):
  a `|` in a name forging a provenance segment; stderr codes as the contract
  with the AI skills; what moving skill text to references loses.
- [message-catalogue-decisions.md](message-catalogue-decisions.md): the
  catalogue's taxonomy repaired at three entries (causes only, `/` for
  variants); effect and actor; forged codes and the accepted residual; the
  exception carrier; the ratchet; skills as consumers.
- [name-keyed-lookups-and-direct-references.md](name-keyed-lookups-and-direct-references.md):
  a `name @ URL` dependency given another project's licence, supplier and
  hash by a lookup on its name; what #405 fixed, left open and keeps silent.
- [registry-key-must-carry-the-release.md](registry-key-must-carry-the-release.md):
  a package id shared by every release; the `name@version` key (#407,
  merged), no migration, and the remote-entry findings behind a second PR.
- [provenance-free-text-and-file-name-crashes.md](provenance-free-text-and-file-name-crashes.md):
  a non-UTF-8 file name crashing the writer; a `:` in free text read as a
  provenance key; a closed reader vocabulary (#402).
- [raw-exception-text-leaks-paths.md](raw-exception-text-leaks-paths.md):
  an exception's text leaking absolute paths and forging lines; a typed
  `failure` field; absent is quiet (#408, merged).
- [model-stub-causes-catalogue.md](model-stub-causes-catalogue.md): why a
  model has no metadata, as six coded causes; decisions D1 to D12 and what
  stays open (#404).
- [ci-cost-and-two-gate-policy.md](ci-cost-and-two-gate-policy.md): what the
  CI repeats, measured and estimated, with sample sizes; the two-gate rule
  (#406); a stale premise in the brief.
- [agent-work-lessons-oct30.md](agent-work-lessons-oct30.md): a stale
  premise, unpushed work lost, a patch-coverage gap derived before the
  push, and tests that fake the failing call.
- [maintainer-decision-log-oct30.md](maintainer-decision-log-oct30.md): a
  dated table of the decisions of 2026-10-29 and 2026-10-30 (the 0.22.0
  cut, the registry key, the catalogue families, the policy).
- [post-publish-verification-of-a-release.md](post-publish-verification-of-a-release.md):
  checking 0.22.0 from the files PyPI serves (digests, `RECORD`, the embedded
  SBOM, smoke tests); a Git LFS pointer named as the licence file; JSON API
  versus simple index; what such a pass cannot see (#414).
- [ci-duplicate-run-skip-experiment.md](ci-duplicate-run-skip-experiment.md):
  skipping the post-merge CI run when the tree equals a green PR head; fail
  open; the residual holes; 8 of 8 equal trees on one day, 0 of 4 code merges
  on the next; the markdown-only case left unbuilt (#415, merged; the skip
  itself not yet observed).
- [ci-platform-subset-on-prs.md](ci-platform-subset-on-prs.md): Windows and
  macOS run only the `platform` tests on a PR; a source-regex marker rule
  and its fail-open gaps; label and skip hazards; a Ctrl-C flake that was a
  thread-start race, not a zombie (#467).
- [bug-ledger-needs-a-severity-scale.md](bug-ledger-needs-a-severity-scale.md):
  a 174-entry ledger over the size limit and without a harm scale; showing the
  split lost nothing; the ranking rule chosen (#417).
- [refactors-proved-by-output-equality.md](refactors-proved-by-output-equality.md):
  status-line, SBOM-byte and stderr equality as proof; a prefetch that resolved
  twice and the drift guard that fixed it; two lint fixes and their cost
  (#416, #418).
- [wall-clock-bounds-on-shared-runners.md](wall-clock-bounds-on-shared-runners.md):
  a 30 s bound that took 60 s on a macOS leg; standing 35 s costs there; three
  hypotheses, none confirmed; discriminating versus ceiling bounds (fix in
  progress).
- [agent-work-lessons-nov02.md](agent-work-lessons-nov02.md): a hand-back
  delivered again and again, PR numbers written before the PR exists,
  figures in a brief re-measured, the rate-limit loss again.
- [maintainer-decision-log-nov02.md](maintainer-decision-log-nov02.md): a
  dated table of the 0.22.1 round (release order, the 0.22.1 and 0.23.0
  scopes, the CI experiment, the ledger split).
- [model-usage-ast-scan-lessons.md](model-usage-ast-scan-lessons.md): how code
  uses a model file, read from the syntax tree: a rendered path is not the path,
  data positions, `str.format` digits as CPython reads them, caps that fail
  closed, what binds a name, mutation testing finding a bug, `.PY` said not
  dropped, a `since` default one release early (#413); a text cap that does not
  bound parser recursion, a process-wide stack size, squared cost, a constant
  only in a message (#432).
- [open-research-questions.md](open-research-questions.md): where the
  formats cannot say what a generator needs (a string that may be one value
  or a list, author kinds, extras and scope, backend disagreements,
  hostile input, name or path keys for ids); each item says what was
  measured, chosen and left open.
- [agent-work-lessons-nov10.md](agent-work-lessons-nov10.md): a worktree
  per session in a shared clone, fenced file ownership, a reviewer that
  reached the network through a subprocess, reviews after a scope growth,
  a merge that renames, a set-up proof stricter than its claim (#468).
- [process-lessons.md](process-lessons.md): how the review rounds and
  test tiers were run; the merge bar; proving a test compaction.
- [release-0-25-0-lessons.md](release-0-25-0-lessons.md): a whole-range
  pre-release review; a detector's new answer shape that switched a rule off
  with every test green; one licence file, two answers; CI green without its
  full legs; a changelog compaction that changed meaning; the README as the
  PyPI page; the Hub's missing, private and gated answers; one-part model
  ids; dataset roles by run; advice per surface; blank nodes joined by a
  validator's merge (#556 to #566).
- [dependency-licences-declared-and-concluded.md](dependency-licences-declared-and-concluded.md):
  licence files when the metadata names none; a dual licence a file must not
  narrow; generic classifiers and "narrowing"; declared versus concluded by
  who stated it, measured; standards that count different relationships;
  `License-File` as a path; oddities in a release's own SBOM (#568 to #572).
- [agent-work-lessons-nov28.md](agent-work-lessons-nov28.md): an isolated
  worktree and a fix session pushing to the PR branch; relayed rulings that
  cross; checking every reported push; green tests and killed mutants with a
  bug left; merge-ready checked per head.
- [licence-text-wrapper-lessons.md](licence-text-wrapper-lessons.md): a
  validator that does not check a relationship's end types; a wrapper whose
  ref is derived from content (and the shared-ref merge bug); one copy of a
  fact; review rounds that find the last round's fixes (#471).

### December 2026 (0.26.0)

In these pages a "reader" or a "review" is an automated one, by a language
model, not a person; a paper that uses a labelled count needs a person to redo
the labels.

- [release-0-26-0-lessons.md](release-0-26-0-lessons.md): what a release showed
  after green tests: skills tested by their answers, green on one system, a
  comparison with the wrong tree, an Action "tested" by imitating it.
- [release-0-26-1-lessons.md](release-0-26-1-lessons.md): a fix for a made-up fault
  that lost a real licence; a licence's permitted forms as test texts; limits
  beside the largest real value; what safety costs in time; a test that fails only
  in one order.
- [release-comparison-lessons.md](release-comparison-lessons.md): 0.25.2 against
  0.26.0 over 198 inputs: 27,521 differences as 408 kinds under 92 rules, a loss
  users were not told of, how the comparison itself was wrong, and what it cannot
  see (#919, #944, #1006, #1011).
- [dependency-version-sources.md](dependency-version-sources.md): which source a
  dependency's version comes from: one stated version in five was the scanning
  machine's; an installed version the project forbids; markers, forked locks,
  edge classes for extras, and one folder that four tools read in two ways
  (#817 to #975).
- [conflicts-between-sources.md](conflicts-between-sources.md): how often sources
  disagree, and about what; what a conflict record must say; silent agreement;
  what SPDX 3 cannot say (#725 to #958).
- [typed-claims-and-stable-ids.md](typed-claims-and-stable-ids.md): claims in
  place of provenance text, closed vocabularies, ids and determinism across the
  change (#681 to #997).
- [skills-read-by-their-follower.md](skills-read-by-their-follower.md): what
  running every command of the skills found, a refusal that is not damage,
  altered licences read as the original (#888 to #987).
- [setuptools-files-read-without-running.md](setuptools-files-read-without-running.md):
  `setup.py` and `setup.cfg` read as text: a list lost for one element, a
  docstring's version taken for the release, which file wins per option,
  requirements that go missing (#732 to #974).
- [model-provenance-kit-scores.md](model-provenance-kit-scores.md): what a
  weight-comparison score says about lineage: one field holding two kinds of
  evidence, a `no-match` with nothing compared, no direction (#758 to #850).
- [model-headers-and-lineage.md](model-headers-and-lineage.md): what each model
  format's header really states; stated versus derived values; base models from
  the file, the card and the Hub; deciding a conflict last (#726 to #995).
- [licence-sources-families-and-lists.md](licence-sources-families-and-lists.md):
  declared and concluded when sources differ; families and "cannot tell"; a list
  as a choice or not, by format (#819 to #952).
- [licence-text-altered-and-near-miss.md](licence-text-altered-and-near-miss.md):
  MIT "for a small fee" read as MIT; a word check on 2,854 and 3,484 real files;
  excuses that open holes (#982).
- [ai-model-licence-clauses.md](ai-model-licence-clauses.md): terms added to the
  licences of AI models, by kind, in 316 files; what a matcher says of them; "open
  source" or not; cases for SBOM-MinBench.
- [licence-matcher-limits-and-cost.md](licence-matcher-limits-and-cost.md): what a
  matcher's score cannot say; a better answer that switches a rule off; the cost
  of matching (#858 to #996).
- [messages-tested-by-known-problems.md](messages-tested-by-known-problems.md):
  194 inputs with a known problem against what users are told; 25 findings by
  kind; what only reading found (#925 to #995).
- [cost-of-evidence.md](cost-of-evidence.md): where the time of an SBOM goes; work
  that grew faster than its input; waiting without a bound; speed-ups that did not
  help (#741 to #1005).

## Five rules that cover most items

1. Compare identifiers the way their ecosystem does (PEP 503 names,
   PEP 440 versions), never as raw strings.
2. Read the raw bytes the archive or file actually holds, not the value a
   library has already normalised for the current OS.
3. Every collection that reaches the output, or picks one candidate, needs
   an explicit stable order that you own.
4. Treat every external file and tool output as untrusted data: check the
   type of each value, not only the presence of each key.
5. Absent data is silent; a failed read is one message, worded once, on
   every surface.
