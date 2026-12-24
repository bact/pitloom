---
Created: 2026-12-21
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: formats and readers

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

15 points, R-22 to R-36. Quick confirmations of built defaults come first.

Re-checked 2026-12-22 against `main` at 5b98faa3: no file of the readers,
the format recognition or the member files changed since 8f66113c
(`git diff --stat`), and both line references still hold. No recommendation
changes its option. Notes are at R-23 and R-29.

### R-22 TensorFlow Lite weights bound

When a `.tflite` file exceeds the weights bound, keep the model with the count
`not-measured`?

- Built: Yes (decision 5): count `not-measured`, model kept.
- Alternative: Refuse the model, as the old branch.
- Effect on output: A package with no parameter count against none.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)
- Recommended: keep as built -- caps bound reading, never reporting: the bound
  stops the count only, so the model is kept and the count is `not-measured`
  with its reason. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-23 TensorFlow Lite malformed files

Is `source-malformed` enough for a malformed `.tflite`?

- Built: Yes (decision 7): one reason.
- Alternative: Closed reasons per defect (`buffer-beyond-file` and the like).
- Effect on output: Reason words in the outcome; more vocabulary to rule.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)
- Recommended: keep as built -- one reason with the defect in the line; a word
  per defect is vocabulary no consumer needs. R-78 is ruled B since (open
  lists in the schemas), so a word can be added when a consumer asks for one;
  a released word is never renamed. Confidence: high.
  (re-checked 2026-12-22: same option; the reason no longer rests on closed
  lists.)

Ruling: keep as built (owner, 2026-12-23).

### R-24 .tflite as a read suffix

Is `.tflite` a read suffix in `format_roles`?

- Built: Yes (decision 11).
- Alternative: Keep it a candidate suffix of the recogniser and teach the folder
  target `format_roles` instead.
- Effect on output: None for a file; folder targets may differ.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)
- Recommended: keep as built -- without it a folder target named a
  `model.tflite` "not listed" (slice 9, decision 11); one role table read by
  every route beats teaching the folder target apart. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-25 A folder of several serialisations

Is a folder holding several serialisations of one model ambiguous, as any two
read files are?

- Built: Yes (decision 15).
- Alternative: The old branch's single-model rule for such a folder.
- Effect on output: One package against several; the `serialization-ambiguous`
  line goes.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)
- Recommended: keep as built -- the user named a folder of two read files:
  saying `model-ambiguous` is an explicit answer, a single-model rule a silent
  pick; the project scan relates the two by `hasVariant`. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-26 .mlmodel as a read suffix

Is `.mlmodel` a read suffix, so a Core ML file under another name is not
recognised?

- Built: Yes (decision 7).
- Suggested alternative: Recognise Core ML by its bytes alone.
- Effect on output: A renamed file is read against not read.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)
- Recommended: keep as built -- Core ML has no magic; protobuf bytes alone would
  admit other protobuf files as models. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-27 Core ML has no conventional name

Is Core ML in `NETWORK_FORMATS` with no conventional file name?

- Built: Yes (decision 9).
- Suggested alternative: A conventional name entry.
- Effect on output: Variant linking of Core ML files.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)
- Recommended: keep as built -- no exporter convention fixes a `.mlmodel` name,
  so a conventional name would be invented; the same-stem rule already links
  `model.mlmodel`. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-28 Writing tool as format-implied

Is a Core ML `writing_tool` recorded as `format-implied`?

- Built: Yes (decision 12).
- Suggested alternative: Another technique for it.
- Effect on output: One claim's technique.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)
- Recommended: keep as built -- the key names the tool and the file states no
  value, which is what `format-implied` means; no other technique says it more
  truly. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-29 Member series with an ID registry

Should `loom model DIR --id-registry` look a member file up in the registry
before minting `File-member-N`?

- Built: No: the series is kept apart so a model's members move no other id; a
  project with the same registry reuses the registry's ids. The package id is
  the registry's on both routes.
- Alternative: Look each member up by its key first, or keep the series apart
  and say so.
- Effect on output: Ids of member files on the model route.
- Source: [slice 3](../slice-3.md#awaiting-the-owner)
- Recommended: alternative (look each member up first) -- every route that
  builds one entity shares its identity rule: with one registry the project
  route reuses the registry's id and the model route mints `File-member-N` for
  the same file (`assemble/spdx3/_ai_member_files.py:29`). The user gave the
  registry to get stable ids; mint the series only for a file it does not hold.
  Confidence: medium.
  (re-checked 2026-12-22: unchanged. On the unmerged masking branch the
  registry mints an id from the masked name (`core/iri.id_name`); a lookup
  built here should use the same name. Not verified on `main`.)

Ruling: alternative: look each member file up first, and mint `File-member-N` only
for a file the registry does not hold (owner, 2026-12-24).

### R-30 Format as an AiModelFormat value

Is the format written as the `AiModelFormat` word (`gguf`, `tf_savedmodel`), in
`Model file format: <word>`?

- Built: Yes (decision 2).
- Alternative: A display name (a second vocabulary), or a media type (none for
  most).
- Effect on output: The comment text and claim value.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)
- Recommended: keep as built -- one vocabulary, already used by `FORMAT=` and
  the annotation; a display name is a second list to keep in step and a media
  type exists for few formats. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-31 A container seen by a name rule

Is the container of a name-decided format a `Note` (`its bytes open a ZIP
archive`), not a second claim?

- Built: Yes (decision 8).
- Alternative: A second `format-signature` claim of the container.
- Effect on output: One `Note` against one more claim.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)
- Recommended: keep as built -- the bytes show a container, not the format; a
  second claim would be of a value no element holds. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-32 Keras v3 and the HDF5 generation

Is `.keras` `v3` `format-implied` with no `Location`, and the Keras HDF5
generation `code-lookup`?

- Built: Yes (decision 11).
- Suggested alternative: Not proposed in the source.
- Effect on output: Basis and technique of the version claim.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)
- Recommended: keep as built -- follows the basis rule of decision 11 (a name is
  `inferred`, a value looked up from a stated one is `declared`); the source
  proposes no other. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-33 No claim for a caller-stated format

Should a format a library caller states (`read_ai_model(path, model_format=X)`)
stay a line with no claim?

- Built: Yes (decision 14): Pitloom recognised nothing.
- Alternative: A `declared` claim with the caller as asserter (no asserter word
  names a library caller).
- Effect on output: One claim on library-built models.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)
- Recommended: alternative (a `declared` claim, asserter `sbom-author`) -- every
  fact has an evidence level: the format line is written with no claim today.
  The asserter word exists (`core/claim/_vocab.py:57`), so the source's
  objection no longer holds. Follows R-13. Confidence: medium.

Ruling: B, one `declared` claim, `Asserter: sbom-author`, following R-13
(owner, 2026-12-23). Built (#820).

### R-34 Core ML bundles unread

Should `.mlpackage` and `.mlmodelc` bundles be read now?

- Built: Unread (decision 8); the formats are recognised.
- Suggested alternative: A reader for each bundle.
- Effect on output: New facts for bundles; a follow-up with its own reader.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)
- Recommended: keep as built -- a bundle's reader needs the weight file's
  evidence too: a follow-up with its own reader and review, not a change to this
  slice. The bundle is listed by its files meanwhile. Confidence: medium.

Ruling: alternative for `.mlpackage`: its specification is read before 0.26.0, the
rest after (owner, 2026-12-24). The weight file is not needed for it, unlike what
the recommendation says: [coreml-mlpackage-reader.md](../../../design/coreml-mlpackage-reader.md).
`.mlmodelc` stays unread. Built as
[coreml-package.md](../coreml-package.md).

### R-35 Type of model for a neural network

Should a Core ML neural network or ML Program get a type of model?

- Built: None (decision 10): no word fits.
- Alternative: Coin `neural network`.
- Effect on output: `ai_typeOfModel` on the package.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)
- Recommended: keep as built -- no ruled word fits, and the member's name is
  kept as `model_type`, so nothing is lost; coining `neural network` maps more
  loosely than the source states. Confidence: high.

Ruling: keep as built (no type written). A word for another kind may be added
later; that a word is broad is no reason against it, as `linear model`,
`support vector machine` and `tree ensemble` are broad too (owner, 2026-12-23).

### R-36 Member file that could not be hashed

Should a member file with no hash get a `not-measured` claim, not only the
comment `not measured: ...`?

- Built: A free-text comment on the `software_File`; a file element has no claim
  entry (the OP6 question).
- Suggested alternative: A `not-measured` claim on the file.
- Effect on output: Provenance entries on file elements.
- Source: [slice 3](../slice-3.md#awaiting-the-owner)
- Recommended: keep as built for now -- the reason is recorded (`not measured:
  ...` on the file), so the evidence rule is met in free text; a claim needs
  claim entries on file elements, which is OP6 and one decision for every file,
  not this point's. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).
