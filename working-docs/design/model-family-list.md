---
Created: 2026-12-24
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# A small list of model families

See also: [R-89](../implementation/model-claims-replay/open-rulings/output-shape.md)
(a model's own type against the folder's, the ruling this follows) and
[sbom-format-gaps-ai-models.md](sbom-format-gaps-ai-models.md) (SPDX has no
property for a model family).

**State:** a study and a proposal; nothing is built. The owner asked for it on
2026-12-24: a small list of common families, from the test fixtures first, then
from sbomminbench and sbomminbench-private.

## The question

A GGUF file states `general.architecture`; the `config.json` of its repository
states `model_type`. The two words often differ for one model. R-89 keeps both
and records no conflict. A list would tell two names for one thing from a real
mismatch, and would let a reader group models by family.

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
| Not explained by a source read here | 3 | `beam_vq` and `beam`; `asr` for two speech models |

## Two relations, not one

1. **The same type, spelt otherwise.** A rule, not a list: compare in lower
   case without `-`, `_` and `.`. Over the 710 types of transformers no two
   share a key, so the rule joins nothing it should not today. It matches 20 of
   gguf-py's 126 words to a type beyond the 52 that are equal. A test over both
   lists would find a later collision.
2. **One GGUF word for several types.** llama.cpp's converter decides it
   (`conversion/*.py`, MIT licence): `MistralForCausalLM` and
   `MixtralForCausalLM` are registered beside `LlamaForCausalLM` under the word
   `llama`. This is a fact about the GGUF loader, not about descent: a Mistral
   model is no Llama model.

A family (below) is a third thing, a grouping for people. It must not be used to
decide that two words agree: `qwen2` and `qwen3` are one family and two types.

## The proposed list

13 families cover 536 of the 607 models that state a type (88%). The words are
those met in the survey.

| Family | Model types and GGUF words | Models |
| --- | --- | --- |
| Qwen | `qwen2`, `qwen2_vl`, `qwen2_5_vl`, `qwen3`, `qwen3_moe`, `qwen3_vl`, `qwen3_5`, `qwen3_5_moe`, `qwen4_exp` and other `qwen*` | 149 |
| Llama | `llama`, `amber` | 129 |
| BERT | `bert`, `roberta`, `xlm-roberta`, `distilbert`, `modernbert`, `deberta-v2`, `electra`, `albert`, `camembert`, `mobilebert`, `nomic_bert`, `mpnet` | 110 |
| Gemma | `gemma`, `gemma2`, `gemma3`, `gemma3_text`, `gemma4`, `gemma4_unified` and other types with `gemma` in the name | 41 |
| wav2vec 2.0 | `wav2vec2`, `wav2vec2-bert` | 21 |
| GPT | `gpt2`, `gpt_neox`, `gpt_oss` | 14 |
| Mistral | `mistral`, `mixtral` | 13 |
| T5 | `t5`, `mt5` | 13 |
| CLIP | `clip`, `clip_text_model`, `siglip`, `siglip2` | 12 |
| Whisper | `whisper` | 11 |
| Phi | `phi`, `phi2`, `phi3`, `phi3_v` | 10 |
| DeepSeek | `deepseek2`, `deepseek_v3`, `deepseek_v32`, `deepseek_v4`, `deepseek_v41`, `deepseek_vl_v2` | 9 |
| ViT | `vit` | 4 |

Limits of the count: a model that states only the GGUF word `llama` is counted
under Llama and may be a Mistral. `GPT` groups three makers' models by name
only; it is the weakest row.

## Proposal

1. Build relation 1 as a rule and relation 2 as a short table (`llama`,
   `qwen2vl`, `gemma4`), each row naming the converter file it was read from.
2. Use them to classify a difference as explained or not. An explained one stays
   as R-89 rules: both words, no record.
3. An unexplained one gets an `INFO:` line at most, no conflict record: 3 of 23
   were unexplained here and none is known to be wrong.
4. Keep the family table for documentation. Pitloom writes a family only as the
   source states it; a family of its own would be a new claim (`synthesized`)
   that no consumer has asked for.

## Open for the owner

- Whether steps 1 to 3 go before or after 0.26.0. Recommended: after. They
  change no name the release freezes, and the survey found no wrong result
  today.
- Whether Pitloom should write the family of the table into an SBOM.
  Recommended: no, until someone needs it.
