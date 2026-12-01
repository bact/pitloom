---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Hugging Face Hub mock data

`tests/extract/huggingface/` exercises `pitloom.extract.remote.huggingface`
entirely through mocks -- no network calls are made at test time.  The survey
covers **165 real model repositories** observed on Hugging Face Hub in May 2026.

## Data source

The 165 models were chosen to stress-test every branch of the extractor.
They span a wide range of tasks, access restrictions, and metadata patterns:

- **Mainstream LLMs**: Mistral, Qwen, DeepSeek, LLaMA, Gemma, Phi, GPT-Neo,
  StableLM, OPT, TinyLlama; instruction-tuned, reasoning, and MoE variants.
- **Regional and low-resource models**: Thai, Japanese, Korean, Indonesian, Malay,
  Arabic, Irish, Indic (22 languages), SEA multilingual, African multilingual.
- **Multimodal and vision-language**: VQA (ViLT, BLIP, DePlot), document
  understanding (Donut, LayoutLM, Tapas), image+text (LLaVA, Gemma-3, OCR),
  text-to-image (ERNIE), food image recognition (Boba), video+text (LLaVA-Video).
- **Vision**: depth estimation (DepthPro, Marigold), keypoint detection (ViTPose),
  image segmentation (RMBG, geospatial flood), CLIP variants, DINOv2 and
  fine-tunes, ResNet/Swin.
- **Audio and speech**: ASR (Whisper, wav2vec2, Conformer, MiMo-ASR),
  TTS (OmniVoice), speaker diarization (pyannote), audio-to-audio translation
  (SeamlessM4T).
- **Embeddings and retrieval**: sentence-BERT (Japanese, Thai), ModernBERT
  (Ruri, Granite), CLIP/visual retrieval (Jina), fill-mask BERT family
  (XLM-RoBERTa, DistilBERT, gaBERT).
- **Domain-specific**: legal (Korean, Thai, Vietnamese, Italian, Arabic),
  medical summarization, educational quality scoring, human value detection,
  geospatial flood detection, food classification, robotics (GR00T, OpenVLA, Pi0.5).
- **Translation and seq2seq**: NLLB (200 languages), Opus-MT, Hunyuan-MT,
  protonX-legal T5.
- **Special-format repos**: GGUF-only (no `config.json`; multiple model families),
  diffusers repos (Marigold, Fibo-Edit, ERNIE), lerobot, timm, pyannote.audio,
  sentence-transformers, TerraTorch.
- **Access-restricted repos**: gated config (gemma-2b, Llama variants, UNI2-h,
  Indic-Conformer, pyannote), fully gated card+config (aya-vision, InkubaLM),
  no model card with config accessible (NLLB, Serengeti-E250).

Two dataset-namespace entries (`ai-for-good-lab/ai4g-flood-dataset`,
`blanchon/ETCI-2021-Flood-Detection`) appear in the granite-geospatial model card
`datasets:` field -- these are HuggingFace `/datasets/` repos, not model repos,
and cannot be passed to `read_huggingface`.  They appear as `DatasetReference`
objects in the extracted metadata.

## Why mocks instead of live API calls

Using real network calls in tests creates four problems:

1. **Flaky CI**: HuggingFace Hub access can be rate-limited, authenticated, or
   temporarily unavailable.
2. **Credential requirements**: gated models (Llama, Gemma, pyannote, etc.) require
   an accepted agreement and a token -- impossible to replicate in public CI.
3. **API instability**: model card YAML, config files, and computed tags can change
   at any time; tests would drift silently.
4. **Latency**: fetching dozens of large `config.json` files from the Hub in every
   test run would be prohibitively slow.

Mocks solve all four: each test controls exactly what the Hub "returns", including
401 responses, missing files, scalar vs. list YAML values, and exotic tag combinations
that may be rare or impermanent in the wild.

## How the mock harness works

`_patch_hf_calls(...)` is a context manager defined in the test file.  It wraps
`unittest.mock.patch.multiple()` over four private functions:

| Patched function | Replaced with | What it simulates |
| :--- | :--- | :--- |
| `_safe_load_json` | `MagicMock(side_effect=...)` keyed on filename | Returns inline dict for `config.json`, `tokenizer_config.json`, `generation_config.json`; `None` for 401/missing |
| `_load_model_card` | `MagicMock(return_value=(text, data))` | Returns model card prose + YAML frontmatter as a `(str, dict)` tuple; `(None, {})` for inaccessible/absent cards |
| `_load_model_info` | `MagicMock(return_value={...})` | Returns Hub API metadata: `author`, `sha`, `created_at`, `last_modified`, and computed `tags` list |
| `_detect_license_from_hf_files` | `MagicMock(return_value=(None, None))` | Suppresses real network calls for license-file detection; overridden per-test when detection is under test |

Each test function constructs its own `config`, `tokenizer_config`,
`generation_config`, `card_data`, and `hub_info` dicts as inline Python
literals that mirror the real API responses captured from HuggingFace Hub.
Tests are therefore self-contained: they assert on `read_huggingface()`'s
output without touching a network, a filesystem outside the test process,
or any installed model weights.

The shared helper `_make_card_data(*, license, pipeline_tag, tags, language, ...)`
assembles a card YAML frontmatter dict with only the keys that are non-None,
matching the real API behaviour where absent fields simply do not appear.
## Survey notes

The survey of the 165 model repositories is split by topic:

- [survey-findings.md](survey-findings.md): what the survey found and how
  the extractor changed (18 findings)
- [metadata-availability.md](metadata-availability.md): which metadata each
  access pattern yields
- [model-zoo.md](model-zoo.md): every model repository, by task, with its
  pattern
