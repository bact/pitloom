---
Created: 2026-12-24
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Which base model do these weights come from

Companion to `../SKILL.md`, which holds the rule for when to read this.

## What is declared

A `descendantOf` relationship is what a source states, not a measurement:

- a model file or folder, local or at a Git URL: its README/model card
  (read only with `--enrich`) and a GGUF header. A GGUF at a Git URL is not
  read by default (`[reader-unsafe/remote]`; `--trust-model-files` only for a
  repository the user says is trusted);
- a Hugging Face model id or URL: the model's card.

No `descendantOf` means no base model was read, not that there is none.
Name the source of each (model card or GGUF header).

## Checking the weights (Model Provenance Kit)

```bash
loom model ./my-model --enrich --provenance-scan -o sbom.spdx3.json
```

- Only when the user asks for, or agrees to, a weight check **and** states the
  model files are trusted: the kit loads the weights, and a scan may contact
  the Hugging Face Hub. Non-interactive without both: do not run it; report
  the declared base model and the command.
- `--provenance-scan` is newer than Pitloom 0.25.2: if `loom model --help`
  does not list it, say the installed release cannot check weights.
- The kit (`provenancekit`) is installed separately; never install it
  yourself. Missing: `ERROR:` `[provenance-kit-missing]`, exit 1, no SBOM (so
  is a kit that cannot be run: `[provenance-scan-unusable/kit-command]`,
  `/start`). Report it and offer the command without `--provenance-scan`.
- A kit run that starts and fails is a `WARNING:`
  `[provenance-scan-unusable]`, exit 0: the SBOM is written, the weights were
  not checked. Say so; do not run it again unasked.
- It scans a local model folder holding `config.json` and one whole weight
  file, `model.safetensors`. Sharded weights, another file name or
  `adapter_config.json` get no scan (`[provenance-scan-no-effect]`), and
  neither does a GGUF or ONNX file. The SBOM records each model not scanned
  as a source outcome `refused`, `tool-not-applicable`: the weights were not
  checked, so report no result of the check. A sharded folder also needs one
  file named for `loom model` (`[model-ambiguous]`).
- A Hugging Face id, wheel, sdist, environment or URL target gets no scan
  (one `WARNING:`).
- It compares with a declared base model only when that model is already in
  the local Hugging Face cache; it never downloads it.

## Reading the result

Only confirmed matches are recorded, as `base_model_match` claims and, for a
model that is not the declared base, an `other` relationship whose comment is
`weight match: sharesWeightsWith`. Shared weights give no direction and prove
no lineage. No confirmed match proves nothing either. Report every
`WARNING:`, `base-model-conflict` above all, and keep both the declared and
the measured answer.

Flags and bounds: `cli-flags.md`. Full page:
<https://bact.github.io/pitloom/model-provenance-kit/>.
