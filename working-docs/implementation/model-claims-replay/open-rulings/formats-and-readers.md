---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: formats and readers

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

15 points, R-15 to R-29. Quick confirmations of built defaults come first.

### R-15 TensorFlow Lite weights bound

When a `.tflite` file exceeds the weights bound, keep the model with the count
`not-measured`?

- Built: Yes (decision 5): count `not-measured`, model kept.
- Alternative: Refuse the model, as the old branch.
- Effect on output: A package with no parameter count against none.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)

Ruling:

### R-16 TensorFlow Lite malformed files

Is `source-malformed` enough for a malformed `.tflite`?

- Built: Yes (decision 7): one reason.
- Alternative: Closed reasons per defect (`buffer-beyond-file` and the like).
- Effect on output: Reason words in the outcome; more vocabulary to rule.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)

Ruling:

### R-17 .tflite as a read suffix

Is `.tflite` a read suffix in `format_roles`?

- Built: Yes (decision 11).
- Alternative: Keep it a candidate suffix of the recogniser and teach the folder
  target `format_roles` instead.
- Effect on output: None for a file; folder targets may differ.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)

Ruling:

### R-18 A folder of several serialisations

Is a folder holding several serialisations of one model ambiguous, as any two
read files are?

- Built: Yes (decision 15).
- Alternative: The old branch's single-model rule for such a folder.
- Effect on output: One package against several; the `serialization-ambiguous`
  line goes.
- Source: [slice 9](../slice-9.md#awaiting-the-owner)

Ruling:

### R-19 .mlmodel as a read suffix

Is `.mlmodel` a read suffix, so a Core ML file under another name is not
recognised?

- Built: Yes (decision 7).
- Suggested alternative: Recognise Core ML by its bytes alone.
- Effect on output: A renamed file is read against not read.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)

Ruling:

### R-20 Core ML has no conventional name

Is Core ML in `NETWORK_FORMATS` with no conventional file name?

- Built: Yes (decision 9).
- Suggested alternative: A conventional name entry.
- Effect on output: Variant linking of Core ML files.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)

Ruling:

### R-21 Writing tool as format-implied

Is a Core ML `writing_tool` recorded as `format-implied`?

- Built: Yes (decision 12).
- Suggested alternative: Another technique for it.
- Effect on output: One claim's technique.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)

Ruling:

### R-22 Member series with an ID registry

Should `loom model DIR --id-registry` look a member file up in the registry
before minting `File-member-N`?

- Built: No: the series is kept apart so a model's members move no other id; a
  project with the same registry reuses the registry's ids. The package id is
  the registry's on both routes.
- Alternative: Look each member up by its key first, or keep the series apart
  and say so.
- Effect on output: Ids of member files on the model route.
- Source: [slice 3](../slice-3.md#awaiting-the-owner)

Ruling:

### R-23 Format as an AiModelFormat value

Is the format written as the `AiModelFormat` word (`gguf`, `tf_savedmodel`), in
`Model file format: <word>`?

- Built: Yes (decision 2).
- Alternative: A display name (a second vocabulary), or a media type (none for
  most).
- Effect on output: The comment text and claim value.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)

Ruling:

### R-24 A container seen by a name rule

Is the container of a name-decided format a `Note` (`its bytes open a ZIP
archive`), not a second claim?

- Built: Yes (decision 8).
- Alternative: A second `format-signature` claim of the container.
- Effect on output: One `Note` against one more claim.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)

Ruling:

### R-25 Keras v3 and the HDF5 generation

Is `.keras` `v3` `format-implied` with no `Location`, and the Keras HDF5
generation `code-lookup`?

- Built: Yes (decision 11).
- Suggested alternative: Not proposed in the source.
- Effect on output: Basis and technique of the version claim.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)

Ruling:

### R-26 No claim for a caller-stated format

Should a format a library caller states (`read_ai_model(path, model_format=X)`)
stay a line with no claim?

- Built: Yes (decision 14): Pitloom recognised nothing.
- Alternative: A `declared` claim with the caller as asserter (no asserter word
  names a library caller).
- Effect on output: One claim on library-built models.
- Source: [format-fact](../format-fact.md#awaiting-the-owner)

Ruling:

### R-27 Core ML bundles unread

Should `.mlpackage` and `.mlmodelc` bundles be read now?

- Built: Unread (decision 8); the formats are recognised.
- Suggested alternative: A reader for each bundle.
- Effect on output: New facts for bundles; a follow-up with its own reader.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)

Ruling:

### R-28 Type of model for a neural network

Should a Core ML neural network or ML Program get a type of model?

- Built: None (decision 10): no word fits.
- Alternative: Coin `neural network`.
- Effect on output: `ai_typeOfModel` on the package.
- Source: [slice 10](../slice-10.md#awaiting-the-owner)

Ruling:

### R-29 Member file that could not be hashed

Should a member file with no hash get a `not-measured` claim, not only the
comment `not measured: ...`?

- Built: A free-text comment on the `software_File`; a file element has no claim
  entry (the OP6 question).
- Suggested alternative: A `not-measured` claim on the file.
- Effect on output: Provenance entries on file elements.
- Source: [slice 3](../slice-3.md#awaiting-the-owner)

Ruling:
