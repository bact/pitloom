---
Created: 2026-12-20
Last-Modified: 2026-12-20
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Evidence: how models on the Hub derive from their base models

See also: [../model-derivation-relationship-types.md](../model-derivation-relationship-types.md)
(the proposal) and [upstream-issue-draft.md](upstream-issue-draft.md).

Public data only. Every number here can be recomputed from the files in
[data/](data/) or, for the wider sample, by rerunning
[hub-derivation-sample.py](hub-derivation-sample.py) (the Hub changes daily,
so a rerun gives other counts).

## 1. GGUF study sample

Source: the public part of the GGUF lineage study of 2026-12-20 (176
repositories: 157 sampled by strata of downloads, age and uploader; 19 from
a benchmark list, read 2026-11-09). Reduced to what this page needs in
[data/gguf-study-relations.jsonl](data/gguf-study-relations.jsonl): the
repository id, whether the card names a base, the card's
`base_model_relation`, and the relations in the Hub's
`base_model:<relation>:<id>` tags.

| | Repositories |
|---|---:|
| in the sample | 176 |
| with a Hub relation tag | 159 |
| tag `quantized` | 152 |
| tag `finetune` | 4 |
| tag `adapter` | 3 |
| card states `base_model_relation` | 39 |
| of which `quantized` / `adapter` / `finetune` | 37 / 1 / 1 |
| card states none | 137 |

- In 120 of the 159 tagged repositories (75%) the card states no relation:
  the Hub inferred it.
- Where the card states one (39), the tag agrees in every case.
- 17 have no relation tag; 16 of them name no base model in the card.

Recount:

```python
import collections, json

tags, cards = collections.Counter(), collections.Counter()
for line in open("data/gguf-study-relations.jsonl"):
    r = json.loads(line)
    tags.update(r["hub_relations"])
    cards[r["card_relation"]] += 1
```

## 2. Wider Hub sample (not GGUF)

Queried 2026-12-20 from 17:44 UTC, anonymously, client name
`spdx-lineage-research/0.1`, 1.5 s between requests: 174 requests, five
waits for the API's rate-limit window. Output:
[data/hub-sample.json](data/hub-sample.json).

Query per base model and relation (sort is irrelevant to the count; it
picks the sampled cards):

```text
GET https://huggingface.co/api/models?filter=base_model:<relation>:<base>
    &limit=1000&sort=downloads&direction=-1
```

The API sends no total count (no `X-Total-Count`), so the script follows
the `Link: rel="next"` header and counts; it stops at 5 pages (5,000
models). Two counts hit that cap, marked `>=`.

### 2.1 Models naming each base, by relation

| Base model | finetune | adapter | quantized | merge |
|---|---:|---:|---:|---:|
| `meta-llama/Llama-3.1-8B-Instruct` | 3,292 | 3,181 | 1,025 | 106 |
| `meta-llama/Llama-3.2-1B-Instruct` | 1,893 | 704 | 459 | 14 |
| `Qwen/Qwen2.5-7B-Instruct` | 3,404 | 3,144 | 513 | 162 |
| `mistralai/Mistral-7B-Instruct-v0.2` | 1,113 | 1,210 | 114 | 129 |
| `google/gemma-2-9b-it` | 530 | 501 | 195 | 20 |
| `microsoft/Phi-3-mini-4k-instruct` | 1,123 | 874 | 188 | 13 |
| `google-bert/bert-base-uncased` | >=5,000 | 149 | 56 | 7 |
| `openai/whisper-large-v3` | 1,140 | 256 | 78 | 3 |
| `google/vit-base-patch16-224-in21k` | 2,620 | 112 | 35 | 0 |
| `stabilityai/stable-diffusion-xl-base-1.0` | 1,246 | >=5,000 | 31 | 8 |
| **Total (lower bound)** | **>=21,361** | **>=15,131** | **2,694** | **462** |

All four relations occur for every family but one (no merge of the ViT
base). Adapters are about as common as fine-tunes for four of the six
chat models; for the diffusion base they are the most common relation.

### 2.2 Cards: stated or inferred

The 5 most downloaded models per base under `adapter`, and under
`finetune`: 50 each, all distinct.

| | Adapters (50) | Fine-tunes (50) |
|---|---:|---:|
| card states `base_model_relation` | 2 | 0 |
| relation inferred by the Hub | 48 | 50 |
| card names a base model | 50 | 50 |
| repository holds `adapter_config.json` | 26 | 0 |

- **The relation is almost always inferred** (98 of 100), so an SBOM
  producer that reads the Hub's tag records the Hub's inference, not the
  author's statement.
- **`adapter_config.json` (the PEFT file) is in 26 of the 50 adapters.**
  The other 24 include all 5 Stable Diffusion XL ones (ControlNet and LoRA
  weights in diffusers form), all 5 for BERT, and 7 repositories whose name
  ends in `GGUF` (a GGUF file can hold a model or a LoRA adapter; the names
  do not say which). Whatever the Hub infers from, it is not only that file.
- **Inferred `finetune` covers more than fine-tuning.** By repository name
  (contents not checked), 8 of the 50 are not fine-tunes: an FP8
  quantisation (`nvidia/Llama-3.1-8B-Instruct-FP8`), four re-uploads of the
  base (`unsloth/...`), two llamafile packagings and a CTranslate2
  conversion (`ivrit-ai/whisper-large-v3-ct2`). An inferred relation is a
  weak claim; a stated one should be kept apart from it.

## 3. Licence consequence

Read 2026-12-20 from `https://huggingface.co/api/models/<id>` (the `license:`
tag and the card's `license` and `base_model`); recorded in
[data/licence-cases.json](data/licence-cases.json).

- **Quantised, licence differs from the base.**
  <https://huggingface.co/AlicanKiraz0/Cybersecurity-BaronLLM_Offensive_Security_LLM_Q6_K_GGUF>
  (commit `0e17b7ba`) declares `mit`; the Hub tags it
  `base_model:quantized:meta-llama/Llama-3.1-8B-Instruct`, whose licence is
  `llama3.1` (<https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct>).
  The card also names a second base that the API did not serve anonymously.
  A quantised copy carries the base's weights, so a consumer who sees only
  `descendantOf` cannot tell whether the `mit` claim can hold.
- **Merge, licences mixed.**
  <https://huggingface.co/T145/Llama-3.1-8B-Instruct-Zeus> (commit
  `86af383e`) declares `apache-2.0` and names four bases;
  `meta-llama/Llama-3.1-8B-Instruct` and `akjindal53244/Llama-3.1-Storm-8B`
  both declare `llama3.1` (the other two were not read: rate limit).

Neither case is a finding about those projects' rights; the point is that
the derivation method decides which licence question a reader must ask.

## 4. Not verified

- How the Hub infers a relation the card leaves out: not documented (see the
  proposal, section 2); section 2.2 only rules out `adapter_config.json` as
  the sole signal.
- Whether a repository named as a quantisation or a re-upload is one: names
  only.
- Counts above the 5,000 cap, and the two unread bases of the merge case.
