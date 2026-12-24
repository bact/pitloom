---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# A Core ML package read by its specification (as built)

See also: [coreml-mlpackage-reader.md](../../design/coreml-mlpackage-reader.md)
(the design; its slices 2 to 4 are not built), [slice-10.md](slice-10.md)
(the `.mlmodel` reader), [slice-3.md](slice-3.md) (model directories).

Slice 1 of the design: an `.mlpackage` that is one directory on disk is read
into its own package.

## How

- `ai_model/coreml_package.py`: the manifest's root path, checked by its
  spelling (`root_parts`, pure); then each part looked for in the listing of
  the directory before it (`_find`). No text of the manifest is joined to a
  path. `only_listed` holds the names a read may open, checked on the path
  the read itself took from the manifest, which is parsed once. The file is opened through `_beside.open_regular`, which checks the
  file opened, and its first bytes are checked before it is mapped.
- `ai_model/coreml.py`: `coreml_metadata` maps a specification for both; a
  `CoremlSource` carries the label, the member and the format that claims and
  messages name.
- `_model_file_read.py` (moved out of `scanner.py`): the guard of a model
  read, used for the directory too, so a failure, a cap or a reader's log
  gives the outcome and the line a file's does.
- `_model_bundle_read.py`: the entry. The specification must be one of the
  files listed, so a project's exclusion and the walk's caps hold.
- `_model_in_directory.py`: the `INFO:` for a specification named alone.

## The hostile table, and its tests

`tests/extract/ai_model/test_coreml_package.py` has a test for each row of
the design's table that slice 1 covers: 18 refused spellings, checked as
Windows reads them too (`PureWindowsPath`); wrong types; an absent file; a
directory or a file in the way; another letter case; links out, in, dangling
and of a directory; a clone; a swap before the open; a pointer; another
format; two specifications; a manifest over the cap.

## Taken, owner to confirm

- **A. A refused or missing root file is `failed`, `source-malformed`; a link
  not followed is `file-unreadable`**, each with a closed text in the
  `model-unreadable` warning. *Alternative*: a reason of its own for a link.
- **B. A linked directory in the package is not entered**, even one that
  leads back into it: the walk lists nothing through one either.
- **C. A package in a wheel, or put together by a `force-include`, stays
  `no-reader`** until slice 2, with an `INFO:` line of its own. The reason
  reads oddly for a format with a reader. *Alternative*: `reader-not-run`,
  which means a setting held a reader back.
- **D. `package_format_version` is a property**, and the model's format
  version stays the specification's, so a package and a bare `.mlmodel`
  compare equal.
- **E. A named inner `model.mlmodel`** is its own model, with an `INFO:`
  under a new code, `serialization-ambiguous/in-directory`.
- **F. A failed read takes nothing from the files beside the package**
  (`config.json`), the rule of a model file; while unread it did. But for a
  Git LFS pointer (a Hugging Face clone's), which is no fault of the
  package: `lfs-pointer` joins `SOUND_UNREAD`.
- **G. `read_ai_model(DIRECTORY)` needs `model_format=`**: with none it still
  refuses a directory. `loom model` and the generators recognise it.
- **H. A folder with one read model file and a package** is still that
  file's; the line that names the others now says "model directories or of
  formats with no reader".
- **I. The weight file is not checked**: a package whose weights are missing
  or a pointer still states its count (`declared`). Slice 3.
- **J. A specification on disk that the listing leaves out** (excluded from
  a distribution, or past the 10,000-file cap) is `file-unreadable`, its
  warning `its model file is not among its listed files`: the manifest is
  not at fault. *Alternative*: read one past the cap, which breaks "only a
  listed file".
- **K. A name is matched by its exact spelling**, so a non-ASCII model file
  name on a file system that rewrites names (HFS+ lists them decomposed) is
  not found. coremltools always writes `model.mlmodel`.
