---
Created: 2026-12-17
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay, slice 4: the files beside a model

See also: [README.md](README.md) (the decision log this page is part of),
[slice-3.md](slice-3.md) (the member files and the grouping this slice
builds on), [mapping.md](mapping.md),
[../../design/provenance-taxonomy/source.md](../../design/provenance-taxonomy/source.md#the-kind-companion-file-provisional-2026-12-15)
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
| `model_max_length`, `bos_token`, `eos_token`, `unk_token`, `pad_token` (`tokenizer_config.json`) | `ai_hyperparameter` `tokenizer.*` | **not written** (the ruling keeps the tokenizer's class and vocabulary size) |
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
  input, which Pitloom read in full, so "the weakest basis of its inputs"
  is `measured` by inspection; the spot is `_fill_vocabulary` in
  `extract/_model_sidecar_facts.py`, where a helper that computes the
  weakest basis belongs once `main` has one. The count is Pitloom's own
  walk of the entries, not a number the file states, so the ruling of
  2026-12-17 on a count taken as stated (`originator`, `stated-count`,
  `declared`) does not reach it: it stays `element-count`, `measured`.
- **The kind by place** is decided once, in `sidecar_folder`
  (`extract/_model_sidecars.py`; the kind `companion-file` is final by
  the owner's ruling of 2026-12-17): `repository` inside
  `reading_remote_clone()`, else `companion-file`. A member of a
  directory-format model is not read by this slice (it is the directory's
  own content, slices 9 and 10), a wheel's or sdist's member is not read
  at all, and a card is not this slice's.
- **`Container`** goes through `source_path` (the label of
  `source_names`): the folder's path below the project a scan found it in,
  nothing for the project's own directory, and with no project (a model
  named on its own) the folder's name alone. The name alone, not a path
  from the current directory, keeps one SBOM for `loom model .`, by name
  and by absolute path (`test_the_same_directory_spelt_three_ways_is_one_sbom`).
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
- **Outcomes.** No JSON object: `failed` / `source-malformed`. Not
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
  `tokenizer.json`: the old 64 MiB, and 4,000,000 arrays and objects,
  new. The file is hashed in chunks whatever its size; hashing has no
  ceiling, as slice 3's `measure_file` has none.
- **What the parse of `tokenizer.json` costs** (process peak, CPython
  3.13, Linux, through `read_sidecar`; scripts in the scratch folder
  `replay/s4/mem/`): 236 MiB for a file of real shape (18 MB: 256,000
  entries, 500,000 merges); 861 MiB for a file at both limits (4,000,000
  arrays of two short strings, the rest vocabulary); 1,031 MiB for 64 MiB
  of the shortest distinct entries (6.2 million). The count of arrays and
  objects keeps a file of empty arrays (1.5 GiB) under that; it does not
  bound a file of entries. The first cut of this page said "about
  400 MiB", which was the parse's own allocation without the file's
  bytes and the interpreter, on a lighter shape.
- **Read once per scan** (`SidecarCache`), so a checkpoint of many shards
  in one folder opens each file once and says a line about it once. The
  cache holds what a read returns: the facts kept (`Limits.keep`: a
  `ConfigFields`, the vocabulary's count), the digests and the outcome,
  never the parsed document, which is dropped inside `_parsed`. A scan of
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
  walked only when it is over the limit (worst case measured: 1.7 s for
  64 MiB of short strings). A chat template or a vocabulary of `[PAD]`
  tokens therefore refuses no file.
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
- **The Hub route is not touched.** `remote/_hub_config_fields.py` keeps
  its own mapping and claims; the two share the key tables only
  (`HYPERPARAMETER_KEYS`, `GENERATION_KEYS`), and a drift test holds them
  to the same values and places on well-typed files
  (`test_the_hub_and_a_local_folder_keep_the_same_fields`).

## Which file a folder describes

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
  `_model_sidecar_facts.config_describes(format, name)`: not a format of
  `NOT_DESCRIBED_FORMATS` (`SELF_DESCRIBING_FORMATS` and NumPy), nor a
  name of `TRAINING_STATE_NAMES` (`optimizer.pt`, `scheduler.pt`,
  `scaler.pt`, `rng_state.pth`, `training_args.bin`, exact names). Such a
  file takes no fact and lists no file of the folder, and nothing is
  said, as for GGUF.
- **Before and after** (`replay/s4/q1/probe.py`: every fixture model file
  copied beside the fixture folder's files, the five trainer names, and
  every model file of the sweep's and the review's inputs): 133 files, of
  which 98 took facts before. Ten lost every fact and every listed file,
  and no other file changed: the four NumPy fixtures
  (`numpy/example-model-bundle.npz`, `example-model-v1.npy`, `-v2.npy`,
  `-v3.npy`), the review's `labels.npy`, and the five trainer names.
- Not narrowed: two checkpoints in one folder both take the facts; a
  pickle or joblib file beside a config does too; grouping still lets a
  NumPy file or `optimizer.pt` be the primary an unread file is listed
  under.

## Names

| Old | Now |
| --- | --- |
| `extract/_hf_sidecar.py` | `extract/_model_sidecars.py` (the read), `extract/_model_sidecar_facts.py` (facts, claims, outcomes) |
| `extract/ai_model/tokenizer_facts.py`, `core/tokenizer_metadata.py`, `assemble/spdx3/_ai_tokenizer.py` | `extract/ai_model/hf_tokenizer.py` (one count); the files go through slice 3's `core/model_member.py` and `assemble/spdx3/_ai_member_files.py` |
| hyperparameter keys `model_family`, `tokenizer.class`, `tokenizer.vocab_size` | properties `model_family`, `tokenizer_class`, `tokenizer_vocabulary_size` |
| relationship comment "Tokenizer files of the model" | "Configuration and tokenizer files of the model" |

## What differs from the old branches

A user of the old stack tip sees, on the same inputs:

1. **Provenance in claim form**, and at `detail = "minimal"` only the
   count's claim: the plain statements of a file beside the model are
   left out, as those of a Hub repository's file are.
2. **Thirteen `ai_hyperparameter` keys are gone**: `model_family` and
   `tokenizer.class` / `tokenizer.vocab_size` are properties now; the
   other ten `tokenizer.*` keys are not written (table above).
3. **Two more files listed**: `config.json` and `generation_config.json`.
4. **A source outcome** for a file that gave nothing; the old stack said
   the `WARNING:` only.
5. **A config file between 4 MiB and 16 MiB**, or of more than 100,000
   arrays and objects, gives no fact and says `[over-cap]`.
6. **A Git LFS pointer in the place of a parsed file** is quiet and
   listed without hashes (in a project scan the project's own element
   of the file has the pointer text's); the old stack said
   `[json-malformed]`.
7. **A directory under a file's name** is quiet; the old stack said
   `[file-unreadable]` ("not a regular file").
8. **A NumPy file and a trainer's state files** take nothing from the
   folder ([above](#which-file-a-folder-describes)).
9. **`loom enrich`** reads no file beside the model; the old stack read
   them, could warn, and wrote nothing of them.
10. **A bracket inside a string** no longer counts toward the limit of
    arrays and objects, in `is_model_config` too.

Unchanged, and checked by the sweep: which files are models, names,
hashes, purls, `ai_typeOfModel`, the kept hyperparameters with their
values (also `NaN`, `INF`, a boolean), exit codes.

## The parity sweep

33 runs through the old stack tip and this tree (`loom model` on a file
and on a folder, `generate`, `project`, `wheel`, `enrich`): a folder with
every file; with none; with each file empty; malformed (cut, no object,
not UTF-8, a byte order mark); values of wrong types; a `config.json` of
5 MiB, of 17 MiB and of over 100,000 arrays; a `tokenizer.json` of 65 MiB; a
Unigram vocabulary (a list); a directory and a dangling link under
`config.json`; a Git LFS pointer as `tokenizer.json`; a GGUF file, a
TensorFlow Lite file and a SavedModel beside the files; two model files in
one folder; a card beside them; a project and its wheel holding five of
these folders; two runs at `detail = "full"`. Compared per run: exit code,
stderr codes by file, each AI package's facts with its hyperparameters key
by key, file elements, relationships.

- 1 run is equal on every point: the folder with no file.
- The wheel differs only in the code of its two `INFO:` lines, which
  `main` renamed (`reader-missing` to `no-reader`; so do the other seven
  runs with a model that has no reader): its members' files are read by
  neither tree. `enrich` differs only in one `INFO: [field-not-recordable]`
  the old stack said for an architecture its fragment did not hold (point
  9): the fragment is the same.
- 30 runs differ, each only in the points 1 to 7 above. Beyond points 1
  to 3, which every run with a file shows: the two over-limit configs
  (point 5: no `ai_typeOfModel`, one more `WARNING:`), the pointer (6),
  the directory (7), and the runs with a failed file (4).
- Re-run after the review's fixes: the output is the earlier one but for
  the renamed code and the `enrich` line. No sweep input holds a NumPy
  file or a trainer's file; those are in the before-and-after probe
  ([above](#which-file-a-folder-describes)).
- `loom model` on the GGUF folder differs by the GGUF file's own
  `tokenizer.*` hyperparameters, which are `main`'s reader's and not this
  slice's (table above).
- No run differs in exit code, in which models exist, or in a kept
  value.
- Not in the sweep: a Git URL's clone (no network, and the old tree's
  clone route differs); its kind and its link rule are held by tests
  (`test_in_a_git_url_s_clone_the_files_are_the_repository_s`,
  `test_a_link_out_of_a_clone_is_not_followed`).

The script, inputs and output are kept outside the repository, in a
scratch folder (`replay/s4/sweep/`: `mk_inputs.py`, `sweep.sh`,
`compare2.py`, `sweep-diff.txt`).

## Mutants tried by hand

40 mutants, each applied in a scratch copy of the tree and run against
`tests/extract/model_sidecars/`, `tests/extract/ai_model/test_hf_config_fields.py`,
`test_hf_tokenizer.py` and `tests/extract/scanner/test_scanner_unread_formats.py`.

- **37 killed at the first run**: the cascade (an empty statement of the
  model file no longer stands, for the type and for the architecture; a
  hyperparameter overwritten; a property checked in `properties` only and
  in `raw_metadata` only); the vocabulary's claim made a plain statement;
  the self-describing check removed; `listed` ignored; `companion-file` in
  a clone, and the clone's label the bare name; `NAMELESS` kept as a
  container; the pointer without its `#`; `>` to `>=` on the byte limit
  and on the count of arrays and objects; `refused` to `failed`; a file
  that is no object accepted; the Git LFS check removed; `present`
  ignored; the last architecture for the first; any value for a scalar; a
  blank `model_type` kept; the `generation.` prefix dropped; a list
  vocabulary not counted; a directory under a name listed; a link out of
  a clone made an outcome; a missing file made a failure; the digests a
  producer holds ignored; the cache not kept; the outcome of a failed
  file dropped; a file that cannot be opened not listed; a file over the
  limit not listed; the role `weights`; the claim field of a
  hyperparameter without its key; the fill removed from the scanner, from
  a model with no reader and from a model directory; the project's
  directory not passed as the root.
- **Survived, test added**: hashing only the bytes read for the parse
  (the file over the limit was one byte over; a file far over it is
  hashed and compared now); the member files left unsorted (the order is
  asserted on a model directory, which has files of two roles).
- **Survived, equivalent, code removed**: an `lexists` probe before a
  read in `SidecarCache.read`; the read of a name that is not there is
  quiet by itself (`test_an_absent_file_is_quiet`).

After the review, 26 more (run with `-o pythonpath=<copy>/src`, which
the repository's `pythonpath = ["src"]` otherwise overrides):

- **The review's eight**, five of which had survived: a truthy first
  `architectures` entry that is no string; the cache keyed by name; the
  text settling removed on the no-reader file and on the directory
  route; digests taken from a producer that holds no SHA-512; the LFS
  check in the hash removed; the fill moved after the cut; a directory's
  own folder read for its parent's. All die now.
- **Eighteen on the fixes**: NumPy and the trainer names described;
  `enrich` reading on each of three routes; the interpreter's text in
  the two parse failures; the document kept in place of its facts; the
  strings counted; an escaped quote closing a string; a pointer asked of
  any length; a problem listing a directory; `once` given back to two
  lines; one file's hyperparameters replacing another's; a buffer of the
  limit's size; a file that grew not read on. 17 died at once; the walk
  that does not stop at the limit survived and its test was corrected.

## Left for later slices

- Slices 5 and 6: the model card beside a local model, base models and
  their datasets.
- Slices 9 and 10: a member file of a directory-format model as its
  content (`artifact-content`, `Location` the member and a pointer).
- A parameter count stated by a file beside a model, with the
  `basis-order` conflict, when a reader of such a file exists.

## Awaiting the owner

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
  ([above](#which-file-a-folder-describes)): NumPy and five trainer file
  names take nothing. *Alternative*: one rule shared with grouping (a
  change to `may_anchor`, which would also stop such a file being a
  primary), or only the folder's primary taking the facts.
- **A link under a file's name is followed wherever it leads** outside a
  clone (`merges.txt -> /etc/passwd` is listed with that file's hashes):
  the open point of slice 3's `measure_file`, unchanged here.
- **`loom enrich` reads none of the files** (was: read, warn, write
  nothing).
- **The memory a `tokenizer.json` at its limits takes** (up to about
  1 GiB while parsed, measured above). *Alternatives*: a lower byte limit
  (40 MiB still holds the largest real file, about 33 MB); a count of the
  vocabulary without a full parse.
- **The entries of the files share the model's per-field limits** and
  its `partial` outcome: a hyperparameter cut there is said in the
  model's own `over-cap` line. *Alternative*: an outcome on the file.
- **A blank hyperparameter string is kept** (a scalar as stated), where a
  blank name is no name. **Duplicate vocabulary keys collapse** in the
  parse before the count.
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
  for all nine files was kept (FG-34).
- **The limits on `tokenizer.json`** (64 MiB; 4,000,000 arrays and
  objects) are chosen from the measurements above, not ruled.
