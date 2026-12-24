---
Created: 2026-12-21
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: formats and readers: files beside a model

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

18 points, R-37 to R-54. Quick confirmations of built defaults come first.

Re-checked 2026-12-22 against `main` at 5b98faa3: no file of the companion
readers changed since 8f66113c, and the line references hold. Probed again:
R-42, R-43, R-47 and R-54. One recommendation changes: R-47, from keep to
the alternative. Notes are at R-37, R-42 and R-47; the Built line of R-42
is corrected.

### R-37 Which tokenizer facts are kept

Keep only the tokenizer's class and vocabulary size?

- Built: Yes, as the ruling reads: the maximum length, algorithm, pre-tokenizer,
  special token texts and counts of merges and added entries are not written.
- Alternative: Keep the stated ones (`declared`) and the counts (`measured`) as
  properties too; the Hub route still writes
  `extra_data.hf.tokenizer_max_length`.
- Effect on output: More properties on the model.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: third option: the ruled two, plus the stated maximum length --
  the ruling of 2026-12-17 names the class and the size, and the listed file
  holds the rest; but the Hub route writes `hf.tokenizer_max_length`
  (`extract/remote/huggingface_field.py:297`) and a local folder does not
  (AGENTS.md: a format maps every field its siblings do). Add that one as
  `declared`. Confidence: medium.
  (re-checked 2026-12-22: unchanged. The Hub route leaves out a length of
  10**20 or more, the library's stand-in for "no limit"
  (`_TOKENIZER_MAX_LEN_UNLIMITED`, `huggingface_field.py:65`): a placeholder
  in the sense of #795. A local read must share that rule.)

Ruling: C, the class, the vocabulary size and the stated maximum length, with
the Hub route's "no limit" rule (owner, 2026-12-23). Built (#809).

### R-38 A file over a limit is refused

Is `refused` the outcome for a companion file over a limit?

- Built: Yes: nothing of the file is parsed.
- Alternative: `partial`, which the ruling also allows.
- Effect on output: One outcome word.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- nothing of the file is parsed, so `partial`
  would say something was used. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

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
- Recommended: keep as built -- the smallest true narrowing, with a before/after
  sweep (ten files lost facts, none else changed); a pattern would also catch a
  renamed model file, and a rule shared with grouping changes `may_anchor`.
  Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-40 A model whose own read gave nothing

Should a model whose read failed, was refused, gated or lacked a library take
nothing from the folder, while a model with no reader does?

- Built: Yes.
- Alternative: Fill those entries too, as a format-only entry with the folder's
  facts (the fill is needed on four more exits).
- Effect on output: Folder facts on failed models.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: third option: fill for a gated read and a missing library --
  those files are sound and Pitloom chose not to, or could not, open them, as
  for a model with no reader; the folder's facts are `companion-file` claims of
  their own (a fact not recorded is lost). A failed or refused read stays empty:
  the file may be no model. Confidence: medium.

Ruling: C, fill for a gated read and a missing library (the file is sound);
a failed or refused read takes nothing of the folder (owner, 2026-12-23). Built
(#809).

### R-41 Container of a model named on its own

Is the folder's on-disk name the `Container` for a model named on its own?

- Built: The caller's name for the model names the folder when it is not where
  the model is; else the folder's own name; a bare file name names none,
  whatever the current directory.
- Alternative: Always the caller's name, or no `Container`.
- Effect on output: The `Container` word of the claims.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- one SBOM whatever the working directory, and no
  temporary directory name leaks; always the caller's name loses the folder for
  a bare file name. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-42 NaN and Infinity in a config

Are a config's `NaN` and `Infinity` recorded as stated hyperparameters, as on
the Hub route?

- Built: Yes: `json.loads` reads them. Written as text, `NaN` and `INF`
  (probed: `Infinity` is written `INF`). The two routes share the key tables
  (`HYPERPARAMETER_KEYS`), each with a loop of its own
  (`extract/ai_model/hf_config.py:286`,
  `extract/remote/_hub_config_fields.py:67`).
- Alternative: Drop a value that is no finite number, with an outcome on the
  file, on both routes.
- Effect on output: Hyperparameter values and one outcome.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- record precisely: the values are stated, a
  hyperparameter value is text in SPDX, and the Hub route shares the key
  tables (one rule on both routes). Confidence: medium.
  (re-checked 2026-12-22: unchanged, Built line corrected. #795 agrees: a
  value that is no text is `real` (`classify`, `core/value_strength.py:123`),
  so `NaN` is no placeholder. `INF` for `Infinity` is a change of spelling;
  say if the stated spelling should be kept.)

Ruling: keep as built: the values are written, always as `NaN`, `INF` and `-INF`,
the spelling of XML Schema, from which SPDX 3 takes its data types. The Python API
follows Python: a float stays a float there (owner, 2026-12-24). Weighed against
`Infinity` (ECMAScript, the Protocol Buffers JSON mapping):

- SPDX 3.0.1 types a hyperparameter's value `xsd:string` and has no `xsd:double`
  property, so both are plain text in RDF today; `INF` stays right if one comes.
- Run with PyLD 3.3.0 and rdflib 7.6.0: both spellings pass as text, and both
  read as infinity when typed `xsd:double` or cast in SPARQL. XML Schema allows
  only `INF` (1.1: also `+INF`), so a strict tool may refuse `Infinity`.
- The cost: JavaScript's `Number("INF")` is `NaN`. Python's `float()` reads both.

### R-43 Config files not in UTF-8

Is a UTF-16 or UTF-32 `config.json` parsed while a `tokenizer.json` in one gives
no count (`json-malformed`)?

- Built: Yes: the parser reads the first, the bracket count the second (RFC 8259
  says UTF-8).
- Alternative: Refuse a config file the same way, or walk a tokenizer file in
  any encoding a parser reads.
- Effect on output: Facts from such files.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- refusing a config a parser reads drops stated
  facts; a tokenizer walk in UTF-16 or UTF-32 is a second reader for a file no
  writer produces. The difference is said (`json-malformed` cites RFC 8259).
  Confidence: low.

Ruling: keep as built (owner, 2026-12-23).

### R-44 An unexpected exception in a companion read

Should an unexpected exception (memory exhausted) in a companion read go to the
caller and fail the run?

- Built: Yes, on all three routes; the CLI's error handler reports it.
- Alternative: A coded `WARNING:` naming the file, a source outcome on it, and
  the model kept.
- Effect on output: Exit status and the SBOM in that failure.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- an unexpected exception is no property of the
  file; a `WARNING:` and a kept model would turn memory exhaustion into a quiet,
  different SBOM. The CLI's handler reports it. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-45 loom enrich reads none of the files

Should `loom enrich` read none of the companion files?

- Built: Yes (it used to read, warn and write nothing).
- Suggested alternative: Read them and write the facts into the fragment.
- Effect on output: Fragment content.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- the fragment holds no file and no fact of the
  model, so a read could only warn about content that reaches nothing.
  Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-46 Entries share the model's per-field limits

Do the entries of the files share the model's per-field limits and its `partial`
outcome, a cut hyperparameter being said in the model's own `over-cap` line?

- Built: Yes.
- Alternative: An outcome on the file.
- Effect on output: Where the cut is said.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- the limit is the model's per-field one and the
  entries are the model's fields; the key tables bound what a folder can add (17
  hyperparameters, three properties), so the case is rare. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-47 A blank hyperparameter string

Is a blank hyperparameter string kept as stated, while a blank name is no name?

- Built: Yes.
- Suggested alternative: Drop blank values.
- Effect on output: A hyperparameter entry.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: alternative (a blank value is absent, on both routes) --
  value-strength rule 1, which the owner ruled again on 2026-12-21 (step 8
  Q16, built by #795; `docs/stated-values.md`, #797): an empty or blank text
  is absent where the format gives it no meaning, and no config gives a blank
  `torch_dtype` one. Probed at HEAD: `"torch_dtype": ""` and
  `"hidden_size": "  "` are written as `ai_hyperparameter` entries of value
  `""` and `"  "`, while a blank `model_type` of the same file is already
  left out (`_stated`, `extract/ai_model/hf_config.py:194`). The Hub route
  keeps a blank value too (`_hub_config_fields.py:67`). `classify` has no
  hyperparameter row, so the reader decides (rule 1: per field). Confidence:
  medium.
  (re-checked 2026-12-22: was keep, high. The "absent against empty" rule of
  AGENTS.md is about `[]` and `{}`; for a text the owner's ruling of
  2026-12-21 says empty is absent.)

Ruling: B, a blank value is absent: no entry, no line (owner, 2026-12-23). Built
(#809).

### R-48 Wheel and sdist members

Are a wheel's or sdist's members not read as files beside a model (the old stack
did not either), so the precedence's `package-file` case has no writer?

- Built: Yes.
- Suggested alternative: Read them.
- Effect on output: Companion facts of packaged models.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- no route reads them today and the old stack did
  not; reading them is a feature with its own precedence case (`package-file`),
  to design when asked for. Confidence: medium.

Ruling: keep as built for now (owner, 2026-12-24).

### R-49 A link out of a clone

Does a link out of a clone say its `WARNING:`, list no file and leave no source
outcome (the reason `outside-project` has no writer on a model)?

- Built: Yes.
- Alternative: A source outcome `refused` / `outside-project`.
- Effect on output: One outcome.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- follows the owner's ruling of 2026-12-20 on
  links (slice 3): a link out of a clone is the host's file, said and not
  listed; an outcome would record a source the model does not have, under a word
  (`outside-project`) that names another boundary. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-50 A Git LFS pointer in a file's place

Is a Git LFS pointer in place of a companion file quiet?

- Built: Yes: no line and no outcome; nothing is parsed, and the file is listed
  with no digest and the reason.
- Alternative: A source outcome `unavailable` / `lfs-pointer` (registered, not
  written; `unavailable` is never recorded today, `outcome-unavailable`).
- Effect on output: One outcome.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- the file is listed with no digest and why
  (`_model_sidecars.py:249`), so the evidence is recorded; the outcome
  `unavailable` is never written by rule (`outcome-unavailable`,
  `core/claim/_check.py:428`). Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-51 A link under a companion file's name

Should a link under a companion file's name (`merges.txt -> /etc/passwd`) be
followed wherever it leads outside a clone, and listed with that file's hashes?

- Built: No (corrected 2026-12-21): since
  the owner's ruling of 2026-12-20 in slice 3 the link is confined as a model's
  own files are: listed with no digest, nothing read, one `WARNING:`
  (`file-unreadable/outside-model`; `link_out` in `extract/_model_sidecars.py`).
- Suggested alternative: Follow it wherever it leads (the behaviour before the
  ruling).
- Effect on output: A hash of a file outside the model's directory against none.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built (now confined) -- settled by the owner's ruling of
  2026-12-20 (slice 3, a link is hashed only where it stays) and built:
  `read_sidecar` asks `link_out` first (`extract/_model_sidecars.py:374`). The
  entry was stale and is corrected. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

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
- Recommended: keep as built -- memory is the file's bytes against some 600 MiB
  for a parse (never load whole structures), and seeded tests hold the count to
  a parser's; a duplicate key counted as written is a true count of what the
  file holds. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-53 tokenizer.json limits

Rule the limits on `tokenizer.json`: 64 MiB (the old stack's) and 16,777,216
tokens walked.

- Built: Built, not ruled; the count of arrays and objects was dropped with the
  parse.
- Alternative: Other bounds.
- Effect on output: Which files are read or refused.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: keep as built -- both bound the read, not the report (an
  over-limit file is `refused` and said); 64 MiB is above real files and the
  token limit bounds time at about 30 s. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-54 Companion file over the reader limit

Is a file beside a model over its limit said with the plain `[over-cap]` line,
its outcome's reason being `over-reader-model-limit`?

- Built: Yes (corrected 2026-12-21: the entry said the variant was used): the
  plain line, since the variant `over-cap/reader-model-limit`
  (`messages/_over_cap.py`) names a model and says "metadata not read". `main`
  says a reason over a setting's limit as that setting's variant elsewhere.
- Alternative: A second line in the variant for a file beside a model, or a
  reason of its own.
- Effect on output: One message code and its reference page.
- Source: [slice 4](../slice-4.md#awaiting-the-owner)
- Recommended: alternative (a second line in the variant) -- the outcome's
  reason is `over-reader-model-limit` while the line's code is the plain
  `[over-cap]` (probed: a 5 MiB `config.json`); code and reason should agree,
  since the catalogue is the contract with the skills. `message-codes-files.md`
  is at 27,862 bytes, so no split is needed first. Confidence: medium.

Ruling: alternative: the line has the code `over-cap/reader-model-limit` (owner,
2026-12-24).
