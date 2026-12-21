---
Created: 2026-12-20
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# GGUF header against model card: worked examples

See also: [README.md](README.md) (the study: method, tables, caveats) and
[decision.md](decision.md) (the rulings).

Public repos only, one or two per cause. Each record is in
`data/data.jsonl` under its repo id. Hub-sample repos were read at `main`
on 2026-12-20; "file commit" is the last commit of the chosen file then
(from `data/chain.jsonl`), which pins the file read, not the card. The
benchmark repo was read, card and file, at its pinned revision. "B" is the
card's base.

1. **Source is a root.**
   [bartowski/Qwen4-35B-A3B-GGUF](https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF),
   file `Qwen4-35B-A3B-bf16/Qwen4-35B-A3B-bf16-00001-of-00004.gguf`, file
   commit `3096ba8ce6d9`. The card says `base_model: Qwen/Qwen4-35B-A3B`
   (relation `quantized`). The header has no `general.base_model.*` key up
   to the 8 MiB cap, which the read reached after the first `tokenizer.*`
   key. B's card at the file's date has no `base_model`, so the converter
   had nothing to copy. File wins leaves this quantisation with no strong
   base at all.
2. **Two levels, original author.**
   [mistralai/Ministral-3-8B-Instruct-2512-GGUF](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512-GGUF),
   file `Ministral-3-8B-Instruct-2512-Q4_K_M.gguf`, file commit
   `65457cc28faf`. The card names `mistralai/Ministral-3-8B-Instruct-2512`;
   the header names `mistralai/Ministral-3-8B-Base-2512`, which is B's own
   card base (B's card now; its history before the file was not listed).
   All 5 sampled mistralai GGUF repos are two-level cases.
3. **Two levels, another licence version.**
   [bartowski/Llama-3.3-70B-Instruct-GGUF](https://huggingface.co/bartowski/Llama-3.3-70B-Instruct-GGUF),
   file `Llama-3.3-70B-Instruct-IQ1_M.gguf`, file commit `9c66b06c0a84`.
   The card names `meta-llama/Llama-3.3-70B-Instruct`; the header names
   `meta-llama/Llama-3.1-70B`, B's own card base (B's card now). Under file
   wins the strong lineage names only the Llama 3.1 base, whose licence is
   the Llama 3.1 Community License, not Llama 3.3's.
4. **Two levels, quantisation-aware training.**
   [google/gemma-4-12B-it-qat-q4_0-gguf](https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf),
   file `gemma-4-12b-it-qat-q4_0.gguf`, file commit `ef7b15515d7e`. The
   card names `google/gemma-4-12B-it-qat-q4_0-unquantized`; the header
   names `google/gemma-4-12B-it`, B's card base at the file's date. The
   header's `general.name` is "Hf", a directory name. All 5 sampled google
   GGUF repos are two-level cases.
5. **Two levels through a mirror.**
   [mradermacher/Qwen3.5-9B-Kimi-k3-Distilled-GGUF](https://huggingface.co/mradermacher/Qwen3.5-9B-Kimi-k3-Distilled-GGUF),
   file `Qwen3.5-9B-Kimi-k3-Distilled.Q2_K.gguf`, file commit
   `e7b50070b4a9`. The card names `khazarai/Qwen3.5-9B-Kimi-k3-Distilled`;
   the header names `unsloth/Qwen3.5-9B`, the mirror the fine-tune was
   trained from (B's card at the file's date). File wins would make an
   unsloth mirror the direct base of a third party's distillation.
6. **Two levels, a merge; the header the only source of a family.**
   [mradermacher/Goetia-26B-A4B-v1.3-Absolute-Heretic-ARA-GGUF at `800f462d2b68`](https://huggingface.co/mradermacher/Goetia-26B-A4B-v1.3-Absolute-Heretic-ARA-GGUF/tree/800f462d2b6814157c87d5826a47f93a64f615c5)
   (public sbomminbench, pinned), file
   `Goetia-26B-A4B-v1.3-Absolute-Heretic-ARA.Q2_K.gguf`. The card names the
   merge `Naphula/Goetia-26B-A4B-v1.3-Absolute-Heretic-ARA`; the header
   lists 15 bases, exactly the merge card's own 15 at the file's date
   (`google/gemma-4-26B-A4B` and 14 fine-tunes). Only the header names a
   Gemma-family model; union surfaces it.
7. **The converter never saw the card.**
   [Zubr-AI/zubr-notes-0.5b](https://huggingface.co/Zubr-AI/zubr-notes-0.5b)
   (file `zubr-notes-0.5b.Q4_0.gguf`, file commit `b0764bbf4ddb`) and
   [vmombo/Hodologic-Qwen3.5-9B-heretic-GGUF](https://huggingface.co/vmombo/Hodologic-Qwen3.5-9B-heretic-GGUF)
   (file `qwen3.5-9b-heretic-Q4_K_M.gguf`, file commit `0344899a2db6`):
   `general.name` is "Merged" and "Out", local directory names, and the
   header has no base keys, although the cards' bases
   (`Qwen/Qwen2.5-0.5B-Instruct`, `Qwen/Qwen3.5-9B`) each name a base of
   their own. In
   [Qwen/Qwen3-8B-GGUF](https://huggingface.co/Qwen/Qwen3-8B-GGUF) (file
   `Qwen3-8B-Q4_K_M.gguf`, file commit `6a569868d07d`), `general.name` is
   "Qwen3 8B Awq Compatible Instruct", which suggests Qwen converted an
   internal AWQ checkpoint, not the published repo (inferred from the
   name).
8. **Old writer.**
   [TheBloke/Llama-2-7B-Chat-GGUF](https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF),
   file `llama-2-7b-chat.Q2_K.gguf`, file commit `fd11da7ce8da`. The
   header has `general.name = "LLaMA v2"`, no `general.type` and no base
   keys: gguf-py before base-model support. The card names
   `meta-llama/Llama-2-7b-chat-hf`. File wins loses the Llama 2 licence
   lineage. All 6 sampled TheBloke repos look like this.
9. **Card silent.**
   [Luminia-productions/AETHOS-Cerberus-9B-Vision-v3.3-GGUF](https://huggingface.co/Luminia-productions/AETHOS-Cerberus-9B-Vision-v3.3-GGUF),
   file `aethos-cerberus-9b-v33-neuro-oracle-Q8_0.gguf`, file commit
   `7ce2f9bd04ed`. The card has YAML but no `base_model`; the header names
   `Qwen/Qwen3.5-9B`. Both rules give the same result: the header is the
   only source.
10. **Sibling variant, a draft file.**
    [turintech/Nemotron-3.5-Bolt-E4B-Artemis-GGUF](https://huggingface.co/turintech/Nemotron-3.5-Bolt-E4B-Artemis-GGUF),
    file `MTP/dflash-Nemotron-3.5-Bolt-E4B-Q8_0.gguf`, file commit
    `b5451dd4c6bf`. The card names `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16`;
    the header names `nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B`. The file is a
    DFlash draft model under `MTP/`, which the auxiliary-name filter
    missed (it then matched the basename only; `scripts/fetch.py` now
    matches the whole path): a card that describes the repo, not this
    file.
