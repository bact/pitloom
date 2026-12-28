---
Created: 2026-12-17
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# AI model formats, files beside a model

See also: [AI model formats](ai-model-formats.md) for what each model file
gives, [AI model formats, Hugging Face Hub](ai-model-formats-hugging-face.md)
for the same files read from the Hub, and
[Metadata provenance: AI model claims](metadata-provenance-model-claims.md#files-beside-a-model)
for the provenance entries.

Use this when a local model's SBOM holds a model type or hyperparameters
its file does not state, lists a `config.json` or a tokenizer file under
the model, or warns about one of those files.

## Which files are read

A model saved with `transformers` lies in a folder with its configuration
and its tokenizer. Pitloom reads those files for a model on disk:

| File | What is taken from it | Limit on what is read |
| :--- | :--- | :--- |
| `config.json` | Model type, architecture, selected hyperparameters | 4 MiB, 100,000 arrays and objects |
| `generation_config.json` | Selected generation settings | 4 MiB, 100,000 arrays and objects |
| `tokenizer_config.json` | The tokenizer's class and stated maximum length | 4 MiB, 100,000 arrays and objects |
| `tokenizer.json` | The number of entries of the vocabulary, counted without parsing the file | 64 MiB, and 16,777,216 tokens walked |
| `added_tokens.json`, `merges.txt`, `special_tokens_map.json`, `spiece.model`, `vocab.json` | Nothing: listed with its hashes only | none (never parsed) |

- **Where**: in the model file's own directory; for a model that is a
  directory (a SavedModel, an `.mlpackage`), in the directory that holds
  it. Never a parent directory or a subdirectory: either may hold another
  export of the model.
- **Which names**: a regular file of exactly that name. A directory, a
  FIFO or a dangling link under the name is no such file. In a project
  scan, only a file of the project's own file list. A symbolic link under
  the name is followed only where its file lies in the model's folder, or
  from a Hugging Face hub cache's `snapshots/` into its `blobs/`
  (`models--org--name/snapshots/<rev>/` into `models--org--name/blobs/`):
  the file it leads to is read and listed with its hashes under the
  link's name. A link out of the folder is listed with no hash, nothing is
  read from it, and one
  [`file-unreadable/outside-model`](message-codes-files.md#file-unreadableoutside-model)
  `WARNING:` says so. Where `models--org--name` or its `blobs/` is itself a
  link, the cache's exception does not hold: its links are listed with no
  hash, said in one
  [`file-unreadable/linked-hub-repo`](message-codes-files.md#file-unreadablelinked-hub-repo)
  `WARNING:` for the model instead. In a repository read from a Git URL a link out of
  the repository is not followed, nor listed.
- **Which commands**: `loom model` on the file or its folder, `loom
  generate`, `loom project`, the Hatchling build hook, the library
  (`generate_model_sbom()`, `generate_project_sbom()`), and a model in a
  repository read from a [Git URL](git-urls.md#model-files).
- **Not read**: the files shipped beside a model inside a wheel or an
  sdist; the files beside a GGUF model, which states its own architecture
  and tokenizer (its folder's files describe the checkpoint it was
  converted from); the files beside a file that is in a model format and
  is no model the folder describes: a NumPy file (`labels.npy`) and what
  a trainer saves beside a checkpoint (`optimizer.pt`, `scheduler.pt`,
  `scaler.pt`, `rng_state.pth` and `rng_state_<n>.pth`, in any letter
  case). Such a file is listed as its own content states it, with no
  fact and no file from the folder. `loom enrich` reads none of the files
  either: its fragment holds no file and no fact of the model.
- **A model whose own read gave nothing** takes the folder's facts, and
  lists its files, when the model file is sound: its format has no reader,
  its format's library is not installed, its reader is not run (a Git
  URL's repository), or it is a Core ML package whose model file is a Git
  LFS pointer. A model whose read failed (a broken or unreadable
  file, an unknown version, a library that is installed and fails to
  import) or that is over a limit takes nothing and lists none of them.
  The model's
  [source outcome](metadata-provenance-source-outcomes.md) says which:
  only reasons `no-reader`, `tool-missing`, `reader-not-run` and
  `lfs-pointer` take them.
- **Every other model file of the folder** takes the folder's facts, two
  checkpoints in one folder too: the files do not say which one they
  describe. So do `ema.pt`, an adapter's weights and a second
  checkpoint's file.

A model in a format Pitloom
[has no reader for](ai-model-formats-unread.md) takes these facts too: they
are all its entry holds beyond its name, format and hashes.

## What is recorded

The model file's own statement stands. A file beside it fills only a field
the model file left absent; an empty value in the model file is a
statement, and stays.

| In the file | In the SBOM |
| :--- | :--- |
| `config.json` `model_type` | `ai_typeOfModel` (first entry); also the property `loader_model_type` |
| `config.json` `architectures`, its first entry | `ai_typeOfModel` (second entry) |
| `config.json` `vocab_size`, `hidden_size`, `num_hidden_layers`, `num_attention_heads`, `num_key_value_heads`, `head_dim`, `intermediate_size`, `max_position_embeddings`, `torch_dtype`, `rope_theta`, `sliding_window`, `seq_length` | `ai_hyperparameter`, under the same key |
| `generation_config.json` `temperature`, `top_p`, `top_k`, `repetition_penalty`, `max_new_tokens` | `ai_hyperparameter`, under `generation.` and the key |
| `tokenizer_config.json` `tokenizer_class` | the property `tokenizer_class` |
| `tokenizer_config.json` `model_max_length` | the property `tokenizer_max_length`: a whole number of tokens; left out from 10^20 up, which the `transformers` library writes for "no limit" |
| `tokenizer.json` `model.vocab` | the property `tokenizer_vocabulary_size`: the number of its entries, which Pitloom counts (`0` for an empty one) |

Only a value of the expected type is taken: a name is a string that is not
blank, a hyperparameter a string that is not blank, a number or a boolean
(`0` and `false` are values), or a list of such values, kept in its order
(`num_attention_heads: [1, 2, 5, 8]`) and written as its JSON text
(`[1,2,5,8]`), the maximum
length a number (not a boolean). An empty list, a list that holds anything else (a `null`, a blank
string, a list, an object) and an object state no hyperparameter. A value of another
type, a `null` and a blank string (empty, or white space only) state nothing:
no entry, no claim and no line. The same rules hold for these files of a
[Hugging Face Hub model](ai-model-formats-hugging-face.md). Nothing else of
the tokenizer is written: not its special tokens or the number of them.

- **`loader_model_type` is always the folder's.** When the model file
  states a type of its own, `ai_typeOfModel` keeps the model file's and the
  property `loader_model_type` still holds the folder's `model_type`: the
  two can differ in one SBOM, each with its own provenance entry.
- **Why two words can differ.** `model_type` is the key by which a library
  such as `transformers` picks the code that loads the model; a model file's
  own type, or a GGUF file's `general.architecture`, is the word of that
  format or its tools. GGUF's `llama` also covers Mistral models, `qwen35`
  there is `qwen3_5` in `config.json`, and
  [TheBloke/Amber-GGUF](https://huggingface.co/TheBloke/Amber-GGUF) states
  `llama` where its `config.json` states `amber`. So an SBOM of a local GGUF
  file and one of the same model from the Hub can give different types.
- **The vocabulary size counts the entries as written.** The file is not
  parsed: its bytes are walked and the entries of `model.vocab` counted,
  so a token written twice is two entries (a JSON parser keeps one), and
  a second `model` or `vocab` replaces the first only when it is an array
  or an object. Only `model.vocab` at that place counts: a `vocab` key
  elsewhere, or the word inside a string, does not.
- **The entries share the model's limits.** What the files give counts
  toward the model's
  [per-field limits](ai-model-scan-limits-caps.md) with what the model file
  gave; an entry cut there is said in the model's own `over-cap` line and
  its outcome `partial`. A list keeps its first 1000 items.

SPDX 3.0.1 has no property for a loader's model type or for a tokenizer, so the
four properties are kept with the model's
[metadata as read](metadata-provenance-artifact-metadata.md), under those
names.

## The files in the SBOM

Each of the nine files that is there is a `software_File` the model's
package `contains`, in one relationship with the comment `Configuration
and tokenizer files of the model`, with its SHA-256 and SHA-512.
`config.json` and `generation_config.json` only describe the model, so the
package also has one `hasMetadata` relationship to those of them that are
listed, with the comment `Configuration files that describe the model`. The
other files have none: `tokenizer_config.json` describes the tokenizer. Both
relationships go by the file's name, not by what it holds: a `config.json`
that is another program's, a broken one and a Git LFS pointer have them too. The
hashes are of the whole file, whatever limit stopped its parse: hashing
has no size limit, and reads the file in pieces. In a project scan the
file's own element in the SBOM is used: no second one is made. A Git LFS
pointer in a file's place is not parsed; it is listed without hashes,
except in a project scan, where the project's own element of that file
carries the hashes of the pointer's text as for any other file of the
project.

## When a file gives nothing

The model is listed whatever its files give; only an error no reading
of a file can expect (a failure of Pitloom itself, out of memory) stops
the run, on every route alike. A file that is there and gave no fact is
recorded in the model's provenance as a
[source outcome](metadata-provenance-source-outcomes.md):

| The file | On stderr | Source outcome |
| :--- | :--- | :--- |
| does not parse as JSON (an empty file too), is over a limit of the parser (`JSON not parsed`: nested too deeply, an integer of too many digits), or its top level is no object; for `tokenizer.json`, is broken (see below) | `WARNING:` [`json-malformed`](message-codes-text.md#json-malformed) | `failed`, reason `source-malformed` |
| is not UTF-8 (but a config file in UTF-16 or UTF-32) | `WARNING:` [`file-unreadable/not-utf8`](message-codes-files.md#file-unreadablenot-utf8) | `failed`, reason `source-malformed` |
| is over a limit of the table above (for `tokenizer.json`, its bytes or the tokens walked) | `WARNING:` [`over-cap/reader-model-limit`](message-codes-files.md#over-capreader-model-limit) | `refused`, reason `over-reader-model-limit`; `Note` names the limit |
| cannot be read | `WARNING:` [`file-unreadable`](message-codes-files.md#file-unreadable) | `failed`, reason `file-unreadable` |
| is a link out of a repository read from a Git URL | `INFO:` [`git-link-unsafe`](message-codes-git.md#git-link-unsafe): the link is removed with the checkout's others, before any file is read | none; the file is not listed |
| is a Git LFS pointer | nothing | none |
| holds a value of another type than expected | nothing | none: the file was read |

```text
WARNING: FILE=hf/config.json: not valid JSON for the model config; Expecting property name enclosed in double quotes: line 1 column 2 (char 1) [json-malformed]
WARNING: FILE=hf/config.json: larger than the 4194304-byte model-config cap; no fact read from it [over-cap/reader-model-limit]
```

```text
Source outcome/1: Source: config.json | Kind: companion-file | Container: hf | Outcome: failed | Reason: source-malformed | Reason-Class: fault
Source outcome/1: Source: config.json | Kind: companion-file | Container: hf | Outcome: refused | Reason: over-reader-model-limit | Reason-Class: limit | Note: model config, byte limit 4194304
```

The limits are fixed: no option raises them. The largest `config.json` on
the Hugging Face Hub are under 2 MB and the largest `tokenizer.json` about
33 MB, so a real file is under them. The limit of 4 MiB and 100,000 arrays
and objects was sized on `config.json` and binds `generation_config.json`
and `tokenizer_config.json` as well; a `tokenizer_config.json` opens one
object per added token, some thousands at most. A `[` or `{` inside a
string (a chat template, a token such as `[PAD]`) opens nothing and is
not counted. In a config file saved as UTF-16 or UTF-32, which a JSON
parser also reads, every `[` and `{` byte counts, inside a string too.

A `tokenizer.json` is never parsed, so its count costs no memory beyond
the file's own bytes, whatever it holds. It must be UTF-8 (a byte order
mark is allowed): in UTF-16 or UTF-32 it gives no count, with
`file-unreadable/not-utf8`. Its bytes are checked as a parser checks them: each
string closed, with only the escapes JSON has and no control character;
its arrays and objects balanced and no more than 64 deep; no byte outside
a string that JSON text cannot hold there; nothing after the top level.
Inside `model.vocab`, and around it among the keys and values of
`model`, the grammar is checked too, as a parser reads it: a key, a colon
and a value, then a comma or the end; no comma leading, doubled or
trailing; each number and literal well formed. A file that fails a check
gives no count, never part of one. Elsewhere (inside another value of
`model`, or outside `model`) the grammar between the tokens is not
checked: a missing or stray comma or colon there, or a literal no parser
reads, is not noticed.

The time grows with the file's tokens (a string, or one bracket), so the
walk takes at most 16,777,216 of them: a file of real shape holds one for
about 7 bytes (some 10 million at the 64 MiB limit), a file built of
brackets one per byte. A file with more is refused with
[`over-cap/reader-model-limit`](message-codes-files.md#over-capreader-model-limit),
as one over the byte limit.

Measured on one machine, the process at its peak holds the interpreter
and the file's bytes and little more: 73 MiB for a real file of 15 MB,
124 MiB at most for a file at the 64 MiB limit. It takes 1 s for the real
file, 5 s for 64 MiB of numbers in the vocabulary, 15 to 20 s for a
vocabulary of the most work per token (empty strings or objects, short
keys), and at most about 30 s for any file (a `model` object holding
millions of short keys written in escapes, which reaches the token
limit). Nothing of a file is kept after its count is taken, so a
scan of many folders needs no more than one does.

A warning is said once per file in a run, however many model files of the
folder take its facts, and again in each later run of one process.
