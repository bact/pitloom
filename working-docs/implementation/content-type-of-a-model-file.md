---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# The `contentType` of a model's own file

See also: [file-headers.md](file-headers.md) (detection and overrides),
[format-fact.md](model-claims-replay/format-fact.md) (the format's comment
line), format gap FG-39.

Owner ruling R-85 (2026-12-24): the format stays a line of the
`ai_AIPackage` comment, and the model's own `software_File` also gets a
`contentType` when the format has a media type registered with IANA.

## Built

- **Table**: `pitloom.core.model_media_type.REGISTERED_MEDIA_TYPES`, one line
  per format. IANA's `application` and `model` lists (2026-12-24) hold one of
  Pitloom's formats: HDF5, `application/vnd.hdfgroup.hdf5` (its registration
  calls `application/x-hdf5` a deprecated, unregistered alias).
- **Precedence**, one value per file (`_file_content_type.py`): a configured
  override, the registered type, the detector's.
- **Claim**: `content_type` on the file, `artifact-content`, `sbom-tool`,
  `derived`, `format-signature`, `measured`.
- **Routes**: every document built with file elements whose models are scanned
  (project, wheel, Git URL of a project, build hook, `embed-wheel`, library).
  An sdist archive is not scanned for models, so its files get none.
  `loom model FILE` has no `software_File` for the model, and `loom model DIR`
  has them for its member files only, not for the model file read: neither gets
  the type, and no element is added for it.
- `embed-wheel --project-dir` reads the models of the project and the files of
  the wheel: a model file the wheel holds with other bytes (a Git LFS pointer,
  a file its build changed) gets none (`_embed_overlay.mark_other_bytes`).
- A file with the type and no other file fact gains a provenance `Annotation`
  and comment, as one with a detected type does.

## Taken, owner to confirm

1. **A Keras v1-v2 `.h5` file gets HDF5's type.** `contentType` says what the
   bytes are, and they are an HDF5 file. R-31 is about a generic container
   told under a name rule; a `.keras` ZIP archive gets none. Alternative: only
   a model whose format is `hdf5` itself, which leaves out most real `.h5`
   models.
2. **Only when the bytes were seen**: the signature at offset 0, or h5py opened
   the file (`AiModelFormatInfo.opened_as`; a userblock moves the signature).
   A `.h5` file told by its suffix alone and not readable gets none, nor does
   one with a userblock that a scan of a wheel or a Git URL's clone lists
   without `--trust-model-files`: its reader is not run.
3. **An override does not apply while `[tool.pitloom.content-type]` is
   disabled**, as documented, so the registered type is written then too.
   There is no switch that leaves it out.

## Known limit

When a fragment gives the same file another `contentType` and comes first in a
merge, its value is kept (`fragment-conflict`) and the losing side's
`content_type` claim stays on the element. A detected type has the same limit:
it is how a merge treats any scalar conflict.
