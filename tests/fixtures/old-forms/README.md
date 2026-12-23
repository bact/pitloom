---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Old-form corpus

SBOMs and loom fragments in the forms of earlier releases, the probe corpus of
old-form input for the last wiring step (release gates RG-C4, RG-W5).

| Directory | Written by |
| :--- | :--- |
| `v0.25.2/` | release v0.25.2: `fields/1`, markers on the old host |
| `step-2/` | `main` at the merge of PR 705, the end of wiring step 2: `fields/2` with typed claims beside a full `legacy` map |
| `hand/` | the v0.25.2 loom fragment with one hand-made old provenance line, or statement, holding a fake credential |

Each directory of a ref holds a project with a dependency version conflict
(`projects/dependency-pin-conflict`), a model folder with a model card,
enriched (`aimodels/hf-folder` and a Safetensors file), and a `loom.run()`
fragment (the same model file and `croissant/full.json`).

`manifest.json` lists each file with its SHA-256, ref, command and forms.
Do not edit a file by hand:

```shell
python -m scripts.old_form_corpus --write
python -m scripts.old_form_corpus --check
```

Both need the two refs in the clone, and the dependencies of the current
environment: another version of a model reader or of the SPDX bindings can
change the bytes.

What today's `loom merge` does with each file is in
`tests/scripts/test_old_form_corpus.py`. All files are licensed CC0-1.0.
