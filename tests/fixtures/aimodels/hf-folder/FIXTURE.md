---
Last-Modified: 2026-11-28
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Hugging Face folder fixture

A local model folder in the layout `transformers` writes, for tests of the
folder reader and its sidecar files. All the text files here are hand-written
and carry no real training data; the values are plausible, not measured.

| File | Role |
| :--- | :--- |
| `config.json` | Architecture and hyperparameters (`GPT2LMHeadModel`, 2 layers, 64-dim embeddings). |
| `generation_config.json` | Default sampling settings and token ids. |
| `tokenizer_config.json` | Tokenizer class, `model_max_length` and two `added_tokens_decoder` entries (one `special`). |
| `tokenizer.json` | Structurally real `tokenizers` file: 2 added tokens, a BPE vocabulary of 14 entries and 4 merges. |
| `README.md` | Model card with YAML front matter; `base_model` is a list of two ids, relation `finetune`. |

The weights are not in this folder. `make_hf_folder()` in
`tests/_model_fixtures.py` copies the five sidecar files above into a
temporary directory and adds a small `model.safetensors` taken from
`tests/fixtures/aimodels/safetensors/`, so the binary is never committed twice.

See also: [AI model fixtures](../README.md) (summary and licences).
