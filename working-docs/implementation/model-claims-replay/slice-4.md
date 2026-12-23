---
Created: 2026-12-17
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 4: the files beside a model

See also: [README.md](README.md) (the decision log this page is part of),
[slice-4-verification.md](slice-4-verification.md) (the parity sweep, the
mutants and the measurements), [slice-3.md](slice-3.md) (the member files
and the grouping this slice builds on), [mapping.md](mapping.md),
[../../design/provenance-taxonomy/source.md](../../design/provenance-taxonomy/source.md#the-kind-companion-file-final-2026-12-17)
(the kind `companion-file` and its precedence),
[../../design/sbom-format-gaps-ai-models.md](../../design/sbom-format-gaps-ai-models.md)
(FG-34), and the user pages `docs/ai-model-formats-companion-files.md` and
`docs/metadata-provenance-model-claims.md`.

Slice 4 brings to `main`'s claim model what the old stack read from the
Hugging Face files beside a local model (old pull requests 589 and 620:
`extract/_hf_sidecar.py`, `extract/ai_model/tokenizer_facts.py`,
`core/tokenizer_metadata.py`, `assemble/spdx3/_ai_tokenizer.py`):

1. the facts of `config.json`, `generation_config.json`,
   `tokenizer_config.json` and `tokenizer.json`, each with a claim of the
   kind `companion-file` (its first writer);
2. each file read, and the other tokenizer files, as a file of the model
   with its hashes;
3. a source outcome, with a coded `WARNING:`, for a file that is there
   and gave nothing.

## What a document says now

| Case | What is written |
| --- | --- |
| a value a file states (`model_type`, a hyperparameter, `tokenizer_class`) | the field, and a claim `Source: <file> \| Kind: companion-file \| Location: #<JSON Pointer> \| Container: <folder> \| Asserter: originator \| Basis: declared` (left out at `detail = "minimal"`: the kind is transparent) |
| the vocabulary of `tokenizer.json` | the property `tokenizer_vocabulary_size`, the number of entries of `model.vocab`; claim `Asserter: sbom-tool \| Method: derived \| Technique: element-count \| Basis: measured`, `Location: #/model/vocab` (kept at `minimal`) |
| a fact with no SPDX property (model family, tokenizer class, vocabulary size) | a property of the model (`meta.properties` and `raw_metadata`), claim key `property.<name>`; in the `artifact-metadata` annotation |
| each of the nine file names that is there | a `software_File` the package `contains` (`Relationship-member-N`, comment `Configuration and tokenizer files of the model`), role `companion`; in a project the project's own file element |
| a file that is no JSON object, or cannot be read | `Outcome: failed \| Reason: source-malformed` (`file-unreadable`), source the file; `WARNING: ... [json-malformed]` (`[file-unreadable]`) |
| a file over a limit | `Outcome: refused \| Reason: over-reader-model-limit \| Note: <limit>`; `WARNING: ... [over-cap]` |
| the same files in a Git URL's clone | the same facts, `Kind: repository`, `Source` the file's path in the repository, `Container` its URL |
| a field the model file states, a file that is absent | nothing: no claim, no outcome |

## What the old stack read, and what became of each

The old stack read these files only for a model file on disk
(`loom model`, a project scan, a Git URL's clone), never for a GGUF file
and never for a member of a wheel or an sdist. This slice keeps that
reach, less the files a folder's config does not describe
([below](#which-file-a-folder-describes)) and less `loom enrich`.

| Old fact (source) | Old home | Now |
| --- | --- | --- |
| `model_type` (`config.json`) | `type_of_model` | kept, claim |
| `model_type` again | `ai_hyperparameter` `model_family` | kept as the property `model_family` (no SPDX home), claim `property.model_family` |
| `architectures[0]` | `architecture` | kept, claim, `Location: #/architectures/0` |
| twelve `config.json` keys (`vocab_size` ... `seq_length`) | `ai_hyperparameter` | kept, one claim each (`hyperparameter.<key>`) |
| five `generation_config.json` keys | `ai_hyperparameter` `generation.*` | kept, one claim each |
| `tokenizer_class` (`tokenizer_config.json`) | `ai_hyperparameter` `tokenizer.class` | kept as the property `tokenizer_class`, claim |
| number of `model.vocab` entries (`tokenizer.json`) | `ai_hyperparameter` `tokenizer.vocab_size` | kept as the property `tokenizer_vocabulary_size`, claim `derived` / `element-count` / `measured` |
| `model_max_length` (`tokenizer_config.json`) | `ai_hyperparameter` `tokenizer.*` | kept as the property `tokenizer_max_length`, claim (R-37, #000); no entry from 10^20 up |
| `bos_token`, `eos_token`, `unk_token`, `pad_token` (`tokenizer_config.json`) | `ai_hyperparameter` `tokenizer.*` | **not written** (the ruling keeps the tokenizer's class and vocabulary size) |
| tokenizer algorithm (`model.type`), `pre_tokenizer.type`, number of merges | `ai_hyperparameter` `tokenizer.*` | **not written** |
| number of added tokens; number of special ones | `ai_hyperparameter` `tokenizer.added_token_count`, `special_token_count` | **not written** (the count of special entries by the owner's ruling; the added count with it) |
| the seven tokenizer file names, hashed | `software_File` under "Tokenizer files of the model" | kept, role `companion`, with `config.json` and `generation_config.json` beside them |
| a GGUF file's own `tokenizer.*` keys | `ai_hyperparameter` | not this slice: read from the model file, not from a file beside it; `main` keeps the keys as properties (`property.tokenizer.ggml.tokens.length`) |

No file beside a model stated a parameter count in the old stack, and none
does here. The owner's ruling on a count stated in two places (both
written; a `basis-order` conflict when the bases differ, source order
when they are equal) therefore has no writer in this slice: nothing was
built in `core/field_conflict.py`.

## Old string to claim

| Old entry | Claim |
| --- | --- |
| `type_of_model: Source: Hugging Face model folder \| File: config.json \| Field: model_type \| Evidence: declared` | `type_of_model: Source: config.json \| Kind: companion-file \| Location: #/model_type \| Container: hf \| Asserter: originator \| Basis: declared` |
| `architecture: ... \| File: config.json \| Field: architectures \| Evidence: declared` | `... \| Location: #/architectures/0 \| ...` (the entry read, not the list) |
| `model_family: ... \| Field: model_type \| Evidence: declared` | `property.model_family: ... \| Location: #/model_type \| ...` |
| `hyperparameters.vocab_size: ... \| Field: vocab_size \| Evidence: declared` | `hyperparameter.vocab_size: ... \| Location: #/vocab_size \| ...` |
| `tokenizer.class: ... \| File: tokenizer_config.json \| Field: tokenizer_class \| Evidence: declared` | `property.tokenizer_class: Source: tokenizer_config.json \| ... \| Location: #/tokenizer_class \| ...` |
| `tokenizer.vocab_size: ... \| File: tokenizer.json \| Field: model.vocab \| Method: entry_count` | `property.tokenizer_vocabulary_size: Source: tokenizer.json \| Kind: companion-file \| Location: #/model/vocab \| Container: hf \| Asserter: sbom-tool \| Method: derived \| Technique: element-count \| Basis: measured` |
| (no record of a file that failed; a `WARNING:` only) | `Source outcome/1: Source: config.json \| Kind: companion-file \| Container: hf \| Outcome: failed \| Reason: source-malformed` |

## Mapping choices

Each choice with the alternative not taken; the unsettled ones are listed
again under [Awaiting the owner](#awaiting-the-owner).

- **The cascade is the old one: the model file first.** A file beside the
  model fills only a field its reader left absent (`None`, or a key not in
  its map); an empty value the model file states is a statement and
  stays. No claim is made for a value the folder did not give, and no
  conflict is recorded between the two: no fact of this slice is one the
  ruling wants written twice. *Not taken*: a conflict record whenever
  both state a type. The folder's `model_type` is still written as the
  property `model_family`, with its claim, when the model file states a
  type of its own: one SBOM can then hold `ai_typeOfModel: bert` (the
  model file's) and `model_family: gpt2` (the folder's). The disagreement
  itself has no record ([Awaiting the owner](#awaiting-the-owner)).
- **One claim per fact, built with `main`'s helpers.** A value taken as
  it is: `stated_claim` (`originator`, `declared`). The vocabulary size:
  `measured_claim` with `TECHNIQUE_ELEMENT_COUNT` (`sbom-tool`, `derived`,
  `measured`). This is the one derived value of the slice and it has one
  input, which Pitloom read in full; `measured_claim` gets its basis
  from `main`'s `core/claim/derived_basis.py` (#756), the weakest of its
  inputs, so `measured`. The count is Pitloom's own walk of the entries,
  not a number the file states, so the rule of #756 on a count taken as
  stated (`originator`, `stated-count`, `declared`) does not reach it: it
  stays `element-count`, `measured`. No file beside a model gives a
  count taken as it is: every other value is a stated value
  (`stated_claim`; a hyperparameter such as `vocab_size` is the value the
  config states, as on every reader's route).
- **The kind by place** is decided once, in `sidecar_folder`
  (`extract/_model_sidecar_folder.py`; the kind `companion-file` is final by
  the owner's ruling of 2026-12-17): `repository` inside
  `reading_remote_clone()`, else `companion-file`. A member of a
  directory-format model is not read by this slice (it is the directory's
  own content, slices 9 and 10), a wheel's or sdist's member is not read
  at all, and a card is not this slice's.
- **`Container`** goes through `source_path` (the label of
  `source_names`): the folder's path below the project a scan found it in,
  nothing for the project's own directory, and with no project (a model
  named on its own) a name alone. The name alone, not a path from the
  current directory, keeps one SBOM for `loom model .`, by name and by
  absolute path (`test_the_same_directory_spelt_three_ways_is_one_sbom`).
  Which name: the folder's as the caller named the model (`shown`'s
  parent) when that is not where the model is, else the folder's own on
  disk (`_folder_name`). The second review found
  `generate_model_sbom(<temp>/model.safetensors,
  shown="repo/hf/model.safetensors")` writing `Container: tmpXXXX`; it
  writes `hf` now, and a bare name (`shown="model.safetensors"` for a
  file elsewhere) names no folder (`test_model_sidecar_folder.py`). A Git
  URL's clone names the repository's URL and a project scan the path
  below the project, so neither had the leak.
- **Properties, not hyperparameters, for what has no SPDX home.** The
  model family, the tokenizer's class and the vocabulary size are no
  hyperparameters; `main` keeps such a fact as a property with a
  `property.<name>` claim. They are visible in the `artifact-metadata`
  annotation only. A property of the same name that the model file holds
  stands. *Not taken*: `ai_hyperparameter` keys as the old stack wrote
  them, visible on the element.
- **Which files are listed**: the four parsed ones and the five that are
  only hashed (`added_tokens.json`, `merges.txt`,
  `special_tokens_map.json`, `spiece.model`, `vocab.json`), as the old
  stack listed its seven tokenizer files, plus `config.json` and
  `generation_config.json`, since the ruling lists each file read. One
  role (`companion`), one relationship, one comment.
- **A file is there when its producer says so**: on disk a regular file
  of that exact name (slice 3's `beside()`), in a project scan a file of
  the build's list. A directory, a FIFO or a dangling link under the name
  is not there, quietly.
- **Outcomes.** No JSON object, or a `tokenizer.json` the walk cannot
  follow: `failed` / `source-malformed`. Not
  readable: `failed` / `file-unreadable`. Over a limit: `refused` /
  `over-reader-model-limit` with the limit in `Note`, since nothing of the
  file is parsed (not `partial`). The outcome is the file's own, on the
  model's record beside the model file's. A value of the wrong type is no
  failure of the source (`DEBUG`).
- **The `over-cap` line is the family's plain one**, `FILE=<path>:
  larger than the N-byte model-config cap; no fact read from it
  [over-cap]`. The variant `over-cap/reader-model-limit` names a model by
  its format and says "metadata not read", which is not true of a model
  whose config was too large.
- **Limits.** The three config files: slice 3's 4 MiB and 100,000 arrays
  and objects (the old stack: 16 MiB, no count), sized on `config.json`
  and binding the other two as well; a `tokenizer_config.json` built at a
  real size (8,000 added tokens, a 1.1 MB chat template holding 120,000
  brackets) is within them
  (`test_a_tokenizer_config_of_real_size_is_a_model_s_file_within_the_limits`).
  `tokenizer.json`: the old 64 MiB, and no count of its arrays and
  objects since the second review (it bounded the parse's memory; the
  walk below keeps nothing per array or object, only a nesting of at most
  64). The file is hashed in chunks whatever its size; hashing has no
  ceiling, as slice 3's `measure_file` has none.
- **`tokenizer.json` is walked, never parsed** (second review; was a
  full parse). `hf_tokenizer.count_vocabulary` walks the bytes once with
  one regular expression whose only repeated group is bounded (a string
  with escapes of more than 64 characters, or with more than 4,096
  escapes, is taken a bounded piece at a time), follows the nesting in a
  byte stack, and counts the entries of `model.vocab` at that exact place.
  Checked as a parser checks them: UTF-8 throughout (decoded a slice at a
  time, the text dropped), each string's escapes and control characters,
  the balance and kind of the brackets, every byte outside a string,
  nothing after the top level, and (third review) the whole grammar
  inside `model.vocab`: a small state machine per array or object there
  (`ai_model/_vocab_entries.py`) takes each token and what lies between
  (commas, colons, numbers, literals), so the count is of entries a
  parser reads and a vocabulary broken anywhere has none; the same
  machine follows `model`'s own keys and values (fourth review), so a
  stray byte at the vocabulary's edge gives none either. Not checked:
  the grammar between tokens elsewhere (inside another value of `model`,
  or outside `model`: a literal `tru`, a stray comma). A value of the top level, or of `model`, whose
  key is not looked for is walked on the fast path (no key decoded per
  bracket), and the walk stops at 16,777,216 tokens
  (`TOKENIZER_JSON_MAX_TOKENS`, `over-cap`, refused), which bounds the
  time at about 30 s on a loaded 4-core machine (fourth review: `model`
  holding short keys in escapes; 15 to 20 s for the worst vocabularies);
  a real file of the byte limit's size holds some 10
  million. A duplicate key counts as written (on the owner's list).
  Seeded agreement tests hold the count to
  `len(json.loads(raw)["model"]["vocab"])` on 6,000 random valid
  documents and give no count on any of 3,000 broken ones a parser
  refuses; scratch fuzzes of 250,000 of each found no difference. The
  measured cost and the broken-input sweep are in
  [slice-4-verification.md](slice-4-verification.md#what-reading-tokenizerjson-costs).
- **Read once per scan** (`SidecarCache`), so a checkpoint of many shards
  in one folder opens each file once and says a line about it once. The
  cache holds what a read returns: the facts kept (`JsonObject.keep`: a
  `ConfigFields`; the vocabulary's count), the digests and the outcome,
  never a document: a config file's is dropped inside `_parsed`, and a
  `tokenizer.json` is never parsed. A scan of
  20 folders with a 10.6 MiB `tokenizer.json` each peaked at 1,664 MiB
  while the cache held the documents; its peak is now that of one folder
  (`test_a_scan_s_memory_does_not_grow_with_the_folders_it_reads`).
- **No line is said once per process.** The warnings carry no `once` key:
  the cache gives one line per file and scan, and a second library or
  hook run in one process says its own
  (`test_each_run_in_one_process_says_its_warnings`).
- **`loom enrich` reads none of the files.** Its fragment holds no file
  and no fact of the model, so a read could only warn about a file whose
  content reaches nothing. `listed=False` (its one caller) now means no
  file beside the model is opened. *Not taken*: read and warn, write
  nothing (the first cut of this slice, and the old stack).
- **A bracket inside a string is not counted** toward the limit of arrays
  and objects (`hf_config.over_containers`, shared with slice 3's
  `is_model_config`). The plain count of the `[` and `{` bytes is kept as
  the fast path: it is never under the true count, so the strings are
  walked only when it is over the limit (worst case measured: 0.4 s for
  a 4 MiB config of short strings, on a loaded machine). A chat template
  therefore refuses no file. The strings are walked only in UTF-8 (with
  or without a byte order mark): in UTF-16 or UTF-32, which `json.loads`
  also reads, the byte `"` occurs inside characters, and the second
  review's 1.8 MB UTF-16 file counted 1 and parsed into 300,002
  containers. There the plain count stands, never under the true one.
- **Two parse failures have Pitloom's own words**: a nesting over the
  interpreter's recursion limit ("arrays and objects nested too deeply")
  and an integer over its digit limit ("an integer of too many digits"),
  whose own text is advice about `sys` settings.
- **The `no-reader` line says what is true at every exit**: "listed by
  its file and hashes; no fact taken from its content". A wheel's member
  takes nothing from a folder, so "and the files beside it only" was
  untrue there, and "only" is untrue where the folder gave facts.
- **A model with no reader, and a model directory, take the facts too**
  (the old stack did), and their text is then settled by the rules of a
  read model's (`settle_read_text`: a lone surrogate, the
  `field-not-recordable` notice). No entry cap: the key tables bound what
  a folder can give (17 hyperparameters, three properties).
- **What a read of a file beside the model raises unexpectedly** (no
  failure the read expects: memory exhausted) is no failure of the model
  file. The fill ran inside the model reader's broad guard, so under
  `ulimit -v` the model was reported `[model-unreadable]` and lost its own
  metadata; it now runs after the guard, so on all three routes (a read
  model, a model with no reader, a model directory) the exception goes to
  the caller and, from the CLI, to its error handler
  (`test_an_unexpected_failure_beside_the_model_is_not_the_model_s`).
  *Not taken*: a coded line naming the file, with an outcome; the other
  two routes have no guard to say it from.
- **The Hub route is not touched.** `remote/_hub_config_fields.py` keeps
  its own mapping and claims; the two share the key tables only
  (`HYPERPARAMETER_KEYS`, `GENERATION_KEYS`), and a drift test holds them
  to the same values and places on well-typed files
  (`test_the_hub_and_a_local_folder_keep_the_same_fields`).

## Which file a folder describes

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-39 ([formats
and readers: files beside a
model](open-rulings/formats-and-readers-companion-files.md)).

The first cut gave the folder's facts to every file of a model format in
it, GGUF excepted, as the old stack did: a NumPy `labels.npy` beside
`config.json` became `ai_typeOfModel: gpt2`, the originator's declared
statement, and so would a trainer's `optimizer.pt`.

- **What exists on `main`**: `format_roles.may_anchor` with
  `SELF_DESCRIBING_FORMATS` (through `_model_grouping.anchors`) says which
  *read* file the unread files of a folder are listed under. It admits
  every read format but GGUF, NumPy included, and it excludes the unread
  formats, of which `flax_model.msgpack` is plainly a model its folder's
  config describes. It cannot carry this rule without changing what
  grouping does, so it was not reused.
- **Built: the smallest true narrowing**, one predicate,
  `_model_sidecar_facts.config_describes(format, name)`, asked for a
  model file and a model directory alike: not a format of
  `NOT_DESCRIBED_FORMATS` (`SELF_DESCRIBING_FORMATS` and NumPy), nor a
  trainer's state (`is_training_state`: `optimizer.pt`, `scheduler.pt`,
  `scaler.pt`, `rng_state.pth` and `rng_state_<n>.pth`, compared
  case-folded). Such a file takes no fact and lists no file of the
  folder, and nothing is said, as for GGUF. `training_args.bin` was in the
  first list and is not now: it is a pickle no reader claims under
  `.bin` (sniffed as fastText or TensorFlow Lite only), so the rule could
  never reach it.
- **Before and after** (`replay/s4/q1/probe.py`: every fixture model file
  copied beside the fixture folder's files, the five trainer names, and
  every model file of the sweep's and the review's inputs): 133 files, of
  which 98 took facts before. Ten lost every fact and every listed file,
  and no other file changed: the four NumPy fixtures
  (`numpy/example-model-bundle.npz`, `example-model-v1.npy`, `-v2.npy`,
  `-v3.npy`), the review's `labels.npy`, and the five trainer names.
- Not narrowed: two checkpoints in one folder both take the facts; a
  pickle or joblib file beside a config does too, as do `ema.pt` and an
  adapter's weights; grouping still lets a NumPy file or `optimizer.pt`
  be the primary an unread file is listed under.
- **A model whose own read gave nothing** takes the folder's facts, and
  lists its files, when its source outcome leaves the file sound
  (`no-reader`, `reader-not-run`, `tool-missing`:
  `_model_sidecar_facts.SOUND_UNREAD`; R-40, #000), as a model with no
  reader always did. One that failed or was refused over a limit takes
  nothing.

## Names

| Old | Now |
| --- | --- |
| `extract/_hf_sidecar.py` | `extract/_model_sidecars.py` (the read), `extract/_model_sidecar_facts.py` (facts, claims, outcomes) |
| `extract/ai_model/tokenizer_facts.py`, `core/tokenizer_metadata.py`, `assemble/spdx3/_ai_tokenizer.py` | `extract/ai_model/hf_tokenizer.py` (one count); the files go through slice 3's `core/model_member.py` and `assemble/spdx3/_ai_member_files.py` |
| hyperparameter keys `model_family`, `tokenizer.class`, `tokenizer.vocab_size` | properties `model_family`, `tokenizer_class`, `tokenizer_vocabulary_size` |
| relationship comment "Tokenizer files of the model" | "Configuration and tokenizer files of the model" |

## Left for later slices

- Slices 5 and 6: the model card beside a local model, base models and
  their datasets.
- Slices 9 and 10: a member file of a directory-format model as its
  content (`artifact-content`, `Location` the member and a pointer).
- A parameter count stated by a file beside a model, with the
  `basis-order` conflict, when a reader of such a file exists.

## Awaiting the owner

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-37 to R-54
([formats and readers: files beside a
model](open-rulings/formats-and-readers-companion-files.md)); R-86, R-88 to R-89
([output shape](open-rulings/output-shape.md)).


- **Which tokenizer facts are kept.** Read literally, the ruling keeps
  the class and the vocabulary size; the maximum length, the algorithm,
  the pre-tokenizer, the special token texts and the counts of merges and
  of added entries are not written. *Alternative*: keep the stated ones
  (`declared`) and the counts (`measured`) as properties too; the Hub
  route still writes `extra_data.hf.tokenizer_max_length`.
- **Properties are visible in an annotation only.** *Alternative*:
  `ai_hyperparameter` keys, as the old stack, visible on the element and
  to a G7 reader of `ai_hyperparameter`.
- **`over-reader-model-limit` with the plain `[over-cap]`.** `main` says a
  reason over a setting's limit as that setting's variant. *Alternatives*:
  a second line in the variant for a file beside a model (the generated
  `message-codes-files.md` is at 29,972 of 30,000 bytes, so its topic
  must be split first), or a reason of its own.
- **`refused` for a file over a limit.** The ruling allows `partial` or
  `refused`; nothing of the file is parsed, so `refused` was taken.
- **A model's own type against the folder's.** When both state one,
  `ai_typeOfModel` is the model file's and the property `model_family` is
  still the folder's, each with its claim; nothing records that they
  disagree. *Alternatives*: a conflict record on the model; no
  `model_family` when the model file states a type.
- **Which file a folder describes** is a provisional rule
  ([above](#which-file-a-folder-describes)): NumPy and a trainer's state
  files take nothing, the trainer's by four names and one pattern
  (`rng_state_<n>.pth`), case-folded. *Alternatives*: one rule shared
  with grouping (a change to `may_anchor`, which would also stop such a
  file being a primary), or only the folder's primary taking the facts;
  the trainer's files as a pattern (`optimizer*.pt`, `scheduler*.pt`)
  rather than names, which would also catch a renamed model file.
- **A model whose own read gave nothing.** Ruled (R-40, built by #000):
  filled for a gated read and a missing library, not for a failed or
  refused read.
- **A folder's on-disk name in `Container` for a model named on its
  own.** Built: the caller's name for the model names the folder when it
  is not where the model is; otherwise the folder's own name; a bare file
  name (`m.safetensors`, `./m.safetensors`) names none, whatever the
  current directory (third review: it used to name the folder when run
  from inside it, so the `Container` depended on the working directory).
  *Alternatives*: always the caller's name, or no `Container` for a
  model named on its own.
- **A config's `NaN` and `Infinity`** (which `json.loads` reads) are
  recorded as stated hyperparameters, as on the Hub route, which shares
  the mapping. *Alternative*: drop a value that is no finite number, with
  an outcome on the file, on both routes.
- **The cap guard matches carriers by bare name across modules**
  (`tests/test_cap_warnings.py`: a name passed to `warn_over_cap` in one
  module makes every same-named value in any module a carrier). This is
  older than the slice; the second review extended the flow to returned
  values. *Follow-up*: scope the carriers per module, with imported
  names followed.
- **A config or tokenizer file not in UTF-8.** A config file in UTF-16
  or UTF-32 is parsed (`json.loads` reads it), its bracket count plain; a
  `tokenizer.json` in one gives no count with `json-malformed`, its line
  citing RFC 8259's UTF-8 rule. *Alternatives*: refuse a config file the
  same way, or walk a tokenizer file in any encoding a parser reads.
- **An unexpected exception in a read of a file beside a model** (memory
  exhausted) goes to the caller on all three routes, and from the CLI to
  its error handler, failing the run. *Alternative*: a coded `WARNING:`
  naming the file, with a source outcome on it, and the model kept.
- **A link under a file's name that leads outside the model** is confined
  as the model's own files are (`merges.txt -> /etc/passwd` is listed with
  no digest, nothing read, one `WARNING:` `file-unreadable/outside-model`;
  `link_out` in `extract/_model_sidecars.py`), since the owner's ruling of
  2026-12-20 in slice 3; awaiting a confirmation only
  ([R-51](open-rulings/formats-and-readers-companion-files.md#r-51-a-link-under-a-companion-files-name)).
- **`loom enrich` reads none of the files** (was: read, warn, write
  nothing).
- **The count of a vocabulary without a parse** (built in the second
  review, from the owner's alternative, provisionally). Consequences: a
  duplicate key counts as written (a parser keeps one); outside
  `model.vocab` and `model`'s own level the file is checked for its
  structure, not its grammar (inside them, whole); a second limit, 16,777,216 tokens walked, refuses a
  file a parser reads (one built of brackets, never a real one). Its
  memory is the file's bytes (124 MiB at most at the limit) and its time
  at most about 30 s (24 to 30 s measured for the worst shape found). *Alternatives*: the interim limits (40 MiB and
  1,000,000 arrays and objects with a full parse, about 600 MiB); the
  grammar checked over the whole file (every token through the state
  machine, so slower per token, and the token limit lower to keep the
  same bound).
- **The entries of the files share the model's per-field limits** and
  its `partial` outcome: a hyperparameter cut there is said in the
  model's own `over-cap` line. *Alternative*: an outcome on the file.
- **A blank hyperparameter string.** Ruled (R-47, built by #000): absent,
  as a blank name is, on both routes. A non-empty list of scalars is a
  stated value on both; an empty list, a list holding anything else and an
  object are not.
- **`config.json` is opened twice in a project scan**: once by slice 3's
  grouping evidence (`is_model_config`, a yes or no) and once here. The
  two reads share no bytes; sharing them means the evidence keeping the
  parsed fields, which was left.
- **A wheel's or sdist's members** are not read as files beside a model
  (the old stack did not either), so the precedence's `package-file` case
  has no writer.
- **A link out of a clone** says its `WARNING:` and leaves no source
  outcome: the reason would be `outside-project`, which has no writer on
  a model yet. The file is not listed.
- **A Git LFS pointer in a file's place** is quiet. *Alternative*: a
  source outcome `unavailable` / `lfs-pointer` (registered, not written).
- **`contains` for a config file.** SPDX 3.0.1 has `hasMetadata`, whose
  meaning fits `config.json` and not a vocabulary; one relationship type
  for all nine files was kept (FG-34); since R-86 (#000) `config.json` and
  `generation_config.json` have a `hasMetadata` beside it.
- **The limits on `tokenizer.json`** (64 MiB, the old stack's, and
  16,777,216 tokens walked, set in the third review) are not ruled; its
  count of arrays and objects was dropped with the parse.
