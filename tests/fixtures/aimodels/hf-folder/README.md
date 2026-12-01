---
license: apache-2.0
base_model:
  - distilbert/distilgpt2
  - openai-community/gpt2
base_model_relation: finetune
datasets:
  - wikitext
  - roneneldan/TinyStories
language: en
pipeline_tag: text-generation
library_name: transformers
tags:
  - fixture
---

# Tiny GPT-2 lineage fixture

A tiny GPT-2-style causal language model used as a test fixture for the
Hugging Face folder reader. It is not trained for any real task: its weights
are random and it has no inference value.

The card states the lineage through `base_model` (a list of two Hub ids) and
`base_model_relation: finetune`, so the reader can check that a folder's card
and its sidecar files are read in the documented order.

## Intended use

Test input only. Do not use for generation.
