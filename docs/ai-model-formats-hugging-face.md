---
Created: 2026-11-26
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# AI model formats, Hugging Face Hub

See also: [AI model formats](ai-model-formats.md) for local model files, and
[AI model formats, fields read](ai-model-formats-fields.md#where-each-field-goes)
for where each value lands.

How Pitloom reads a model from the Hugging Face Hub by its URL or model ID.
The same files in a local model folder are on
[AI model formats, files beside a model](ai-model-formats-companion-files.md).

## Hugging Face Hub models

Pass a Hugging Face Hub URL or a bare model ID instead of a local file --
no download required for the SBOM itself (needs
`pip install pitloom[huggingface_hub]`):

```bash
loom model https://huggingface.co/mistralai/Mistral-7B-v0.1
loom model Qwen/Qwen3-235B-A22B
```

The `www.huggingface.co` and `hf.co` forms, `http://` and any ASCII case of
the host are read as `https://huggingface.co/...` (a Unicode lookalike such
as `huggıngface.co` is no Hub host), with one `INFO:` line saying so
([`target-ambiguous/hf-url`](message-codes-targets.md#target-ambiguoushf-url)):
`INFO: URL=<url>: read as Hugging Face model <target> [target-ambiguous/hf-url]`.
A page URL of a model (`https://hf.co/owner/name/tree/main`, or another
page kind: `blob`, `resolve`, `commit`, `commits`, `discussions`, `edit`,
`raw`, `blame`, `settings`) names that model. A target URL of a one-part id,
or a page of one (`https://hf.co/gpt2`, `https://hf.co/gpt2/tree/main`), names
no owner, and is refused before any request
([`hf-url-invalid`](message-codes-targets.md#hf-url-invalid)): the Hub moved
such models under an owner, so give `owner/name`
(`openai-community/gpt2`). A model card's `base_model` link of that form is
still read as the one-part id it names. A bare ID is `owner/name`, and is
read as one only when no local path of that name exists (a dangling symbolic
link is a local path).

The model's `name` in the SBOM is its whole ID (`owner/name`), so two owners' models of one name are two models with two
spdxIds. The Hub compares IDs without regard to letter case: an `owner/name`
ID typed in another case (`Mistralai/mistral-7B-v0.1`) is named as the Hub
spells it, so one model has one name however its case is typed, with one
`INFO:` line
([`url-moved/hub-id-case`](message-codes-url-moves.md#url-movedhub-id-case)):

```text
INFO: URL=<url>: the Hub names this model <target>, in another letter case; named as the Hub spells it [url-moved/hub-id-case]
```

A renamed or moved model still answers to its old ID (`owner/name` moved
to `new-owner/name`). Its files are read from the repository the Hub
names, but the SBOM keeps the ID as given: the name, the URL (which the Hub
redirects), the PURL's name and the ID registry key are the old ID's, so a
run the Hub does not answer (offline, rate-limited, a refused `HF_ENDPOINT`)
names the model the same. The document id, the spdxIds and the PURL's
`@<commit>` also depend on the commit the Hub answers with (the ids are
derived from the name, the version and the format): a run that gets no
answer has no version, so they differ from an answered run's: the document
id, the PURL and every spdxId no ID registry pins (a registry can pin the
model's).
The new ID is not in the SBOM; one `WARNING:` line names it
([`url-moved/hub-id`](message-codes-url-moves.md#url-movedhub-id)); to name the
model by it, give that ID, and use it in every run that names the model:

```text
WARNING: URL=<url>: named by the id as given; the Hub names this model by another id, <target> [url-moved/hub-id]
```

When the Hub gives no ID (its `model_info()` request failed, or `HF_ENDPOINT`
is refused), the model keeps the ID as given, in its letter case. Without
`-o`, `loom model` writes `<last part of the ID as given>.spdx3.json`, decided
before the Hub is asked: `Org-A/Llama` writes `Llama.spdx3.json` whatever the
Hub's spelling.

An ID follows the Hub's own rule (as `huggingface_hub` checks it): each part
is 1 to 96 of `A-Z`, `a-z`, `0-9`, `_`, `.`, `-`, starts and ends with a
letter, digit or `_`, holds no `--` or `..`, and does not end in `.git`. A
URL naming another ID is refused before any request
([`hf-url-invalid`](message-codes-targets.md#hf-url-invalid)); a bare name
breaking the rule (`a/b--c`) is read as a local path. A URL of one of the
site's own pages (`https://huggingface.co/docs/hub`, `/learn/<x>`,
`/models`) is refused too, and so is a bare ID whose first part the Hub
reserves (`docs/hub`, `kernels/gemm`) when no local path has its name: see
[Reserved Hub names](#reserved-hub-names).

A model the Hub does not know is an error: nothing is fetched, no SBOM is
written, exit 1
([`input-not-found/hub`](message-codes-targets.md#input-not-foundhub)). Without
a token the Hub answers a private model the same way, so the line ends with
the remedy. For an ID it also says no local path of that name exists:

```text
ERROR: loom model: target not found: '<id>' is no local path, and the Hugging Face Hub knows no model <url>; if it is private, set HF_TOKEN to a token with access, or run 'hf auth login' [input-not-found/hub]
ERROR: loom model: URL=<url>: the Hugging Face Hub knows no such model; if it is private, set HF_TOKEN to a token with access, or run 'hf auth login' [input-not-found/hub]
```

When the Hub gives no usable answer (`HF_HUB_OFFLINE`, a refused `HF_ENDPOINT`,
no network, a timeout, any error status, a 403 of a proxy too), an ID that can as
well be a mistyped path is refused with the same code: its name ends in a model
file's suffix (`acme/model.gguf`), or its first part is a directory here. Any
other ID, and every URL, is taken at its word, and the SBOM holds what the ID
gives. The refusal:

```text
ERROR: loom model: target not found: '<id>' is no local path, and the Hugging Face Hub gave no usable answer about a model of that id; check the path, or give the model as its URL, <url> [input-not-found/hub]
```

`loom generate` and the library (`generate()`, `generate_model_sbom()`) refuse
it the same way. A page that needs a login (`https://hf.co/gpt2/settings`) is read as
the model `gpt2/settings` and refused so.

This reads the model card, `config.json`, `tokenizer_config.json`,
`generation_config.json` and the Hub's model information, and produces an
`ai_AIPackage` as in the tables in
[What each format holds](ai-model-formats-fields.md#what-each-format-holds).
The card's licence is compared with the licence files at the top of the
repository, and one is concluded unless what is stated differs
([the rules](licence-decision-rules.md#what-pitloom-concludes-for-a-model)).
What counts as a stated value in the three config files is the rule of the
[files beside a local model](ai-model-formats-companion-files.md#what-is-recorded):
a blank string, an object, an empty list and a list that holds anything but
strings with text, numbers and booleans state nothing. A list is not cut.

Those files (and each licence file, and each listed dataset's card) are
downloaded at the revision the Hub's model information names, from the Hub
(`huggingface.co`) and its CDN (`cdn.hf.co` or a host under it, https on the
default port) only, into a temporary directory removed afterwards; none goes
to the `huggingface_hub` cache. Each is capped at the smaller of
`--max-download-bytes` (`max-download-bytes`, 512 MiB by default) and its own
cap (`config.json`, `tokenizer_config.json` and `generation_config.json`
16 MiB; a model or dataset card 1 MiB; a licence file 1 MiB), counted on
the bytes received, and read within 120 s per file (a licence file 30 s, and all
the licence files of a model 120 s together: those left are not asked for, and
leave its licence open); a file over the cap or
the time is left out with a `WARNING:` naming the cap
([`over-cap`](message-codes-files.md#over-cap)) and the rest is read. A local card
over 1 MiB still has its frontmatter read when that closes within the first
MiB; a Hub card over 1 MiB is not downloaded. A Hugging
Face token (`HF_TOKEN`, or the stored `hf auth login`) is sent to the Hub
only, never to the CDN a file is redirected to. With `huggingface_hub`'s
`HF_ENDPOINT` set to another Hub (a mirror), the files are asked of that Hub
instead of `huggingface.co`, the token sent to it only, with an `INFO:`
(none with `HF_HUB_OFFLINE`, when nothing is fetched)
([`url-moved/hf-endpoint`](message-codes-url-moves.md#url-movedhf-endpoint)); an
`HF_ENDPOINT` that is not https (or holds credentials, a query or a fragment)
is refused, so the token never goes over plain http: nothing is asked of the
Hub (no file, no model or dataset information), the SBOM
holds the model's id and URL only, with one `WARNING:`
([`url-unsafe/hf-endpoint`](message-codes-network.md#url-unsafehf-endpoint)).
A redirect of a file's download to `http` is refused. One of the model or
dataset information is followed by `huggingface_hub`, with a `WARNING:`
([`url-moved/downgrade`](message-codes-url-moves.md#url-moveddowngrade)).
`https://HuggingFace.co/` and the port 443 count as the default Hub. A file the
repository does not hold is skipped silently; any other failed download (a
file of a gated repository read without access, a network failure, a
timeout, a server error, a redirect elsewhere) leaves that file out with a `WARNING:`
carrying the code a Git or PyPI URL fails with
([`access-denied`](message-codes-network.md#access-denied) for the first,
[`download-network-failed`](message-codes-network.md#download-network-failed),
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
what is lost, with the same codes: a request the Hub denied (HTTP 401 or 403:
[`access-denied`](message-codes-network.md#access-denied)), one that failed or
timed out (`download-network-failed`, `download-timeout`), `HF_HUB_OFFLINE`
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
default branch [hub-revision-unpinned/url]`. The run record keeps the revision
asked for: `"asked": {"target": "https://huggingface.co/<org>/<name>",
"revision": "<rev>"}` ([`asked`](metadata-provenance-run-record.md)).

It never opens a model file of the repository, so it reads no per-file
metadata and no hash: a repository whose weights are a `.keras` file gets an
SBOM from its card and configuration files, with no Keras-derived field, no
format and no file entry. Reading the archive's members over HTTP range
requests would be a partial download of the file from the Hub's storage hosts,
which Pitloom does not do. To get a model file's fields, download it and run
`loom model <file>`; for a model file in a Git repository, give its Git URL
(see [SBOM from a Git URL](git-urls.md#model-files)).

Each dataset the model card lists (`datasets:`, else the Hub's
`dataset:*` tags) that is a Hub dataset id is located at its page,
`https://huggingface.co/datasets/<id>`; one listed as that page (on any
Hub host, in any ASCII case: `hf.co`, `www.huggingface.co`) is named by
its id. Any other entry (a plain name, `wikipedia + bookcorpus`, an id
whose owner is a [reserved Hub name](#reserved-hub-names),
another URL) keeps its text as the name and gets no download location. A
local model card's `datasets:` (`--enrich`, `loom enrich`; a list or one bare
name, as on the Hub) names a dataset page by its id, located there, but locates no bare id: a local name may be
any dataset's. With `--enrich`, a dataset an earlier source named gets only
the fields it lacks from the card; a `loom enrich` fragment does not carry
such a fill, and says so in one `WARNING:` line per dataset
([`field-not-recordable/fragment`](message-codes-model-fields-unrecordable.md#field-not-recordablefragment)). For
each Hub dataset id, Pitloom also reads that
dataset's own card and repository information, the first 20 datasets only. A dataset listed twice (a Hub id is
case-insensitive, so `O/D` is `o/d`) is one dataset, and a card lists at most
1000, with one `WARNING:` when it lists more. The card's datasets
(its `datasets` list, or the `dataset:<id>` tags the Hub adds from it when
the list is absent) are `finetunedOn` for a fine-tune or an adapter: the
relation is a Hub model's `base_model:finetune:<id>` (or `adapter`) tag of
a base model the SBOM draws (each base model's own tag; the first that
implies the role gives it), or a local card's `base_model_relation:
finetune` (or `adapter`), and the SBOM draws a base model for it
from a `base_model` list (the card's, or a model file's base models), not
from the tag, and not one naming the model itself
([What each format holds](ai-model-formats-fields.md#what-each-format-holds)).
A dataset an earlier source named keeps its role, with one `INFO:`
([`model-field-conflict/card-dataset-role`](message-codes-model-fields.md#model-field-conflictcard-dataset-role)).
A base model's own card is not read for its datasets. Each dataset's
fields:

| Dataset field | From | Provenance |
| :------------ | :--- | :------------------ |
| licence | the card's `license`; for `other`, its `license_name` and `license_link` (name first, as `name (link)`; a name that reads as an SPDX licence is used alone unless the link reads as a different one, so `apache-2.0` with the Apache link gives `Apache-2.0`; with no name, the link; a name that does not read, such as `Modified MIT License`, keeps its link); `unknown`, `N/A`, `NOASSERTION` or an `other` with no real name or link give none; a list of several gives one `hasDeclaredLicense` each, in order, and a package comment that the card does not say whether they combine as AND or OR | the dataset's `README.md`, `Kind: card`, `Location: #/license` |
| description | the card's first prose paragraph, cut to 500 characters; a table of contents, key lines (`**Paper:** [...]`), badges, HTML, tables and code blocks are passed over | the dataset's `README.md`, `Kind: card`, `Technique: first-paragraph` |
| keywords (not written: SPDX 3.0.1 has no dataset keyword property) | the card's `tags` | none |
| version | the repository's commit hash | `Hugging Face Hub API`, `Location: #/sha` |
| creator (`originatedBy`) | the repository owner | `Hugging Face Hub API`, `Location: #/author`, `Asserter: other-party` |

A field the dataset does not state is left out. A failed request (a network
error, a gated, private or deleted dataset) is one `WARNING:` naming the
dataset's page and what is not recorded, as for a model
(`WARNING: URL=<url>: access denied: <failure>; <outcome> [access-denied]`, or
another code for another failure; never a path in the local cache); the dataset
keeps its name and download URL, and its provenance records the failure as a
[source outcome](metadata-provenance-source-outcomes.md); so does a dataset past
the first 20. A card
that cannot be read or parsed is one `WARNING:` of its own, as a local card is.
These requests run only when the model itself is looked up, so `--offline`
stops them too.

## Reserved Hub names

Hugging Face gives some first path segments of
`huggingface.co` a meaning of its own: the `spaces`, `datasets` and `kernels`
repository areas and the site's pages (`api`, `blog`, `brand`, `chat`,
`classrooms`, `collections`, `docs`, `enterprise`, `join`, `languages`, `learn`,
`login`, `models`, `new`, `organizations`, `papers`, `playground`, `posts`,
`pricing`, `privacy`, `search`, `settings`, `storage`, `support`, `tasks`,
`welcome`). No user or organisation can own
one, so Pitloom never reads such a segment, in any ASCII letter case, as the
owner of a model or dataset: `https://huggingface.co/docs/hub` is a page, not
the repository `docs/hub`. A base model link of that form names its base
model by the URL; a dataset link of that form is only the dataset's download
location. A target is refused before any request
([`hf-url-invalid`](message-codes-targets.md#hf-url-invalid)) when it is a
site page's URL, given to `loom model`, `loom project`, `loom generate` or
the library, or a bare `<name>/<x>` such as `docs/hub` or `kernels/gemm`
that no local path has, given to `loom model`, `loom generate`,
`generate_model_sbom()` or `generate()`. `loom project` and
`generate_project_sbom()` read a bare target as a path only, so a missing one
is `input-not-found` there. A Space or kernel is given by its full URL,
`https://huggingface.co/kernels/<owner>/<name>`, a dataset by
`https://huggingface.co/datasets/<name>` or longer; a bare target on a site
page's name (`models/x.gguf`) is most often a mistyped path, and its line
says only to check the path.
