---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# A file's header and content type entries: as built

See also: [pull-requests.md](pull-requests.md) (rows 9.1a, 9.1b),
[inventory.md](inventory.md) (U1 to U3, L8), [questions.md](questions.md)
(Q2, the ruling), [loom-entries-as-built.md](loom-entries-as-built.md) (the
other half), [method.md](../method.md), [asserter.md](../asserter.md),
[source.md](../source.md) (the rules applied).

The file half of slice 9. A file's licence entry (W13, same function) is
step 7's and keeps the string form.

## What is written

`_file_header_claims.py` makes the header's claims, `_file_content_type.py`
that of the content type (both in `src/pitloom/assemble/spdx3/`).

| Field | Before | Now |
| --- | --- | --- |
| `copyright_text`, `file_type`, `file_contributors` | `Source: a.py \| Field: SPDX-FileType` | `Source: a.py \| Kind: artifact-content \| Location: SPDX-FileType \| Asserter: originator \| Basis: declared` |
| `copyright_text`, no tag | `Source: a.py \| Field: bare Copyright line` | `Source: a.py \| Kind: artifact-content \| Asserter: originator \| Method: parsed \| Technique: copyright-lines \| Basis: declared` |
| `content_type`, by Magika | `Source: a.py \| Method: magika_content_detection \| Tool: magika==1.0.3` | `Source: a.py \| Kind: artifact-content \| Asserter: sbom-tool \| Method: matched \| Technique: content-type \| Tool: magika 1.0.3 \| Basis: detected` |
| `content_type`, by extension | `Source: a.py \| Method: extension_guess` | `Source: a.py \| Kind: artifact-name \| Asserter: sbom-tool \| Method: synthesized \| Technique: file-extension \| Basis: inferred` |
| `content_type`, an override | `Source: a.bin \| Role: sbomAuthorSupplied` | `Source: pyproject.toml \| Kind: config \| Location: tool.pitloom.content-type.override \| Asserter: sbom-author \| Basis: declared` |

A file on disk is named in NFC, with `Listed` when its directory lists it
another way, as a model's own claims are.

**The configuration file.** No code kept which file an override was read
from. Each one now carries it (`ContentTypeOverride.origin`, not part of its
equality); `get_wheel_files` names it from the project directory, so a path
outside the project is a bare name. A shared embed scan (`EmbedFileCache`)
counts the origin among the settings that must not differ.

**The release check reads the claim.** `scripts/extract_wheel_sbom.py
--require-magika` (in `build.yml` and `pypi-publish.yml`) read the old
`Method` word: the change alone would have failed every wheel build. It
reads both forms, as an isolated build runs the released Pitloom. A test
gives it the entries the writer makes.

## Taken, owner to confirm

1. **A copyright line with no tag has no `Location`**, and the technique
   `copyright-lines`, whose meaning is widened from "of a licence file" to
   "of a licence file, or of a file's own header". "bare Copyright line" is
   prose, not a locator (rule 6 of [source.md](../source.md)).
2. **An override built in Python code names the calling script** (`Kind:
   caller`, asserter `sbom-author`), as a model id given to the library does.
3. **The table is the `Location`, not the pattern that matched**, as the
   worked example of the [README](../README.md) has it. In `setup.cfg` it is
   spelt as that file spells it (`tool:pitloom:content-type:override`).
4. **Magika with no readable version is `Tool: magika`**, not
   `magika==unknown`: a placeholder is no claim.

## Left

- A pointer file's `verified_using` claim and the file's licence entry name
  the file as listed, not in NFC: on one element whose name is stored
  decomposed, two spellings stand side by side. The licence entry is step 7's.
- `Role` has no writer in `src` now; its reader stays for old input (L8 of
  [inventory.md](inventory.md)).
