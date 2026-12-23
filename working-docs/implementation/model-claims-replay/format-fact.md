---
Created: 2026-12-18
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay: a model's format as a fact

See also: [README.md](README.md) (the decision log this page is part of;
its note that recording the format is "a change of its own, for every
format"), [mapping.md](mapping.md) (c3 and d5, which this page revisits),
[slice-10.md](slice-10.md) (the Core ML reader, whose shape this page
follows), [sbom-format-gaps-ai-models.md](../../design/sbom-format-gaps-ai-models.md)
(FG-39), [method.md](../../design/provenance-taxonomy/method.md) (the
technique rows) and the user pages `docs/ai-model-formats.md`,
`docs/ai-model-formats-fields.md`, `docs/ai-model-formats-unread.md` and
`docs/metadata-provenance-model-claims.md`.

Every AI model element Pitloom writes from a file or a directory now says
which format it is, and the format version where the reader has one, with
a claim of how Pitloom knows (a format a library call states itself has
the caller's claim: decision 14). Until now the format was only the
artifact-metadata annotation's `format`, and no element held the format
version; mapping d5 gave no claim for a recognition, since no element
held the value. This change makes the value an element's, so d5's reason
no longer applies and c3's question (which technique for a format told by
a name) needs an answer.

## What was built

- `core/model_format_recognition.py`: `FormatRecognition` (the format,
  the rule that decided: `signature`, `marker`, `suffix`, `file-name`, the
  generic container a name rule's bytes check saw, the marker file's
  name), a frozen value.
- `extract/ai_model/format_recognition.py`:
  `recognise_model_format(header, name, sibling=)`, the one function every
  route asks; the rules moved out of `reader.py` unchanged
  (`_match_magic`, the suffix admits, the unread-format rule), each now
  also saying how it decided. `reader.detect_ai_model_format*` are views
  of it; `reader.recognise_model_file(path)` reads the header (an
  unreadable or absent file falls back to its suffix, as before).
- `unread_formats.RECOGNISED_BY`: the recognition of each format with no
  reader (TensorFlow Lite's identifier and OpenVINO's `<net>` root are
  signatures; Flax and `rust_model.ot` are their exact names, with the
  container their bytes open).
- `directory_formats.recognise_directory` returns the recognition with its
  marker; `DirectoryCandidate.recognition` replaces `model_format` (kept
  as a property).
- `extract/_model_sniff.py` (moved out of `scanner.py`, which was over the
  size limit): `sniff_recognition`; the scan plan keeps each candidate's
  recognition (`ScanPlan.recognitions`, `recognition_of`).
- `AiModelFormatInfo.recognition`: set by the scanner for every read or
  format-only entry, by `read_ai_model` when it recognised the file itself,
  and by `read_directory_candidate`.
- `core/model_format_entry.py`: `format_claim(info)`, the one place the
  claim is made, from the recognition; `assemble/spdx3/_ai_package.py`
  `package_provenance` adds it (`setdefault`: a reader's own claim stands)
  on both assembly routes (`ai.py` for a project, wheel or hook;
  `_document_model.py` for `loom model` and the library).
- `assemble/spdx3/_ai_package_comment.py`: `format_lines`, two comment
  lines after the parameter-count note.
- Readers record where the format version is stated (`format_version`):
  GGUF, ONNX, NumPy `.npy`, CRFsuite, fastText, TensorFlow Lite, Core ML,
  PT2; HDF5 (Keras) records `model_format` and `format_version`; `.keras`
  records `format_version` as implied.
- `core/model_keys`: `MODEL_FORMAT_KEY`, `MODEL_FORMAT_VERSION_KEY`;
  vocabulary: `conventional-file-name` (provisional), `TECHNIQUE_FILE_EXTENSION`
  as a constant (also used by `_legacy_methods.py`).

## Mapping

| Fact | SBOM | Claim |
| - | - | - |
| format, told by the file's bytes (a magic, the Safetensors header, TFLite `TFL3` at 4, Core ML's leading bytes with `.mlmodel`, OpenVINO `<net>` with its `.bin`) | `comment`: `Model file format: <format>` | `model_format`: `artifact-content`, `sbom-tool`, `derived`, `format-signature`, `measured`, no `Location`; told under its suffix only (Core ML, OpenVINO, an unconfirmed GGUF or CRFsuite magic): `Note: admitted by its <suffix> suffix` |
| format of a directory, told by its marker | the same | the same, `Location` the marker (`Manifest.json`, `metadata.json`, `saved_model.pb`, `_CHECKPOINT_METADATA`) |
| format, told by the suffix alone (ONNX, `.h5` with no signature at 0) | the same | `artifact-name`, `sbom-tool`, `synthesized`, `file-extension`, `inferred` |
| the same, the bytes checked for a container (`.keras`, `.pt2`, `.npz`, `.pt`, `.pth`) | the same | as above, `Note: its bytes open a ZIP archive` (or `a pickle`) |
| format, told by the exact name (`flax_model.msgpack`, `rust_model.ot`) | the same | as above, `conventional-file-name`, `Note: its bytes open a MessagePack map` (or `a ZIP archive`) |
| Keras HDF5: `keras_version` on the root | `Model file format: keras` | the reader's: `format-signature`, `measured`, `Location: /@keras_version` |
| format version a file states | `comment`: `Model file format version: <v>` | `format_version`: originator, declared, at the field (`header/version[bytes 4-7]`, `/ir_version`, `header/version[bytes 6-7]`, `header/version[bytes 12-15]`, `/version`, `/specificationVersion`, `<root>/archive_version` or `version`) |
| Keras HDF5 generation (`v1`, `v2`) | the same | `code-lookup`, declared, `Location: /@keras_version`; a `keras_version` whose major part is no number (`dev`) tells none: no line, no claim |
| `.keras` `v3` | the same | `format-implied`, inferred, no `Location` |
| a Hub model (no file) | none | none: its format is unknown |
| a format a library caller names (`read_ai_model(path, model_format=X)`) or a model it builds | `Model file format: X` | `caller`, sbom-author, declared (decision 14) |

## Decisions

1. **SPDX home: two lines of `ai_AIPackage.comment`**, as the writing
   tool (FG-16), with the ledger entry FG-39. SPDX 3.0.1 has no format
   property on `ai_AIPackage`. *Alternatives*: `software_contentType` (on
   the `software_File` only, a media type, none registered for most
   model formats); `standardName` or `ai_standardCompliance` (a standard
   complied with, another meaning); a `property.*` entry in the
   artifact-metadata annotation (a Pitloom schema; the annotation's
   `format` already holds the format, and it is not an SPDX field).
2. **Format names are `AiModelFormat` values** (`gguf`, `tf_savedmodel`),
   the words the messages (`FORMAT=`) and the annotation already use.
   *Alternatives*: display names (`TensorFlow SavedModel`; a second
   vocabulary to keep in step); media types (none for most formats).
3. **Field keys `model_format` and `format_version`**, the names of the
   `format_info` attributes, as `writing_tool` is. *Alternative*: `format`
   (clashes with the annotation's key and reads as a serialisation
   setting).
4. **The claim is made at assembly, from a recognition carried with the
   model**, as the name made from a file name is: one function
   (`format_claim`), so every route (project, wheel, hook, `loom model`
   FILE or DIR, the library, a Git clone) gives the same claim.
   *Alternative*: each route records it at extraction (seven call sites
   to keep in step).
5. **A format told by its suffix reuses `file-extension`**; mapping c3
   found its definition ("content type looked up from the file name's
   extension") not to fit. A model format is a content type in the sense
   the technique means (what kind of file this is, from its extension),
   and the class and basis are the same. *Alternative*: a new provisional
   word (`model-file-suffix`).
6. **A format told by the exact name its convention gives the file is a
   new provisional technique, `conventional-file-name`**: neither
   `file-extension` (Flax's `.msgpack` and `.ot` are shared with other
   tools; the whole name decides) nor `file-name-stem` (a name made from
   the file name) fits. *Alternative*: `file-extension` with a `Note`
   naming the rule (hides that the suffix alone would not have decided).
7. **A marker file is `format-signature` with `Location` the marker**:
   the marker's bytes are read and must be of the format (a JSON manifest
   that parses, a SavedModel's protobuf opening), so it is the format's
   signature, found in a file of the directory. *Alternative*: a new
   technique `marker-file` (one more word for the same act).
8. **A container seen by a name rule is a `Note`, not a second claim**:
   the bytes show a ZIP archive or a pickle, never the format; the claim
   stays `inferred`. *Alternative*: a second `format-signature` claim of
   the container (a claim of a value no element holds).
9. **Core ML's leading bytes, TFLite's identifier at offset 4 and
   OpenVINO's root element are signatures**, as the magic is: the bytes
   decide (with the suffix for Core ML, which has no magic). The signature
   claim carries no `Location` (the bytes at the start of the file; the
   rule is the format's, not a field).
10. **A reader that tells a finer format keeps its own claim**: an HDF5
    file with `keras_version` is reported as `keras`; the reader records
    the claim at `/@keras_version`, and the recognition (HDF5) is not
    applied, since it names another format. A recognition is a second
    claim only when the reader has none (`setdefault`).
11. **Basis**: bytes read are `measured`; a name is `inferred`; a version
    the file states is `declared` (asserter `originator`); one looked up
    from a stated value is `declared` (`code-lookup`, the weakest input);
    `v3` for any `.keras` is `inferred` (`format-implied`).
12. **Hub models record no format**: a Hub model read with no file has
    `UNKNOWN`; its tags (`gguf`, `onnx`) are not used. No line, no claim.
13. **The PT2 format version comes from `archive_version`, else the root
    `version`**, and the claim names the file it came from (the user
    page's note 20 said so already).

14. **A format a library caller states has the caller's claim** (owner
    ruling R-33, built in #000): one that calls `read_ai_model(path,
    model_format=X)` or builds an `AiModelMetadata` states the format
    itself, `Kind: caller`, `Asserter: sbom-author`, `Basis: declared`
    (`core/invocation.caller_claim`). The CLI, hook and scans never take
    this path: each records a recognition. A format set on a model after
    Pitloom read it is the caller's too: `AiModelFormatInfo.mark_recognised`
    keeps the format as the reader left it (`read_format`), so a finer
    format the reader told itself is not taken for one. *Replaced*: the line with no
    claim.
15. **A name-decided format whose deciding name is not its source's
    names it in `Note`** (`named m.onnx in the distribution`): a Git URL
    clone labels a file by its path in the clone (`assets/m.bin`), and a
    Hatch force-include can rename it; the suffix that decided is the
    distribution name's. The `Source` stays the clone path, as every other
    claim of the file names it. *Alternative*: the distribution name as
    `Source` (one file under two labels). The name made from the file
    name (`file-name-stem`) names the clone path too, with the same
    renamed `Note` (*ruled #766-9*).
    A signature that the name took part in (Core ML bytes checked under
    `.mlmodel` only, an OpenVINO `.xml` with its `.bin` beside it, a GGUF
    or CRFsuite magic its own suffix let stand unconfirmed:
    `FormatRecognition.name_needed`) carries the same `Note` when renamed,
    and always `Note: admitted by its <suffix> suffix`, the suffix in
    lower case, after the renamed one (`; `-joined, as the name
    rules join theirs) (*ruled*, the suffix `Note`); bytes that tell the
    format under any name (TensorFlow Lite) carry neither.

## The output sweep

Corpus: every fixture under `tests/fixtures/aimodels` (37 files and
directories: all twelve read formats, the three with no reader, the four
directory formats, a no-signature `.h5`), each through `loom model`; one
project holding one model of each family (14 files, an OpenVINO pair, the
four directories) through `loom project`, and its wheel through
`loom wheel`; base `origin/coreml-model-reader` (`0dc8aaf3`), head this
branch, a fixed creation time.

- Exit codes and stderr: equal on all 41 runs.
- Elements: the same ids on every SBOM; no value changed but the model
  packages' `comment` and their provenance `Annotation`.
- Every one of the 77 model packages gains `Model file format: <format>`
  and a `model_format` claim; 36 gain `Model file format version: <v>`
  and a `format_version` claim. Claims added:
  - `format-signature`, `measured`: 37 with no `Location`; 12 directory
    models at their marker (3 each); 2 Keras HDF5 at `/@keras_version`.
  - `file-extension`, `inferred`: 9 with no `Note` (ONNX, the no-signature
    `.h5`), 11 with `its bytes open a ZIP archive`.
  - `conventional-file-name`, `inferred`: 3 Flax (`MessagePack map`), 3
    `rust_model.ot` (`ZIP archive`).
  - `format_version`: 31 stated (`declared`), 2 `code-lookup`, 3
    `format-implied`.
- No entry, claim, line or statement key was lost or changed.
- The sweep predates the fastText `format_version` (its header version at
  `header/version[bytes 4-7]`, added in a later review round): a fastText
  model also gains that line and claim.

## Checks

- Tests: per rule (`test_format_recognition.py`), per claim shape
  (`test_model_format_entry.py`), per format and per surface (CLI project,
  wheel and model, hook, library; twice the same bytes; schema-valid:
  `tests/test_model_format_surfaces.py`); the unread-format and directory
  surface tests check the claim on every surface; reader tests check each
  `format_version` claim.
- Branch coverage of the 37 changed modules: 100%.
- Mutation: 25 hand mutants over the rules, the claim shapes and the
  routes; 24 killed, 1 equivalent (emptying the scan plan's recognitions:
  the scanner sniffs again and writes the same claim).
- Linters clean: ruff, pylint, mypy, pyright, pyrefly, bandit, flake8; the
  message inventory, message reference and claim schema generators pass
  `--check`.
- `scripts/manual_cli_checks` model and enrich sets: 138 pass, 0 fail,
  2 skipped (network).
- Full suite (`-n 4`): 40334 passed, 177 skipped; the 77
  failures are all `tests/scripts/action` (no `rm` in this sandbox),
  as on the base.

## Awaiting the owner

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-30 to R-33
([formats and readers](open-rulings/formats-and-readers.md)); R-71 to R-73
([vocabulary and schema](open-rulings/vocabulary-and-schema.md)); R-85 ([output
shape](open-rulings/output-shape.md)). R-71 to R-73 (points 2 to 4) are ruled as
built (owner, 2026-12-23).

1. **SPDX home**: two `comment` lines (decision 1), FG-39. Alternative: an
   artifact-metadata `property.*` entry.
2. **`file-extension` for a format told by a suffix** (decision 5),
   against mapping c3's reading of its definition. Alternative: a new
   provisional word.
3. **`conventional-file-name`**, a new provisional technique (decision 6).
   Name and need.
4. **A marker file as `format-signature`** (decision 7). Alternative:
   `marker-file`.
5. **A container as `Note`** (decision 8), wording `its bytes open a <x>`.
6. **Format names as `AiModelFormat` values** (decision 2).
7. **`.keras` `v3` as `format-implied`** with no `Location`, and the Keras
   HDF5 generation as `code-lookup` (decision 11).
8. (Removed: the format gap numbers are fixed, FG-36 to FG-45 published.)
9. Ruled (2026-12-21): the renamed-file `Note` stays and the
   `file-name-stem` claim says the same; a name-needed signature always
   names its suffix (decision 15).
10. Ruled (2026-12-23), built (#000): a caller-stated format has a
    `declared` claim, `sbom-author` (decision 14).
