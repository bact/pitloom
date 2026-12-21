---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: formats and readers: files beside a model

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

18 points, R-37 to R-54. Quick confirmations of built defaults come first.

### R-37 Which tokenizer facts are kept

Keep only the tokenizer's class and vocabulary size?

- Built: Yes, as the ruling reads: the maximum length, algorithm, pre-tokenizer,
  special token texts and counts of merges and added entries are not written.
- Alternative: Keep the stated ones (`declared`) and the counts (`measured`) as
  properties too; the Hub route still writes
  `extra_data.hf.tokenizer_max_length`.
- Effect on output: More properties on the model.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-38 A file over a limit is refused

Is `refused` the outcome for a companion file over a limit?

- Built: Yes: nothing of the file is parsed.
- Alternative: `partial`, which the ruling also allows.
- Effect on output: One outcome word.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-39 Which file a folder describes

Keep the provisional rule: NumPy and a trainer's state files take nothing (four
names and `rng_state_<n>.pth`, case-folded)?

- Built: Yes.
- Alternative: One rule shared with grouping (changes `may_anchor`), or only the
  folder's primary taking the facts, or the trainer's files as a pattern
  (`optimizer*.pt`, `scheduler*.pt`).
- Effect on output: Which models get the folder's facts.
- Source: [slice 4](../slice-4.md#awaiting-the-owner), [slice 4, which file a
  folder describes](../slice-4.md#which-file-a-folder-describes)

Ruling:

### R-40 A model whose own read gave nothing

Should a model whose read failed, was refused, gated or lacked a library take
nothing from the folder, while a model with no reader does?

- Built: Yes.
- Alternative: Fill those entries too, as a format-only entry with the folder's
  facts (the fill is needed on four more exits).
- Effect on output: Folder facts on failed models.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-41 Container of a model named on its own

Is the folder's on-disk name the `Container` for a model named on its own?

- Built: The caller's name for the model names the folder when it is not where
  the model is; else the folder's own name; a bare file name names none,
  whatever the current directory.
- Alternative: Always the caller's name, or no `Container`.
- Effect on output: The `Container` word of the claims.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-42 NaN and Infinity in a config

Are a config's `NaN` and `Infinity` recorded as stated hyperparameters, as on
the Hub route?

- Built: Yes: `json.loads` reads them and the mapping is shared.
- Alternative: Drop a value that is no finite number, with an outcome on the
  file, on both routes.
- Effect on output: Hyperparameter values and one outcome.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-43 Config files not in UTF-8

Is a UTF-16 or UTF-32 `config.json` parsed while a `tokenizer.json` in one gives
no count (`json-malformed`)?

- Built: Yes: the parser reads the first, the bracket count the second (RFC 8259
  says UTF-8).
- Alternative: Refuse a config file the same way, or walk a tokenizer file in
  any encoding a parser reads.
- Effect on output: Facts from such files.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-44 An unexpected exception in a companion read

Should an unexpected exception (memory exhausted) in a companion read go to the
caller and fail the run?

- Built: Yes, on all three routes; the CLI's error handler reports it.
- Alternative: A coded `WARNING:` naming the file, a source outcome on it, and
  the model kept.
- Effect on output: Exit status and the SBOM in that failure.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-45 loom enrich reads none of the files

Should `loom enrich` read none of the companion files?

- Built: Yes (it used to read, warn and write nothing).
- Suggested alternative: Read them and write the facts into the fragment.
- Effect on output: Fragment content.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-46 Entries share the model's per-field limits

Do the entries of the files share the model's per-field limits and its `partial`
outcome, a cut hyperparameter being said in the model's own `over-cap` line?

- Built: Yes.
- Alternative: An outcome on the file.
- Effect on output: Where the cut is said.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-47 A blank hyperparameter string

Is a blank hyperparameter string kept as stated, while a blank name is no name?

- Built: Yes.
- Suggested alternative: Drop blank values.
- Effect on output: A hyperparameter entry.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-48 Wheel and sdist members

Are a wheel's or sdist's members not read as files beside a model (the old stack
did not either), so the precedence's `package-file` case has no writer?

- Built: Yes.
- Suggested alternative: Read them.
- Effect on output: Companion facts of packaged models.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-49 A link out of a clone

Does a link out of a clone say its `WARNING:`, list no file and leave no source
outcome (the reason `outside-project` has no writer on a model)?

- Built: Yes.
- Alternative: A source outcome `refused` / `outside-project`.
- Effect on output: One outcome.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-50 A Git LFS pointer in a file's place

Is a Git LFS pointer in place of a companion file quiet?

- Built: Yes.
- Alternative: A source outcome `unavailable` / `lfs-pointer` (registered, not
  written).
- Effect on output: One outcome.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-51 A link under a companion file's name

Should a link under a companion file's name (`merges.txt -> /etc/passwd`) be
followed wherever it leads outside a clone, and listed with that file's hashes?

- Built: Yes: the open point of slice 3's `measure_file`, unchanged.
- Suggested alternative: Confine it as slice 3 now confines a model's own files
  (listed with no digest and a `WARNING:`).
- Effect on output: A hash of a file outside the model's directory against none.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-52 Vocabulary count without a parse

Keep the built count of a vocabulary without a parse (second review, from the
owner's alternative, provisional)?

- Built: Yes: a duplicate key counts as written; the file is checked for
  structure, not grammar, outside `model.vocab` and `model`'s own level; a
  second limit of 16,777,216 tokens walked; memory the file's bytes (124 MiB at
  most), time about 30 s at worst.
- Alternative: The interim limits (40 MiB and 1,000,000 arrays and objects, full
  parse, about 600 MiB), or the grammar checked over the whole file (slower, the
  token limit lower).
- Effect on output: The count on edge cases; memory and time bounds.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-53 tokenizer.json limits

Rule the limits on `tokenizer.json`: 64 MiB (the old stack's) and 16,777,216
tokens walked.

- Built: Built, not ruled; the count of arrays and objects was dropped with the
  parse.
- Alternative: Other bounds.
- Effect on output: Which files are read or refused.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:

### R-54 Companion file over the reader limit

Should the over-cap family's `reader_model_limit` variant
(`messages/_over_cap.py`) serve a file beside a model?

- Built: Yes: `main` says a reason over a setting's limit as that setting's
  variant.
- Alternative: A second line in the variant for a file beside a model (the
  generated `message-codes-files.md` is at 29,972 of 30,000 bytes, so its topic
  must be split first), or a reason of its own.
- Effect on output: One message code and its reference page.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)

Ruling:
