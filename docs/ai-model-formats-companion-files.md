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
  scan, only a file of the project's own file list.
- **Which commands**: `loom model` on the file or its folder, `loom
  generate`, `loom project`, the Hatchling build hook, the library
  (`generate_model_sbom()`, `generate_project_sbom()`), and a model in a
  repository read from a [Git URL](git-urls.md#model-files).
- **Not read**: the files shipped beside a model inside a wheel or an
  sdist; the files beside a GGUF model, which states its own architecture
  and tokenizer (its folder's files describe the checkpoint it was
  converted from).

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
type, and a `null`, state nothing. Nothing else of the tokenizer is
written: not its maximum length, its special tokens or the number of them.

SPDX 3.0.1 has no property for a model family or for a tokenizer, so the
three properties are kept with the model's
[metadata as read](metadata-provenance-artifact-metadata.md), under those
names.

## The files in the SBOM

Each of the nine files that is there is a `software_File` the model's
package `contains`, in one relationship with the comment `Configuration
and tokenizer files of the model`, with its SHA-256 and SHA-512. The
hashes are of the whole file, whatever limit stopped its parse. In a
project scan the file's own element in the SBOM is used: no second one is
made. A Git LFS pointer in a file's place is listed without hashes and not
parsed. `loom enrich`, whose fragment holds no file of the model, reads
the facts and lists and hashes no file.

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
33 MB, so a real file is under them.
