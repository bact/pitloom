---
Created: 2026-12-16
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 3: formats with no reader, model directories

See also: [README.md](README.md) (the decision log this page is part of:
the owner's rulings and slice 2), [mapping.md](mapping.md) (rows c4, d1,
d6 and d9 are the ones this slice writes),
[../../design/sbom-format-gaps-ai-models.md](../../design/sbom-format-gaps-ai-models.md)
(FG-32, FG-33), and the user pages
`docs/ai-model-formats-unread.md` and
`docs/metadata-provenance-model-claims.md`.

Slice 3 brings three things of the old stack to `main`'s claim model:

1. five single-file formats recognised with no reader (TensorFlow Lite,
   Core ML `.mlmodel`, Flax `flax_model.msgpack`, `rust_model.ot`,
   OpenVINO IR), each a model element with a format and no content fact;
2. four directory formats (Core ML `.mlpackage` and `.mlmodelc`,
   TensorFlow SavedModel, an Orbax checkpoint step), each one model that
   `contains` its member files;
3. the format roles (old pull request 619 with its review fix, the
   named-file rule): one named set and one predicate per rule, and the
   grouping of the files of one Hugging Face folder under one primary.

## What a document says now

| Case | What is written |
| --- | --- |
| a file of a recognised format with no reader | an `ai_AIPackage` named by the file's stem, its hashes; **no claim** for the format; a source outcome `Source: <file> \| Kind: artifact-content \| Outcome: failed \| Reason: no-reader`; one `INFO: ... [reader-missing]` |
| a model directory | the same, `Source` the directory, kind `artifact-content`; no digest of its own; each member a `software_File` (`File-member-N`) under one `contains` relationship (`Relationship-member-N`) |
| unread files beside a read model in a folder whose `config.json` states a model | listed as files of the primary's package (`contains`), each with a comment "Another serialisation of the model, format X, not read"; on the primary one claim, field `other_serialisation`; one `INFO: ... [serialization-ambiguous]` |
| the same folder with no read file | the first unread file by name is the primary (outcome `failed` / `no-reader`); the others are listed under it |
| the same files with no `config.json` | each is its own model |

## Mapping choices

Each choice with the alternative not taken. "Provisional" means the
owner has not ruled; all are listed again under
[Awaiting the owner](#awaiting-the-owner).

- **The pairing lives in one place.**
  `pitloom.extract._format_only.NO_READER = (OUTCOME_FAILED,
  REASON_NO_READER)`; `no_reader_outcome()` and `no_reader()` are the
  only writers. The writer-level test
  `test_the_no_reader_pair_is_failed_never_refused_or_tool_missing`
  (`tests/extract/ai_model/test_unread_formats.py`) pins it, as the owner
  asked; the vocabulary check still lets `refused` through (README,
  "Open for the owner"). *Not taken*: a rule in `core/claim` holding
  `no-reader` to `failed`: `main`'s check gives `refused` and `failed`
  one list, and slice 2 added no restriction.
- **No claim for recognition** (mapping c3, the owner's ruling). The
  old `format:` entry (`Method: magic_bytes`, `marker_file`,
  `file_name_and_leading_bytes`, with `Evidence: declared` for a name)
  is gone, and so is its text in a member file's comment ("recognised by
  ... (measured)"). `Serialisation.evidence`, `.basis` and `.grouped_by`
  of the old stack are not carried.
- **No `not-measured` rows.** The old stub wrote `parameter_count`,
  `quantization` and `raw_metadata` as `Evidence: not_measured |
  Reason: reader-missing`. A fact that cannot be computed gets no
  claim; the source outcome says why once.
- **A model directory is the outcome's source** (mapping d6;
  accepted by the owner, 2026-12-16): `Source` its name, `Kind: artifact-content`. *Not
  taken*: the marker file as the source (it names one member, and the
  outcome is about the whole artefact).
- **A member file of a directory model is `artifact-content`** (mapping
  d1; accepted by the owner, 2026-12-16). **No writer in this slice**: the only facts the old
  stack read from a member were those of `.mlmodelc/metadata.json`
  (`compiled_metadata_facts`: the writing tool and its version), and
  they are content facts of the Core ML reader, slice 10. The rule is
  recorded here and in `docs/metadata-provenance-model-claims.md`; the
  first writer has to follow it.
- **The grouping claim** (provisional). The primary of a grouped folder
  gets one claim: field key `other_serialisation` (singular, as every
  key), `Asserter: sbom-tool`, `Method: synthesized`, `Technique:
  same-folder-grouping`, `Basis: inferred`. Its source is **the
  primary's own file, kind `artifact-name`**: the same source shape as
  the `name` entry of the file-name stem, since the judgement rests on
  the names and places of files. A claim needs a source
  (`record_claim` refuses one without). *Not taken*: the folder's
  `config.json` as the source (kind by place: `companion-file`,
  `package-file` or `repository`); it is the evidence of "one model",
  yet it says nothing of the other files, and its kind rule belongs to
  slice 4. *Also to rule*: mapping.md gave `same-folder-grouping` to
  the variants of slice 7 ("these files are one model"); this slice
  uses it for the same judgement, said by `contains` instead of
  `hasVariant`.
- **"Files of the model" has no claim** (mapping d9): the listing of a
  directory is no judgement. The format gap is in the ledger: FG-32 (no
  relationship marks a file as another serialisation) and FG-33 (no
  element says a directory is the model).
- **The message code stays `reader-missing`**, `INFO`, effect `none`,
  while the reason is `no-reader`. `CATALOGUE_TO_REASON` maps one to
  the other. *Not taken*: renaming the code (a catalogue code is an
  interface of the skills; the rule of the catalogue is reuse first),
  and effect `thinner` (the catalogue's test holds an `INFO`-only code
  to `none`/`none`; so the code is not in the skills' model-stub table,
  which requires `thinner`, and `model-stub-diagnosis.md` explains
  `no-reader` in prose instead).
- **Every recognised format has a registry row with a reader**
  (`_reader_registry.REGISTRY`, `_no_reader(fmt)`): the registry's test
  holds each row's reader callable, and one path then serves a named
  file, a scan and a wheel. *Not taken*: `reader=None` rows.
- **Two batches** (`assemble/spdx3/_ai_batches.ModelBatches`): models
  of formats with no reader are built after every other element, so a
  project that gains one moves no existing id. Same as the old stack.
- **Enrichment**: `model_folder()` gives the folder the enrichers read;
  a clone's root gives none and no enricher runs; `loom enrich` reads
  without grouping and without listing (`group=False`): no member file
  is recorded, so none is walked or hashed.

## Names

No alias, no shim. Old name, then the name here:

| Old | Here |
| --- | --- |
| `extract/ai_model/sidecar_only.py` | `unread_formats.py` (`RECOGNISED_FORMATS`) |
| `extract/_sidecar_only_entry.py` | `_unread_entry.py` (`unread_entry`) |
| `core/model_companion.py` (`ModelCompanion`, `companions`) | `core/model_member.py` (`MemberFile`, `AiModelMetadata.member_files`) |
| `assemble/spdx3/_ai_contained_files.py` | `_ai_member_files.py` (`add_member_files`, `member_comment`) |
| ids `File-companion-N`, `Relationship-companion-N` | `File-member-N`, `Relationship-member-N` |
| `is_sidecar_only`, `add_sidecar_only` | `is_unread`, `add_unread` |

"Companion" is taken by the source kind `companion-file` (a file beside
a model that states facts of it); a file the model consists of is a
member. `messages/model-ambiguous` moved from the topic `targets` to
`models` (the generated `message-codes-targets.md` crossed 30,000
bytes), and the new codes are in a new topic, `model-formats`.

## What differs from the old branches

A user of the old stack tip sees, on the same inputs:

1. **Provenance in claim form**: `Metadata provenance/2` and `Source
   outcome/1` in place of the old strings; one more `Annotation` per
   document (the run record of `main`).
2. **No `format:` provenance entry and no `not_measured` rows** on a
   model of a format with no reader (above).
3. **Reason word**: `no-reader` in the document where the old strings
   said `reader-missing`; the stderr code is unchanged.
4. **The `reader-missing` line is shorter**: "listed by its file and
   hashes only" (old: "... and the files beside it only"), since no
   file beside the model is read in this slice.
5. **Member file comments** lose "recognised by ... (measured |
   declared by its name)".
6. **Element ids** of member files: `member` in place of `companion`.
7. **No fact from `config.json`** beside a model (`ai_typeOfModel`,
   `model_family`): slice 4. The grouping still reads `config.json` to
   decide that the folder is one model.
8. **No "Model file written by" comment** on a `.mlmodelc`: slice 10.
9. **A new claim**, `other_serialisation`, on the primary of a grouped
   folder; the old stack said the same in an entry without a method.
10. **A source inside a wheel or a clone** is named by its path in it,
    with `Container:` the wheel's file name or the clone's URL, as
    `main` names every such source (old: the bare file name).

Unchanged, and checked by the sweep: which files are models, the
element and relationship sets, names, hashes, purls, exit codes and the
codes of every stderr line (but `field-not-recordable`, which came from
the `config.json` facts of point 7).

## The parity sweep

24 runs through the old stack tip and this tree
(`loom model`, `generate`, `project`, `wheel`, `enrich`): the five
files and four directories alone, an OpenVINO `.bin` named alone, two
runs at `detail = "full"`, a Hugging Face folder with one read and four
unread files (named as a folder, by its read file, by an unread file),
a folder of unread files only, the files without `config.json`, a
project and a wheel holding all of them. Compared per run: exit code,
stderr codes, element counts by type, each AI package's facts, file
elements, relationships with both ends by name, comments.

- 3 runs equal on every point (the two `enrich` runs, and the refusal of
  the `.bin`: `model-wrong-format`, exit 1, on both).
- 21 runs differ, each only in the points 1 to 10 above: every one in
  the provenance comment and the one added annotation; five (the
  grouped folders and the project) also by the `config.json` facts and
  their `field-not-recordable` line; the `.mlmodelc` runs by the
  "written by" comment.
- No run differs in files, relationships, names, hashes or exit code.

Run again after the review's changes (below): the same three runs equal
and the same 21 differing, in the same points; against the first run of
this tree every document is byte-identical, and only the two `enrich`
runs' `reader-missing` line reads differently (its code is the same).

The script, inputs and output are kept outside the repository, in a
scratch folder (`replay/s3/sweep/`: `mk_inputs.py`, `sweep.sh`,
`compare.py`, `sweep-diff.txt`).

## Changes after the review

A review of the five commits (its report and repro scripts are kept in the
scratch folder, `replay/s3/review/`) found the points below. Each is an
intended change of behaviour against the first state of this slice; a
user of the old stack sees them too.

1. **A clone root is never named by its temporary directory.** The name
   is the repository's, from the URL's last path segment less `.git`;
   `.`, `..`, `.git` and an empty segment name none (so do `...git` and
   `.git.git`), and the root is then `model-directory`
   (`ROOT_DIRECTORY_NAME`, the name a file system's root has). The name
   is also what a bundle's suffix is asked of, so the root of
   `.../x.mlpackage.git` is recognised. Before: `pitloom-git-<random>` in
   the package name, the member file names and the outcome's `Source`,
   different on each run. *Not taken*: the URL's host as the fallback (two
   repositories of one host would share a name that looks like a claim).
2. **A project lists a model directory as its wheel does.** The marker is
   the file the build's list places at `DIR/<marker>`, read where that
   file is on disk, not the marker of one shared source directory
   (`scanner_project._listed_marker`). A directory a `force-include`
   assembles from several source directories is then the model, named
   by its distribution path (it has no one place on disk), and the unread
   model file in it is a file of it. A directory whose marker the build
   leaves out is no model, as in the wheel. *A path listed twice under a
   model directory* (a `force-include` onto a file the package holds):
   Hatchling refuses to build such a list, so there is no wheel to agree
   with; the last listed is taken, the one the document's file element
   of that path is, said in one `WARNING:` with the existing code
   `file-discovery-conflict` (its line unchanged, its summary extended).
3. **One listing for a model directory on every route.** Beside a read
   model whose folder's `config.json` groups them, a directory is walked
   as on its own (`_model_directory.listed_files`): the files read up to
   a cap are listed, a file that could not be read is listed with why,
   and the walk's own `WARNING:` (`over-cap`, `file-unreadable`,
   `dir-unlistable`) is said. Before: none of its files was listed and one
   `INFO: ... [serialization-ambiguous]` said why. The quiet walk
   (`walk_quietly`, `DirectoryCandidate.quiet_files`) and the line
   `SERIALISATION_NOT_LISTED_LINE` are gone. This reverses the earlier
   reading "a directory under a read model adds no `WARNING:`".
4. **`loom enrich` lists nothing of the model.** On a model directory no
   file is walked or hashed; on an OpenVINO IR its `.bin` is not hashed.
   `reader-missing` has two more lines for that route: `...; no fact
   taken from its content` and `..., a directory; no fact taken from its
   content, the files in it not read`.
5. **`config.json` as evidence.** Read up to 4 MiB (before: 16 MiB). The
   largest found on the Hugging Face Hub are 1,666,324 to 1,666,570 bytes
   (`facebook/convnext-large-224-22k`,
   `microsoft/beit-base-patch16-224-pt22k-ft22k`,
   `microsoft/swin-large-patch4-window12-384-in22k`: 21,841 labels in
   `id2label` and in `label2id`), so the reviewer's 1 MiB would have
   lost real ones; others measured hold 665 to 82,540 bytes. A file
   that opens more than 100,000 arrays and objects (counted as bytes,
   before any parse) is no evidence either: 4 MiB of `[[]],` peaked at
   126 MiB in `json.loads`, and the count bounds that. `"model_type":
   ""` and `"architectures": []` (or a list with no non-empty string)
   are placeholders, not evidence.
6. **One name rule for a scan and a folder target.** A project or wheel
   scan and the ID registry's walk look at a file by
   `scan_candidates.is_scan_candidate`, the rule of
   `plausible_model_names`: an `.xml` only beside its same-stem `.bin`
   in the producer's list. Before, a scan sniffed every `.xml`, so
   TensorFlow Lite bytes named `x.xml` with no `x.bin` were a model for
   `loom project` and none for `loom model FOLDER`. Now none on both;
   `loom model FOLDER/x.xml` still reads it by its content.
   `is_scan_candidate_name` is gone.
7. **A wheel reads of a marker its own limit.** `saved_model.pb` is read
   to 4 KiB, as on disk (before: 256 KiB + 1, charged to the wheel's
   marker budget). No document effect.
8. **A file listed beside a model is measured where the list places it**
   (`BesideFiles.located`): under a `force-include` the weights of an
   OpenVINO IR can lie in another directory than its `.xml`. Before, the
   file beside the `.xml` on disk was read when the list held no digest
   (a Git LFS pointer). No document effect was found: a project reuses
   the list's own file element.

Three tests the review's mutants passed through were repaired. The
outermost rule is now tested on a project and a wheel (an `.mlmodelc`
inside an `.mlpackage`); the link rule with the link's target inside the
clone; the clone root's parent by a unit test of `parent_folder()`. For
the last, the end-to-end test now puts its decoy model, `config.json` and
model card beside the clone, yet the mutant still writes the same bytes
there: every read out of the clone is refused further down
(`open_regular`), so only the unit test tells it apart.

The parity sweep was run again after these changes (above).

## Mutants tried by hand

Nine, each in a scratch copy of the tree, each killed by a test: the
pair written as `refused`; the grouping claim not recorded; its source
kind `artifact-content`; `loom model` minting no member file; a project
minting a member file it does not hold (no test caught this at first:
`test_a_project_lists_no_member_file_it_does_not_hold` was added);
the file a user named asked its name as well; models with no reader
built in the first batch; `tflite` taken out of one role set; the
outcome's source kind `artifact-name`.

## Left for later slices

- Slice 4: facts from files beside a model (`config.json`, tokenizer,
  sidecars), their kind by place, and the member-file claim's first
  need of `companion-file`.
- Slice 7: `hasVariant` and the variant sets; this slice lists the
  other serialisations under `contains` only.
- Slice 9: the TF Lite reader. `tflite` then leaves each set of
  `format_roles` whose rule changes for it
  (`tests/extract/ai_model/test_format_roles.py` demands each
  decision) and may need a row in `WHEEL_GATED_FORMATS`.
- Slice 10: the Core ML reader, with the `.mlmodelc/metadata.json`
  facts as `artifact-content` of the directory.
- A `partial` outcome when a directory's listing stops at a cap (below).

## Awaiting the owner

- **The grouping claim's source and kind** (`artifact-name`, the
  primary's file), its field key `other_serialisation`, and the use of
  `same-folder-grouping` before slice 7.
- **`no-reader` and `same-folder-grouping` are still in `PROVISIONAL`**
  though both now have a writer. Not lifted here, by instruction: one
  line each in `core/claim` to lift, and the rows then return to the
  user tables (`docs/metadata-provenance-model-claims.md` lists only
  provisional words without a writer; the `no-reader` row is in
  `docs/metadata-provenance-reasons.md`).
- **A listing that stops at a cap** (members of a directory on its own
  or under a read model, files beside a model) says a `WARNING:` and the
  outcome stays `failed` / `no-reader` (under a read model: that model's
  own outcome). Whether the members left out make it `partial` with a
  second reason is open; the evidence-level rule would say the count is
  a lower bound.
- **A `config.json` over 4 MiB, or of more than 100,000 arrays and
  objects,** is no evidence that a folder holds one model, and nothing
  says so: the grouping reads it quietly, as the old stack did (at
  16 MiB), where the old stack's sidecar reading said the over-cap
  `WARNING:`. That reading is slice 4; until then both caps are listed
  as exceptions in `tests/test_cap_warnings.py`.
- **A container inside a model directory puts files under two
  packages.** An `.mlpackage` holding a SavedModel's files, a read
  model file and a model `config.json`: the container's files are
  contained by the directory's package ("Files of the model directory")
  and by the read model's ("Other serialisations of the model"), and the
  shared file element's comment says "Another serialisation of the
  model", which is false for the directory's package. Options: no
  grouping inside a model directory (its files are its own only); or
  keep both and word the comment per relationship, not per file.
- **A link to a file is hashed wherever it leads; a project's list
  follows a link to a directory.** `m.mlpackage/outlink ->
  /etc/hostname` puts that file's SHA-256 and SHA-512 in the SBOM
  (documented, as the old stack; never in a clone), so a hostile
  directory can confirm the content of any file the user can read. And
  `loom model DIR` does not follow a link to a directory where the
  project's file list (`main`'s) does: a project listed 1,285 files of
  `/etc` as files of a model. Options: hash a link's file only when it
  resolves inside the model directory or a known cache layout; make the
  project's member list drop what lies under a linked directory; or
  leave both and say so on the user page.
- **`loom model DIR --id-registry` mints `File-member-N`** for files the
  registry already holds an id for; a project with the same registry
  reuses the registry's ids. The package id is the registry's on both
  routes. Options: look a member file up in the registry by its key
  before minting; or keep the member series apart on purpose and say so.
- **A member file that could not be hashed** keeps a free-text comment
  "not measured: ..." on its `software_File`, as the old stack wrote
  it. A file element has no claim entry today; whether it gets a
  `not-measured` claim is the same question as OP6 in the README.
- **`reader-missing` (code) against `no-reader` (reason)**: two words
  for one cause, kept apart on purpose (above). One could be renamed
  before 0.26.0.
- **The skill description** of `sbom-generate` lost some trigger words
  to stay within 1,024 characters after the new formats were added.
- **The CHANGELOG entries** carry the placeholder `[#000]` (three
  bullets under `### Added` in `[Unreleased]`, and the link definition
  `[#000]:` above `[#683]:`), to replace with the pull request number.
