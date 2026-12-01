---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Hugging Face Hub survey: findings and extractor changes

See also: [README.md](README.md) (the mock data, its source and harness),
[metadata-availability.md](metadata-availability.md),
[model-zoo.md](model-zoo.md).

Every model in the zoo was tested against the extractor as it stood at the
time of addition.  Test failures and unexpected `None` values revealed bugs,
gaps, and a wide range of unusual patterns in real HF repos.

## 1. Language field as scalar string (bug fix)

The YAML field `language: ja` (scalar) previously caused the extractor to
iterate over the string character-by-character, yielding `["j", "a"]` instead
of `["ja"]`.  Fixed by guarding with `isinstance(raw_language, str)`.

Affected models: `sonoisa/sentence-bert-base-ja-mean-tokens`,
`jonatasgrosman/wav2vec2-large-xlsr-53-japanese`, `impira/layoutlm-document-qa`,
`google/tapas-large-finetuned-wtq`, `abeja/gpt-neox-japanese-2.7b`.

## 2. Expanded `_DOMAIN_TAGS` (19 new pipeline tags)

The frozenset `_DOMAIN_TAGS` controls which HF pipeline tags become
`ai_domain` values in the SPDX output (rather than raw `hf.tags`).  Survey
of the 165 models found 19 tags missing:

| New tag | Example model(s) |
| :--- | :--- |
| `image-text-to-text` | `aisingapore/Gemma-SEA-LION-v4-4B-VL` |
| `video-text-to-text` | `llava-hf/LLaVA-NeXT-Video-7B-hf` |
| `image-to-image` | `briaai/Fibo-Edit-RMBG`, `windowseat-ai/windowseat-reflection` |
| `image-feature-extraction` | `facebook/dinov2-small` |
| `depth-estimation` | `apple/DepthPro-hf`, `prs-eth/marigold-depth-v1-0` |
| `keypoint-detection` | `usyd-community/vitpose-plus-huge`, `ETH-CVG/lightglue_superpoint`, `qualcomm/HRNetPose` |
| `zero-shot-image-classification` | `laion/CLIP-convnext_base_w`, `geolocal/StreetCLIP` |
| `document-question-answering` | `naver-clova-ix/donut-base-finetuned-docvqa` |
| `table-question-answering` | `google/tapas-large-finetuned-wtq` |
| `visual-document-retrieval` | `jinaai/jina-embeddings-v4` |
| `any-to-any` | `nvidia/Nemotron-3-Nano-Omni-30B-A3B-Reasoning-BF16`, `inclusionAI/LLaDA2.0-Uni`, `ByteDance-Seed/BAGEL-7B-MoT` |
| `text-to-speech` | `k2-fsa/OmniVoice`, `drbaph/OmniVoice-bf16`, `HKUSTAudio/Llasa-3B` |
| `speaker-diarization` | `pyannote/speaker-diarization-community-1` |
| `audio-to-audio` | `facebook/seamless-m4t-v2-large` (via card `tags` list) |
| `time-series-forecasting` | `Salesforce/moirai-2.0-R-small` |
| `text-to-3d` | `stabilityai/stable-zero123`, `openai/shap-e`, `FreedomIntelligence/BlenderLLM` |
| `image-to-3d` | `apple/Sharp` |
| `voice-activity-detection` | `FireRedTeam/FireRedVAD` |
| `text-ranking` | `Alibaba-NLP/gte-multilingual-reranker-base` |

## 3. `pipeline_tag` always captured; `tags` items filtered by `_DOMAIN_TAGS`

These two card YAML fields feed `usage.domains` via **different rules**:

- **`pipeline_tag`** (scalar) → always appended to `usage.domains`, regardless
  of whether the value appears in `_DOMAIN_TAGS`.  A non-standard or novel tag
  such as `"pathology-image-analysis"` (`LGAI-EXAONE/EXAONE-Path-2.0-rev-EGFR`)
  is still captured as a domain when it is the model's `pipeline_tag`.
- **`tags`** (list) → each item is checked against `_DOMAIN_TAGS`; only matching
  values are added to `usage.domains`.  Non-matching items go to
  `extra_lists["hf.tags"]`.  This prevents generic metadata strings
  (`"safetensors"`, `"transformers"`, geography tags, etc.) from polluting domains.

This means a model can have **multiple domains** when both sources fire:

| Model | `pipeline_tag` domain | Domain from `tags` |
| :--- | :--- | :--- |
| `llava-hf/LLaVA-NeXT-Video-7B-hf` | `video-text-to-text` | `image-text-to-text` |
| `facebook/seamless-m4t-v2-large` | `automatic-speech-recognition` | `audio-to-audio`, `text-to-speech` |
| `openvla/openvla-7b` | `robotics` | `image-text-to-text` |
| `google/deplot` | `visual-question-answering` | `image-text-to-text` |
| `aisingapore/Gemma-SEA-LION-v4-27B-IT` | `image-text-to-text` | `image-text-to-text` (dedup'd) |

The deduplication guard (`if tag_str not in usage_domains`) prevents double-counting
when `pipeline_tag` and a `tags` entry carry the same value.

## 4. New extraction: `base_model`, `base_model_relation`, `arxiv`, `doi`

`_load_model_info` was extended to return the `tags` list from the Hub API.
The main extraction loop now parses prefix-encoded tags:

| Tag prefix | Stored as | Notes |
| :--- | :--- | :--- |
| `base_model:{id}` | `extra_data["hf.base_model"]` | First ID only; also resolved from card YAML `base_model:` field |
| `base_model:{rel}:{id}` | `extra_data["hf.base_model_relation"]` | `finetune`, `quantized`, `merge`, `adapter` |
| `arxiv:{id}` | `extra_lists["hf.arxiv"]` | List; multiple papers accumulate |
| `doi:{id}` | `extra_data["hf.doi"]` | Single value |

**`base_model` in card YAML: scalar or list.**
The field may appear as a bare string (`base_model: owner/name`) or as a YAML
list (`base_model: ["owner/name"]`).  The extractor always takes the first
entry.  Example: `iapp/chinda-qwen3-4b-gguf` uses scalar form;
`sugoitoolkit/Sugoi-14B-Ultra-GGUF` uses list form.

**Relation type comes from Hub API tags, not card YAML.**
The card YAML `base_model:` field only provides the ID.  The relation keyword
(`finetune` / `quantized` / `merge` / `adapter`) always comes from the computed
`base_model:{rel}:{id}` tag in `model_info().tags`.

**Both `base_model:{id}` and `base_model:{rel}:{id}` may appear simultaneously.**
Some repos emit the plain-ID tag alongside the relational tag, e.g.:
`base_model:Qwen/Qwen3-VL-8B-Instruct` and
`base_model:finetune:Qwen/Qwen3-VL-8B-Instruct` (`TencentARC/TimeLens-8B`).
The extractor only extracts the relation from the relational form; the plain
tag is ignored (the ID is resolved from the card YAML instead).

**All four relation keywords confirmed in the wild:**
`finetune` (most common), `quantized` (GGUF/AWQ/FP8/MLX/ONNX/OpenVINO repos,
and unexpectedly for layer-distilled models — see §11), `merge` (Crow-9B,
Qwen3-REAP, GLM-4.5-Air-REAP), `adapter` (no new examples, already supported).

## 5. Dataset fallback from `model_info` tags

When `card_data.get("datasets")` is empty -- either because the model has no
card, or because the card and config are both gated -- the extractor falls back
to `dataset:*` prefix tags from `model_info().tags`.  Card YAML always takes
priority when non-empty; the fallback fires only for no-card or fully-gated repos.

This fixed dataset capture for `lelapa/InkubaLM-0.4B`: the card and config
are both gated, but `model_info().tags` contains `"dataset:lelapa/Inkuba-Mono"`,
which is now captured as a `DatasetReference`.

## 6. YAML 1.1 boolean hazard

The ISO 639-1 language code `"no"` (Norwegian Bokmål) is parsed by PyYAML's
YAML 1.1 parser as the boolean `False`.  `openai/whisper-large-v3` has 99
language codes in its card YAML, including `"no"`.  The extractor filters
with `if lang is not False and lang`, dropping the boolean while keeping all
real strings.

## 7. Non-ISO values in the `language` field

The `hf.language` extractor passes non-standard values through unchanged
(only `False` and empty strings are filtered).  Real repos use:

| Non-ISO value | Meaning | Example model(s) |
| :--- | :--- | :--- |
| `"multilingual"` | Covers many languages (not a specific code) | `jinaai/jina-embeddings-v4`, `k2-fsa/OmniVoice`, `tencent/Hy-MT1.5-1.8B-2bit-GGUF` |
| `"code"` | Programming-language content | `huggingface/CodeBERTa-small-v1` |
| `False` (bool) | ISO code `"no"` parsed by YAML 1.1 | `openai/whisper-large-v3` — filtered out |

## 8. License handling: sources, the stated value, vague values, and no-license patterns

pitloom's role is to **find license information** from available sources.
A card id is recorded as stated; LicenseID only identifies licence-file text.

### License sources (priority order)

1. **Model card YAML `license` field** — the primary source; a license
   identifier string supplied by the model author.
2. **License files** (`LICENSE`, `COPYING`, etc.) — full license text;
   used when the card value is vague (see below).  Detection performed by
   `_detect_license_from_hf_files()` via LicenseID.

### The card value is recorded as stated

HF Hub stores license identifiers in **lowercase** (e.g. `apache-2.0`,
`bsd-3-clause`). The extractor records the card value as written (leading
and trailing white space stripped), with or without the LicenseID
database: the output must not depend on whether a database is present. The
classification that follows (`classify_license`) folds the case of a known
SPDX License ID, and records a deprecated bare id such as `gpl-3.0` as the
deprecated `GPL-3.0` (never `GPL-3.0-only`).

pitloom does **not** add `LicenseRef-` prefixes or otherwise interpret
unrecognized values.

| HF card value | `meta.license` recorded |
| :--- | :--- |
| `apache-2.0` | `apache-2.0` |
| `mit` | `mit` |
| `bsd-3-clause` | `bsd-3-clause` |
| `cc-by-4.0` | `cc-by-4.0` |
| `cc-by-nc-4.0` | `cc-by-nc-4.0` |
| `cc-by-nc-nd-4.0` | `cc-by-nc-nd-4.0` |
| `cc-by-sa-4.0` | `cc-by-sa-4.0` |
| `gemma` | `gemma` |
| `llama3.2` | `llama3.2` |
| `llama3` | `llama3` |
| `apple-amlr` | `apple-amlr` |
| `bigscience-bloom-rail-1.0` | `bigscience-bloom-rail-1.0` |
| `bigcode-openrail-m` | `bigcode-openrail-m` |
| `openrail++` | `openrail++` |
| `agpl-3.0` | `agpl-3.0` |
| `gpl-3.0` | `gpl-3.0` |

### Vague license values

`VAGUE_LICENSE_VALUES` = `{"other", "custom", "proprietary", "unknown", "unlicensed", "n/a"}`.
When the card YAML `license` field matches one of these, the extractor:

1. Saves the raw value in `extra_data["hf.license_raw"]`
2. Calls `_detect_license_from_hf_files()` — downloads license files and uses
   LicenseID text detection to identify the SPDX License ID

When the `license` field is absent entirely, `meta.license` is `None` and
`hf.license_raw` is not set (distinct from the vague-value path).

### `license_name` secondary field

Some model cards include a `license_name` key alongside the primary `license`
field — typically a human-readable or more specific name.  pitloom records it
verbatim in `extra_data["hf.license_name"]` without canonicalization.

| `license_name` value | Example model | Notes |
| :--- | :--- | :--- |
| `qwen` | `openthaigpt/openthaigpt-r1-32b-instruct` | Clarifies which custom license |
| `sai-nc-community` | `stabilityai/stable-zero123` | Stability AI non-commercial |
| `tencent-hunyuan-community` | `tencent/HY-Motion-1.0` | Tencent Hunyuan community |
| `open-aleph-license` | `Aleph-Alpha/Pharia-1-LLM-7B-control` | Aleph Alpha open licence |
| `bsd-3-clause` | `TencentARC/TimeLens-8B` | SPDX License ID used as secondary name |

## 9. BLOOM architecture: non-standard config key names (known gap)

BLOOM models (`bigscience/bloom`, `bigscience/bloomz-7b1`) use `n_layer` and
`n_head` instead of `num_hidden_layers` and `num_attention_heads` — these are
**not** in `_HYPER_KEYS` → layer count and head count are silently skipped.
Similarly, BLOOM uses ALiBi positional bias with no fixed `max_position_embeddings`
field; instead it has `seq_length` for the training context window.

`"seq_length"` was **added to `_HYPER_KEYS`** so BLOOM's (and similar models')
training context length is now captured.  `n_layer` and `n_head` remain
unaliased — adding generic BLOOM aliases is deferred until other models using
those key names are found.

ALiBi also appears in `Gen-Verse/MMaDA-8B-Base` (`model_type=llada`): no
`max_position_embeddings`, uses `alibi: true` instead.

## 10. Additional library names

The survey expanded the set of known `library_name` values stored in
`extra_data["hf.library_name"]`:

| `library_name` | Example model | Notes |
| :--- | :--- | :--- |
| `vllm` | `mistralai/Voxtral-Mini-4B-Realtime-2602` | vLLM serving framework for multimodal models |
| `scaling` | `Aleph-Alpha/Pharia-1-LLM-7B-control` | Aleph-Alpha proprietary training framework; config 404 |
| `stanza` | `stanfordnlp/stanza-fi`, `stanfordnlp/stanza-de` | Stanford Stanza NLP; no config.json; no pipeline_tag |
| `openvino` | `OpenVINO/Mixtral-8x7B-Instruct-v0.1-int8-ov` | OpenVINO quantized model; config accessible (unlike GGUF) |
| `mlx` | `mlx-community/gemma-4-e2b-it-4bit` | Apple MLX quantized model; config accessible |
| `transformers.js` | `onnx-community/gemma-4-E2B-it-ONNX` | Transformers.js ONNX export; config accessible |
| `aion` | `polymathic-ai/aion-base` | Custom scientific foundation model framework; no model_type |
| `ml-sharp` | `apple/Sharp` | Apple Sharp 3D generation library; no config.json |
| `bagel-mot` | `ByteDance-Seed/BAGEL-7B-MoT` | ByteDance BAGEL Mixture-of-Tokens framework |
| `HY-Motion-1.0` | `tencent/HY-Motion-1.0` | Tencent Hunyuan Motion series; non-standard `library_name` value |
| `pytorch` | `qualcomm/HRNetPose` | Qualcomm native PyTorch format; no config.json |
| `sap-rpt-1-oss` | `SAP/sap-rpt-1-oss` | Self-referential: `library_name` equals the model slug; gated config |

Previously seen: `sentence-transformers`, `diffusers`, `open_clip`, `timm`,
`pyannote.audio`, `lerobot`, `TerraTorch`, `nemo`, `peft`, `gguf`.

## 11. Nested config → empty hyperparameters (known gap)

Some models split their configuration across nested sub-dicts (e.g. `llm_config`,
`vit_config`, `vae_config`, `text_config`, `vision_config`).  The extractor's
`_HYPER_KEYS` lookup is shallow — it reads only the top-level keys of
`config.json`.  When all numeric parameters are inside a nested sub-config,
the top-level search finds nothing and `hyperparameters` is returned as `{}`.

This is intentional: adding recursive key scanning would risk false matches
across heterogeneous model families.  The gap is documented and deferred until
a need to extract nested keys from a common family arises.

Affected models:

| Model | Nested key(s) | Top-level gap |
| :--- | :--- | :--- |
| `ByteDance-Seed/BAGEL-7B-MoT` | `llm_config`, `vit_config`, `vae_config` | All LM numeric keys nested |
| `sensenova/SenseNova-U1-8B-MoT` | `llm_config` | All LM numeric keys nested |
| `TencentARC/TimeLens-8B` | `text_config`, `vision_config` | All LM numeric keys nested; top level uses `dtype` not `torch_dtype` |
| `ETH-CVG/lightglue_superpoint` | `keypoint_detector_config` | Non-standard top-level keys (`descriptor_dim`, etc.) also not in `_HYPER_KEYS` |
| `polymathic-ai/aion-base` | — (no `model_type`; fully custom) | No standard keys at any level |

**`dtype` vs `torch_dtype`** (related gap): Some newer VLMs use `dtype` at the
config top level instead of `torch_dtype`.  `dtype` is not in `_HYPER_KEYS`
and is therefore silently skipped.  Example: `TencentARC/TimeLens-8B` has
`dtype: bfloat16` at the top level; the equivalent `torch_dtype: bfloat16`
would have been captured.

## 12. `architectures` field absent from config.json (known gap)

Most model configs include an `architectures` list (e.g. `["BertForMaskedLM"]`).
Some older or minimally maintained repos omit this field entirely — the key is
simply absent rather than an empty list.  The extractor handles this safely:
`meta.architecture` is `None`, while `meta.type_of_model` is still populated
from the always-present `model_type` key.

Example: `dbmdz/bert-base-turkish-cased` — config.json has `model_type: bert`
but no `architectures` field → `type_of_model="bert"`, `architecture=None`.

## 13. `model_type` vs `architectures[0]`: base type vs custom wrapper

The `model_type` field identifies the base architecture family (used for
framework routing), while `architectures[0]` names the specific Python class
(which may be a custom wrapper around the base).  These can diverge:

- `XiaomiMiMo/MiMo-Audio-7B-Instruct`: `model_type="qwen2"` (base decoder)
  but `architectures=["MiMoAudioModel"]` (Xiaomi's audio-augmented wrapper).
  The extractor captures both: `type_of_model="qwen2"`,
  `architecture="MiMoAudioModel"`.
- `mistralai/Voxtral-Mini-4B-Realtime-2602`: `model_type="voxtral_realtime"`;
  `architectures=["VoxtralRealtimeForConditionalGeneration"]` — both custom,
  both captured.

## 14. `model_type="new"` as a literal placeholder string

The Alibaba GTE reranker family uses the string `"new"` as `model_type` — not
a descriptive name but a literal placeholder retained during Transformers
upstream work.  The `architectures` class is correspondingly named
`NewForSequenceClassification`.  The extractor captures both values verbatim:
`type_of_model="new"`, `architecture="NewForSequenceClassification"`.

Example: `Alibaba-NLP/gte-multilingual-reranker-base`.

## 15. `quantized` base_model relation applied to layer-reduced models

The Hub API tag `base_model:quantized:` is not limited to numeric precision
quantization (INT4/INT8/FP8/AWQ).  It is also applied when a model is
compressed by **layer reduction** (distillation to fewer layers):

- `cross-encoder/ms-marco-MiniLM-L6-v2`: distilled from the 12-layer L12
  model to 6 layers.  Hub tags it `base_model:quantized:cross-encoder/ms-marco-MiniLM-L12-v2`.
  The extractor faithfully stores `hf.base_model_relation="quantized"` even
  though no numeric quantization occurred.

The semantic gap between "model compression" (which `quantized` was intended
for in practice) and "numeric precision reduction" (the literal meaning) is a
Hub tagging convention, not an extractor bug.

## 16. Generation config: `generation.` prefixed hyperparameters

`generation_config.json` is read alongside `config.json`.  Keys in
`_GEN_HYPER_KEYS` = (`temperature`, `top_p`, `top_k`, `repetition_penalty`,
`max_new_tokens`) are extracted and stored in `hyperparameters` with a
`generation.` prefix: e.g. `"generation.temperature"`, `"generation.top_p"`.

Example: `Qwen/Qwen3-235B-A22B` has a thinking-mode generation config that
sets `temperature` and `top_p`; these appear as `generation.temperature` and
`generation.top_p` in the extracted hyperparameters.

## 17. Non-transformer (vision/seq2seq) configs: domain-specific keys (known gap)

Models that are not standard decoder-only transformers use config schemas with
no overlap with `_HYPER_KEYS`:

| Model family | Config keys present | Keys missing from `_HYPER_KEYS` |
| :--- | :--- | :--- |
| RT-DETR (`PekingU/*`) | `d_model`, `decoder_attention_heads`, `num_queries` | All except `torch_dtype` |
| NLLB (`facebook/nllb-*`) | `d_model`, `encoder_layers`, `decoder_layers` | `d_model`, `encoder_layers`, `decoder_layers` |
| Moirai (`Salesforce/moirai-*`) | `d_model`, `patch_sizes`, `context_length` | All — custom time-series schema |
| LightGlue (`ETH-CVG/lightglue_*`) | `descriptor_dim`, `filter_threshold` | All — feature matching schema |

For these models only `torch_dtype` (if present) is captured from `config.json`;
all other hyperparameters are `{}`.  This is a known gap deferred until
specific non-LM key extraction becomes a project need.

## 18. `pipeline_tag` mismatch between card YAML and Hub API

The card YAML `pipeline_tag:` (set by the author) and the Hub API's
`transformersInfo.pipeline_tag` (inferred by the framework) can disagree:

- `TencentARC/TimeLens-8B`: card says `video-text-to-text`; Hub auto-detection
  returns `image-text-to-text` (the Qwen3VL default).
- `cross-encoder/ms-marco-MiniLM-L6-v2`: card says `text-ranking`; Hub
  transformers auto-detection returns `text-classification`.
- `dbmdz/bert-base-turkish-cased`: no `pipeline_tag` in card; Hub would infer
  `fill-mask` from the BERT config, but the card author did not set one.

The extractor always uses the **card YAML** value (author's intent), never the
Hub API auto-detection.  If the card has no `pipeline_tag`, `usage.domains`
starts empty (then the `tags` list may still contribute domains).
