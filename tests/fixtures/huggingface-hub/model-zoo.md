---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Hugging Face Hub survey: model zoo (165 model repos)

See also: [README.md](README.md) (the mock data, its source and harness),
[survey-findings.md](survey-findings.md),
[metadata-availability.md](metadata-availability.md).

## Text generation and language models

| Model ID | Pattern | Notable |
| :--- | :--- | :--- |
| `mistralai/Mistral-7B-v0.1` | Baseline transformer | Standard LLM: GQA, `Apache-2.0`, `text-generation` pipeline |
| `Qwen/Qwen3-235B-A22B` | MoE, `qwen` license (verbatim), generation config | `qwen3_moe` arch; `Qwen3MoeForCausalLM`; thinking-mode temperature+top_p |
| `Qwen/Qwen3.5-27B` | Dense Qwen3.5, GQA (8 KV heads), `Apache-2.0` | `qwen3` arch; `Qwen3ForCausalLM`; 40 attention heads / 8 KV heads |
| `openthaigpt/openthaigpt-r1-32b-instruct` | Vague license + file detection | `license=other`; `license_name=qwen` secondary field; Thai |
| `hexgrad/Kokoro-82M` | No `model_type` / `architectures` | Custom config schema → `type_of_model=None`, `architecture=None` |
| `moonshotai/Kimi-K2.6` | Vague license + file detection | `license=other` → `hf.license_raw`; `_detect_license_from_hf_files` triggered |
| `google/gemma-2b` | Gated config, custom license | 401 on config.json; `gemma` recorded verbatim |
| `meta-llama/Llama-3.2-1B` | Gated config, custom license, 8 languages | `llama3.2` recorded verbatim; config inaccessible → no arch |
| `meta-llama/Llama-3.2-3B` | Gated base, no architecture | Config gated → `type_of_model=None`; `llama3.2` recorded verbatim |
| `meta-llama/Llama-3.2-3B-Instruct` | Gated instruct, base_model finetune | Config gated; `base_model_relation=finetune` from 3B base |
| `NousResearch/Hermes-3-Llama-3.2-3B` | Not gated, llama3 license, finetune | `LlamaForCausalLM`; `llama3` recorded verbatim; finetune from Llama-3.2-3B |
| `deepseek-ai/DeepSeek-R1` | MIT license, no pipeline_tag, MoE | Empty `usage.domains`; standard SPDX MIT |
| `bigcode/starcoder2-3b` | `"code"` tag → domain, dataset ref, custom license | `code` → `usage.domains`; `bigcode-openrail-m` recorded verbatim |
| `SeaLLMs/SeaLLMs-v3-7B-Chat` | Vague license, 12 SEA/Asian languages | `license=other`; no pipeline_tag; qwen2 base |
| `typhoon-ai/typhoon-7b` | Thai-only, GQA | `["th"]`; `num_key_value_heads=8`; Apache-2.0 |
| `iapp/chinda-qwen3-4b` | Base_model finetune, DOI | Thai LLM; Qwen3-4B base; `doi:10.57967/hf/5709`; Apache-2.0 |
| `iapp/chinda-qwen3-4b-gguf` | GGUF-only, base_model quantized, scalar base_model | `base_model` as scalar string in card YAML; no config.json |
| `talkie-lm/talkie-1930-13b-it` | No config.json, finetune, no domain | No pipeline_tag → empty `usage.domains` |
| `pythainlp/wangchanglm-7.5B-sft-enth` | Multi-dataset, tokenizer sentinel | 3 datasets; `model_max_length` sentinel filtered; `CC-BY-SA-4.0` |
| `mesolitica/mallam-1.1B-4096` | No license, Malay only | `license=None`; `language=["ms"]`; mistral base |
| `llm-jp/llm-jp-3-1.8b` | Large JP vocab LLaMA | 99 584-token vocab; Apache-2.0; Japanese+English |
| `mistralai/Mistral-Medium-3.5-128B` | 22 languages, vague license, no pipeline_tag | `usage.domains==[]`; `license=other` |
| `poolside/Laguna-XS.2` | Custom `model_type` and architecture | `model_type=laguna`; `LagunaForCausalLM`; custom tags preserved |
| `abeja/gpt-neox-japanese-2.7b` | Language scalar, multi-dataset | `language: ja` scalar → `["ja"]`; cc100+wikipedia datasets |
| `ibm-granite/granite-4.1-8b` | GQA (8 KV heads), 12 languages, finetune | granite arch; finetune from granite-4.1-8b-base; Apache-2.0 |
| `Crownelius/Crow-9B-HERETIC-4.6` | `base_model_relation=merge`, 26 languages | Qwen3.5; merged/distilled from Claude |
| `SamsungSAILMontreal/Qwen3-Coder-Next-REAP` | `base_model_relation=merge`, MoE | Qwen3-Next 80B→60B expert pruning; merge relation |
| `facebook/opt-2.7b` | Vague license (other), OPT arch | `opt` arch; Meta non-commercial → `hf.license_raw=other` |
| `facebook/opt-iml-max-1.3b` | Vague license, arxiv, instruction-tuned OPT | `arxiv:2212.12017`; instruction-tuned on ~2000 NLP tasks |
| `EleutherAI/gpt-neo-2.7B` | gpt_neo arch, standard SPDX license | `GPTNeoForCausalLM`; 32 layers; Apache-2.0 |
| `stabilityai/stablelm-2-zephyr-1_6b` | stablelm_epoch arch, 12 languages | `StableLMEpochForCausalLM`; 100 352-token vocab; Apache-2.0 |
| `TinyLlama/TinyLlama-1.1B-Chat-v1.0` | Shallow LLaMA (22 layers) | Shallower than standard 7B (32 layers); Apache-2.0 |
| `microsoft/phi-2` | phi arch, `"code"` tag → domain | `code` in `_DOMAIN_TAGS`; MIT; `code` not in `hf.tags` |
| `tokyotech-llm/Qwen3-Swallow-8B-SFT-v0.2` | Qwen3 finetune, Japanese+English | SFT from CPT stage; Apache-2.0 |
| `aisingapore/Gemma-SEA-LION-v4-27B-IT` | `image-text-to-text` in tags → extra domain | Gemma3 27B; 11 SEA languages; `gemma` license |
| `FINAL-Bench/Darwin-28B-KR-Legal` | Korean legal LLM, finetune | `qwen3_5` arch; 64 layers; Korean+English |
| `Intelligent-Internet/II-Medical-8B` | Qwen3 finetune, empty card tags | Medical domain; `hidden_size=4096`; no pipeline_tag; Apache-2.0 |
| `THUDM/GLM-4.5-Air-REAP` | MoE, `base_model_relation=merge`, `Apache-2.0` | `glm4_moe` arch; `Glm4MoeForCausalLM`; Samsung REAP merge from GLM-4.5-Air |
| `Fujitsu/Fujitsu-LLM-KG-8x7B` | Gated config, NeMo library | Config 401; `library_name=nemo` → `hf.library_name`; Apache-2.0 |
| `mistralai/Voxtral-Mini-4B-Realtime-2602` | Multimodal audio+text (ASR), `vllm` library | `voxtral_realtime` arch; audio encoder + text decoder; `library_name=vllm` |
| `TildeAI/TildeOpen-30b-64k` | YaRN RoPE context extension, 7 datasets, `CC-BY-4.0` | 8 192 → 65 536 tokens via YaRN; `rope_scaling` not in `_HYPER_KEYS`; `tokenizer_max_length=65536` |
| `TildeAI/TildeOpen-30b` | Base 30B, unlimited tokenizer sentinel | Same 7 corpora; LlamaTokenizer sentinel filtered; no YaRN |
| `openeurollm/datamix-9b-80-20` | Gemma-3 tokenizer (262K vocab), no GQA, no pipeline_tag | `vocab_size=262400`; `num_kv_heads=num_attn_heads=32`; empty `usage.domains` |
| `bigscience/bloom` | BLOOM 176B, ALiBi, custom key names, custom license | `n_layer`/`n_head` not in `_HYPER_KEYS` → layers skipped; `bigscience-bloom-rail-1.0` recorded verbatim |
| `bigscience/bloomz-7b1` | BLOOM 7B, `seq_length` captured, xP3 finetune | `seq_length=2048` (new `_HYPER_KEYS` entry); finetune from bloom-7b1; `bigscience/xP3` dataset |
| `CohereLabs/aya-23-8B` | Fully gated (card + config 401) | Same pattern as `CohereLabs/aya-vision-8b`; only `hf.author` from `model_info` |
| `occiglot/occiglot-7b-eu5-instruct` | Mistral, `sliding_window` captured, 5 EU langs | `sliding_window=4096` in `_HYPER_KEYS`; finetune from occiglot-7b-eu5 |
| `Aleph-Alpha/Pharia-1-LLM-7B-control` | Config 404, custom `scaling` lib, `license_name` | `library_name=scaling`; `license_name=open-aleph-license`; 7 EU langs |
| `Aleph-Alpha/Pharia-1-LLM-7B-control-aligned` | DPO-aligned variant of control, finetune | Same `scaling` framework; `base_model_relation=finetune` from control |
| `utter-project/EuroLLM-1.7B` | 34 languages, GQA (16h/8kv), no pipeline_tag | Smallest multilingual EU model; unlimited tokenizer sentinel filtered |
| `FreedomIntelligence/BlenderLLM` | text-to-3d pipeline, Qwen2 LLM | Standard Qwen2 decoder fine-tuned for Blender script generation; `pipeline_tag=text-to-3d` |
| `hellork/BlenderLLM-IQ3_XXS-GGUF` | GGUF of BlenderLLM, text-to-3d, quantized | No config.json; `base_model_relation=quantized`; `text-to-3d` domain inherited |
| `MiniMaxAI/MiniMax-M2.7` | minimax_m2 arch, MoE with MTP, 1M context, vague license | `MiniMaxM2ForCausalLM`; `max_position_embeddings=1_000_000`; `license=other` |
| `apple/OpenELM-270M` | openelm arch, `apple-amlr` license (verbatim), head_dim captured | Custom efficient arch; `head_dim=64` in `_HYPER_KEYS` → captured; non-standard keys skipped |
| `sail/Sailor2-20B` | Qwen2, 10 SEA languages, `Apache-2.0` | Covers Thai, Khmer, Lao, Malay, Burmese, Filipino; `num_key_value_heads=8` |
| `huggingface/CodeBERTa-small-v1` | RoBERTa, fill-mask, no license, `language=["code"]` | Pre-trained on The Stack; `language="code"` preserved (non-ISO identifier) |
| `Bencode92/tradepulse-finbert-sentiment` | BERT, text-classification, finetune from finbert | `BertForSequenceClassification`; financial sentiment; `base_model_relation=finetune` |
| `OpenVINO/Mixtral-8x7B-Instruct-v0.1-int8-ov` | OpenVINO int8 quant, config accessible | Config.json present (unlike GGUF); `torch_dtype=int8` captured; `library_name=openvino` |
| `Unbabel/wmt22-cometkiwi-da` | Fully gated (card + config 401) | MT quality estimation; only `hf.author` captured |

## Embeddings, retrieval, and text classification

| Model ID | Pattern | Notable |
| :--- | :--- | :--- |
| `sonoisa/sentence-bert-base-ja-mean-tokens` | Language scalar string fix | `language: ja` → `["ja"]`; sentence-similarity; `CC-BY-SA-4.0` |
| `cl-nagoya/ruri-v3-310m` | ModernBERT, base_model finetune, arxiv | `arxiv:2409.07737`; Japanese embedding; sentence-similarity |
| `nomic-ai/nomic-embed-text-v1.5-GGUF` | GGUF-only, base_model quantized | No config.json; `base_model_relation=quantized`; nomic-embed |
| `ibm-granite/granite-embedding-97m-multilingual-r2` | ModernBERT, sentence-transformers library | 200+ languages; `hf.library_name=sentence-transformers`; feature-extraction |
| `FacebookAI/xlm-roberta-base` | fill-mask, 100+ languages, MIT | xlm-roberta arch; 250 002-token multilingual vocab |
| `distilbert/distilbert-base-multilingual-cased` | fill-mask, 6 layers (distilled), `["multilingual"]` | DistilBERT halves BERT's `num_hidden_layers` to 6; 119 547-token vocab |
| `DCU-NLP/bert-base-irish-cased-v1` | fill-mask, Irish (`ga`), no license | gaBERT; 30 000-token vocab; `license=None` |
| `airesearch/WangchanX-Legal-ThaiCCL-Retriever` | Base_model finetune, MIT, dataset ref | Fine-tuned from BAAI/bge-m3; xlm-roberta arch; Thai legal |
| `jinaai/jina-embeddings-v4` | visual-document-retrieval domain, no license | 131 072 token context; `language=["multilingual"]` keyword preserved; `license=None` |
| `HuggingFaceFW/fineweb-edu-classifier` | text-classification, base_model finetune | Fine-tuned from Snowflake arctic-embed; educational quality 0–5 |
| `tum-nlp/Deberta_Human_Value_Detector` | text-classification, `openrail++` verbatim | `openrail++` ∉ `VAGUE_LICENSE_VALUES`; not recognized by LicenseID → recorded verbatim; 20 value categories |
| `nlp-chula/aspect-finnlp-th` | text-classification, Thai financial, no license | CamemBERT-based; fine-tuned from wangchanberta; `license=None` |
| `openai/privacy-filter` | token-classification, 128 K context | `hf.tokenizer_max_length=128000` captured; custom arch |
| `line-corporation/line-distilbert-base-japanese` | fill-mask, DistilBERT (6 layers) | Japanese BERT distilled to 6 layers; `DistilBertForMaskedLM`; Apache-2.0 |
| `line-corporation/clip-japanese-base-v2` | feature-extraction, custom `clyp` model_type | Line Corp CLIP variant; `CLYPModel` arch; Apache-2.0; Japanese |
| `Alibaba-NLP/gte-multilingual-reranker-base` | text-ranking domain, `model_type="new"` placeholder | `NewForSequenceClassification`; `model_type="new"` is a literal string, not a typo |
| `Alibaba-NLP/gte-modernbert-base` | modernbert arch, sentence-similarity, multilingual | `ModernBertModel` (base encoder); `max_position_embeddings=8192` captured |
| `dbmdz/bert-base-turkish-cased` | bert, no `architectures` field, Turkish, no pipeline_tag | `model_type=bert` present; `architectures` absent → `architecture=None`; minimal card (2 fields) |
| `cross-encoder/ms-marco-MiniLM-L6-v2` | BERT, text-ranking, distilled, `quantized` relation | `hidden_size=384` (half of BERT-base); `base_model:quantized:` tag for layer reduction |

## Vision

| Model ID | Pattern | Notable |
| :--- | :--- | :--- |
| `apple/DepthPro-hf` | depth-estimation domain, custom license | `apple-amlr` recorded verbatim; DepthPro arch |
| `prs-eth/marigold-depth-v1-0` | depth-estimation, diffusers, no config | `library_name=diffusers`; no config.json → no arch |
| `usyd-community/vitpose-plus-huge` | keypoint-detection domain | ViTPose arch; human pose estimation |
| `laion/CLIP-convnext_base_w-laion2B-s13B-b82K-augreg` | zero-shot-image-classification, no config | No config.json → no arch; `library_name=open_clip` |
| `geolocal/StreetCLIP` | zero-shot-image-classification, CLIP, `CC-BY-NC-4.0` | CLIP arch; geo-localisation tags in extra_lists |
| `microsoft/swin-tiny-patch4-window7-224` | No pipeline_tag, domain from card tags | `"image-classification"` in `tags` → domain; imagenet-1k dataset |
| `microsoft/resnet-18` | image-classification from card tags | `resnet` arch; Apache-2.0; same tag-domain pattern as Swin |
| `facebook/dinov2-small` | image-feature-extraction domain | DINOv2 self-supervised ViT; Apache-2.0 |
| `microsoft/rad-dino` | image-feature-extraction, no license | DINOv2 fine-tuned on radiology; `license=None` |
| `MahmoodLab/UNI2-h` | Gated config, `CC-BY-NC-ND-4.0` | Pathology/histology ViT; restrictive NC+ND license; tags in extra_lists |
| `timm/convnext_large.dinov3_lvd1689m` | Vague license, timm library, no config | `license=other`; `library_name=timm`; no config.json |
| `briaai/RMBG-1.4` | Vague license, image-segmentation | `license=other` → `hf.license_raw`; custom tags |
| `briaai/RMBG-2.0` | Gated config, vague license | Config gated → no type_of_model; domain from card; `license=other` |
| `ibm-granite/granite-geospatial-uki-flooddetection` | image-segmentation, TerraTorch, HF dataset refs | No transformers config; two `/datasets/` repos as `DatasetReference` |
| `prithivMLmods/Flood-Image-Detection` | image-classification, siglip, arxiv, finetune | Fine-tuned from google/siglip2-base-patch16-512; `arxiv:2502.14786` |
| `LGAI-EXAONE/EXAONE-Path-2.0-rev-EGFR` | Gated config, non-standard pipeline tag | Config 401; `pathology-image-analysis` captured as domain (pipeline_tag, not tags); `license=other` |
| `windowseat-ai/windowseat-reflection` | No config, PEFT library, image-to-image | Config 404; `library_name=peft` → `hf.library_name`; Apache-2.0 |
| `stabilityai/stable-zero123` | text-to-3d, diffusers, vague license + `license_name` | No config.json; `hf.license_name=sai-nc-community`; `library_name=diffusers` |
| `openai/shap-e` | text-to-3d, MIT, no config | Generates 3D assets from text/images; no config.json; MIT |
| `apple/Sharp` | image-to-3d, `apple-amlr` license (verbatim), ml-sharp library | Single-image 3D generation; `library_name=ml-sharp`; no config.json |
| `FireRedTeam/FireRedVAD` | voice-activity-detection, no config, apache-2.0 | VAD; new `_DOMAIN_TAGS` entry; no config.json → `type_of_model=None` |
| `ETH-CVG/lightglue_superpoint` | keypoint-detection, lightglue arch, vague license | Feature matching; non-standard config keys → `hyperparameters={}`; `license=other` |
| `qualcomm/HRNetPose` | keypoint-detection, pytorch library, vague license | Native PyTorch format; `library_name=pytorch`; no config.json; `license=other` |
| `PekingU/rtdetr_r50vd_coco_o365` | rt_detr arch, object-detection, COCO+O365 | `RTDetrForObjectDetection`; only `torch_dtype=float32` from `_HYPER_KEYS`; no LM keys |
| `PekingU/rtdetr_r50vd` | rt_detr arch, object-detection, COCO-only | Same arch as coco_o365; both share arxiv:2304.08069; detection config keys not in `_HYPER_KEYS` |

## Multimodal and visual question answering

| Model ID | Pattern | Notable |
| :--- | :--- | :--- |
| `dandelin/vilt-b32-finetuned-vqa` | visual-question-answering, base_model finetune, arxiv | ViLT on VQAv2; `arxiv:2102.03334`; finetune from vilt-b32 |
| `google/deplot` | visual-question-answering + `image-text-to-text` in tags | pix2struct; both pipeline tag and card tag → two domains; `arxiv:2212.10505` |
| `Salesforce/blip-vqa-base` | visual-question-answering, `BSD-3-Clause` | `bsd-3-clause` recorded as stated; blip arch |
| `naver-clova-ix/donut-base-finetuned-docvqa` | document-question-answering, vision-encoder-decoder | `image-to-text` also captured via card tags; donut arch |
| `impira/layoutlm-document-qa` | document-question-answering, language scalar | `language: en` scalar → `["en"]`; layoutlm arch; MIT |
| `google/tapas-large-finetuned-wtq` | table-question-answering, language scalar, dataset ref | `language: en` scalar; dataset ref; tapas arch |
| `llava-hf/LLaVA-NeXT-Video-7B-hf` | video-text-to-text + image-text-to-text (two domains) | Both pipeline tag and card tag → two domain entries; `llava2` recorded verbatim |
| `aisingapore/Gemma-SEA-LION-v4-4B-VL` | image-text-to-text, `gemma` license (verbatim), SEA, finetune | Gemma3 multimodal; 9 SEA languages; finetune from google/gemma-3-4b-it |
| `openvla/openvla-7b` | robotics + image-text-to-text (two domains), MIT | VLA policy; pipeline tag and card tag → two domains |
| `nvidia/Nemotron-3-Nano-Omni-30B-A3B-Reasoning-BF16` | any-to-any domain, vague license | Reasoning + audio+video+text; `license=other`; card dataset takes priority |
| `briaai/Fibo-Edit-RMBG` | image-to-image, arxiv, base_model finetune | `arxiv:2511.06876`; finetune from briaai/Fibo-Edit; diffusers |
| `baidu/ERNIE-Image-Turbo` | text-to-image, diffusers, Chinese+English | Distilled DiT; `library_name=diffusers`; Apache-2.0 |
| `Doses-AI/boba-0.8b-food-GGUF` | image-text-to-text, GGUF, food domain | No config.json → `type_of_model=None`; finetune from Qwen3.5-0.8B |
| `bakrianoo/arabic-legal-documents-ocr-1.0` | image-text-to-text, `gemma` license (verbatim), Arabic OCR | Gemma3; `gemma` recorded verbatim; scanned Arabic legal documents |
| `kakaobank/kanana-1.5-v-3b-instruct` | image-text-to-text, `kanana-license` (verbatim) | `kanana-1.5-v` arch; `KananaVForConditionalGeneration`; Korean VLM |
| `LGAI-EXAONE/EXAONE-4.5-33B` | image-text-to-text, vague license, 6 languages | `exaone4_5` arch; Korean+multilingual; `license=other` → `hf.license_raw` |
| `LGAI-EXAONE/EXAONE-4.5-33B-AWQ` | AWQ quantized, config accessible (unlike GGUF) | Config present; `base_model_relation=quantized`; `license=other` |
| `LGAI-EXAONE/EXAONE-4.5-33B-FP8` | FP8 quantized, `torch_dtype=float8_e4m3fn` | `torch_dtype` in `_HYPER_KEYS` → captured in hyperparameters |
| `LGAI-EXAONE/EXAONE-4.5-33B-GGUF` | GGUF, no config.json, vague license | `type_of_model=None`; `base_model_relation=quantized`; `license=other` |
| `aisingapore/Gemma-SEA-LION-v4-4B-VL-GGUF` | GGUF-only VLM, `gemma` license (verbatim), SEA langs | No config.json; `image-text-to-text`; 9 SEA languages; `gemma` recorded verbatim |
| `Gen-Verse/MMaDA-8B-Base` | llada arch, ALiBi positional bias, any-to-any, MIT | ALiBi: no `max_position_embeddings`; `vocab_size=32000` captured; masked-token diffusion |
| `mlx-community/gemma-4-e2b-it-4bit` | MLX 4-bit quant, gemma4 arch, any-to-any | `library_name=mlx`; config.json accessible; `base_model_relation=quantized` |
| `onnx-community/gemma-4-E2B-it-ONNX` | ONNX export, gemma4 arch, transformers.js | `library_name=transformers.js`; config.json accessible; `base_model_relation=quantized` |
| `ByteDance-Seed/BAGEL-7B-MoT` | bagel arch, any-to-any, nested config | Mixture-of-Tokens multimodal; `hyperparameters={}`; `library_name=bagel-mot` |
| `sensenova/SenseNova-U1-8B-MoT` | neo_chat arch, any-to-any, nested config | `NEOChatModel`; Chinese+English; `hyperparameters={}` |
| `inclusionAI/LLaDA2.0-Uni` | llada2_moe arch, discrete diffusion, any-to-any | Masked-token diffusion model; `LLaDA2MoeModelLM`; Apache-2.0 |
| `XiaomiMiMo/MiMo-Audio-7B-Instruct` | qwen2 base + MiMoAudioModel wrapper, any-to-any | Architecture field captures custom wrapper; `model_type=qwen2` (base) preserved |
| `tencent/HY-Motion-1.0` | text-to-3d, custom config, vague license + `license_name` | `library_name=HY-Motion-1.0`; non-standard config → `type_of_model=None`; `hf.license_name=tencent-hunyuan-community` |
| `TencentARC/TimeLens-8B` | qwen3_vl, nested text_config, video-text-to-text, `dtype` key | All LM keys inside `text_config` → `hyperparameters={}`; `dtype` (not `torch_dtype`); `license_name=bsd-3-clause` |
| `polymathic-ai/aion-base` | aion library, any-to-any, no model_type | Scientific foundation model; `library_name=aion`; config accessible but no model_type/architectures → all None |

## Audio and speech

| Model ID | Pattern | Notable |
| :--- | :--- | :--- |
| `openai/whisper-large-v3` | 99-language ASR, YAML 1.1 boolean hazard | ISO code `"no"` parsed as `False` → filtered; Apache-2.0 |
| `facebook/seamless-m4t-v2-large` | ASR pipeline + `audio-to-audio` + `text-to-speech` from tags | Three domains captured; `CC-BY-NC-4.0` |
| `ibm-granite/granite-speech-4.1-2b` | ASR, base_model finetune, 6 languages | Conformer + Q-Former + granite LM; finetune from granite-4.0-1b-base |
| `ai4bharat/indic-conformer-600m-multilingual` | Gated ASR, 22 Indian language codes | MIT; config gated; 22 ISO language codes extracted from card |
| `cstr/mimo-asr-GGUF` | GGUF ASR, base_model quantized | Qwen2-based; quantized from XiaomiMiMo/MiMo-V2.5-ASR; zh+en |
| `microsoft/VibeVoice-ASR` | ASR with diarization, arxiv, no license | 51+ languages; `arxiv:2601.18184`; vibevoice arch; `license=None` |
| `neurlang/ipa-whisper-medium` | ASR → IPA phonetics, base_model finetune | Fine-tuned from whisper-medium; outputs IPA transcriptions; 74 languages |
| `indonesian-nlp/wav2vec2-indonesian-javanese-sundanese` | ASR, 3 languages (id+jv+su), finetune | Fine-tuned from facebook/wav2vec2-large-xlsr-53 |
| `jonatasgrosman/wav2vec2-large-xlsr-53-japanese` | Language scalar, DOI | `language: ja` scalar; `doi:10.57967/hf/3568`; ASR domain |
| `k2-fsa/OmniVoice` | text-to-speech domain, arxiv, base_model finetune | 646 languages as `["multilingual"]`; `arxiv:2604.00688`; Qwen3-0.6B base |
| `drbaph/OmniVoice-bf16` | text-to-speech domain, finetune | BF16 conversion of k2-fsa/OmniVoice; same TTS domain |
| `pyannote/speaker-diarization-community-1` | speaker-diarization domain, gated, pyannote.audio | `CC-BY-4.0` (permissive, despite gating); no config.json; `library_name=pyannote.audio` |
| `HKUSTAudio/Llasa-3B` | text-to-speech, LLaMA arch, large vocab | `LlamaForCausalLM` repurposed for TTS; `vocab_size=193800` (speech tokens); `CC-BY-NC-4.0` |

## Translation, seq2seq, and domain-specific

| Model ID | Pattern | Notable |
| :--- | :--- | :--- |
| `facebook/nllb-200-distilled-600M` | No model card, config accessible; 200 languages | m2m_100 arch; 256 K vocab; `d_model`/`encoder_layers` outside `_HYPER_KEYS` |
| `Helsinki-NLP/opus-mt-th-en` | Translation domain from card tag (no pipeline_tag) | `"translation"` in card `tags` → domain; marian arch; Thai→English |
| `tencent/HY-MT1.5-1.8B` | Translation from tag, no license, tokenizer sentinel | `"translation"` in tags; `model_max_length` sentinel filtered; `license=None` |
| `tencent/Hy-MT1.5-1.8B-2bit-GGUF` | GGUF quantized, `"multilingual"` language keyword | No config.json; `language=["multilingual"]`; `base_model_relation=quantized` |
| `tencent/Hunyuan-MT-7B` | Translation from tag, no license | Same hunyuan arch as HY-MT1.5; `license=None` |
| `protonx-models/protonx-legal-tc` | text2text-generation, NC license → other, Vietnamese | T5; proprietary non-commercial → `license=other` → `hf.license_raw` |
| `ReDiX/Legal-Embedding-ita-0.6B` | sentence-similarity, Italian legal, `CC-BY-NC-4.0` | Qwen3 base; Italian legal corpus |
| `lmg-anon/vntl-llama3-8b-v2-gguf` | GGUF, base_model quantized, llama3 license | Quantized from rinna/llama-3-youko-8b; translation domain |
| `sugoitoolkit/Sugoi-14B-Ultra-GGUF` | GGUF, base_model as list | `base_model: ["sugoitoolkit/Sugoi-14B-Ultra-HF"]` → first entry extracted |
| `Falconsai/medical_summarization` | T5 summarization, tokenizer max length | `model_type=t5`; `hf.tokenizer_max_length=512` captured |
| `UBC-NLP/serengeti-E250` | No model card, 250 K-vocab Electra, tokenizer sentinel | Domains/languages only in `model_info.tags` → not captured; sentinel filtered |
| `CohereLabs/aya-vision-8b` | Fully gated, license not captured | Card + config 401; `CC-BY-NC-4.0` only in `model_info` object |
| `lelapa/InkubaLM-0.4B` | Fully gated, dataset captured via tag fallback | Card + config 401; `dataset:lelapa/Inkuba-Mono` captured from `model_info` tags |
| `nvidia/GR00T-N1.7-3B` | Robotics domain, no license | Humanoid robot foundation model; `pipeline_tag=robotics`; `license=None` |
| `lerobot/pi05_base` | Robotics, lerobot library, custom license, no config | `license=gemma`; `library_name=lerobot`; no config.json; Pi0.5 policy |
| `Salesforce/moirai-2.0-R-small` | `time-series-forecasting` domain, custom config keys | New `_DOMAIN_TAGS` entry; config keys (`d_model`, `patch_sizes`) not in `_HYPER_KEYS` → empty hyperparameters; `CC-BY-NC-4.0` |
| `stanfordnlp/stanza-fi` | stanza library, no config, Finnish, empty domains | `library_name=stanza`; no pipeline_tag → empty `usage.domains`; language=`["fi"]` |
| `stanfordnlp/stanza-de` | stanza library, no config, German | Same pattern as stanza-fi; language=`["de"]`; no config.json |
| `SAP/sap-rpt-1-oss` | tabular-classification, gated config, self-referential `library_name` | Uses `.pt` files; `library_name=sap-rpt-1-oss` (same as model slug); `arxiv:2506.10707` |
