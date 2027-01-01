---
Created: 2026-12-24
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# A file's header and content type entries: as built

See also: [pull-requests.md](../../../design/provenance-taxonomy/wiring-step-9/pull-requests.md) (rows 9.1a, 9.1b),
[inventory.md](../../../design/provenance-taxonomy/wiring-step-9/inventory.md) (U1 to U3, L8),
[questions.md](../../../design/provenance-taxonomy/wiring-step-9/questions.md)
(Q2, the ruling), [loom-entries-as-built.md](../../../design/provenance-taxonomy/wiring-step-9/loom-entries-as-built.md) (the
other half), [method.md](../../../design/provenance-taxonomy/method.md),
[asserter.md](../../../design/provenance-taxonomy/asserter.md),
[source.md](../../../design/provenance-taxonomy/source.md) (the rules applied).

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
equality), as an absolute path, since a library caller may change directory
between reading the file and making the SBOM; `get_wheel_files` names it from
the project directory, so a path outside the project is a bare name. A
mapping parsed from no file on disk (an archive's member) has none. A shared embed scan (`EmbedFileCache`)
counts the origin among the settings that must not differ.

**The release check reads the claim.** `scripts/extract_wheel_sbom.py
--require-magika` (in `build.yml` and `pypi-publish.yml`) read the old
`Method` word: the change alone would have failed every wheel build. It
reads both forms, as an isolated build runs the released Pitloom; an entry
that does not say how is refused, not skipped, and only a claim of `sbom-tool`
counts. A test gives it the entries the writer makes.

## Taken, owner to confirm

1. **A copyright line with no tag has no `Location`**, and the technique
   `copyright-lines`, whose meaning is widened from "of a licence file" to
   "of a licence file, or of a file's own header". "bare Copyright line" is
   prose, not a locator (rule 6 of [source.md](../../../design/provenance-taxonomy/source.md)).
2. **An override built in Python code names the calling script** (`Kind:
   caller`, asserter `sbom-author`), as a model id given to the library does.
3. **The table is the `Location`, not the pattern that matched**, as the
   worked example of the
   [README](../../../design/provenance-taxonomy/README.md) has it. In `setup.cfg` it is
   spelt as that file spells it (`tool:pitloom:content-type:override`).
4. **Magika with no readable version is `Tool: magika`**, not
   `magika==unknown`: a placeholder is no claim.

## Left

- A pointer file's `verified_using` claim and the file's licence entry name
  the file as listed, not in NFC. The first stands on the file's own element
  beside these claims, so a name stored decomposed is spelt two ways there;
  the second, on the licence's element, is step 7's.
- A merge with an older SBOM's fragment keeps both entries of an override in
  the comment: their sources differ (the file, the configuration file), so
  neither is the other's old spelling. The other entries of a file become the
  one claim there. The Annotations of both SBOMs stay, as in any merge.
- An override built in code and used in a worker thread names the library
  file that runs the thread as its caller (`caller_file`: the script is not on
  that thread's stack). Every claim of a caller has it, a model id's too; it
  needs one answer for all of them.
- `embed-wheel --project-dir` copies the project file's header fields to the
  wheel's file of the same path without comparing their bytes
  (`merge_file_extras`), as before: when they differ, the claim says
  `artifact-content` of bytes the wheel does not hold.
- Time: a project of 3,000 small files with headers takes about 1 ms more a
  file (7.6 s before, 11.2 s now). The shared claim code parses each claim
  string about six times (`parse_claim_string`, 72,001 calls for 12,001
  claims): a matter of every area, not of this one.
- `Role` has no writer in `src` now; its reader stays for old input (L8 of
  [inventory.md](../../../design/provenance-taxonomy/wiring-step-9/inventory.md)).
