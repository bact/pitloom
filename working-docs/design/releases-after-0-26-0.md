---
Created: 2026-12-26
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Releases after 0.26.0

Ruled by the owner:

- **0.26.0**: correctness, consistency and (2026-12-28) the security points
  first put off to 0.26.1.
- **0.26.1**: what is left of the provenance work, and any security point left
  or found too late for 0.26.0 (2026-12-29).
- **0.26.2**: performance, optimisation and use of resources (2026-12-26,
  2026-12-29).
- **0.26.3**: reorganisation, and the foundation to extract more metadata, also
  what tools such as Magika and the Model Provenance Kit give (2026-12-29).
- **0.27.0**: Pitloom's own readers for ONNX and fastText, and the next formats,
  Core ML and OpenVINO (2027-01-02).

0.26.1 and 0.26.2 are finished before SBOM-MinBench and the data of the LLMSC
paper are run again (2026-12-30).

Which item goes to 0.26.3 is a proposal, but for the time limit of a whole run
(2027-01-02). See also:
[roadmap.md](roadmap.md). An item with a link is described there.

## 0.26.0: security

Released 2026-12-30. Kept as the record of what was ruled; every item is done.

- [x] A password in a dependency's URL is written into the SBOM, with no
  warning. *Done 2026-12-28 (#962).*
- [x] `loom env` runs a module of the current directory that has a standard
  name, such as `tempfile.py`. *Done 2026-12-26 (#955).*
- [x] A URL field is read for credentials from its first word only. *Done
  2026-12-28 (#969).*
- [x] An import failure's text is printed unmasked. *Done 2026-12-28
  (#969).*
- [x] A name like `https:u:secret@h` (no `//`) is shown unmasked. *Done
  2026-12-28 (#969).*
- [x] A redirect of a Git server is held to the rules of the URL given, and one
  to `ftp` is refused. *Done 2026-12-28 (#968, #970).*
- [x] An installed setuptools file finder still runs `git` in the clone.
  *Done 2026-12-30 (#1006).*
- [x] The fastText layout walk has no cap on the dictionary's entry count, so
  a hostile file is slow:
  [roadmap-completed-bugs.md](../implementation/roadmap-completed-bugs.md).
  *Done 2026-12-28 (#974).*
- [x] A long method-call chain in a script makes the usage scan slow:
  [roadmap-completed-bugs.md](../implementation/roadmap-completed-bugs.md).
  *Done 2026-12-28 (#974).*
- [x] `setup.py` and `setup.cfg` parsing may crash on a deep chain on
  Python 3.10:
  [roadmap-completed-bugs.md](../implementation/roadmap-completed-bugs.md).
  *Done 2026-12-28 (#974), but for setuptools' own read of an `attr:` module.*
- [x] A small tar can link to one licence text many times, and each is matched
  again (below, 0.26.2). *Done 2026-12-28 (#974).*

## 0.26.1: provenance and security

Released 2027-01-01. Kept as the record; what a user sees of it: `CHANGELOG.md`.

- [x] Licence files that gave no licence: a wheel's, a model folder's and a Hub
  model's (7.2f, 7.2g). *Done 2026-12-31 (#1042, #1046,
  #1047).*
- [x] A card's `license: other` in a list (7.3b). *Done 2026-12-30 (#1035).*
- [x] What was left of wiring step 8: a conflict record for a repeated key of an
  ONNX file, for several installed copies of a project, and for two references
  to one dataset (8.4; 7.3c, 7.3d and Q14 were built in 0.26.0):
  [steps-8-and-9-remaining.md](provenance-taxonomy/steps-8-and-9-remaining.md).
  *Done 2026-12-30 (#1026, #1017, #1030).*
- [x] A changed licence text found word by word, with `compare()` of
  LicenseID 0.11 (required since 0.26.0):
  [changed-licence-words-plan.md](../implementation/changed-licence-words-plan.md).
- [x] An installed package whose `METADATA` names another package:
  [installed-folder-of-two-names.md](../implementation/installed-folder-of-two-names.md).
- [x] The known bugs marked `0.26.1`: [known-bugs.md](known-bugs.md), ticked there
  with their pull requests. *None left open, 2027-01-01.*
- [x] Security: a model name or a label shortened in the middle of a URL's
  password is not masked:
  [ai-models-readers-and-metadata-fixed.md](known-bugs/ai-models-readers-and-metadata-fixed.md).
  *Done 2026-12-31 (#1040).*
- [x] Security: a credential warning quotes the value by the place where it was
  found. *Done 2026-12-30 (#1023).*
- [x] Speed: `loom env` asks for pipdeptree's installed version once for each run,
  not for each package (about 0.14 s of 5.9 s for 800 packages). *Done
  2026-12-30 (#1012).*
- [x] A merge of two SBOMs of one package from two commits keeps one commit, with
  a warning. *Done 2026-12-30 (#1022).*
- [x] A dependency locked at several versions has the installed version only if
  it is one of them:
  [lock-of-several-versions.md](../implementation/lock-of-several-versions.md).
  *Done 2026-12-30 (#1024).*
- [x] A model kit scan that compared nothing says `no-reference`:
  [no-reference.md](provenance-taxonomy/no-reference.md). *Done 2026-12-30
  (#1025).*
- [x] Limits on the member names and tar headers of an archive:
  [archive-member-names.md](../implementation/archive-member-names.md).
  *Built 2026-12-31 (#1054).*
- [x] An access token is told of in every string of an SBOM:
  [credential-leak-fixes-pr3-detector.md](../implementation/credential-leak-fixes-pr3-detector.md#access-tokens-in-every-string-0261).
  *Built 2026-12-31 (#1054).*
- [x] A licence file that was not read, or that is outside the project, leaves a
  warning and has no silent effect on the licence. *Done (#1053, #1058).*
- [x] Archives and installed metadata that are damaged are said. *Done (#1054,
  #1055).*
- [x] One time limit for listing a project's files, and for each program that
  Pitloom asks:
  [file-discovery-time-limit.md](../implementation/file-discovery-time-limit.md).
  *Done (#1056, #1057).*
- [x] LicenseID 0.11.3 required, then the release. *Done 2027-01-01 (#1064, #1067).*

## 0.26.2: performance, optimisation, resources

- [ ] What is slower than 0.25.2 (import, merge, `loom env`), the waits for
  AUTHORS files and Hub datasets, and the slowest tests:
  [speed-0-26-2.md](speed-0-26-2.md).
- [x] #1125: the PyPI prefetch asked for what is already filled locally (a merge is no
  longer quadratic in the elements that take a later id, #1105):
  [performance-optimizations.md](performance-optimizations.md).
- [x] `group_dependencies` is quadratic. *Done 2027-01-02 (#1110):* see
  [extraction-and-fragments-fixed.md](known-bugs/extraction-and-fragments-fixed.md).
- [x] The last SBOM parsed stays in memory. *Done 2027-01-02 (#1111):* see
  [surfaces-hook-and-wheel.md](known-bugs/surfaces-hook-and-wheel.md).
- [x] Identical licence files are each matched again: 32 copies of a 260 KB
  file take about 44 s. Match each text once by its digest.
  *Done 2026-12-28 (#974), in 0.26.0.*
- [x] `installed_files` parses a `RECORD` that holds a quote twice (fixed in
  0.26.0) and asks the disk for each row: now only for those that may be under
  the `.dist-info` (#1107).
- [x] The conflict record of a model file's licence and its card's grades every
  pair of licences: a card that lists 240 takes 1 to 4 s, one that lists 800
  about 45 s. Without a licence in the model file, 800 take 1 s.
  *Done 2026-12-28 (#974), in 0.26.0: no pair of more than 100 is graded.*
- [x] A project or a card with thousands of licences compared every pair of
  them, and a project searched its list once for each: 600 words of no licence
  took 259 s in a project, 84 s as broken expressions in a card.
  *Done 2026-12-28 (#974), in 0.26.0: found by licence id
  (`_license_many.py`).*
- [x] Each licence of a project's classifiers is read several times. *Closed
  2027-01-02, measured: the repeats take 4 ms for all 60 OSI classifiers.*
- [x] The usage scan reads a long template once (#1106):
  [extraction-and-fragments.md](known-bugs/extraction-and-fragments.md).
- [ ] LicenseID keeps no answer over 64 KB, so such a text held by several
  files is matched again for each.
- [ ] Lower the memory a hostile fastText file can take in fastText's own
  loader: 3.8 GB measured at 10 million entries, about 11 GB at the cap of 30
  million (extrapolated), and up to about 17 GB at the subword cap. Bound the
  vocabulary and the subwords together; an own reader replaces the loader in
  0.27.0.
- [ ] Time limits, the first part (owner, 2027-01-02); the one for a whole run is
  in 0.26.3.
- [ ] An installed dependency's own licence files are read by default, and compared
  with what its metadata states (owner, 2027-01-02);
  `--no-read-dependency-license-files` turns it off. About 14 s of CPU for 457
  packages.
- [ ] The licence of a text no licence matches: declared, not concluded, on every
  route (owner, 2026-12-31). `MIT` followed by a line that limits its use is
  concluded `MIT` today.
- [ ] Licences (2027-01-01): a Creative Commons licence named without its version,
  the other licence and metadata entries marked `0.26.2`
  ([known-bugs.md](known-bugs.md)), named add-on clauses and the PSF-2.0 text with
  another holder's name ([roadmap.md](roadmap.md#after-0252)).
- [ ] `mask_split_tokens` takes about 15 s for 1 MB of token prefixes that
  each end in a tab. The time is linear.
- [ ] On Python 3.10 a package can lose its list of installed files with no
  line:
  [extraction-and-fragments.md](known-bugs/extraction-and-fragments.md).
- [ ] Small points that can make an SBOM wrong or leave a fact out (owner,
  2027-01-02): Hatchling's version settings in `hatch.toml`, or without a path;
  the version in the file name `embed-wheel` writes; the name of a `.tgz` or `.zip`
  sdist; licence wordings, placeholders and `license_name`; `LICENSE.html` on every
  route; licence files whose names differ only in case; the file list on
  Python 3.10 (above). The other small points are for 0.26.3.
- [ ] This repository follows REUSE (owner, 2027-01-02), last, as it touches many
  files: [reuse.md](reuse.md).

## 0.26.3: reorganisation, and the foundation for more metadata

Reorganisation:

- [ ] Functions and files over the complexity and size targets:
  [complexity-and-file-size-roadmap.md](complexity-and-file-size-roadmap.md).
- [ ] The mutation-test backfill, before code moves.

Small points moved here (owner, 2027-01-02):

- [ ] `import pitloom` loads its parts when they are needed (about 0.7 s).
- [ ] Wording of messages on damaged or Zstandard members of a wheel, and on an
  SBOM too big to embed; the advice of `loom id` for a project with no name.
- [ ] Two `loom.run()` in two threads; another Pitloom version already loaded; a
  folder without search permission.
- [ ] Slow only in extreme cases: a very large merge, a Poetry dependency with
  many Python variants, a very long licence text.
- [ ] Upkeep: a CI input, a Dependabot setting, the PR template, built plan pages.

Limits:

- [ ] One time limit for a whole run, over everything external, in place of one
  for each step (owner, 2026-12-30; moved here 2027-01-02).

Foundation. To design first: one way for a tool or library to add what it finds
about a file or model (a claim naming the tool and its version, what it could
not tell, and its rank beside Pitloom's own readers), instead of one adapter
for each tool. The Model Provenance Kit and Magika are its first two users.

- [ ] Magika 2.0, its format label kept, not only the media type:
  [magika-2-adoption.md](magika-2-adoption.md).
- [ ] The Model Provenance Kit moved onto the same way.
- [ ] The model readers decoupled from the main code: bounded readers of a
  model's header, with no import from the rest, in place of whole-library reads.
  They may become a package of their own (owner, 2026-12-29):
  plan and order in [model-readers-plan.md](model-readers-plan.md).
- [ ] A check on model type words: [model-family-check.md](model-family-check.md);
  the base models of a base model, asked of the Hub:
  [base-model-lineage-fetch.md](base-model-lineage-fetch.md).

## 0.27.0: own readers for ONNX and fastText, and two new formats

Ruled by the owner on 2027-01-02: these four come together.

- [ ] ONNX loads the whole protobuf into memory; fixed by an own reader
  ([model-readers-plan.md](model-readers-plan.md), step 1):
  [ai-models-readers-and-metadata.md](known-bugs/ai-models-readers-and-metadata.md).
- [ ] fastText read without its native loader (the same plan, step 2).
- [ ] Core ML and OpenVINO, the next formats to support (owner, 2026-12-30):
  [next-formats-coreml-openvino.md](next-formats-coreml-openvino.md), with
  slices 2 to 4 of [coreml-mlpackage-reader.md](coreml-mlpackage-reader.md).

For 0.27.0 or after (owner, 2027-01-02):

- [ ] The network treated as a resource that cannot always be relied on: one place
  that decides what is asked, and a cache: [network-access.md](network-access.md).
