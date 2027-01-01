---
Created: 2027-01-01
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Roadmap -- completed: known bugs fixed up to 0.26.0

See also: [roadmap-completed.md](roadmap-completed.md) (what each release
built, and the bugs fixed in 0.20.0 to 0.21.0),
[known-bugs.md](../design/known-bugs.md) (open bugs, and those fixed for the
release in progress).

One line for each entry that left the known-bugs pages because its release is
out, by the part it was in. The full entry, with its cause and its reasons, is
in those pages
[as they were at the tag `v0.26.0`](https://github.com/bact/pitloom/tree/v0.26.0/working-docs/design/known-bugs).
"Kept" marks a decision to leave the behaviour as it is.

## AI model readers and metadata

- Safetensors: tensor names are no longer `inputs` (#294); a blank `framework`
  is absent (#509); `modelspec.license` is read (#376); the name does not fall
  back to `ss_base_model_version` (#483).
- PT2: tags are not written as Python repr, a root-level `version` file is not
  the model's version, and a malformed `model.json` loses only itself (#426);
  the framework is `pytorch`, not `executorch`.
- PyTorch: a full save's type of model was `OrderedDict` (#483).
- Keras v3: `compile_config` is read and `config.json` parsed as for v1 and v2;
  a lone surrogate no longer fails the read, and a `date_saved` that is no text
  is not a property (#464).
- GGUF: one string that is not UTF-8 loses only itself, and more hyperparameter
  suffixes are read (#427); a second dataset entry of one name is said (#509); a
  text file that starts with `GGUF` is no model (#613).
- fastText: `quantization` of a `.ftz` file is filled (#614); reading such a
  file has limits (#634, #974).
- ONNX: the provenance of `framework` cited a value the SBOM never showed (#509).
- All readers: a blank text field is absent (#427); a placeholder licence with
  nothing to point at is no licence text (#483); bidi controls in annotation keys
  are escaped (#609); corner cases of the JSON escape (#429).
- `canonical_json` takes a `numpy.timedelta64` (#429).
- `--content-type` no longer calls a Safetensors or GGUF file `text/plain`
  (#1005).
- A clone's build file list, its own code and its native-library model files are
  held to the clone's rules (#464); an Azure DevOps `path=` is decoded once
  (#597).
- A licence given as a name or a URL (`Apache License 2.0`) is read as its id
  (#437, #455, #461).
- The SBOM of a model file from a Git URL holds the commit and the URL (#826).
- An invalid path in a Git URL has a message code, `git-url-invalid` (#503).

## Licences and LicenseID

- A licence with no source is not concluded; a dependency's were declared only (#569), until the rules of
  0.26.0 (#864); each element holds the claim of its own licence, so a shared
  one no longer names the first source only (step 7.3b).
- A top match that holds only part of its licence concludes nothing (#437).
- A classifier is read as an id (#437), for the main package too (#276).
- An unknown id in a field for SPDX ids only is said; a Hub `gpl-3.0` reads the
  same with and without the licence database (#357), and the reading of any
  declared value no longer depends on it (#437), in an isolated build too.
- A LicenseID database that breaks after the matcher is cached is said (#287).
- A very long id ending in `+` is no broken database (LicenseID 0.4.3, #292).
- `license = {text = "MIT License"}` beside an Apache file keeps `MIT` declared
  (#276).
- LicenseID 0.10.1 (#651): one reading of each text, the List names of 14
  deprecated ids, a lone CR in a value, an Apache 2.0 file of a dependency that
  states no licence, and a licence file that holds only an
  `SPDX-License-Identifier:` line (open for `license = {file = ...}`:
  [known bugs](../design/known-bugs/licences-and-licenseid.md)).
- Two spellings of one deprecated id give one expression (#440).
- A dependency's copyright notices come from the exact `License-File` paths
  (#572).
- A `license = {file = ...}` that is a Git LFS pointer is not the licence text
  (#422).
- The licence families have message codes (#498).
- With `--enrich`, a card's licence that differs from the model file's is declared
  beside it, with a warning and a conflict record (#958).

## ID registry and identity

- Registry v3 (#305): one AI model has one id on every surface; a registry inside
  the scanned tree settles; a project under a `build/` directory is indexed;
  model files of one stem are apart; the letter case of a path is compared as the
  disk does; the harvest count is never negative.
- A package key holds the version (#407). `none` and `n/a` stay versions (kept).
- A Hub model is named and keyed by its whole id (#598), in any letter case
  (#632).
- An sdist's placeholder name is none (#612).
- One person is one `Agent` (#353).
- `loom enrich --project-dir` of the second of two models of one stem named the
  first (#915).
- Two local models of one name and version have two document ids: the file's
  SHA-256 is in the seed (0.26.0).
- A fragment drafted on a `loom project` SBOM and a wheel build of a project with a
  lock file: the ids stay (kept), and the error names the cause and the way out
  (#914).
- A registry file name near the length limit is saved (#591).
- A Git LFS pointer's entry no longer flips between routes (#378).
- `loom id generate -e %40scope/pkg@1.0` stores the entry by its name, and says so
  (#429).
- An error on the `PATH` of `loom id generate` has a code (#485).

## Messages, catalogue and provenance

- Every `ERROR:`, `WARNING:` and `INFO:` line has a code or is a summary: the
  unreadable files, model cards, Croissant files and JSON caps (#444), imports that
  are found but fail (#446), file discovery (#501), programming errors (#524), the
  rest (ratchet 0, #534), and `--allow-build`'s line on the code it runs (#506).
- The usage-scan hint names the flag, the parameter or the key of the surface that
  runs (#556).
- setuptools' own lines on stderr are tagged (#356), and a failed discovery is not
  followed by a second, wrong warning (#365).
- The check of a URL for a credential was widened (#555).
- A second provenance comment block is found after a merge (#386).
- A name in a `Source:` string is escaped (#389).
- A project file whose name is not UTF-8 (#402), or that cannot be read (#408), has
  a line.
- The test of the export sites kills its mutant (#552).

## Remote sources, Git LFS and datasets

- `--max-download-bytes` (also `max-download-bytes` in a `--config` file) caps what
  a Git URL fetches, 512 MiB by default (#468).
- A Hub `404` is told from a failure (#950); a reserved Hub name is no model id
  (#636); a name of one character is one (#365).
- A Git URL that names no repository is refused (#571); messages name the checkout
  `<checkout>` (#375); a project path that is not there has a code,
  `input-not-found` (#482).
- A clone runs no metadata hook, an installed plugin's included, and follows the
  rules for a repository that is not trusted (#464).
- Git LFS pointers outside AI models are listed by their `oid`, with one warning
  (#378). The path in that line is not quoted (kept).
- A `license = {file = ...}` that is a pointer has a warning in `loom project` too
  (#910).
- `dataset_datasetSize` holds bytes, not a record count (#382).
- The two size ceilings have flags, and `loom id generate -e` heeds the project's
  dataset ceiling (#381).
- The pages say 10 MiB, and which blobs the filter of a clone leaves out.

## Extraction, fragments and merge

- A fragment's value replaces one that Pitloom generated (#349); a respelt copy
  of it does not warn (#352), and its "generated" claim goes too (#596).
- A merge: an `SpdxDocument` with `profileConformance`, one licence element for
  each licence (#284); a differing dictionary entry is said (#357); annotations of one
  `spdxId` merge in one order (#834, #835); a renamed element is still found, and
  an agent that is none fails the merge (#876); a hash conflict names the smallest
  digest (#513).
- `loom env` reads another environment's own metadata (#951).
- A dependency given by URL is not looked up on PyPI by name (#405); the PyPI
  prefetch uses the versions already resolved (#418).
- A very long version number no longer ends the run (#354). A lone `%` in
  `setup.cfg` is an error that names the key and how to write it (#355).
- Usage scan: `raise ... from load(P)` is an edge (#600); a coding cookie and a
  `bytes` path are read (#602); long scripts and setup files are read within
  limits (#974). A host thread may get the scan's smallest
  stack (kept).

## CLI, Action, hook and wheel

- One default SBOM file name on every surface (#334); the order of the choices in
  `--help` is fixed; `-v` tells "no copy" from "to stdout" (#429); the library pages
  say what `output_path="-"` does (#616).
- `loom.run` sets up logging (#305).
- `embed-wheel --sbom` refuses what is no SPDX 3 JSON under a `.spdx3.json` name
  (#374), stores CycloneDX and SPDX 2 under their own extensions and warns of a
  file hash that is not the wheel's (#913).
- `verify-wheel` and `validate-wheel` fail a broken SBOM (#913).

## Process, tooling and release checks

- Flaky tests: the member order (#279), a wall-clock bound on macOS (#421).
- A test file holds no literal combining accent (#657).
- Workflow permissions are set for each job, and the maintenance scripts' fetches
  were tightened (#608).
- `document.py` is under the size limit and `main` has no pylint finding (#418).
- A push to `main` after a green PR does not repeat the Linux runs (#415, #428).
- **Release checks of 0.22.0, re-run 2026-11-02**: 610 manual CLI checks, 551 pass,
  none fail, 22 known, 37 skipped; 42 merged PRs against the CHANGELOG; the four
  coverage snapshots equal; `scripts/` lint clean (#416).
