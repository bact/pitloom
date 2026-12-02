---
Created: 2026-11-26
Last-Modified: 2026-12-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# AI model formats, Hugging Face Hub

See also: [AI model formats](ai-model-formats.md) for local model files, and
[AI model formats, fields read](ai-model-formats-fields.md#where-each-field-goes)
for where each value lands.

How Pitloom reads a model from the Hugging Face Hub by its URL or model ID,
and the Hugging Face config files beside a local model file.

## Hugging Face Hub models

Pass a Hugging Face Hub URL or a bare model ID instead of a local file --
no download required for the SBOM itself (needs
`pip install pitloom[huggingface_hub]`):

```bash
loom model https://huggingface.co/mistralai/Mistral-7B-v0.1
loom model Qwen/Qwen3-235B-A22B
```

The `www.huggingface.co` and `hf.co` forms, `http://` and any case of the host
are read as `https://huggingface.co/...`, with one `INFO:` line saying so
([`target-ambiguous/hf-url`](message-codes-targets.md#target-ambiguoushf-url)):
`INFO: URL=<url>: read as Hugging Face model <target> [target-ambiguous/hf-url]`.
A page URL of a model with a one-part id (`https://hf.co/gpt2/tree/main`,
or another page kind: `blob`, `resolve`, `commit`, `commits`, `discussions`,
`edit`, `raw`, `blame`, `settings`, with a part after it) names that model,
here `gpt2`; with nothing after the page kind it is read as a two-part id. A
bare ID is `owner/name`, and is read as one only when no local path of that
name exists (a dangling symbolic link is a local path).

The model's `name` in the SBOM is its whole ID as given (`owner/name`, or the
one part of a one-part id), so two owners' models of one name are two models
with two spdxIds.

An ID follows the Hub's own rule (as `huggingface_hub` checks it): each part
is 1 to 96 of `A-Z`, `a-z`, `0-9`, `_`, `.`, `-`, starts and ends with a
letter, digit or `_`, holds no `--` or `..`, and does not end in `.git`. A
URL naming another ID is refused before any request
([`hf-url-invalid`](message-codes-targets.md#hf-url-invalid)); a bare name
breaking the rule (`a/b--c`) is read as a local path.

A model the Hub does not know is an error: nothing is fetched, no SBOM is
written, exit 1
([`input-not-found/hub`](message-codes-targets.md#input-not-foundhub)). Without
a token the Hub answers a private model the same way, so the line ends with
the remedy. For an ID it also says no local path of that name exists:

```text
ERROR: loom model: target not found: '<id>' is no local path, and the Hugging Face Hub knows no model <url>; if it is private, set HF_TOKEN to a token with access, or run 'hf auth login' [input-not-found/hub]
ERROR: loom model: URL=<url>: the Hugging Face Hub knows no such model; if it is private, set HF_TOKEN to a token with access, or run 'hf auth login' [input-not-found/hub]
```

`loom generate` and the library (`generate()`, `generate_model_sbom()`) refuse
it the same way. A page that needs a login (`https://hf.co/gpt2/settings`) is read as
the model `gpt2/settings` and refused so.

This reads the model card, `config.json`, `tokenizer_config.json`,
`generation_config.json` and the Hub's model information, and produces an
`ai_AIPackage` as in the tables in
[What each format holds](ai-model-formats-fields.md#what-each-format-holds).

Those files (and a licence file, and each listed dataset's card) are
downloaded at the revision the Hub's model information names, from the Hub
(`huggingface.co`) and its CDN (`cdn.hf.co` or a host under it, https on the
default port) only, into a temporary directory removed afterwards; none goes
to the `huggingface_hub` cache. Each is capped at the smaller of
`--max-download-bytes` (`max-download-bytes`, 512 MiB by default) and its own
cap (`config.json`, `tokenizer_config.json` and `generation_config.json`
16 MiB; a model or dataset card 1 MiB; a licence file 256 KiB), counted on
the bytes received, and read within 120 s per file; a file over the cap or
the time is left out with a `WARNING:` naming the cap
([`over-cap`](message-codes-files.md#over-cap)) and the rest is read. A local card
over 1 MiB still has its frontmatter read when that closes within the first
MiB; a Hub card over 1 MiB is not downloaded. A Hugging
Face token (`HF_TOKEN`, or the stored `hf auth login`) is sent to the Hub
only, never to the CDN a file is redirected to. With `huggingface_hub`'s
`HF_ENDPOINT` set to another Hub (a mirror), the files are asked of that Hub
instead of `huggingface.co`, the token sent to it only, with an `INFO:`
([`url-moved/hf-endpoint`](message-codes-network.md#url-movedhf-endpoint)); an
`HF_ENDPOINT` that is not https (or holds credentials, a query or a fragment)
is refused, so the token never goes over plain http: nothing is asked of the
Hub (no file, no model or dataset information), the SBOM
holds the model's id and URL only, with one `WARNING:`
([`url-unsafe/hf-endpoint`](message-codes-network.md#url-unsafehf-endpoint)).
`https://HuggingFace.co/` and the port 443 count as the default Hub. A file the
repository does not hold is skipped silently; any other failed download (a
file of a gated repository read without access, a network failure, a
timeout, a server error, a redirect elsewhere) leaves that file out with a `WARNING:`
carrying the code a Git or PyPI URL fails with
([`download-network-failed`](message-codes-network.md#download-network-failed),
[`download-timeout`](message-codes-network.md#download-timeout),
[`url-unsafe`](message-codes-network.md#url-unsafe)). `--offline` refuses the model
([`offline-unusable`](message-codes-network.md#offline-unusable)), and with
`huggingface_hub`'s `HF_HUB_OFFLINE` set no file is downloaded (one
`WARNING:` each). The Hub's model and dataset information (the model
information also lists the repository's files) are `huggingface_hub`
requests, each with a 30-second socket timeout (per connect or read, no total
deadline), and pass through neither the cap nor the library's `check_url=`,
which every file download does.

`huggingface_hub` also makes one request of its own, which Pitloom does not
ask for and does not read: on the first Hub request of a process it asks the
Hub (`HF_ENDPOINT`, if set) for `/api/agent-harnesses`, a list it uses to tell
whether an AI coding agent runs it, for its own user agent. It sends no token
with it, waits 3 seconds at most, and keeps the answer in
`.agent_harnesses.json` under `HF_HOME` for 24 hours. It is not made with
`HF_HUB_OFFLINE` set, and `HF_HUB_DISABLE_TELEMETRY=1` stops it for Pitloom's
requests (seen with `huggingface_hub` 2.2.0 and 2.4.0).

A failed model or dataset information request is one `WARNING:` that says
what is lost, with the same codes: a request that failed or timed out
(`download-network-failed`, `download-timeout`), `HF_HUB_OFFLINE`
(`offline-unusable`), or an answer that could not be read
([`hub-response-invalid`](message-codes-network.md#hub-response-invalid)):
`WARNING: URL=<url>: the Hub's answer could not be read (<failure>); <outcome>
[hub-response-invalid]`. A model whose information failed keeps its id and
URL and has no author, version, dates, tags or parameter count from the Hub,
and no licence file is looked for, since only the information lists them.

A model read with no revision (the information failed, or the Hub, a mirror
say, stated none) has its files read at the default branch as it is at the
time of the run, which can change between runs. One `WARNING:` says so, once
per read of a model, however many files are read
([`hub-revision-unpinned`](message-codes-network.md#hub-revision-unpinned)):
`WARNING: URL=<url>: the Hub stated no revision; files are read at the default
branch as it is now [hub-revision-unpinned]`. No file is read, and this line is
not said, with the Hub refused (`--offline`, a refused `HF_ENDPOINT`) or
`HF_HUB_OFFLINE` set. There is no option to pin the revision: for a repeatable
result, download the repository at a commit and run `loom model` on the local
copy.

A URL naming a revision other than `main` (`/tree/<rev>`, `/blob/<rev>/<file>`,
`/commit/<sha>` and the other page kinds but `discussions` and `settings`) is
still read at the default branch: the revision is not honoured yet. One
`WARNING:` says so before anything is fetched, online or offline
([`hub-revision-unpinned/url`](message-codes-network.md#hub-revision-unpinnedurl)):
`WARNING: URL=<url>: the URL names the revision <ref>; files are read at the
default branch [hub-revision-unpinned/url]`.

It never opens a model file of the repository, so it reads no per-file
metadata and no hash: a repository whose weights are a `.keras` file gets an
SBOM from its card and configuration files, with no Keras-derived field, no
format and no file entry. Reading the archive's members over HTTP range
requests would be a partial download of the file from the Hub's storage hosts,
which Pitloom does not do. To get a model file's fields, download it and run
`loom model <file>`; for a model file in a Git repository, give its Git URL
(see [SBOM from a Git URL](git-urls.md#model-files)).

For each dataset the model card lists (`datasets:`, else the Hub's
`dataset:*` tags) that is a Hub repository id, Pitloom also reads that
dataset's own card and repository information, the first 20 datasets only. A dataset listed twice (a Hub id is
case-insensitive, so `O/D` is `o/d`) is one dataset, and a card lists at most
1000, with one `WARNING:` when it lists more:

| Dataset field | From | Provenance `Field:` |
| :------------ | :--- | :------------------ |
| licence | the card's `license`; for `other`, its `license_name` and `license_link` (name first, as `name (link)`; a name that reads as an SPDX licence is used alone unless the link reads as a different one, so `apache-2.0` with the Apache link gives `Apache-2.0`; with no name, the link; a name that does not read, such as `Modified MIT License`, keeps its link); `unknown`, `N/A`, `NOASSERTION` or an `other` with no real name or link give none; a list of several gives one `hasDeclaredLicense` each, in order, and a package comment that the card does not say whether they combine as AND or OR | `dataset card license` |
| description | the card's first prose paragraph; a table of contents, key lines (`**Paper:** [...]`), badges, HTML, tables and code blocks are passed over | `dataset card` |
| keywords (not written: SPDX 3.0.1 has no dataset keyword property) | the card's `tags` | `dataset card tags` |
| version | the repository's commit hash | `dataset_info sha` |
| creator (`publishedBy`) | the repository owner | `dataset_info author`, `Method: repository_owner` |

A field the dataset does not state is left out. A failed request (a network
error, a gated, private or deleted dataset) is one `WARNING:` naming the
dataset's page and what is not recorded, as for a model
(`WARNING: URL=<url>: <failure>; <outcome> [download-network-failed]`; never a
path in the local cache); the dataset keeps its name and download URL. A card
that cannot be read or parsed is one `WARNING:` of its own, as a local card is.
These requests run only when the model itself is looked up, so `--offline`
stops them too.

## Sidecar files

A sidecar is a file beside a model's weight file that describes the model
without being part of the weights. A value taken from one is recorded as
declared, with the file and the key that state it, never as measured: the
file only says something about the model.

Pitloom follows the Hugging Face convention:

| Rule | What counts |
| :--- | :---------- |
| Name | A fixed, exact file name (below), whatever the model file is called. The model card's name is matched in any letter case. |
| Place | The model file's own directory: never a parent, never a subdirectory. |
| Extension | Means nothing alone: another `.json` beside a model is not a sidecar. |

| Read for | Files |
| :------- | :---- |
| Model type, architecture, hyperparameters | `config.json`, `generation_config.json` |
| The tokenizer's facts | `tokenizer_config.json`, `tokenizer.json` |
| The tokenizer's files, listed with their digests | those two and `vocab.json`, `merges.txt`, `special_tokens_map.json`, `added_tokens.json`, `spiece.model` |
| Base models, datasets and licence, with `--enrich` | `README.md`, else `MODEL_CARD.md` |

Not every model has one, and an absent sidecar is not an error: the fields it
would fill stay absent.

| The model file | Example | Sidecars |
| :------------- | :------ | :------- |
| States everything itself | GGUF | Not read: the file's own statement is the only one. |
| States some facts | ONNX, Keras, PyTorch PT2 | Fill only what the file leaves absent. |
| Holds weights only | Safetensors, PyTorch, Flax, NumPy | The main source of the model type and the tokenizer. |
| Lies alone, outside a model folder | a copied `.tflite` | None to read. |

These are not sidecars:

- A file that is part of the format: the `.bin` of an OpenVINO `.xml`, or the
  marker file of a
  [model directory](ai-model-formats.md#directory-formats).
- The check that a folder holds one model in several files, which reads
  `config.json` for a `model_type` or `architectures` key: see
  [beside a model Pitloom reads](ai-model-formats.md#beside-a-model-pitloom-reads).
- Another ecosystem's description file, such as MLflow's `MLmodel`: not read.

See [a local Hugging Face model folder](#a-local-hugging-face-model-folder)
and [the tokenizer](#the-tokenizer) for the fields,
[metadata provenance](metadata-provenance.md) for how a declared value is
marked, and [the caps](ai-model-scan-limits-caps.md) on how much of a file is
read.

## A local Hugging Face model folder

A local model file (`loom model path/to/model.safetensors`, a model found by
a project scan or the Hatchling build hook) gets the same values from the
`config.json`, `generation_config.json` and `tokenizer_config.json` beside it
as a Hub model gets from its repository's copies: the model type and
architecture, the same hyperparameters, and the tokenizer class and maximum
length. Only the files in the model file's own directory count, never a
parent or a subdirectory (such as `onnx/`), and they describe every model
file in that directory.

The model file's own statement wins: the config files fill only a field the
file leaves absent, and a model card read with `--enrich` fills only what is
still absent after them. A GGUF file takes nothing from the folder: it states
its own architecture and tokenizer, and a GGUF quantisation kept in its
source checkpoint's folder is not described by that folder's `config.json`
or `tokenizer*.json`, which describe the source checkpoint. Its type, its
`torch_dtype` and its tokenizer facts and files come from the GGUF file
alone. Each value is recorded as declared, its provenance
naming the config file and key (`Source: Hugging Face model folder | File:
config.json | Field: model_type | Evidence: declared`), never a path.

The same `tokenizer_config.json`, and `tokenizer.json` too, give the model's
tokenizer: see [the tokenizer](#the-tokenizer).

A config file that is absent is skipped silently. One that cannot be read or
is no regular file
([`file-unreadable`](message-codes-files.md#file-unreadable)), is over its
16 MiB cap ([`over-cap`](message-codes-files.md#over-cap)), or does not
parse as a JSON object
([`json-malformed`](message-codes-text.md#json-malformed)) is left out with
one `WARNING:`; the model file is still read. A value of the wrong type is
left out silently. A symbolic link is followed (a Hugging Face cache's
`snapshots/` links into `blobs/`), except out of a Git URL's checkout
([`file-unreadable/outside-repository`](message-codes-files.md#file-unreadableoutside-repository)).

## Base models and model family

A model's base models come from its card's `base_model` (one Hub id, or a
list) with `base_model_relation` (`finetune`, `quantized`, `merge`,
`adapter`) as the derivation kind of each, and, on the Hub, from the
`base_model:<id>` and `base_model:<kind>:<id>` tags the Hub computes. A
local card is read with `--enrich` (or by `loom enrich`) through the same
parse as a Hub card. Each base model is recorded once, in the order stated:
a Hub id in any letter case is one model (the Hub redirects
`OpenAI-Community/GPT2` to `openai-community/gpt2`), unless the two state
different versions. A tag fills the kind the card leaves unset; a card's
`base_model: []` states there is none, and no tag adds one. A GGUF file's
`general.base_model.<id>.*` entries are its own statement: they come
first, and a card names the same base model only to fill what the file
leaves unset (the kind, which GGUF cannot state).

Each base model becomes one `descendantOf` from the model, its kind in the
`comment` (`base_model_relation:finetune`); see
[What each format holds](ai-model-formats-fields.md#what-each-format-holds).
A base model that is no model of the SBOM gets its own `ai_AIPackage`, named
as the model read from the Hub would be: by its whole ID (`org-a/llama`, the
ID of a Hub model page's address), so two owners' base models of one name
are two packages with two spdxIds and two ID registry keys.

The datasets a card names are the model's training data, `trainedOn`. When
the model states a base model of kind `finetune`, they are its fine-tuning
data instead (the base model's own datasets are the pre-training): the role
`finetunedOn`, its provenance naming the `base_model_relation` it was
derived from (`Method: dataset_role_from_base_model_relation`). SPDX 3.0.1
has no `finetunedOn`, so the SBOM says `trainedOn` with the `comment`
`dataset_role:finetunedOn`.

With `--enrich` and not `--offline`, a base model known by a Hub id (or the
address of its Hub model page) is looked up on the Hub, once per base model
per run: the datasets its own card (else its `dataset:` tags) states are the
base model's, `trainedOn` from the base model's package, never from the model
that names it (the fine-tune was not trained on them directly). Their
provenance names the base model's card and the revision read, evidence
`declared`. A dataset the model and its base both state, at the same version
(or both at none), is one dataset package with two relationships; at two
versions, or one with a version and one without, two packages. A base model
that is itself a model of the SBOM keeps its own relationships and gains only
the datasets it lacks. The base model's own base models are not followed. The
cards are fetched under the run's `--offline`, `--max-download-bytes` (and a
library caller's `check_url`). A name that is no Hub id, a one-part name the
Hub knows no model for (silently), `--offline`, a card that is there but
cannot be fetched or parsed (one `WARNING:` from the card reader), a two-part
id or Hub page the Hub knows no model for (one `WARNING:`,
[`input-not-found/hub`](message-codes-targets.md#input-not-foundhub)) or another
failed request (one `WARNING:`,
[`download-network-failed`](message-codes-network.md#download-network-failed))
leaves the base model without datasets; the Hub client missing is one
`WARNING:` ([`library-missing`](message-codes-models.md#library-missing)). For
a Hub model, `--enrich` does only this: its own card is read natively.

The model family is GGUF `general.basename`, else `config.json`
`model_type` (on the Hub, or beside a local model file), else the family of
a match a Model Provenance Kit report confirms, written as the
`ai_hyperparameter` `model_family`.

A declared base model is a claim. To check it against the weights, give
Pitloom a Model Provenance Kit report (`--provenance-report`): see [Model
Provenance Kit reports](model-provenance-kit.md).

## The tokenizer

A model's tokenizer is recorded from `tokenizer_config.json` (a Hub model, a
local folder) and `tokenizer.json` (a local folder; the Hub route does not
fetch it), or, for a GGUF file, its own header. Each fact is left out when no
source states it, and an empty list counts as `0`, not as absent.

| Fact (`ai_hyperparameter` key) | Source |
| :--- | :--- |
| `tokenizer.class` | `tokenizer_config.json` `tokenizer_class` |
| `tokenizer.model_max_length` | `tokenizer_config.json` `model_max_length` as stated (`512.0` is `512`; a number that is no integer, such as `512.9`, is kept as written), unless it is the "unlimited" sentinel (`1e30` and the like) |
| `tokenizer.model_type` | `tokenizer.json` `model.type` (`BPE`, `WordPiece`, `Unigram`); GGUF `tokenizer.ggml.model` |
| `tokenizer.pre_tokenizer` | `tokenizer.json` `pre_tokenizer.type`; GGUF `tokenizer.ggml.pre` |
| `tokenizer.vocab_size` | the entries of `tokenizer.json` `model.vocab`; GGUF `tokenizer.ggml.tokens` length |
| `tokenizer.merge_count` | the entries of `model.merges`; GGUF `tokenizer.ggml.merges` length |
| `tokenizer.added_token_count`, `tokenizer.special_token_count` | the entries of `tokenizer.json` `added_tokens` (those with `"special": true`); else `tokenizer_config.json` `added_tokens_decoder`; GGUF `tokenizer.ggml.added_tokens` length |
| `tokenizer.bos_token`, `eos_token`, `unk_token`, `pad_token` | `tokenizer_config.json`, the text of the token (a string, or the `content` of an object) |
| `tokenizer.bos_token_id`, `eos_token_id`, `unk_token_id`, `pad_token_id` | GGUF `tokenizer.ggml.{bos,eos,unknown,padding}_token_id`, as stored |

`tokenizer.vocab_size` is the vocabulary of the tokenizer; `vocab_size` is
the model's own hyperparameter from `config.json`, and the two can differ.
A count Pitloom makes from the entries it read has no `Evidence:` in its
provenance (`Method: entry_count`); a value a file states is `declared`.
`tokenizer.json` holds the whole vocabulary and merges, so it has its own
cap of 64 MiB (real files reach about 33 MB), above the 16 MiB of the config
files. Over it, or malformed, it gives one `WARNING:` naming the file and
what it is read for, `for the tokenizer`
([`over-cap`](message-codes-files.md#over-cap), the `tokenizer-json` cap;
[`json-malformed`](message-codes-text.md#json-malformed)) and the facts read
from it stay absent, while the facts of `tokenizer_config.json` stand and
the file is still listed with its digest.

The tokenizer files beside a local model file (`tokenizer.json`,
`tokenizer_config.json`, `vocab.json`, `merges.txt`, `spiece.model`,
`special_tokens_map.json`, `added_tokens.json`) are hashed, in chunks and
with no size cap (SHA-256 and SHA-512 of the bytes), and each becomes a
`software_File` that the model's `ai_AIPackage` `contains`, in one
relationship with the comment `Tokenizer files of the model`. `loom model`
and `generate_model_sbom()` make these elements, since the folder is what the
SBOM describes. A project scan, a wheel and the Hatchling build hook only
reuse the file elements the project or wheel already has: a tokenizer file
it does not ship is not said to be contained, while the tokenizer facts are
written all the same. Each file is read once per scan, however many model
files share the folder. A file that is there but
cannot be read is still listed, without a digest, with one `WARNING:`. A
Git LFS pointer is listed without a digest. SPDX 3.0.1 has no relationship
for "this is the tokenizer", so `contains` and the hyperparameters are the
nearest true statement.
