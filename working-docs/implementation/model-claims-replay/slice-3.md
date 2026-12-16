---
Created: 2026-12-16
Last-Modified: 2026-12-16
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
  provisional): `Source` its name, `Kind: artifact-content`. *Not
  taken*: the marker file as the source (it names one member, and the
  outcome is about the whole artefact).
- **A member file of a directory model is `artifact-content`** (mapping
  d1; provisional). **No writer in this slice**: the only facts the old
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
  without grouping (`group=False`).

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

The script, inputs and output are kept outside the repository, in a
scratch folder (`replay/s3/sweep/`: `mk_inputs.py`, `sweep.sh`,
`compare.py`, `sweep-diff.txt`).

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

- **Provisional readings**, implemented as ruled for now: a model
  directory is the outcome's source; a member file of a directory model
  is `artifact-content` (no writer yet).
- **The grouping claim's source and kind** (`artifact-name`, the
  primary's file), its field key `other_serialisation`, and the use of
  `same-folder-grouping` before slice 7.
- **`no-reader` and `same-folder-grouping` are still in `PROVISIONAL`**
  though both now have a writer. Not lifted here, by instruction: one
  line each in `core/claim` to lift, and the rows then return to the
  user tables (`docs/metadata-provenance-model-claims.md` lists only
  provisional words without a writer; the `no-reader` row is in
  `docs/metadata-provenance-reasons.md`).
- **A listing that stops at a cap** (members of a directory, files
  beside a model) says a `WARNING:` and the outcome stays `failed` /
  `no-reader`. Whether the members left out make it `partial` with a
  second reason is open; the evidence-level rule would say the count is
  a lower bound.
- **A `config.json` over 16 MiB** is no evidence that a folder holds
  one model, and nothing says so: the grouping reads it quietly, as the
  old stack did, where the old stack's sidecar reading said the
  over-cap `WARNING:`. That reading is slice 4; until then the cap is
  listed as an exception in `tests/test_cap_warnings.py`.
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
