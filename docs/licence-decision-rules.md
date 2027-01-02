---
Created: 2026-12-03
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence decision rules

See also: [Metadata provenance: licences and
copyright](metadata-provenance-licences.md) for how a licence value is
recorded and the provenance keys it carries,
[Licence files](licence-files.md) for the files that are read,
[Sources and examples](licence-decision-examples.md) for the sources of each
subject and worked examples, and the
[licence message codes](message-codes-licences.md).

This page is where to look up how Pitloom decides a licence from a
licence file: which rule decided it, when no licence is decided, and which
licence is declared and which concluded.

## Declared and concluded

- A **declared** licence is what a source says: the project's
  `pyproject.toml`, a distribution's metadata, a licence file it ships, a
  model card. It is normalised only from its own text: `Apache License 2.0`
  becomes `Apache-2.0` because those words name that licence, never because
  a licence file says so. It is recorded as `hasDeclaredLicense`.
- A **concluded** licence is Pitloom's own judgement of all that is declared.
  It is recorded as `hasConcludedLicense`.

Several licences may be declared. Each is recorded as its own value, with
its own provenance; none overwrites another. At most one is concluded.
When two declared licences disagree, none is concluded and a `conflict`
Annotation lists them
([format](metadata-provenance-licences.md#the-conflict-record)).

## What Pitloom concludes for a project

The project's metadata is one statement (its manifest, the headers of its
sdist or wheel, an installed copy). When two of its sources, or a licence field
and the classifiers, state licences that differ, the one read first is
declared, a `WARNING:`
([`metadata-conflict`](message-codes-metadata.md#metadata-conflict)) and a
`conflict` record name both, and none is concluded; [what counts as a
difference](#a-licence-field-and-classifiers) is below. Each of the project's
own files (`CITATION.cff`, `codemeta.json`, a licence file) is another
statement, read alone; a licence file that a manifest's `file` table or a
`License` header already holds word for word is not counted twice. The
[claim](metadata-provenance-licence-claims.md) of the
licence concluded names the rule in `Rule`. Metadata and one
of those files that state licences that differ are a `conflict` too, with a
`WARNING:` that names the first such file
([`license-conflict/license-file`](message-codes-licence-conflicts.md#license-conflictlicense-file));
a dependency's line names the package. When the metadata differs from none of
them, the line names the first two files that differ from each other, but for two
cases: the `COPYING.LESSER` (LGPL) and `COPYING` (GPL) of one package, as the LGPL
3.0 adds to the GPL (still a `conflict`, none concluded, except in the case of the
next paragraph), and two files whose licences a `license-ambiguous` line named.

The GPL 3.0 text is no difference where the metadata states LGPL 3.0, of either
variant and no other licence (`GNU LGPL` beside it names none), and another file
holds the LGPL 3.0 text: such a package ships both. The LGPL is concluded, the GPL
is not declared, and an `INFO:` names the two files. Neither text may have a word
changed, and the file of the GPL may have no other words but copyright lines: a
term, or a notice that states a variant, is of the package.

What is declared and concluded:

| What is stated | Declared | Concluded | `Rule` |
| --- | --- | --- | --- |
| One licence, by one source | it | the same | `sole-statement` |
| An MIT `LICENSE`, and a `license` that [`setup.py` computes](metadata-provenance-project.md#setup-files) | `MIT` | none, with a `WARNING:` | |
| `LicenseRef-Acme`, and a `LICENSE` [in words of its own](licence-files.md#a-licence-file-in-words-of-its-own) | `LicenseRef-Acme` | the same | `sole-statement` |
| `MIT`, and an MIT `LICENSE` | `MIT` | `MIT` | `statements-agree` |
| `BSD License`, a [family](metadata-provenance-licences.md#families-of-licences), and a BSD-3-Clause `LICENSE` | both | `BSD-3-Clause` | `narrowed` |
| `GPL-3.0-or-later`, and the GPL 3.0 text, which states no variant | `GPL-3.0-or-later`, `GPL-3.0` | `GPL-3.0-or-later` | `stated-twin` |
| `GNU General Public License, version 3 or later`, and the GPL 3.0 text | `GPL-3.0` | `GPL-3.0-or-later` | `stated-twin` |
| The same name, and no licence file | it, as licence text | `GPL-3.0-or-later` | `sole-statement` |
| `GNU GPL v3 or later, non-commercial use only`, and the GPL 3.0 text: a later version, in words that are not read | `GPL-3.0` | none | - |
| `GPLv2`, no variant stated anywhere | `GPL-2.0` | `GPL-2.0-only`, or as [`license-variant`](#the-variant-nothing-states) says | `variant-default` |
| `Apache-2.0`, and an MIT `LICENSE` | both | none, with a `conflict` and a `WARNING:` | |
| `MIT`, and a `LICENSE` that holds the MIT text, or its notice, and those of bundled code | `MIT` | `MIT`; one `INFO:` names the licences of the file, and a `conflict` lists the others as `passed-over` | `sole-statement` |
| `MIT`, and a `LICENSE` of several licences' texts, none the MIT one | `MIT` | none, with one `WARNING:` and a `conflict` that lists the licences of the file | |
| `MIT`, and a licence file that [is not read](licence-files.md#a-licence-file-that-is-not-read) (a Git LFS pointer, over the cap, a `LICENSE` that is a PDF) | `MIT` | none, with a `WARNING:` that says why it was not read | |
| `MIT`, and a licence file [in words of its own](licence-files.md#a-licence-file-in-words-of-its-own) that may be further terms | `MIT` | none, with a `WARNING:` | |
| `MIT non-commercial`, or another value with more than the name of the licence, and an MIT `LICENSE` | both, the first as licence text | none, with a `conflict` and a `WARNING:` | |
| `MIT License (see LICENSE)`, `PSFL`, `BSD (three-clause)`, and a `LICENSE` of that licence | the file's | the file's | |
| `Commercial`, which names no licence, and an MIT `LICENSE` | `MIT` | `MIT`; one `INFO:` ([`metadata-no-effect/no-license-named`](message-codes-metadata-no-effect.md#metadata-no-effectno-license-named)) names the value passed over | `sole-statement` |
| `Proprietary`, alone in its field, and an MIT `LICENSE` | both, the first as licence text | none, with a `conflict` and a `WARNING:` | |
| `GPL`, which names licences but no one SPDX licence, and an MIT `LICENSE` | both, the first as licence text | none, with a `conflict` and a `WARNING:` | |
| `MIT` as free text, and the `Apache Software License` classifier | `MIT` | none, with a `conflict` and a `WARNING:` | |
| `MIT` as an SPDX license expression, and that classifier | `MIT` | `MIT`, with a `conflict` and a `WARNING:` ([`license-conflict`](message-codes-licence-conflicts.md#license-conflict)) | `sole-statement` |
| `Proprietary` alone | it, as licence text | none | |
| `see LICENSE`, and the `MIT License` classifier | `MIT` | `MIT`; the same `INFO:` | `sole-statement` |
| `MIT OR Foo-1.0`, a broken expression, and an MIT `LICENSE` | both, the first as licence text with a `WARNING:` | none, with a `conflict` and a `WARNING:` | |
| The `MIT License` and `BSD License` classifiers, with or without a `LICENSE` | each, and the file's licence | none, with a `WARNING:` ([`license-ambiguous`](message-codes-licences.md#license-ambiguous)); with a `conflict` when the file's licence is none of them | |

A library caller's `license_concluded=` stands, and Pitloom concludes none.
So does a fragment's `hasConcludedLicense` for the project's package, or for
a dependency:
merging it drops Pitloom's own conclusion, with one `INFO:`
([`generated-value-conflict`](message-codes-fragment-merges.md#generated-value-conflict)).
The provenance of an SBOM of Pitloom 0.25.2 or earlier is not read: a licence
it concludes counts as the fragment's own. Generate that SBOM again first.

How a list of licences is read depends on the file's format
([each format, with its specification](licence-lists.md)). A
`license` list in `CITATION.cff` is a choice, as its format says: `MIT` and
`Apache-2.0` are declared as `Apache-2.0 OR MIT`. Several `License ::`
classifiers do not say how they combine, so each is a declared licence of its
own and none is concluded; a file's licence that is one of them, or of a
family among them, is no conflict.

### The variant nothing states

`GPL-2.0` and the other bare ids of the GPL, LGPL, AGPL and GFDL do not say
whether a later version may be used. When nothing stated does, the setting
`license-variant` (`--license-variant`, library `license_variant=`) decides
what is concluded, for the project, each dependency and each AI model:

| `license-variant` | Declared | Concluded | `Rule` |
| --- | --- | --- | --- |
| `only` (the default) | `GPL-2.0` | `GPL-2.0-only` | `variant-default` |
| `or-later` | `GPL-2.0` | `GPL-2.0-or-later` | `variant-default` |
| `none` | `GPL-2.0` | `GPL-2.0` | that of the statements, below |

With `none` no variant is chosen, so the `Rule` is the one that the statements
give: `sole-statement` for one, `statements-agree` for two that say the same,
`stated-agrees` for a stated id and a notice of it, `narrowed` when one says
more than another (`GPL-2.0` beside a value that names only its family), or
`stated-twin` when an expression states the variant of one id and leaves
another open.

It never changes a declared licence, a variant that is stated, or a
`license_concluded=` of a library caller. The deprecated ids
`GPL-2.0-with-classpath-exception` and `GPL-3.0-with-GCC-exception` are
concluded as written on every setting. A licence text that leaves the
variant open is said once for each licence and variant used, not for each
package, with the variant concluded, and without `; using ...` when none is
concluded or the bare id is. The line names no package, so an SBOM of several
packages (`loom env`) can have more than one for `GPL-2.0`; each package's
`hasConcludedLicense` says what was concluded for it:

```text
INFO: licenseid: input: variant not stated: GPL-2.0; using GPL-2.0-or-later
```

### A licence field and classifiers

One rule reads a licence field with the `License ::` classifiers beside it, in
one source of the metadata: a `pyproject.toml`, an sdist's `PKG-INFO`, an
installed copy, `setup.py` with `setup.cfg`.

A field of free text is `License` in core metadata, `project.license.text`,
`[tool.poetry] license`, or `license` of `setup.cfg` and `setup.py`:

| The field, beside the MIT and ISC classifiers of its source | Declared | Concluded |
| --- | --- | --- |
| Each names a licence that the other does not: `MIT OR Zlib` | the first | none, with a `conflict` and a `WARNING:` |
| It names all that they do: `ISC AND MIT AND Zlib` | it | the same |
| It names only part: `MIT` | `MIT` and `ISC` | none, with a `WARNING:` ([`license-ambiguous`](message-codes-licences.md#license-ambiguous)) |
| It names no licence: `Dual`, `see LICENSE` | `MIT` and `ISC` | none; an `INFO:` names the value passed over; another source that names a licence goes first |
| `Proprietary`, that word alone | the first | none, with a `conflict` and a `WARNING:` |

`Proprietary` is a claim, so it differs from any open licence. The classifier
`Other/Proprietary License` is not: it gives way to a licence field or to
another source's licences. Among several classifiers of one source it is
declared as each of them is.

An expression that Pitloom cannot read (`MIT OR`, `MIT OR Apache License 2.0`)
is declared as its text. It conflicts with the classifiers when it names a
licence that they do not, or has a part that names none; then nothing is
concluded, though it names each of them.

**Exception: an SPDX license expression replaces the classifiers**, as [PEP
639](https://peps.python.org/pep-0639/) says, also when they differ. This holds for `project.license` as a string, `License-Expression`
and PyPI's `license_expression`, when the value reads as an expression (a
licence name read as its id, `MIT License`, too). The
expression is declared and concluded. When classifiers name a licence that it
does not, a `WARNING:`
([`license-conflict`](message-codes-licence-conflicts.md#license-conflict)) names the
expression and those classifiers. When they name it without its exception, or
Pitloom cannot tell whether it is the same (`LicenseRef-Acme` beside
`Apache Software License`), the `WARNING:` says only that both state a licence.
In each case the claim of the licence concluded names them in `Note`. An expression
that differs from a licence file, or from another source's licence field, is a
conflict as any other. A `License` text that holds a licence of its own
(`MIT OR LicenseRef-Acme`) is declared and concluded with the same `WARNING:`
beside a classifier that Pitloom cannot tell is the same.

- Two licence fields differ also when one only says more: `MIT` and
  `MIT OR Zlib`.
- A variant or a family's member that only one of them states is no difference,
  nor is a classifier of LGPL 2 beside LGPL 2.1, which has none of its own. The
  variant is used: `GPL-3.0` beside the GPLv3+ classifier concludes
  `GPL-3.0-or-later`.

When two sources state a licence, the first by order that names one is
declared, read as above as if it were alone; a source of which only the
classifiers name one, beside a field that names none, waits for a later source
that does. Another source adds only a
variant of that licence or the member of its family. When it states another
licence, or more or fewer, that is a `conflict` with a `WARNING:`, and nothing
is concluded; its classifiers are not declared, and an expression in it does
not replace the first source's. One licence agrees with a list that names it;
two lists agree when they name the same licences. A list that is neither
declared nor in a conflict, and names more, is named in an `INFO:`
([`license-ambiguous`](message-codes-licences.md#license-ambiguous)).

### A model card

Each licence of a model card's `license` list is declared and none is
concluded; the package's comment says that the card does not tell AND from OR.
Items that name none ([`other`](licence-lists.md), `unknown`, `NOASSERTION`) are
left out beside one that does, with an `INFO:`, and kept in the provenance. An
`other` is declared by its `license_name` and `license_link`, or a licence
file's own words.

## What Pitloom concludes for a dependency

The same rules hold for each dependency, and for each package of `loom env`,
from what its installed copy states:

- Its `METADATA` headers (`License-Expression`, `License`, the `License ::`
  classifiers) are one statement, compared by [the rule
  above](#a-licence-field-and-classifiers).
- Its installed licence files are each another, and each is compared with the
  headers: `MIT` and an MIT file conclude `MIT` by `statements-agree`; `MIT` and an
  Apache 2.0 file are two declared licences, with a `conflict` and none concluded. A
  package that lists the licence files of its bundled libraries at the top loses its
  conclusion so, in `loom env` as in `loom wheel` on its own wheel. The build hook sees what
  is installed where the build runs: in an isolated build, the build requirements alone.
- With `read-dependency-license-files` off (`--no-read-dependency-license-files`),
  which saves about 0.05 s of CPU time for each, the files are read only when the
  first of those headers names no SPDX licence. Several classifiers count
  before the text of a `License` header: the files are read when one of them
  names only a family (`BSD License`) that the header does not name, and not
  when each names an SPDX licence
  ([Sources per subject](licence-decision-examples.md#sources-per-subject)). So most
  conclusions rest on the headers alone then (`sole-statement`).
- Of the files it lists, those at the top count. With none there, or when each
  of them only points elsewhere (a line or two that name no other licence),
  those in a `LICENSES` folder count. Files in any other folder are taken for
  another component's. A file at the top that cannot be read, unless it is
  [outside](licence-files.md#a-licence-file-that-is-not-read), may be the licence, so
  no folder is looked at in its place, and [none is
  concluded](licence-files.md#a-licence-file-that-is-not-read).
- A file that speaks of others (`NOTICE`, `AUTHORS`, `CONTRIBUTORS`, `CONTRIBUTING`,
  `CREDITS`, `ACKNOWLEDGEMENTS`, `THANKS`, `README`, `CHANGES`, `CHANGELOG`, `HISTORY`,
  `CODE_OF_CONDUCT`, `OPEN_SOURCE_LICENSES`) or of bundled code (a path with
  `vendor`, `bundled`, `dependencies`, `third party` or `3rd party`) never
  counts.
- Its PyPI record is asked when the installed copy states no licence, and when
  it has a licence file in words of its own and names none. It is then read
  with the copy: a licence it states goes before that file, and before a value
  that names none (`Dual`). With no such file, that value stays declared and the
  record is not asked. Beside a licence file that is not read, a licence that the
  record states is declared, and none is concluded.

One `INFO:` line counts the dependencies left with a declared licence and none
concluded ([its words](message-codes-licence-conflicts.md)): with `-v`, a line names
each.

| Dependency | Declared | Concluded | `Rule` |
| --- | --- | --- | --- |
| packaging: `Apache-2.0 OR BSD-2-Clause`, an Apache 2.0 and a BSD-2-Clause file | the three | `Apache-2.0 OR BSD-2-Clause` | `statements-agree` |
| colorama: `BSD License`, a BSD-3-Clause file | both | `BSD-3-Clause` | `narrowed` |
| mccabe: `Expat license`, the `MIT License` classifier, an MIT file | `MIT` | `MIT`; an `INFO:` names the value passed over | `statements-agree` |
| `MIT License` and `Apache-2.0` in two headers | the first | none, with a `conflict` and a `WARNING:` | |
| nothing, a GPL-3.0 `LICENSE-GPL` and an MIT `LICENSE-MIT` | both | none, with a `conflict` and a `WARNING:`; `project.license = "MIT OR GPL-3.0-or-later"` states what applies | |
| ply: `BSD`, no file | it, as licence text | none | |

A dependency that states no licence, or only `NOASSERTION`/`UNKNOWN`, and a
library found bundled in a wheel have no concluded licence. The two lines on a
stated value (`metadata-conflict`, `metadata-no-effect/no-license-named`) and
the one on a file that differs (`license-conflict/license-file`) begin with `PACKAGE=<name>` for a dependency.

## What Pitloom concludes for a model

The rules of a project hold for a model file, a model folder and a model in a
project. What the model file states is one statement, and each licence file of
the model's own folder is another
([which folder](licence-decision-examples.md#sources-per-subject)):

- one of them alone, or all that agree: concluded. A variant that nothing
  states is that of `license-variant`;
- two that differ: each is declared, none is concluded, with a `conflict` and
  one `WARNING:` for each file or card that differs from the model file. So it
  is for a card that differs, read with `--enrich`, whatever the files state, and
  for one that allows later versions where the model file has `gpl-3.0` or `GPL`;
- a name that is no SPDX id (`llama3`, `gemma`, `proprietary`), beside a licence
  file of another licence: they differ, and each is declared, the name as
  written. The name of the file's licence agrees with it: its id or its name in
  the SPDX licence list, with or without the version, also with words that name
  no licence (`Apache License 2.0`, `MIT (see LICENSE)`, `Charm is released under
  the MIT license`, a copyright notice after the name, a comment after ` #` with no
  term in it), a second name of it in brackets, a few other names in use (`ASL 2.0`,
  `Expat`, `PSFL`, `ISCL`, `FreeBSD`) and the URL of its page. Any other word, in any
  script, is more than the name, and differs (`MIT non-commercial`), as do `MIT, other
  terms`, `not MIT` and what is of a part (`The core is licensed under the MIT
  license`). Of several names (`MIT and Acme Licence`, `MIT or Acme Licence`) each
  must be that of a file. A value that names none (`Dual`, `see LICENSE`, a link
  to a file of the licence file's name) is passed over, with one `INFO:`; words
  beside a link are read as any others. `GNU General Public License, version 3 or
  later` is read, and concluded; *or later* in words that are not read (`GPL v3 or
  later, non-commercial use only`) differs from the text of the GPL. A value of 200 characters
  or more is no name, and differs. One of several lines is read as [a licence file in
  words of its own](licence-files.md#a-licence-file-in-words-of-its-own);
- a list of licences that does not say how they combine (a card with
  `[mit, apache-2.0]`): each is declared, none is concluded. That is no
  difference, so there is no `conflict` and no line, unless a licence file
  states one that is not in the list;
- a licence file with a text that is no known licence's (the terms of Llama, an
  OpenRAIL) beside a licence that the model, its card or another file states: as in a
  project ([the rule](licence-files.md#a-licence-file-in-words-of-its-own)); its line is
  an `INFO:` where a difference or a list leaves the licence open already. When
  nothing else states a licence, the text is declared;
- a licence file, or a card, that is there and
  [was not read](licence-files.md#a-licence-file-that-is-not-read): what is stated is
  declared, and none is concluded; a licence file outside the folder has no effect;
- a placeholder (`other`, `TBD`, `see LICENSE`) gives way to the licence that the files
  declare, with one `INFO:`.

A Hugging Face Hub model's card and the licence files at the top of its
repository are compared by the same rules, always.

## How a licence file is read

Pitloom reads a licence file by steps 1 to 3 alone, without regard to what is
stated elsewhere, and its entry has no `Rule`: the rule is that of the
[conclusion](#what-pitloom-concludes-for-a-project).

1. **The whole file is one line that looks like an SPDX id or
   expression** (one token of letters, digits, `.`, `-`, `+`, under 100
   characters, such as `MIT`; or a line of up to 200 characters with `AND`,
   `OR` or `WITH`, in any case, between words), or a
   `CITATION.cff`/`codemeta.json` `license` field is one id, or ids with `/`
   between them (a choice), or in `codemeta.json` the address of a licence:
   taken as written, rule `stated-in-file`. A value that names no licence is
   recorded as licence text, still marked `stated-in-file`: `Proprietary`
   silently, a dual-licence sentence (`dual licensed under MIT or
   Apache-2.0`) with a `WARNING:`.
2. **The text is too short to be a licence** (under 100 characters): no
   licence.
3. **LicenseID ranks the licences the text matches.** A file with an
   `SPDX-License-Identifier:` tag gets the tag's match only: the tag's id
   decides, and the text beside it is not read (an `MIT` tag beside the
   BSD-3-Clause text gives `MIT`). In a file of over 7,500 words, a first tag
   after the first 200 is that of a bundled part, and is not used. Only the
   matches ranked first count, and only when their score is at least 0.85. A
   licence ranked below the first never wins, even when it is stated: the
   verbatim MIT text stays `MIT` beside a stated `FSL-1.1-MIT`. LicenseID must
   also find the whole text of a licence that is
   more than a notice, and [its words must be the
   licence's](licence-files.md#a-changed-licence-text), but for matters of form.
4. For the conclusion, **the rules below decide** among the matches ranked first.

A match is a **fragment** when the file holds less than 0.8 of that
licence's text, and LicenseID does not find the licence's text whole in
it: a notice that points to the licence (the Apache 2.0 notice), or one
sentence of it.

### What counts as stated

The **stated** licence is the licence the subject's own metadata states
(see [Sources per subject](licence-decision-examples.md#sources-per-subject) for which field that is
on each route). It counts as every id Pitloom reads in it when it records
the declared licence: an SPDX id or expression as written, or a name
LicenseID reads as an id, List names included (`Apache License 2.0` states
`Apache-2.0`; `MIT OR GPL-2.0+` states `MIT` and `GPL-2.0-or-later`). A
name LicenseID reads as no id (`Apache Software License`, which names no
version) states nothing here: a family's name does not pick among the
licences a file matches. It is compared with the licence the file gives.

## The rules

How the text of a licence file decides its licence, the first that fits:

| # | Rule | When | Gives |
| --- | --- | --- | --- |
| 1 | `stated-in-file` | A licence file is one line that looks like an SPDX id or expression, or a `CITATION.cff`/`codemeta.json` `license` field is one id, or in `codemeta.json` an address of a licence. | That id or expression, as written; a value that names no licence is licence text (a `WARNING:` when it looks like an expression). |
| 2 | `single-text` | One whole licence text ranked first, a text no other List id shares; or an `SPDX-License-Identifier:` tag in the file, whatever text is beside it (not one deep in a long file, step 3 above). | That licence, stated or not: an `MIT` tag beside the Apache 2.0 notice gives `MIT`. |
| 3 | `variant-default` | One whole text two ids share (`GPL-2.0-only`, `GPL-2.0-or-later`), nothing stated names either, and the text states no variant. | LicenseID's default, the one it ranks first (`GPL-2.0-only` for the GPL 2.0 text, with LicenseID's `variant not stated` note). |
| 4 | `text-variant` | The file states the variant ([a notice above a text](licence-files.md#a-notice-above-a-gnu-text)): "or (at your option) any later version", or "only"; or the file is a notice alone and the stated licence names the other variant; or an `SPDX-License-Identifier:` tag names an `-only` or `-or-later` id. | That variant, whatever the stated licence says: an LGPL 2.1 "or later" notice gives `LGPL-2.1-or-later` beside a stated `LGPL-2.1-only`, so the two licences differ visibly. |
| 5 | `stated-twin` | One whole text two ids share, the text states no variant, and the stated licence names one of the two. | The stated one: the GPL 2.0 text with `GPL-2.0-or-later` stated gives `GPL-2.0-or-later`. |
| 6 | `stated-agrees` | Only a notice or fragment of the licence ranked first, and the stated licence is that licence or shares its text; the notice states no other variant. | The stated one: the Apache 2.0 notice with `Apache-2.0` stated gives `Apache-2.0`; the one-line MPL 2.0 header with `MPL-2.0-no-copyleft-exception` stated gives that id. |
| 7 | `stated-tie` | Two texts ranked first alike; the stated licence is one of them (or a twin of one), and the file is more than a fragment of it. | The stated one. |

### No licence

These give no licence from the file. Every other licence file is still read.

| Case | Said |
| --- | --- |
| The file holds the whole texts of several licences (numpy's `LICENSE.txt`: BSD-3-Clause, BSD-3-Clause-Open-MPI and GPL-3.0), stated or not | [`license-ambiguous/several-texts`](message-codes-licences.md#license-ambiguousseveral-texts) |
| A notice of the licence ranked first beside the whole text of another licence (python-dateutil's Apache 2.0 notice, then the BSD-3-Clause text), stated or not; when the other text ranks first, the rules above decide as for that text (BSD-3-Clause: `single-text`; GPL 2.0: `variant-default`), and its score can fall under the gate (the notice before the MIT text: 0.845, no licence) | [`license-ambiguous/several-texts`](message-codes-licences.md#license-ambiguousseveral-texts) |
| A notice or fragment, and nothing stated agrees with it; one that is [not the whole file](licence-decision-examples.md#worked-examples) (none stated, another stated, or a name read as no id) | [`license-ambiguous/notice`](message-codes-licences.md#license-ambiguousnotice) |
| Two texts ranked first alike (a tie), and nothing stated picks one, or the file is only a fragment of the one stated | as below |
| The score ranked first is below 0.85, or the licence's whole text is not found or has a word changed; [none is concluded](licence-files.md#a-changed-licence-text), stated or not | [`license-ambiguous/near-miss`](message-codes-licences.md#license-ambiguousnear-miss), or as below |
| The text is under 100 characters | as below |

Each `INFO:` line is said once per file, text and outcome per process
([what is said of each file](licence-files.md#what-is-said-of-each-file)). A file that
names licences here and gives none declares nothing. Where a project or a
dependency declares another licence, its [conflict
record](metadata-provenance-licences.md#the-conflict-record) lists each licence
the file names, `passed-over`, with the `reason` (`several-texts`,
`partial-notice`, `near-miss`, `tie-unbroken`). A file whose words name no
licence is in no record beside one that states one.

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
