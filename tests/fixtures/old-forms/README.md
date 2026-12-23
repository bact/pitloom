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
| `step-2a/` | `main` at the merge of PR 683, no release: `fields/1` on the present host |
| `step-2/` | `main` at the merge of PR 705, the end of wiring step 2: `fields/2` with typed claims beside a full `legacy` map |
| `hand/` | one file of those above with one hand-made change: a fake credential in an old-form line, statement or note, or another domain for a model |

The files of a directory are some of: a project with a dependency version
conflict (`project`), a model folder with a model card, enriched (`model`), a
fastText model (`fasttext`), a `loom.run()` fragment with a Croissant dataset
(`loom`), one with a plain dataset (`data`), the same over the dataset hash
limit (`data-capped`) and a `loom merge` of `loom` and `data` (`merged`).

`manifest.json` lists each file with its SHA-256, ref, command and forms.
Do not edit a file by hand:

```shell
python -m scripts.old_form_corpus --write
python -m scripts.old_form_corpus --check
```

Both need the three refs in the clone, so CI runs neither. The old releases use
the dependencies of the current environment, fastText's library included:
another version of a model reader or of the SPDX bindings can change the bytes.
Text fixtures are copied with LF line ends, whatever the checkout.

What today's `loom merge` does with each file, and which readers of the old
forms no file reaches, is in
`tests/scripts/test_old_form_corpus_merge.py`.

Not covered: no file holds

- `Role: sbomAuthorSupplied` (a content type set in the config);
- a content type from `magika`;
- a bare `Copyright` line with no SPDX tag;
- a `loom.run()` caller that is unknown (`Source: unknown`);
- the version note of a build-time environment lookup;
- a `Role:` line as a skill writes it;
- an `SPDX-FileContributor` entry;
- an `Evidence:` word other than `not_measured`.

All files are licensed CC0-1.0.
