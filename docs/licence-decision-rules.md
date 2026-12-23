---
Created: 2026-12-03
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence decision rules

See also: [Metadata provenance: licences and
copyright](metadata-provenance-licences.md) for how a licence value is
recorded and the provenance keys it carries, and the
[licence message codes](message-codes-licences.md).

This page is where to look up how Pitloom decides a licence from a
licence file: which rule decided it, when no licence is decided, and which
licence is declared and which concluded.

## Declared and concluded

- A **declared** licence is what a source says: the project's
  `pyproject.toml`, a distribution's metadata, a licence file it ships, a
  model card. It is normalised only from its own text: `Apache License 2.0`
  becomes `Apache-2.0` because those words name that licence, never because
  a licence file says so. One exception: on the dependency route, a
  `License` header that holds a licence text the dependency's licence
  files agree with becomes the files' id (see
  [Sources per subject](#sources-per-subject)); otherwise it stays text.
  It is recorded as `hasDeclaredLicense`.
- A **concluded** licence is Pitloom's own judgement, here from reading the
  project's licence files beside the licence it states. It is recorded as
  `hasConcludedLicense`.

Several of each may coexist. Each is recorded as its own value, with its
own provenance; none overwrites another. When two disagree, a `conflict`
Annotation lists both
([format](metadata-provenance-licences.md#how-a-licence-source-is-chosen)).
A stated value that names only a family of licences (`BSD License`) does not
disagree with a licence of it (`BSD-3-Clause`), which is concluded
([families](metadata-provenance-licences.md#families-of-licences)).

## How a licence file is read

Pitloom reads a licence file in this order:

1. **The whole file is one line that looks like an SPDX id or
   expression** (one token of letters, digits, `.`, `-`, `+`, under 100
   characters, such as `MIT`; or a line of up to 200 characters with `AND`,
   `OR` or `WITH`, in any case, between words), or a
   `CITATION.cff`/`codemeta.json` `license` field is one id: taken as
   written, rule `stated-in-file`. A value that names no licence is
   recorded as licence text, still marked `stated-in-file`: `Proprietary`
   silently, a dual-licence sentence (`dual licensed under MIT or
   Apache-2.0`) with a `WARNING:`.
2. **The text is too short to be a licence** (under 100 characters): no
   licence, nothing said, and the next file is read.
3. **LicenseID ranks the licences the text matches.** A file with an
   `SPDX-License-Identifier:` tag gets the tag's match only: the tag's id
   decides, and the text beside it is not read (an `MIT` tag beside the
   BSD-3-Clause text gives `MIT`). Only the matches ranked first count, and
   only when their score is at least 0.85. A
   licence ranked below the first never wins, even when it is stated: the
   verbatim MIT text stays `MIT` beside a stated `FSL-1.1-MIT`.
4. **The rules below decide** among the matches ranked first.

A match is a **fragment** when the file holds less than 0.8 of that
licence's text, and LicenseID does not find the licence's text whole in
it: a notice that points to the licence (the Apache 2.0 notice), or one
sentence of it.

### What counts as stated

The **stated** licence is the licence the subject's own metadata states
(see [Sources per subject](#sources-per-subject) for which field that is
on each route). It counts as every id Pitloom reads in it when it records
the declared licence: an SPDX id or expression as written, or a name
LicenseID reads as an id, List names included (`Apache License 2.0` states
`Apache-2.0`; `MIT OR GPL-2.0+` states `MIT` and `GPL-2.0-or-later`). A
name LicenseID reads as no id (`Apache Software License`, which names no
version) states nothing here: a family's name does not pick among the
licences a file matches. It is compared with the licence the file gives.

## The rules

Each licence a licence file decides names its rule in its provenance
(`Rule: single-text`; `rule` in a provenance Annotation).

| # | Rule | When | Gives |
| --- | --- | --- | --- |
| 1 | `stated-in-file` | A licence file is one line that looks like an SPDX id or expression, or a `CITATION.cff`/`codemeta.json` `license` field is one id. | That id or expression, as written; a value that names no licence is licence text (a `WARNING:` when it looks like an expression). |
| 2 | `single-text` | One whole licence text ranked first, a text no other List id shares; or an `SPDX-License-Identifier:` tag in the file, whatever text is beside it. | That licence, stated or not: an `MIT` tag beside the Apache 2.0 notice gives `MIT`. |
| 3 | `variant-default` | One whole text two ids share (`GPL-2.0-only`, `GPL-2.0-or-later`), nothing stated names either, and the text states no variant. | LicenseID's default, the one it ranks first (`GPL-2.0-only` for the GPL 2.0 text, with LicenseID's `variant not stated` note). |
| 4 | `text-variant` | The text states its variant (an "or (at your option) any later version" notice): a whole text, or a notice when the stated licence names the other variant; or an `SPDX-License-Identifier:` tag names an `-only` or `-or-later` id. | That variant, whatever the stated licence says: an LGPL 2.1 "or later" notice gives `LGPL-2.1-or-later` beside a stated `LGPL-2.1-only`, so the declared and concluded licences differ visibly. |
| 5 | `stated-twin` | One whole text two ids share, the text states no variant, and the stated licence names one of the two. | The stated one: the GPL 2.0 text with `GPL-2.0-or-later` stated gives `GPL-2.0-or-later`. |
| 6 | `stated-agrees` | Only a notice or fragment of the licence ranked first, and the stated licence is that licence or shares its text; the notice states no other variant. | The stated one: the Apache 2.0 notice with `Apache-2.0` stated gives `Apache-2.0`; the one-line MPL 2.0 header with `MPL-2.0-no-copyleft-exception` stated gives that id. |
| 7 | `stated-tie` | Two texts ranked first alike; the stated licence is one of them (or a twin of one), and the file is more than a fragment of it. | The stated one. |

### No licence

These give no licence from the file:

| Case | Said | Next licence file read |
| --- | --- | --- |
| The file holds the whole texts of several licences (numpy's `LICENSE.txt`: BSD-3-Clause, BSD-3-Clause-Open-MPI and GPL-3.0), stated or not | [`license-ambiguous/several-texts`](message-codes-licences.md#license-ambiguousseveral-texts) | no: a later file would name one licence of several |
| A notice of the licence ranked first beside the whole text of another licence (python-dateutil's Apache 2.0 notice, then the BSD-3-Clause text), stated or not; when the other text ranks first, the rules above decide as for that text (BSD-3-Clause: `single-text`; GPL 2.0: `variant-default`), and its score can fall under the gate (the notice before the MIT text: 0.845, no licence) | [`license-ambiguous/several-texts`](message-codes-licences.md#license-ambiguousseveral-texts) | no |
| A notice or fragment, and nothing stated agrees with it (none stated, another stated, or a name read as no id) | [`license-ambiguous/notice`](message-codes-licences.md#license-ambiguousnotice) | yes |
| Two texts ranked first alike (a tie), and nothing stated picks one, or the file is only a fragment of the one stated (the two-sentence Apache 2.0 grant ties `Apache-2.0` and `FSL-1.1-ALv2`) | nothing | yes |
| The score ranked first is below 0.85 | nothing | yes |
| The text is under 100 characters | nothing | yes |

Each `INFO:` line is said once per file and text per process. A file that
gives no licence reports no conflict with the stated licence: there is no
second value to compare.

## Sources per subject

| Subject | Stated licence (declared) | Licence files read | What the files give |
| --- | --- | --- | --- |
| Project directory, `loom project`, `generate_project_sbom()`, the Hatchling build hook | `project.license`, `[tool.poetry] license`, `setup.cfg`/`setup.py` `license`, the `License ::` classifiers, then (not on the hook) a `.egg-info`/`.dist-info` beside the project for a licence these leave unstated | `CITATION.cff`, `codemeta.json`, then `LICENSE`, `LICENCE`, `COPYING`, `COPYRIGHT` (bare or `.txt`, `.rst`, `.md`) at the root, first decided wins, read after every stated licence | With a stated licence, an installed one too: the **concluded** licence. With none, or only a placeholder (`UNKNOWN`, `NOASSERTION`, which then gives way, with one `INFO:`, [`metadata-no-effect/placeholder`](message-codes-metadata.md#metadata-no-effectplaceholder)): the **declared** licence. |
| sdist | `License-Expression`/`License` of its `PKG-INFO` (else `pyproject.toml`), the `License ::` classifiers | the same files at the root of the directory holding `PKG-INFO` | As for a project directory. |
| Wheel, `loom wheel` | `License-Expression`/`License` of its `METADATA`, the `License ::` classifiers | none | Nothing: only the declared licence. |
| Wheel, `loom embed-wheel` with `--project-dir` | the wheel's `METADATA`, as above | the project directory's, as for a project, only when the wheel states a licence | The **concluded** licence. |
| Dependency (installed, in a project SBOM or `loom env`) | installed `License-Expression`/`License`, then `License ::` classifiers, then the PyPI record | its `License-File` entries (under `.dist-info/licenses/`, else at the `.dist-info` root; with none, the licence files at that root by name), only when the metadata names no SPDX licence and the classifiers name at most one licence | A second **declared** licence. It is the **concluded** one too when the metadata names only its family; Pitloom concludes no other licence for a dependency. |
| Hugging Face Hub model | the model card's `license` | `LICENSE`, `LICENCE`, `COPYING` (bare, `.txt` or `.md`) and `NOTICE` that the repository lists, only when the card states no licence or a vague one (`other`, `custom`, `proprietary`, `unknown`, `unlicensed`, `n/a`) | The **declared** licence. Each file is read as text (rule 1 does not apply), and nothing counts as stated, so a notice alone gives none. |

On the dependency route, the stated licence that decides among the
matches is the one the `License ::` classifiers name; a `License` header
is not. A dependency stating `License: GNU LGPL` (no SPDX licence) and the
`LGPLv3+` classifier has its files read, and the classifier makes the
verbatim LGPL 3.0 text `LGPL-3.0-or-later`, rule `stated-twin`; with the
classifier alone the files are not read, as it already names that
licence. The files' licence is declared beside the stated
value:

- No stated value, or `NOASSERTION`/`UNKNOWN`: the files' licence is the
  dependency's declared licence.
- A `License` header that holds the licence text the files hold (a header
  that agrees): one declared id, its provenance keeping the header as
  `Normalized-From`.
- A stated text that names only the family of the files' licence (`Apache
  Software License` beside `Apache-2.0`): both are declared, the files'
  licence is concluded, and there is no conflict.
- Any other stated text (`see LICENSE`, `BSD License` beside `MIT`): it
  stays declared, the files' licence is a second declared licence beside
  it, and a `conflict` Annotation lists both, each `role: declared`.

## What LicenseID gives and what Pitloom adds

[LicenseID](https://pypi.org/project/licenseid/) gives:

- the reading of a licence name, URL or re-spelt id as an SPDX id
  (`Apache2`, `MIT License`, `GPLv3+`);
- for a text, its matches ranked by score; for each, the ids that share
  its text, how much of the licence's text the input covers, the licence
  texts it finds whole, and whether the input states its variant;
- the default variant of a text two ids share (the first), with its
  `variant not stated` note.

Pitloom adds:

- the length gate (100 characters) and the score gate (0.85);
- the rules above: only the matches ranked first count, a stated licence
  picks among them and their twins, a fragment needs a stated licence that
  agrees, and several texts give none;
- the order of the licence files and where the search stops;
- which licence is declared and which concluded, the `Rule` in the
  provenance, the `conflict` Annotation and the `INFO:` lines.

## Worked examples

A project states `GPLv2` and ships the GPL 2.0 text as `LICENSE`:

- declared `GPL-2.0`: `GPLv2` re-spelt; a bare deprecated id stays as
  written, its provenance noting the two ids it could mean;
- concluded `GPL-2.0-only`, rule `variant-default`, with LicenseID's
  `INFO: licenseid: input: variant not stated: GPL-2.0; using GPL-2.0-only`;
- the two differ, so a `conflict` Annotation lists both.

A project states `Apache License 2.0` and its `LICENSE` holds only the
Apache 2.0 notice, after the copyright lines:

- declared `Apache-2.0`, the List name read as its id;
- concluded `Apache-2.0`, rule `stated-agrees`: the notice is a fragment,
  and the stated licence is that licence.
- With `MIT` stated, or nothing stated, the notice gives no licence:

  ```text
  INFO: FILE=LICENSE: only a notice or fragment of Apache-2.0; not concluded without a stated licence that agrees [license-ambiguous/notice]
  ```

python-dateutil's `LICENSE` is the Apache 2.0 notice, then the
BSD-3-Clause text:

- as a project's licence file it gives no licence, whatever is stated, and
  no licence file after it is read:

  ```text
  INFO: FILE=LICENSE: holds several licences (Apache-2.0, BSD-3-Clause); none concluded from it [license-ambiguous/several-texts]
  ```

- the declared licence is what the project states (`Apache-2.0 AND
  BSD-3-Clause` stays that expression);
- as an installed dependency, python-dateutil 4.0.0 states
  `License-Expression: BSD-3-Clause`, so its licence files are not read.
  A release that states only the `BSD License` and `Apache Software
  License` classifiers gets no file read either: they name two licences.

numpy's `LICENSE.txt` holds the BSD-3-Clause text, then the texts of
bundled libraries (BSD-3-Clause-Open-MPI, GPL-3.0):

- as a project's licence file it gives no licence, stated or not,
  `license-ambiguous/several-texts` naming the three;
- as an installed dependency, numpy states its `License-Expression`, so
  its licence files are not read.
