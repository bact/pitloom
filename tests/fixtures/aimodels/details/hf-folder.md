---
Last-Modified: 2026-11-28
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Hugging Face folder fixture

File details for `hf-folder/`. See also: [AI model fixtures](../README.md)
and [FIXTURE.md](../hf-folder/FIXTURE.md) (what each file is for).

| Property | Value |
| :--- | :--- |
| Format | Hugging Face model folder (text sidecars) |
| Architecture | GPT-2 (`GPT2LMHeadModel`, 2 layers, 64-dim embeddings) |
| Weights | Not stored here; `make_hf_folder()` adds `phi-tiny-random.safetensors` as `model.safetensors` |
| License | CC0-1.0 (hand-written) |
| Card `base_model` | `distilbert/distilgpt2`, `openai-community/gpt2` (list) |
| Card `base_model_relation` | `finetune` |
| Required library | none for the sidecars |
