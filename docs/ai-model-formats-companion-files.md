---
Created: 2026-12-17
Last-Modified: 2026-12-17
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

| File | What is taken from it | Limit on what is parsed |
| :--- | :--- | :--- |
| `config.json` | Model type, architecture, selected hyperparameters | 4 MiB, 100,000 arrays and objects |
| `generation_config.json` | Selected generation settings | 4 MiB, 100,000 arrays and objects |
| `tokenizer_config.json` | The tokenizer's class | 4 MiB, 100,000 arrays and objects |
| `tokenizer.json` | The number of entries of the vocabulary | 64 MiB, 4,000,000 arrays and objects |
| `added_tokens.json`, `merges.txt`, `special_tokens_map.json`, `spiece.model`, `vocab.json` | Nothing: listed with its hashes only | none (never parsed) |

- **Where**: in the model file's own directory; for a model that is a
  directory (a SavedModel, an `.mlpackage`), in the directory that holds
  it. Never a parent directory or a subdirectory: either may hold another
  export of the model.
- **Which names**: a regular file of exactly that name. A directory, a
  FIFO or a dangling link under the name is no such file. In a project
  scan, only a file of the project's own file list. A symbolic link under
  the name is followed wherever it leads, as a Hugging Face cache links
  its `snapshots/` into `blobs/`: the file it leads to is parsed and
  listed with its hashes under the link's name, also when it lies outside
  the folder. Only a repository read from a Git URL is different: a link
  out of it is not followed.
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
  `scaler.pt`, `rng_state.pth`, `training_args.bin`, by those exact
  names). Such a file is listed as its own content states it, with no
  fact and no file from the folder. `loom enrich` reads none of the files
  either: its fragment holds no file and no fact of the model.
- **Every other model file of the folder** takes the folder's facts, two
  checkpoints in one folder too: the files do not say which one they
  describe.

A model in a format Pitloom
[has no reader for](ai-model-formats-unread.md) takes these facts too: they
are all its entry holds beyond its name, format and hashes.

## What is recorded

The model file's own statement stands. A file beside it fills only a field
the model file left absent; an empty value in the model file is a
statement, and stays.

| In the file | In the SBOM |
| :--- | :--- |
| `config.json` `model_type` | `ai_typeOfModel` (first entry); also the property `model_family` |
| `config.json` `architectures`, its first entry | `ai_typeOfModel` (second entry) |
| `config.json` `vocab_size`, `hidden_size`, `num_hidden_layers`, `num_attention_heads`, `num_key_value_heads`, `head_dim`, `intermediate_size`, `max_position_embeddings`, `torch_dtype`, `rope_theta`, `sliding_window`, `seq_length` | `ai_hyperparameter`, under the same key |
| `generation_config.json` `temperature`, `top_p`, `top_k`, `repetition_penalty`, `max_new_tokens` | `ai_hyperparameter`, under `generation.` and the key |
| `tokenizer_config.json` `tokenizer_class` | the property `tokenizer_class` |
| `tokenizer.json` `model.vocab` | the property `tokenizer_vocabulary_size`: the number of its entries, which Pitloom counts (`0` for an empty one) |

Only a value of the expected type is taken: a name is a string that is not
blank, a hyperparameter a string, a number or a boolean. A value of another
type, and a `null`, state nothing. A hyperparameter that is a blank string
is kept as it is stated; a blank name is not a name. Nothing else of the
tokenizer is written: not its maximum length, its special tokens or the
number of them.

- **The model family is always the folder's.** When the model file states
  a type of its own, `ai_typeOfModel` keeps the model file's and the
  property `model_family` still holds the folder's `model_type`: the two
  can differ in one SBOM, each with its own provenance entry.
- **The vocabulary size counts distinct entries.** A token written twice
  in `model.vocab` is one entry, as a JSON parser reads an object.
- **The entries share the model's limits.** What the files give counts
  toward the model's
  [per-field limits](ai-model-scan-limits-caps.md) with what the model file
  gave; an entry cut there is said in the model's own `over-cap` line and
  its outcome `partial`.

SPDX 3.0.1 has no property for a model family or for a tokenizer, so the
three properties are kept with the model's
[metadata as read](metadata-provenance-artifact-metadata.md), under those
names.

## The files in the SBOM

Each of the nine files that is there is a `software_File` the model's
package `contains`, in one relationship with the comment `Configuration
and tokenizer files of the model`, with its SHA-256 and SHA-512. The
hashes are of the whole file, whatever limit stopped its parse: hashing
has no size limit, and reads the file in pieces. In a project scan the
file's own element in the SBOM is used: no second one is made. A Git LFS
pointer in a file's place is not parsed; it is listed without hashes,
except in a project scan, where the project's own element of that file
carries the hashes of the pointer's text as for any other file of the
project.

## When a file gives nothing

The model is always listed. A file that is there and gave no fact is
recorded in the model's provenance as a
[source outcome](metadata-provenance-source-outcomes.md):

| The file | On stderr | Source outcome |
| :--- | :--- | :--- |
| does not parse as JSON (an empty file too), or its top level is no object | `WARNING:` [`json-malformed`](message-codes-text.md#json-malformed) | `failed`, reason `source-malformed` |
| is over a limit of the table above | `WARNING:` [`over-cap`](message-codes-files.md#over-cap) | `refused`, reason `over-reader-model-limit`; `Note` names the limit |
| cannot be read | `WARNING:` [`file-unreadable`](message-codes-files.md#file-unreadable) | `failed`, reason `file-unreadable` |
| is a link out of a repository read from a Git URL | `WARNING:` [`file-unreadable/outside-repository`](message-codes-files.md#file-unreadableoutside-repository) | none; the file is not listed |
| is a Git LFS pointer | nothing | none |
| holds a value of another type than expected | nothing | none: the file was read |

```text
WARNING: FILE=hf/config.json: not valid JSON for the model config; Expecting property name enclosed in double quotes: line 1 column 2 (char 1) [json-malformed]
WARNING: FILE=hf/config.json: larger than the 4194304-byte model-config cap; no fact read from it [over-cap]
```

```text
Source outcome/1: Source: config.json | Kind: companion-file | Container: hf | Outcome: failed | Reason: source-malformed
Source outcome/1: Source: config.json | Kind: companion-file | Container: hf | Outcome: refused | Reason: over-reader-model-limit | Note: model config, byte limit 4194304
```

The limits are fixed: no option raises them. The largest `config.json` on
the Hugging Face Hub are under 2 MB and the largest `tokenizer.json` about
33 MB, so a real file is under them. The limit of 4 MiB and 100,000 arrays
and objects was sized on `config.json` and binds `generation_config.json`
and `tokenizer_config.json` as well; a `tokenizer_config.json` opens one
object per added token, some thousands at most. A `[` or `{` inside a
string (a chat template, a token such as `[PAD]`) opens nothing and is
not counted.

Parsing a `tokenizer.json` takes memory in proportion to its entries: a
real one of 18 MB about 200 MiB, and a file built to sit at both limits up
to about 1 GiB while it is parsed. Nothing of the parsed file is kept
after its count is taken, so a scan of many folders needs no more than one
does.

A warning is said once per file in a run, however many model files of the
folder take its facts, and again in each later run of one process.
