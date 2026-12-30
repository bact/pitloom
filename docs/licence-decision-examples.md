---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence decision rules: sources and examples

See also: [Licence decision rules](licence-decision-rules.md), the rules that
this page shows at work.

## Sources per subject

| Subject | Stated licence (declared) | Licence files read | What the files give |
| --- | --- | --- | --- |
| Project directory, `loom project`, `generate_project_sbom()`, the Hatchling build hook | `project.license`, `[tool.poetry] license`, `setup.cfg`/`setup.py` `license`, the `License ::` classifiers, then (not on the hook) a `.egg-info`/`.dist-info` beside the project for a licence these leave unstated | every one of `CITATION.cff`, `codemeta.json`, then the [licence files](licence-files.md#names-of-licence-files) at the root, read after every stated licence | A **declared** licence each. A stated placeholder (`UNKNOWN`, `NOASSERTION`) gives way to one, with one `INFO:` ([`metadata-no-effect/placeholder`](message-codes-metadata-no-effect.md#metadata-no-effectplaceholder)). |
| sdist | `License-Expression`/`License` of its `PKG-INFO`, the `License ::` classifiers; its `pyproject.toml` when these state none or a placeholder. Two that differ are a conflict, with one `WARNING:` ([`metadata-conflict`](message-codes-metadata.md#metadata-conflict)): `PKG-INFO`'s stands | the same files at the root of the directory holding `PKG-INFO` | As for a project directory. |
| Wheel, `loom wheel` | `License-Expression`/`License` of its `METADATA`, the `License ::` classifiers | none | Nothing: the declared licence is the one statement. |
| Wheel, `loom embed-wheel` with `--project-dir` | the wheel's `METADATA`, as above | the project directory's, as for a project | As for a project directory. |
| Dependency (installed, in a project SBOM or `loom env`) | installed `License-Expression`/`License`, then `License ::` classifiers, then the PyPI record | its `License-File` entries (under `.dist-info/licenses/`, else at the `.dist-info` root; with none, the [licence files](licence-files.md#names-of-licence-files) at that root), only when the first of these that is stated names no SPDX licence, or is several classifiers of which one names none; always with `read-dependency-license-files` | A **declared** licence each, as for a project directory. |
| Hugging Face Hub model | the model card's `license`, each of a list | `LICENSE`, `LICENCE`, `COPYING` (bare, `.txt` or `.md`) and `NOTICE` that the repository lists, only when the card states no licence or a vague one (`other`, `custom`, `unknown`, `unlicensed`, `n/a`) | The **declared** licence. Each file is read as text (rule 1 does not apply), and nothing counts as stated, so a notice alone gives none. |

A dependency stating `License: GNU LGPL` (no SPDX licence) and the `LGPLv3+`
classifier has its files read; beside the verbatim LGPL 3.0 text the
classifier makes the conclusion `LGPL-3.0-or-later`, rule `stated-twin`. With
the classifier alone the files are not read, unless
`read-dependency-license-files` is on. When its files are read, the licence they name is declared beside the stated value,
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

A project's `LICENSE` holds only a sentence that offers two licences
("dual-licensed under the Apache License, Version 2.0 and the GNU General
Public License ..."): `Apache-2.0 OR GPL-2.0-or-later` is declared and
concluded, when the installed LicenseID reads such a sentence (the lowest
version Pitloom accepts does not). The same sentence in a README or in a source
file's header gives the package no licence.

python-dateutil's `LICENSE` is the Apache 2.0 notice, then the
BSD-3-Clause text:

- as a project's licence file it declares no licence, and none is concluded
  whatever else is stated:

  ```text
  WARNING: FILE=LICENSE: holds several licences (Apache-2.0, BSD-3-Clause); none concluded from it [license-ambiguous/several-texts]
  ```

- the declared licence is what the project states (`Apache-2.0 AND
  BSD-3-Clause` stays that expression);
- as an installed dependency, python-dateutil 4.0.0 states
  `License-Expression: BSD-3-Clause`, so its licence files are not read by
  default.
  A release that states only the `BSD License` and `Apache Software
  License` classifiers declares each of the two, and its files are read: a
  file of several texts adds nothing, with the line above, and none is
  concluded.

numpy's `LICENSE.txt` holds the BSD-3-Clause text, then the texts of
bundled libraries (BSD-3-Clause-Open-MPI, GPL-3.0):

- as a project's licence file it gives no licence, stated or not,
  `license-ambiguous/several-texts` naming the three;
- as an installed dependency, numpy states its `License-Expression`, so
  its licence files are not read by default.
