---
Last-Modified: 2026-12-17
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model Provenance Kit report fixtures

See also: [../aimodels/README.md](../aimodels/README.md) (the model file
fixtures) and [../pipdeptree/README.md](../pipdeptree/README.md) (the same
"captured, not authored" method for another tool).

Real, unmodified `provenancekit ... --json` standard output, for the
reader of what a run of the Model Provenance Kit prints (issue #79): the
fake kit of the tests (`tests/_fake_kit.py`) prints these files, read
through `tests/_provenance_kit.py`.
The shapes are captured, not written by hand: a `matches` entry can be
`Not Matched`, any score can be `null`, and `compare` spells `mfi_match`
where `scan` spells `mfi_match_type`.

| File | Command | Shows |
| --- | --- | --- |
| `compare-finetune-confirmed.json` | `compare distilbert/distilgpt2 bkwalsh/distilgpt2-finetuned-wikitext2` | a declared fine-tune confirmed (`weights_agree`); a low tokenizer score because one side ships no tokenizer files |
| `compare-unrelated-not-matched.json` | `compare distilbert/distilgpt2 sshleifer/tiny-gpt2` | `Not Matched`, `null` signals |
| `compare-local-folders.json` | the first pair as local snapshot folders, `HF_HUB_OFFLINE=1` | `model_a`/`model_b` are paths as typed |
| `compare-config-inconsistent.json` | a copy of the fine-tune with `n_layer` and `vocab_size` edited in `config.json`, against the original | two `config_inconsistent` entries; `observed` is a list |
| `scan-metadata-only.json` | `scan bkwalsh/distilgpt2-finetuned-wikitext2`, deep-signal database absent | every entry `mfi_only`, `Metadata Match (unverified)`, `null` weight scores |
| `scan-base-not-in-database.json` | the same scan, database installed | three `matches`, all `Not Matched` |
| `scan-confirmed.json` | `scan openai-community/gpt2`, database installed | one `Confirmed Match` (`exact_arch`) and two `Not Matched` entries |

## Method

- Tool: `cisco-ai-provenance-kit` 1.2.0 (Apache-2.0) from PyPI, with
  `torch` 2.15.0+cpu and `transformers` 5.5.4, Python 3.12, Linux.
  Captured on 2026-11-28.
- Every command also had `--json`; the files are standard output, byte
  for byte. Standard error (progress, hints, warnings) is not kept.
- The deep-signal database is `deep-signals-v2` from the Hugging Face
  dataset `cisco-ai/model-provenance-kit` (CC-BY-4.0); none of it is
  stored here.
- `time_seconds`, `timing`, `elapsed_ms`, `extract_seconds` and
  `lookup_seconds` differ on every run; a reader must not depend on them.

Hostile shapes (wrong types, an oversized file, a byte-order mark, control
characters in an id) are built inside the tests, not stored here.
