---
Created: 2026-11-29
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Sidecar-only tier and the package model for a model folder

See also: [model-provenance-kit.md](model-provenance-kit.md) (the issue #79
design this was section 4.9 of; work package 10),
[jax-orbax-support.md](jax-orbax-support.md) (directory-shaped targets),
[model-sidecar-only-tier-measurements.md](model-sidecar-only-tier-measurements.md)
(sections 3 and 4: the probe and the recognition rules measured),
[model-sidecar-only-tier-format-roles.md](model-sidecar-only-tier-format-roles.md)
(section 6: one predicate per ruling).

Status: steps 1 to 4 built 2026-11-29 (section 5), revised the same day
after review (sections 1a and 1b). TensorFlow Lite and Core ML `.mlmodel` have
a reader since 2026-11-30 and are no longer unread: where this document says
otherwise it records 2026-11-29 (see
[model-sidecar-only-tier-format-roles.md](model-sidecar-only-tier-format-roles.md)).

## 1. Package model (ruling, user, 2026-11-29)

In SPDX a package is a unit of distribution that may hold many files. A
model folder often holds one model serialised several ways. Ruling:

- **The distribution is the package.** A model folder (one `config.json`,
  one card) is one model; a lone model file is one package, as today.
- **A serialisation Pitloom cannot read** that sits beside one it can read
  (same directory, same `config.json`) is a `software_File` the read
  model's package `contains`: digest and size measured, its format named,
  nothing else claimed. It is not a second model.
- **A second serialisation Pitloom can read** stays its own package, as
  today, and gains a `hasVariant` edge from the folder's primary package
  only where the two were read to state differing facts (data type,
  quantisation, parameter count); where every read fact agrees it is
  recorded internally as the same model and the edge's comment says
  `same-model-serialisation`. This part changes existing output for a
  multi-format folder, so it ships after the unread formats, behind its
  own before/after sweep.
- **The primary** of a folder is chosen by a fixed format order, then by
  path, never by scan order: safetensors, GGUF, ONNX, PyTorch, then the
  rest by format name.
- **An unread format with no read sibling** (a lone `rust_model.ot`, a folder
  with only `flax_model.msgpack`) is its own package: the sidecar-only
  entry of section 2 (built, section 5 step 1).
- **Record precisely**: the grouping fact (which files are serialisations
  of one model, and why: same directory and config) is kept internally
  whatever the format can say.

## 1a. Rulings 2026-11-29 after review (user)

The guiding rule: **the tier never takes away or changes what was read
before it.** Any input for which the release before the tier produced a model
entry still produces that entry (same reader, same facts); the tier only adds
entries or files, and says what it did.

- **Ruling 2 (a marker in an ordinary directory).** A model file of a format
  Pitloom reads is always a candidate and is read exactly as before, wherever
  it lies (inside a model directory too). A container format recognised by a
  marker file in a directory of any name (a SavedModel's `saved_model.pb`,
  an Orbax step's `_CHECKPOINT_METADATA`) is a model directory only when no
  read-format model file lies directly in that directory and the directory
  is no Python package or project (`__init__.py`, or a file of
  `pitloom.core.project_markers.PROJECT_MARKERS`). Otherwise the marker and
  its own files (`directory_formats.container_part`: a SavedModel's
  `saved_model.pb`/`.pbtxt`, `fingerprint.pb`, `keras_metadata.pb`,
  `variables/`, `assets/`, `assets.extra/`; an Orbax step's
  `_CHECKPOINT_METADATA`, `_METADATA`, `manifest.ocdbt`,
  `commit_success.txt`, `d/`, `ocdbt.process_<n>/` and each item directory,
  one holding a `_METADATA`) are "another serialisation, not read" files of
  the read model when the evidence of ruling 5 holds, else left exactly as
  before, with one `serialization-ambiguous/marker` `INFO:` naming the
  directory and why. A bundle by suffix (`*.mlpackage`, `*.mlmodelc`) stays a model
  directory; a read-format file in it is still read as its own model, as
  before (a project scan listed an `.onnx` there; `loom model x.mlpackage/`
  read an `.onnx` directly in it). `__init__.py` and other project files are
  never files of a model.
- **Ruling 5 (what groups).** The evidence that files are serialisations of
  one model is a `config.json` in their directory that is a Hugging Face
  model config: a JSON object holding a string `model_type` or a list
  `architectures`, read through a bounded, quiet read
  (`hf_config.is_model_config`; one that does not parse is no evidence).
  Two files of the same format are never serialisations of each other: each
  stays its own model (an app's `detector.tflite` and `classifier.tflite`).
- **Ruling 11 (a folder target).** Exactly one read-format model file in a
  folder target is the target, as before; the unread candidates (files,
  model directories in it, the folder itself when it holds a marker) that
  are not grouped with it are named in one `target-ambiguous` `INFO:` as
  recognised but not part of this model and not listed. Two or more
  read-format files: exactly the behaviour before the tier (ambiguous, the
  unread ones not counted). Only unread candidates: as steps 2-3 built.

Open, not blocking the first step: a model folder nested in a wheel (the
wheel's package contains the model's package, as a model file is contained
today); which serialisation's facts describe the distribution when two
read ones disagree (the primary's, with the other on its variant package).

## 1b. Rulings 2026-11-29 after the Gate B review (user)

The governing rule of 1a, made exact: for an input the release before the
tier handled, every element it produced keeps its id and content, and no
`WARNING:`/`ERROR:` is added; the tier only adds.

- **Ids.** A companion file's `contains` and the file elements minted for it
  have their own series (`Relationship-companion-N`, `File-companion-N`:
  `_ai_contained_files.COMPANION_SERIES`), as `hasVariant` has; the models
  recognised, not read are built after every other element of the document
  (`_ai_batches.ModelBatches`, after the acquisition record, the precedent),
  so a new `AIPackage-model-N` never takes a read model's number. Each batch
  has its own lineage: a base model a model of the other batch states is
  not linked to that model's package (not done).
- **No new warning beside a read model.** A model directory or container
  listed as another serialisation of a read model is listed quietly
  (`_model_directory_walk.walk_quietly`); a cap reached or a file that could
  not be read lists none of its files, said in one `serialization-ambiguous`
  `INFO:` with why; an unread file grouped there is hashed quietly (its
  record says why it has no digest).
- **F1 (names).** Step 4: a variant's name must be evidence too.
- **F2.** A container's files are walked once.
- **F4 (enrich).** `loom enrich FILE` groups nothing and says nothing
  (`read_model_file(..., group=False)`): its fragment lists no file.
- **F5.** A container beside only GGUF files has its own line; one whose
  primary gave no entry is said after the read (`say_containers_left`).
- **F6.** A directory named from inside it (`.`) is planned from its parent
  (`shown_from_parent`), so the file beside it is `../model.safetensors`.
- **F7.** A directory is never called a file: `model-ambiguous` and
  `model-wrong-format` have directory lines.
- **F8.** A read format's suffix decides as before the tier (`x.onnx` with
  `TFL3` at offset 4 is an ONNX model whose read fails); a force-included
  bundle is recognised by its distribution name; a root directory is named
  `model-directory` and has no folder beside it.
- **F9.** A wheel's `config.json` and marker reads have a budget of their
  own (`scanner_wheel._BesideBudget`, the size of the models' budget); once
  it is spent none is read, said once. They never take from the models'
  budget: a wheel whose models spend exactly theirs reads as before.

## 2. The tier

Ruling (user, 2026-11-28): use every source that can be reached. A model
whose weight format has no reader yet is still listed, with what the files
around it say.

The facts beside the weights (`config.json`, `generation_config.json`,
tokenizer files, the model card) do not depend on the weight format. So a
recognised but unread format gets a sidecar-only entry:

- **Recognise**: the format is named by a file-name or magic-byte rule
  only; no weight is parsed. First set: Flax (`flax_model.msgpack`),
  TensorFlow Lite (`.tflite`, `TFL3` at offset 4), Core ML (`.mlmodel`,
  an `.mlpackage` directory by its `Manifest.json`, a compiled
  `.mlmodelc` directory), `rust_model.ot`, OpenVINO IR
  (`openvino_model.xml` with its `.bin`), TensorFlow SavedModel (a
  directory with `saved_model.pb`), Orbax (per
  [jax-orbax-support.md](jax-orbax-support.md)). The probe below
  corrected this list.
  Already covered with no new code: MLX `.safetensors` and `tf_model.h5`
  (supported formats, sidecars now read).
- **Record**: the model file (or directory) with its measured digest and
  size; config, tokenizer, family, base models and dataset roles through
  the same sidecar and card path as a read format; the format name.
- **Say what was not read**: every field that needs the weights
  (parameter count, tensor types, the format's own metadata) is
  `not_measured` with reason "no reader for this format", once per model,
  through the existing unread-format message and evidence segment. Never
  silent, never a guessed value.
- **A lone file with no sidecars** is listed as today's unread stub: name,
  format, digest.
- **Directory-shaped models** (SavedModel, `.mlpackage`, Orbax) need the
  directory-target branch the JAX and TensorFlow design docs already call
  for; the tier defines what such a candidate records, that branch defines
  how it is discovered. They ship second.
- A later header reader for a format replaces `not_measured` facts with
  measured ones and changes nothing else (precedence is unchanged: the
  file's own statement, then sidecars, then the card).

## 3. Probe of real repositories (Hub file listings, 2026-11-28)

Moved to [model-sidecar-only-tier-measurements.md](model-sidecar-only-tier-measurements.md#3-probe-of-real-repositories-hub-file-listings-2026-11-28).

## 4. Recognition rules, measured (first bytes of real files, 2026-11-29)

Moved to [model-sidecar-only-tier-measurements.md](model-sidecar-only-tier-measurements.md#4-recognition-rules-measured-first-bytes-of-real-files-2026-11-29).

## 5. Steps

1. **Built (2026-11-29).** Single-file recognisers and the sidecar-only
   entry for a lone file or a folder with no read sibling: TensorFlow Lite,
   Flax, Core ML `.mlmodel`, `rust_model.ot`, OpenVINO IR. Decisions:
   - **Recogniser**: `recognise(prefix, name)` in
     `pitloom.extract.ai_model.sidecar_only`, a pure function of at most
     4 KiB (`SNIFF_BYTES` is now 4096: every candidate's header read is that
     long); the rules are section 4's
     ([measurements](model-sidecar-only-tier-measurements.md#4-recognition-rules-measured-first-bytes-of-real-files-2026-11-29)). A new `AiModelFormat` member has no
     extension, so a file that fails its second check is no model, as before,
     and `has_model_suffix` (a named file with a model suffix is refused, not
     passed over) is unchanged. A project or wheel scan also sniffs
     `.tflite`, `.mlmodel` and `.xml`, and the exact names
     `flax_model.msgpack` and `rust_model.ot` (`is_scan_candidate_name`); a
     folder target counts and sniffs only names that can still be a model
     (`plausible_model_names`: an `.xml` beside its `.bin`), its read-format
     names first (ruling 11); the Git URL project-mode hint keeps
     `is_model_candidate_name`.
   - **`rust_model.ot` today**: a ZIP named `rust_model.ot` was not a
     candidate (`.ot` is no suffix of a format), so a scan ignored it and
     `loom model` refused it (`model-wrong-format`, "not an AI model file of a
     supported format"); the PyTorch ZIP reader was never reached, because the
     reader is chosen by the `.pt`/`.pth` suffix or a pickle header, never by
     a ZIP alone. It is now recognised by exact name and the ZIP signature,
     declared by name, and not handed to the PyTorch reader.
   - **Evidence**: TFLite (magic) and OpenVINO (root element) are measured;
     Flax, Core ML and `rust_model.ot` are `Evidence: declared` in the
     `format` provenance entry (name and a few bytes, never the weights). The
     weights' facts (`parameter_count`, `quantization` for the tensor types,
     `raw_metadata` for the format's own metadata) are `Evidence: not_measured
     | Reason: reader-missing`; `reader-missing` is a new reason code and a new message
     (`INFO`, once per model, said by
     `pitloom.extract._sidecar_only_entry.complete_unread_entry`), as nothing
     failed and the model is read as far as a name and bytes allow.
   - **Sidecars and cap**: the entry gets `fill_from_sidecars` and the entry
     cap as a read format does (a file on disk only: not a wheel member).
     The card's base models and dataset roles come from enrichment, as for
     every format.
   - **OpenVINO pair**: the `.xml` is the model file (its content says what
     the format is; it is the entry's name, path and package hashes). The
     same-stem `.bin` is a `CompanionFile` (`AiModelMetadata.
     companion_files`, role `weights`) that the model package `contains`
     (comment `Weights file of the model`), through the shared
     `_ai_contained_files.add_contained_files` that the tokenizer files use:
     minted with its digests for `loom model`, reused from the distribution's
     files for a project or wheel. The pair check is the `ModelCandidate.
     sibling` callback (an exact listing, so every file system answers alike);
     a `.xml` with no `.bin` is no model. A project hashes the `.bin` twice
     (its own file element, and the entry's companion record).
   - **Not done here**: grouping under a read sibling (step 2); the
     `hasVariant` edge (step 4); directory-shaped formats (step 3).
2. **Built (2026-11-29).** Grouping in a folder with a read sibling (section
   1, second bullet). Decisions:
   - **Same model**: same directory in the distribution *and* on disk (a
     force-include that maps two source folders into one package folder is
     not one model), a `config.json` there that is a Hugging Face model
     config (ruling 5; `ModelCandidate.model_config`, `None` is no: a file
     on disk read beside it, a project's from its build's file list, a
     wheel's member), and formats met once there. Nothing else groups. The
     plan of a scan (`pitloom.extract._model_scan_plan.plan_scan`) is the one
     decision of every surface, the ID registry's walk included (one plan per
     walk); files grouped under a primary that gives no entry are read as
     their own models.
   - **Only unread files are grouped.** Read-format siblings keep their own
     packages and nothing between them changes (step 4). The one rule is
     `pitloom.extract._model_grouping.group_serialisations`; the primary is
     the minimum of `primary_rank` (`PRIMARY_ORDER`: safetensors, GGUF, ONNX,
     PyTorch; then every other format by its value), then distribution path,
     then the stable physical path.
   - **GGUF takes no unread file**: a GGUF file describes itself and skips
     the folder's sidecars (`SELF_DESCRIBING_FORMATS`), so the folder's
     `config.json` describes another checkpoint and is no evidence that a
     `flax_model.msgpack` beside it is the GGUF model. Such files group among
     themselves (or stay alone) as if no read file were there. GGUF stays
     second in the order, which step 4 uses.
   - **Unread only**: the same order applies (by format name: Flax,
     OpenVINO IR, `rust_model.ot`; Core ML `.mlmodel`, read since 2026-11-30, sorts first), then path; the primary
     keeps its step 1 entry and its one `reader-missing` line.
   - **Record**: each grouped file is a `CompanionFile` (role
     `serialisation`) on the primary, with a `Serialisation` (format value,
     evidence `measured_read` or `declared` from `recognition_of`, the
     recognition basis, `part_of` for an OpenVINO `.bin`, `grouped_by`), its
     digests and its size. The SPDX mapping is `contains` (comment `Other
     serialisations of the model, not read`) and the file's own `comment`;
     a reused project or wheel file element gets the comment if it has none.
     Ledger FG-24.
   - **Message**: a new code `serialization-ambiguous` (INFO, effect none,
     topic page "Model formats not read", which `reader-missing` moved to so
     the models page stays under 30,000 bytes): one line per model naming the
     count and formats, one line when a named file is not its directory's
     primary. No `reader-missing` for a grouped file.
   - **Surfaces**: a scan (`discover_ai_models`, so project, wheel, hook and
     library) plans first (`plan_scan`: a directory with two or more
     candidates and a `config.json` is sniffed quietly, the format then reused
     for the read, so nothing is sniffed twice); `read_model_file` lists the
     file's directory (`scan_candidate_names`, at most `MAX_SIBLINGS`,
     names that can be models only; over it no grouping, said in one
     `over-cap` unless the file is of a format Pitloom reads); `model_files_in` (the folder
     target and the Git URL model route) now looks at the scan's suffixes and
     drops grouped files; the ID registry walk gives a grouped file no
     `ai_AIPackage` entry (the scan's plan). A folder target with one read
     file is that file (ruling 11); a folder with a lone unread file is its
     model.
   - **Named unread file**: the user's target is the subject: its own
     package as in step 1, nothing attached, one `INFO:` naming the
     directory's primary. A named read file that is not the primary gets
     nothing and no line (read siblings are step 4).
   - **Hash once**: a project candidate reuses the file list's SHA-256 and
     SHA-512 (`ModelCandidate.measured`; not a Git LFS pointer's), so the
     OpenVINO `.bin` and the grouped files are no longer hashed twice; a
     file named on its own is hashed once here. Hashing goes through
     `open_regular`, so in a Git URL's clone a `.bin` link out of the clone
     is not read (`file-unreadable/outside-repository`).
   - **Not done**: a script's usage of a grouped file (`--scan-model-usage`)
     is not recorded as usage of the model; the Git URL project-mode hint
     (`_model_like_names`) still names read-format suffixes only.
3. **Built (2026-11-29).** Directory-shaped formats: `.mlpackage`,
   `.mlmodelc`, SavedModel, Orbax (section 4 of the [measurements file](model-sidecar-only-tier-measurements.md) has the layouts measured and
   the rules). Decisions:
   - **Recogniser**: `recognise_directory(name, read)` in
     `pitloom.extract.ai_model.directory_formats`, pure: a bundle suffix
     (`.mlpackage`, `.mlmodelc`) decides its one marker; any other directory
     is asked `saved_model.pb`, `saved_model.pbtxt`, then
     `_CHECKPOINT_METADATA`. A marker is spelt exactly, a regular file
     (`open_regular`), at most 256 KiB read whole (JSON) or 4 KiB of its
     opening; over the cap the directory is no model, one `over-cap` line
     (`model-directory-marker`, once per marker). Four `AiModelFormat`
     members (`coreml_package`, `coreml_compiled`, `tf_savedmodel`, `orbax`);
     each has a REGISTRY "reader" (`directory_entry` of the name), and
     `read_ai_model` still refuses a directory (it is the per-file dispatch).
   - **The one directory rule**: `pitloom.extract._model_directory`
     (`DirectoryCandidate`, `read_directory_candidate`,
     `directory_serialisation_files`), `_model_directory_disk`
     (`child_directories`, `local_directory_candidate`) and the walk
     (`_model_directory_walk.walk_directory`). Found from a path list
     (`directory_paths`, the paths under each gathered in one pass:
     `members_by_directory`; never the distribution root), confirmed by the
     marker, a container only per ruling 2, the outermost of nested ones
     only; a model file of a format Pitloom does not read under a confirmed
     directory is no candidate of its own on any surface (scan, folder
     target, ID registry walk); one it reads is read, as before. A directory
     on disk is resolved lexically where it is named (`.`, its name and its
     absolute path are one model) and named by its own name; a Git URL's
     clone root by its repository's name (`clone_mark.remote_clone_name`),
     with no sidecars or card read beside it (out of the clone).
   - **Entry**: name = the directory's stem (as a file's), no package
     `verifiedUsing` (no single file: FG-25); each regular file under it a
     `CompanionFile` (role `directory`, name = POSIX path from the
     directory's parent) that the package `contains` (comment `Files of the
     model directory`); `CompanionFile.unmeasured` says why a file has no
     digest (dangling link, link out of the directory, link to a directory,
     a link in a Git URL's clone, not a regular file, unreadable, a Git LFS
     pointer), written as the file's `comment`. Weight facts `not_measured`,
     `reader-missing` once per model with its directory line.
   - **Sidecars beside the directory** (its parent), through
     `fill_from_sidecars`, for every directory format. An export subfolder
     with none (`coreml/fill-mask/`) records none: nothing walks up. The
     container formats were seen at a repository's root with the card and
     `config.json` *inside* them (both SavedModels, both Orbax checkpoints);
     those are listed as files of the model, not read as its sidecars: a
     later decision, with the "weaker parent source" one.
   - **Caps**: a walk on disk (`loom model DIR`, the folder target, a Git
     URL) lists at most 10,000 files and 16 levels, each said once naming
     what was not listed; a link to a directory, or a Windows junction
     (`os.path.isjunction` from 3.12, else its real path compared with the
     root's), is never followed (no cycle), nor a version control directory
     at its root (`walk_rules.VCS_DIR_NAMES`); a link to a file is hashed
     wherever it leads, as the single-file and sidecar reads follow it (a
     Hugging Face cache's `snapshots/` into `blobs/`), and never in a Git
     URL's clone. A Git LFS pointer, there or as an OpenVINO `.bin`, is
     recorded with no digest and why, through one helper
     (`_model_directory_walk.measure_file`). A project lists the
     files its file list holds under the directory (the list's digests,
     placed on disk by stripping the path below it from each member's
     physical path; members placed apart, a force-include from two source
     folders, make no model); a wheel lists its members (no digest in the
     record: the wheel's own file elements carry RECORD's).
   - **Grouping**: a directory beside a read model file the folder's
     Hugging Face `config.json` describes (not GGUF), of a format met once
     there, is another serialisation of that file's model (`plan_scan(..., directories=)`: a folder with one file
     candidate and a directory is now sniffed quietly); its files are
     `CompanionFile`s role `serialisation`, `Serialisation.directory` naming
     the directory. Beside no read file it is its own model, never under an
     unread file or another directory: whisperkit's three `.mlmodelc` beside
     one `config.json` are a pipeline's parts, not serialisations.
   - **`loom model DIR` precedence**: a named file first (as before); a
     project config under auto (as before: a model directory holding a
     `pyproject.toml` is its project); then its read-format model files, as
     before (one is the target, ruling 11); then the folder itself when it
     is a model directory; else its one model among its unread files *and*
     subdirectories that are model directories. A probe beside a read-format
     target counts only names that can be models, warns of no cap (a
     read-format target is listed exactly as before) and is done once. A model
     directory named on its own beside a read model and a `config.json` is
     the model as named, with the step 2 `INFO:`.
   - **ID registry**: the walk registers `ai_AIPackage` at the directory's
     key (a member's key less its path below the directory), no hash; a
     project lookup's key (`join_key(prefix, physical)`) is the same.
   - **Not done**: a model file *named* inside a model directory (`loom
     model x.mlpackage/Data/com.apple.CoreML/model.mlmodel`, or a folder
     target inside one) is still read as its own model, as named, with no
     line saying it is a file of the directory's model; an Orbax item
     directory without `_CHECKPOINT_METADATA`; the sidecars inside a
     container directory; a digest of the directory as a whole (FG-25).
4. **Built (2026-11-29).** `hasVariant` between read serialisations.
   Decisions:
   - **Same model**: step 2's evidence only: one directory (distribution
     and disk), its `config.json` a Hugging Face model config. The one rule
     is `pitloom.extract._model_variants.variant_sets`, computed in
     `plan_scan` (`ScanPlan.variants`) from the members step 2 already
     sniffed: no new read.
   - **Formats**: only one that stores a network's weights or graph
     (`VARIANT_FORMATS`: safetensors, ONNX, PyTorch, PT2, HDF5, Keras). An
     array or a classical model beside the config (NumPy, fastText,
     CRFsuite) is not claimed to be the model the config describes; GGUF
     describes itself (`SELF_DESCRIBING_FORMATS`).
   - **Names (ruling, user, 2026-11-29, after review)**: a count of formats
     drew `model.safetensors` -> `optimizer.pt` (or `rng_state.pth`,
     `scheduler.pt`) beside an HF config. A read file is a variant only when
     its name is evidence too (`_model_variants.named_alike`): its stem is
     the primary's (`model.safetensors` + `model.onnx`), or both names are in
     `CONVENTIONAL_WEIGHT_NAMES` (`model.safetensors`, `tf_model.h5`,
     `model.onnx`, `model.h5`, `model.keras`, `model.pt`, `model.pth`;
     `pytorch_model.bin` left out: Pitloom does not read a `.bin` as
     PyTorch), spelt exactly. Anything else: no edge. The basis in the
     comment names it (`VARIANTS_GROUPED_BY`).
   - **Primary** is step 2's (`_model_grouping.member_order`); variants are
     the other read files of a format met once there. Two files of one
     format are never variants of each other nor of the primary; when the
     primary's own format is met twice (shards), or is no weight format,
     there is no set. A file whose read gave no entry is left out; no entry
     for the primary, no set.
   - **Record**: `AiModelMetadata.variant_set`
     (`pitloom.core.model_variant.VariantSet`), one shared record on every
     entry of the set, set by `record_variants` in `discover_ai_models`.
   - **Mapping**: `pitloom.assemble.spdx3._ai_variants`: one `hasVariant`
     per variant from the primary's package, own id series
     `Relationship-variant-N`, a comment saying it is inferred, not
     measured, with both formats and the basis. Only relationships are
     added: every package as before (FG-26).
   - **Surfaces**: project, wheel, Hatchling hook, library, `loom
     generate`. `loom model FOLDER` with several read files is refused as
     before; `loom model FILE` lists one model and draws none. No new
     message.
   - **Sweep**: 170 inputs, 0 violations; each output equals the "before"
     one less the added relationships (run before the format list was
     narrowed, which only removes edges). Re-run after the Gate B fixes
     (section 1b), by id (every element the release before the tier wrote
     has its id and content; a list may grow, a file element gain a
     `comment`), with the review's inputs added (a rich Hugging Face folder
     as project and wheel, SavedModel/Core ML beside a read model, 7,788
     SavedModel variables, GGUF beside a SavedModel, `loom enrich`, a
     force-include, `TFL3` under read suffixes): 336 inputs, 190 handled
     before the tier, 0 violations (no lost or changed element, no new
     `WARNING:`/`ERROR:`); 146 refused before the tier, 31 of them listed now.
   - **Not done**: the section 1 rule "only where read facts differ": every
     qualifying pair gets the edge; `loom model FILE` with read siblings.

## 6. One predicate per ruling (2026-11-30)

Each ruling above asks its own set in `pitloom.extract.ai_model.format_roles`,
not `SIDECAR_ONLY_FORMATS`; the sets, their rulings and call sites:
[model-sidecar-only-tier-format-roles.md](model-sidecar-only-tier-format-roles.md).
