---
Created: 2026-12-30
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence decision rules: sources and examples

See also: [Licence decision rules](licence-decision-rules.md), the rules that
this page shows at work.

## Sources per subject

Where Pitloom takes the licence of each subject from, and when. The licences
stated and those of the files are declared; [one is
concluded](licence-decision-rules.md#what-pitloom-concludes-for-a-project) only
where all agree, but for a dataset, for which none is concluded.

| Subject | Stated licence (declared) | Licence files read | What the files give |
| --- | --- | --- | --- |
| Project directory, `loom project`, `generate_project_sbom()`, the Hatchling build hook | `project.license`, `[tool.poetry] license`, `setup.cfg`/`setup.py` `license`, the `License ::` classifiers, then (not on the hook) a `.egg-info`/`.dist-info` beside the project for a licence these leave unstated | every one of `CITATION.cff`, `codemeta.json`, then the [licence files](licence-files.md#names-of-licence-files) at the root, read after every stated licence | A **declared** licence each. A stated placeholder (`UNKNOWN`, `NOASSERTION`) gives way to one, with one `INFO:` ([`metadata-no-effect/placeholder`](message-codes-metadata-no-effect.md#metadata-no-effectplaceholder)). |
| sdist | `License-Expression`/`License` of its `PKG-INFO`, the `License ::` classifiers; its `pyproject.toml` when these state none or a placeholder. Two that differ are a conflict, with one `WARNING:` ([`metadata-conflict`](message-codes-metadata.md#metadata-conflict)): `PKG-INFO`'s stands | the same files at the root of the directory holding `PKG-INFO` | As for a project directory. |
| Wheel, `loom wheel` | `License-Expression`/`License` of its `METADATA`, the `License ::` classifiers | its [licence files](licence-files.md#names-of-licence-files) right in `.dist-info/licenses/` or in `.dist-info`, and any other file there that a `License-File` header names; none in a sub-folder | As for a project directory. |
| Wheel, `loom embed-wheel` with `--project-dir` | the wheel's `METADATA`, as above | the wheel's, as above, and the project directory's, as for a project | As for a project directory. |
| Dependency (installed, in a project SBOM or `loom env`) | installed `License-Expression`/`License`, then `License ::` classifiers, then the PyPI record | its `License-File` entries (under `.dist-info/licenses/`, else at the `.dist-info` root; with none, the [licence files](licence-files.md#names-of-licence-files) at that root), always; with `read-dependency-license-files` off, only when the first of these that is stated names no SPDX licence, or is several classifiers of which one names none | A **declared** licence each, as for a project directory. |
| Model file, `loom model <file>` | the [licence key](licence-lists.md) of the model file; with `--enrich` (or `loom enrich`) the `license` of the `README.md` or `MODEL_CARD.md` beside it too | none: a `LICENSE` beside one file may be of something else; one `INFO:` names it | - |
| Model folder, `loom model <folder>`, or a folder of a Git repository | as for a model file | always, every [licence file](licence-files.md#names-of-licence-files) right in the folder given, and right in the model where that is a directory in it (a SavedModel, an `.mlpackage`), and no `CITATION.cff` or `codemeta.json`; none in a sub-folder or in the folder above | A **declared** licence each, as for a project directory. Beside a card that lists several licences, a file adds its own only when that is none of them. |
| Model in a project, on each route that reads the project directory | as for a model file | always, the same files right in the folder that holds the model, unless that is the project directory itself or has an `__init__.py`: those are the project's. Those right in a model that is a directory (a SavedModel, an `.mlpackage`) too, wherever it is | As for a model folder. |
| Model in a wheel (`loom wheel`, `loom embed-wheel`) | the licence key of the model file | none, with no line (`loom env` lists no model) | - |
| Hugging Face Hub model | the model card's `license`, each of a list; not the licence key of its model files, which are not downloaded | always, every [licence file](licence-files.md#names-of-licence-files) at the top of the repository, at the commit the Hub states; none in a sub-folder, no `NOTICE` | As for a model folder. An `other` in the card is also kept as a property. |
| Dataset | of a Hub model: the dataset card's `license`, from the Hub; of a `loom` library call: the licence the caller gives, else that of a Croissant file it names or of the dataset card in the dataset's directory | none | - |

What needs the network: the PyPI record of a dependency, and a Hub model with
its datasets. With `--offline` neither is asked. Everything else is read from
disk.

### Files that are never taken

| File | Why |
| --- | --- |
| the licence file at the top of a Git repository, for a model folder below it | it may be of the code. The model's folder states the model's licence; a model at the top is read with the files there |
| a link in a model folder given to a file out of that folder | the folder is the model; with the project given, the project is the bound, and the link is read |
| a licence file in a sub-folder of a project, of a model folder or of a Hub repository | it may be of the part in that sub-folder |
| `NOTICE`, beside a project, a dependency or a model | it lists attributions, which name the licences of others |
| the licences of bundled code (`LICENSE-third-party.txt`, a `vendor` folder) | they are of another component |
| the licence of one other file (`logo.png.license`), and a project's `LICENSES/` folder | they are of single files |
| a model card in a local folder, without `--enrich` | enrichment is [off by default](cli.md#enrich-an-sbom) |
| `config.json` of a model | it has no licence key |

A dependency stating `License: GNU LGPL` (no SPDX licence) and the `LGPLv3+`
classifier has its files read; beside the verbatim LGPL 3.0 text the
classifier makes the conclusion `LGPL-3.0-or-later`, rule `stated-twin`. With
the classifier alone the files are read too, unless
`read-dependency-license-files` is off. When its files are read, the licence they name is declared beside the stated value,
unless that names no licence:

- No stated value, or `NOASSERTION`/`UNKNOWN`, or a text that names no licence
  (`see LICENSE`, `Expat license`): the files' licence is the declared one.
  An `INFO:` names the text passed over.
- A `License` header that holds the licence text the files hold: that licence,
  declared by the header.
- A stated text that names only the family of the files' licence (`Apache
  Software License` beside `Apache-2.0`): both are declared, the files'
  licence is concluded, and there is no conflict.
- A stated family the files' licence is outside (`BSD License` beside `MIT`):
  both are declared, none is concluded, and a `conflict` Annotation lists both,
  each `coexisting`.

## Worked examples

A project states `GPLv2` and ships the GPL 2.0 text as `LICENSE`:

- declared `GPL-2.0`: `GPLv2` re-spelt, and the text, which states no
  variant; a bare deprecated id stays as written, its provenance noting the
  two ids it could mean;
- concluded `GPL-2.0-only`, rule `variant-default`: nothing states the
  variant, so it is that of [`license-variant`](licence-decision-rules.md#the-variant-nothing-states),
  `only` by default;
- the two are no conflict: the conclusion only says more.

A project's `LICENSE` holds only the Apache 2.0 notice, after the
copyright lines:

- the whole notice declares `Apache-2.0`, whatever else is stated;
- so does a part of it, word for word and with no gap, that LicenseID tells
  is of that licence: its first sentence, alone or with the one that gives the
  address. Its first line alone (under 100 characters) and its last sentences,
  which do not name the licence, declare no Apache-2.0;
- a text of under 30 words is matched by the licence's name in it, so the
  first sentence declares `Apache-2.0` with a few other words beside it too;
- any other file that holds more, even three words beside the whole notice, or
  sentences of it with a gap between them, declares nothing. It is said unless
  the licence it names is concluded:

  ```text
  INFO: FILE=LICENSE: only a notice or fragment of Apache-2.0; not concluded without a stated licence that agrees [license-ambiguous/notice]
  ```

A project's `LICENSE` holds only a sentence of 100 characters or more that offers two
licences ("dual-licensed under the Apache License, Version 2.0 and the GNU General
Public License ... any later version", or "licensed under the Apache License, Version
2.0 or the MIT license" below a copyright line): `Apache-2.0 OR GPL-2.0-or-later`, or
`Apache-2.0 OR MIT`, is declared and concluded. With a condition beside it ("for
academic use only"), or with "the Commons Clause", none is concluded. The same sentence
in a README or in a source file's header gives the package no licence.

A model folder holds `model.safetensors`, whose `modelspec.license` is `MIT`,
and other files:

| Beside the model | Declared | Concluded |
| --- | --- | --- |
| nothing | `MIT` | `MIT`, rule `sole-statement` |
| `LICENSE`, the MIT text | `MIT`, by both | `MIT`, rule `statements-agree` |
| `LICENSE`, the Apache 2.0 text | `MIT` and `Apache-2.0` | none, with a `conflict` and one `WARNING:` ([`license-conflict/license-file`](message-codes-licence-conflicts.md#license-conflictlicense-file)) |
| `LICENSE`, the MIT text, and `LICENSE-APACHE`, the Apache 2.0 text | `MIT` and `Apache-2.0` | none, as above |
| `README.md` with `license: apache-2.0`, and `--enrich` | `MIT` and `Apache-2.0` | none, as above |
| `sub/LICENSE`, the Apache 2.0 text | `MIT` | `MIT`: the file is not read |
| `LICENSE`, a Git LFS pointer | `MIT` | none, with a `WARNING:` that says why it was not read |
| `LICENSE`, a link out of the folder | `MIT` | `MIT`: the file has no effect, and a `WARNING:` says it was not read |

With no `modelspec.license`, a `LICENSE` with the MIT text gives `MIT`, declared
and concluded, and one in words of its own is declared as that text, with none
concluded. `loom model model.safetensors` in the same folder reads no
`LICENSE`: only the file is named.

A project has that model in `src/demo/weights/` with a `LICENSE` of its own, and
its own `LICENSE` at the top: the first is compared with the model's licence, the
second with the project's. In `src/demo/`, which has an `__init__.py`, a
`LICENSE` is of the package `demo`, and is not taken for the model.

Two files of several licences, python-dateutil's and numpy's:
[A file of several licences](licence-files.md#a-file-of-several-licences).
