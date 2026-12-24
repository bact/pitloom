---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# A small list of model families

See also: [model-family-check.md](model-family-check.md) (the design and
estimate of a check on these words), [R-89](../implementation/model-claims-replay/open-rulings/output-shape.md)
(a model's own type against the folder's, the ruling this follows) and
[sbom-format-gaps-ai-models.md](sbom-format-gaps-ai-models.md) (SPDX has no
property for a model family).

**State:** a study; nothing is built. The owner asked for it on 2026-12-24: a
small list of common families, from the test fixtures first, then from
sbomminbench and sbomminbench-private. Ruled the same day: the list stays in
these notes, and a check on the words comes after 0.26.0.

## The question

A GGUF file states `general.architecture`; the `config.json` of its repository
states `model_type`. The two words often differ for one model. Pitloom writes
one of them, never both: a local GGUF file gives its own word (the folder is not
read), and the Hub route gives the `config.json`'s. So two SBOMs of one model can
state two words. A list would say when that is expected.

R-89 is about another pair: `config.json` beside an ONNX, PyTorch, Keras, HDF5,
Core ML or fastText file, whose own word is a class name or a coined word.

## What was measured (2026-12-24)

| Source | Models or words | State a type |
| --- | --- | --- |
| Test fixtures (`"model_type"` in `tests/`) | 79 words | 61 are types of transformers; the others are made up, or a repository's own |
| sbomminbench (public, commit `43b4a11`) | 102 models | 87 |
| Both benchmarks, by repository id | 711 models | 607, in 131 different words |

The benchmarks hold no model type, so each model's was read from the Hub's API
(`config`, `gguf`) at its current revision, not the pinned one; two answered
401. sbomminbench-private is not public: only counts appear here.

**Both words stated: 23 models; 12 pairs differ, and none is a known mismatch.**

| Why they differ | Models | Example |
| --- | --- | --- |
| Punctuation only | 1 | `qwen35` and `qwen3_5` |
| The GGUF word covers several types | 8 | `llama` for `mistral` and `amber`; `qwen2vl` for `qwen2_5_vl`; `gemma4` for `gemma4_unified` |
| The word of another tool that writes GGUF, not in gguf-py | 3 | `beam_vq` and `beam`; `asr` for two speech models |

Six of the 12 pairs have a `config.json` with no `architectures`: the shape of a
loader's hint file, not of a transformers config.

## Two relations, not one

1. **The same type, spelt otherwise.** A rule, not a list: compare in lower
   case without `-`, `_` and `.`. Over the 712 types of transformers no two
   share a key, so the rule joins nothing it should not today. It matches 20 of
   gguf-py's 126 words to a type beyond the 52 that are equal. A test over both
   lists would find a later collision.
2. **One GGUF word for several types.** llama.cpp's converter decides it
   (`conversion/*.py`, MIT licence): `MistralForCausalLM` and
   `MixtralForCausalLM` are registered beside `LlamaForCausalLM` under the word
   `llama`. It registers class names (`architectures`), not `model_type`, so a
   table by `model_type` needs transformers' mappings too. This is a fact about
   the GGUF loader, not about descent: a Mistral model is no Llama model.

Equal words can differ in meaning: a projector file states `clip` whatever model
it belongs to.

A family (below) is a third thing, a grouping for people. It must not be used to
decide that two words agree: `qwen2` and `qwen3` are one family and two types.

## The list

13 families cover 536 of the 607 models that state a type (88%). The words are
those met in the survey.

| Family | Model types and GGUF words | Models |
| --- | --- | --- |
| Qwen | `qwen2`, `qwen2_vl`, `qwen2_5_vl`, `qwen3`, `qwen3_moe`, `qwen3_vl`, `qwen3_5`, `qwen3_5_moe`, `qwen4_exp` and other `qwen*` | 149 |
| Llama | `llama` | 129 |
| BERT-like encoders | `bert`, `roberta`, `xlm-roberta`, `distilbert`, `modernbert`, `deberta-v2`, `electra`, `albert`, `camembert`, `mobilebert`, `nomic_bert`, `mpnet` | 110 |
| Gemma | `gemma`, `gemma2`, `gemma3`, `gemma3_text`, `gemma4`, `gemma4_unified` and other types with `gemma` in the name | 41 |
| wav2vec 2.0 and w2v-BERT | `wav2vec2`, `wav2vec2-bert` | 21 |
| GPT | `gpt2`, `gpt_neox`, `gpt_oss` | 14 |
| Mistral | `mistral`, `mixtral` | 13 |
| T5 | `t5`, `mt5` | 13 |
| CLIP-like image and text encoders | `clip`, `clip_text_model`, `siglip`, `siglip2` | 12 |
| Whisper | `whisper` | 11 |
| Phi | `phi`, `phi2`, `phi3`, `phi3_v` | 10 |
| DeepSeek | `deepseek2`, `deepseek_v3`, `deepseek_v32`, `deepseek_v4`, `deepseek_v41`, `deepseek_vl_v2` | 9 |
| ViT | `vit` | 4 |

Limits of the count: 86 of the 129 Llama models state only the GGUF word
`llama`, which also covers Mistral, Mixtral and LLaVA, so 43 are sure; one of the
129 states `amber`, a word of its own repository. The two "like" rows and `GPT`
group several makers' models by kind or by name, not by descent.
