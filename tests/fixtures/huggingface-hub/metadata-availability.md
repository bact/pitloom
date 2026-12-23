---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Hugging Face Hub survey: metadata availability patterns

See also: [README.md](README.md) (the mock data, its source and harness),
[survey-findings.md](survey-findings.md), [model-zoo.md](model-zoo.md).

**Standard access (card + config accessible)**
Full extraction: name, type_of_model, architecture, hyperparameters, license,
domains, languages, datasets, base_model, arxiv, doi.
Examples: `mistralai/Mistral-7B-v0.1`, `Qwen/Qwen3-235B-A22B`,
`bigcode/starcoder2-3b`, `openai/whisper-large-v3`, `deepseek-ai/DeepSeek-R1`,
`typhoon-ai/typhoon-7b`, `EleutherAI/gpt-neo-2.7B`,
`kakaobank/kanana-1.5-v-3b-instruct`, `LGAI-EXAONE/EXAONE-4.5-33B`,
`THUDM/GLM-4.5-Air-REAP`, `line-corporation/line-distilbert-base-japanese`,
`line-corporation/clip-japanese-base-v2`, `Salesforce/moirai-2.0-R-small`,
`HKUSTAudio/Llasa-3B`, `mistralai/Voxtral-Mini-4B-Realtime-2602`,
`TildeAI/TildeOpen-30b-64k`, `TildeAI/TildeOpen-30b`,
`openeurollm/datamix-9b-80-20`, `bigscience/bloom`, `bigscience/bloomz-7b1`,
`occiglot/occiglot-7b-eu5-instruct`, `utter-project/EuroLLM-1.7B`,
`FreedomIntelligence/BlenderLLM`, `apple/OpenELM-270M`, `MiniMaxAI/MiniMax-M2.7`,
`inclusionAI/LLaDA2.0-Uni`, `Gen-Verse/MMaDA-8B-Base`,
`XiaomiMiMo/MiMo-Audio-7B-Instruct`, `sail/Sailor2-20B`,
`Alibaba-NLP/gte-modernbert-base`, `Bencode92/tradepulse-finbert-sentiment`,
`Alibaba-NLP/gte-multilingual-reranker-base`,
`OpenVINO/Mixtral-8x7B-Instruct-v0.1-int8-ov`,
`mlx-community/gemma-4-e2b-it-4bit`, `onnx-community/gemma-4-E2B-it-ONNX`,
`PekingU/rtdetr_r50vd_coco_o365`, `PekingU/rtdetr_r50vd`,
`TencentARC/TimeLens-8B`, `dbmdz/bert-base-turkish-cased`,
`cross-encoder/ms-marco-MiniLM-L6-v2`.

**Gated config, accessible card**
`config.json` returns 401; `type_of_model`, `architecture`, and `hyperparameters`
are absent, but `license`, `language`, and `usage.domains` still come from
the card YAML.  Examples: `google/gemma-2b`, `meta-llama/Llama-3.2-1B`,
`meta-llama/Llama-3.2-3B`, `meta-llama/Llama-3.2-3B-Instruct`,
`MahmoodLab/UNI2-h`, `ai4bharat/indic-conformer-600m-multilingual`,
`pyannote/speaker-diarization-community-1`, `briaai/RMBG-2.0`,
`LGAI-EXAONE/EXAONE-Path-2.0-rev-EGFR`, `Fujitsu/Fujitsu-LLM-KG-8x7B`,
`CohereLabs/aya-23-8B` (partially gated — card 401, config 401).

**GGUF-only repo (no `config.json`, not gated)**
`config.json` returns 404 (file absent, not a permissions error); all metadata
comes from the model card YAML.  Architecture and hyperparameters are absent.
Examples: `aisingapore/Gemma-SEA-LION-v4-4B-VL-GGUF`,
`nomic-ai/nomic-embed-text-v1.5-GGUF`, `iapp/chinda-qwen3-4b-gguf`,
`cstr/mimo-asr-GGUF`, `Doses-AI/boba-0.8b-food-GGUF`, `lmg-anon/vntl-llama3-8b-v2-gguf`.
Same pattern applies to diffusers repos (`prs-eth/marigold-depth-v1-0`,
`briaai/Fibo-Edit-RMBG`, `stabilityai/stable-zero123`), PEFT adapter repos
(`windowseat-ai/windowseat-reflection`), custom-framework repos
(`Aleph-Alpha/Pharia-1-LLM-7B-control`, `Aleph-Alpha/Pharia-1-LLM-7B-control-aligned`),
other library-specific repos (`lerobot/pi05_base`, `timm/convnext_large.dinov3_lvd1689m`,
`ibm-granite/granite-geospatial-uki-flooddetection`), and stanza repos
(`stanfordnlp/stanza-fi`, `stanfordnlp/stanza-de`).
Also applies to: `openai/shap-e`, `apple/Sharp`, `FireRedTeam/FireRedVAD`,
`qualcomm/HRNetPose`, `SAP/sap-rpt-1-oss` (gated with `.pt` format files, no config.json).

**No model card, config accessible**
The card is absent (`404`), so `card_data = {}`.  Architecture and
hyperparameters come from `config.json`; `usage.domains`, `hf.language`, and
`license` are empty/None because these fields only exist in the card YAML.
**Known gap**: tags in `model_info().tags` (which do carry domain and language
info for some no-card models) are not mapped to those fields.
Examples: `UBC-NLP/serengeti-E250`, `facebook/nllb-200-distilled-600M`.

**Fully gated (card + config both return 401)**
`model_info()` exposes `card_data`, but the extractor reads `model_info` only
for `author`, `sha`, dates, and computed tag prefixes -- not for the
`card_data` object on the API response.  Result is nearly empty: only `name`,
`hf.model_id`, `hf.url`, and `hf.author` are populated.
**Known gap**: extending `_load_model_info` to read `model_info().card_data`
would improve coverage for gated repos.
Examples: `CohereLabs/aya-vision-8b`, `CohereLabs/aya-23-8B`,
`Unbabel/wmt22-cometkiwi-da`, `lelapa/InkubaLM-0.4B`
(InkubaLM's dataset is still captured via the `dataset:*` tag fallback).

**Vague license → file detection** (`"other"`, `"custom"`, …)
The raw card value is preserved in `extra_data["hf.license_raw"]`;
`_detect_license_from_hf_files` downloads license files and runs LicenseID
detection.  In tests, file detection is mocked to `(None, None)` by default
and overridden per-test when the detection path is being exercised.
Examples: `openthaigpt/openthaigpt-r1-32b-instruct`, `moonshotai/Kimi-K2.6`,
`SeaLLMs/SeaLLMs-v3-7B-Chat`, `briaai/RMBG-1.4`, `facebook/opt-2.7b`,
`facebook/opt-iml-max-1.3b`, `timm/convnext_large.dinov3_lvd1689m`,
`mistralai/Mistral-Medium-3.5-128B`, `nvidia/Nemotron-3-Nano-Omni-30B-A3B-Reasoning-BF16`,
`LGAI-EXAONE/EXAONE-4.5-33B`, `LGAI-EXAONE/EXAONE-4.5-33B-AWQ`,
`LGAI-EXAONE/EXAONE-4.5-33B-FP8`, `LGAI-EXAONE/EXAONE-4.5-33B-GGUF`,
`LGAI-EXAONE/EXAONE-Path-2.0-rev-EGFR`,
`Aleph-Alpha/Pharia-1-LLM-7B-control`, `Aleph-Alpha/Pharia-1-LLM-7B-control-aligned`,
`stabilityai/stable-zero123`, `tencent/HY-Motion-1.0`,
`MiniMaxAI/MiniMax-M2.7`, `ETH-CVG/lightglue_superpoint`, `qualcomm/HRNetPose`,
`TencentARC/TimeLens-8B` (`license_name=bsd-3-clause` — an SPDX identifier used as `license_name`).

**No license** (`license` field absent from card YAML)
`meta.license` is `None`; `hf.license_raw` is not set.
Examples: `deepseek-ai/DeepSeek-R1` (MIT via `license: mit`), contrast with:
`jinaai/jina-embeddings-v4`, `microsoft/rad-dino`, `nvidia/GR00T-N1.7-3B`,
`mesolitica/mallam-1.1B-4096`, `tencent/HY-MT1.5-1.8B`, `tencent/Hunyuan-MT-7B`,
`DCU-NLP/bert-base-irish-cased-v1`, `nlp-chula/aspect-finnlp-th`,
`microsoft/VibeVoice-ASR`, `talkie-lm/talkie-1930-13b-it`.

**Domain from `tags` instead of `pipeline_tag`**
When `pipeline_tag` is absent, the extractor scans the card `tags` list for
any value in `_DOMAIN_TAGS`.  Examples: `microsoft/swin-tiny-patch4-window7-224`
and `microsoft/resnet-18` (both have `"image-classification"` in `tags`);
`Helsinki-NLP/opus-mt-th-en` has `"translation"` in `tags`; `microsoft/phi-2`
has `"code"` in `tags` (→ `usage.domains`, not `extra_lists["hf.tags"]`).

**Dataset priority: card YAML beats `model_info` tags**
When both the card YAML `datasets:` field and `model_info().tags` carry dataset
information, card YAML always wins.  Only when `card_data.get("datasets")` is
empty does the extractor fall back to `dataset:*` prefix tags.
Two tests verify this: `test_dataset_card_yaml_takes_priority_over_info_tags`
and `test_dataset_info_tag_fallback_when_no_card_datasets`.

**`"multilingual"` language keyword**
The string `"multilingual"` is not an ISO 639-1 code but appears in real card
YAML.  The extractor's language filter only drops `False` (YAML 1.1 bool) and
empty strings, so `"multilingual"` is preserved in `extra_lists["hf.language"]`.
Examples: `jinaai/jina-embeddings-v4`, `tencent/Hy-MT1.5-1.8B-2bit-GGUF`,
`k2-fsa/OmniVoice` (646 languages listed as `["multilingual"]`).

**HF dataset-namespace repos as `DatasetReference`**
Entries in the card YAML `datasets:` list that point to
`https://huggingface.co/datasets/...` repos are wrapped as `DatasetReference`
objects with that URL as `download_url`.  `read_huggingface` itself cannot be
called on dataset repos (they have no `config.json` or model card in the model
sense).  Example: `ibm-granite/granite-geospatial-uki-flooddetection` references
`ai-for-good-lab/ai4g-flood-dataset` and `blanchon/ETCI-2021-Flood-Detection`.

**Encoder-decoder / non-transformer config keys**
The m2m_100 config (`facebook/nllb-200-distilled-600M`) uses `d_model` instead
of `hidden_size`, and `encoder_layers`/`decoder_layers` alongside
`num_hidden_layers`.  Only keys in `_HYPER_KEYS` are captured, so `d_model`,
`encoder_layers`, `encoder_attention_heads`, and their decoder counterparts are
silently skipped.  This is a general pattern for seq2seq and vision models whose
config schemas differ from standard decoder-only transformers.  See also
[survey-findings.md](survey-findings.md) §17.

**Tokenizer `model_max_length` sentinel**
Some tokenizers set `model_max_length` to `1_000_000_000_000_000_019_884_624_838_656`
(≈ 10³⁰) to indicate "unlimited".  The extractor compares against
`TOKENIZER_MAX_LENGTH_UNLIMITED = 10**20` and skips values at or above that
threshold.  Examples: `UBC-NLP/serengeti-E250`, `tencent/HY-MT1.5-1.8B`,
`pythainlp/wangchanglm-7.5B-sft-enth`.  Real (small) values such as 512
(`Falconsai/medical_summarization`) and 128 000 (`openai/privacy-filter`)
are captured normally as `hf.tokenizer_max_length`.

**Multiple domains from both `pipeline_tag` and card `tags`**
When `pipeline_tag` is set *and* the `tags` list contains additional values
that are in `_DOMAIN_TAGS`, the extractor accumulates all of them into
`usage.domains`.  See [survey-findings.md](survey-findings.md) §3 for examples and the dedup rule.  Models with three
domains: `facebook/seamless-m4t-v2-large` (`automatic-speech-recognition` +
`audio-to-audio` + `text-to-speech`).

**Quantized format repos with accessible `config.json`**
Unlike GGUF repos (where `config.json` returns 404), several other quantized or
converted formats retain the original `config.json`:

- **AWQ**: `LGAI-EXAONE/EXAONE-4.5-33B-AWQ` — config present; `torch_dtype`
  and standard keys captured.
- **FP8**: `LGAI-EXAONE/EXAONE-4.5-33B-FP8` — `torch_dtype=float8_e4m3fn`
  captured in hyperparameters.
- **OpenVINO**: `OpenVINO/Mixtral-8x7B-Instruct-v0.1-int8-ov` —
  `torch_dtype=int8` captured; `library_name=openvino`.
- **MLX**: `mlx-community/gemma-4-e2b-it-4bit` — config present;
  `library_name=mlx`.
- **ONNX / Transformers.js**: `onnx-community/gemma-4-E2B-it-ONNX` — config
  present; `library_name=transformers.js`.

All carry `base_model_relation=quantized` from the Hub API tags.

**RoBERTa-family `max_position_embeddings=514`**
RoBERTa (and XLM-RoBERTa) reserves one extra position for `[BOS]` and one for
`[EOS]`, yielding 514 rather than the 512 seen in BERT.  Both values are
captured normally by `_HYPER_KEYS`; 514 is correct and intentional, not an off-by-one.
Examples: `FacebookAI/xlm-roberta-base` (514).

**Minimal model cards (2–3 fields only)**
Some repos have near-empty card YAML.  `dbmdz/bert-base-turkish-cased` has only
`language: tr` and `license: mit` — no `pipeline_tag`, no `tags`, no `datasets`,
no `library_name`.  The extractor handles gracefully: language and license are
captured; `usage.domains` is empty; `type_of_model` and `architecture` still
come from `config.json`.

**Models with no card AND no standard config keys**
`polymathic-ai/aion-base` has a card and a config.json, but the config has no
`model_type` and no `architectures`, and the config keys (`decoder_depth`,
`encoder_depth`, `domains_in`) are all custom.  Result: `type_of_model=None`,
`architecture=None`, `hyperparameters={}`.  The domain still comes from
`pipeline_tag=any-to-any` in the card.
