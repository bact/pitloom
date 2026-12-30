---
Created: 2026-12-03
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Licence decision rules

See also: [Metadata provenance: licences and
copyright](metadata-provenance-licences.md) for how a licence value is
recorded and the provenance keys it carries,
[Licence files](licence-files.md) for the files that are read, and the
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
cases: the `COPYING.LESSER` (LGPL) and `COPYING` (GPL) of one package, as the
LGPL 3.0 adds to the GPL (still a `conflict`: none is concluded), and two files
whose licences a `license-ambiguous` line named:

| What is stated | Declared | Concluded | `Rule` |
| --- | --- | --- | --- |
| One licence, by one source | it | the same | `sole-statement` |
| `MIT`, and an MIT `LICENSE` | `MIT` | `MIT` | `statements-agree` |
| `BSD License`, a [family](metadata-provenance-licences.md#families-of-licences), and a BSD-3-Clause `LICENSE` | both | `BSD-3-Clause` | `narrowed` |
| `GPL-3.0-or-later`, and the GPL 3.0 text, which states no variant | `GPL-3.0-or-later`, `GPL-3.0` | `GPL-3.0-or-later` | `stated-twin` |
| `GPLv2`, no variant stated anywhere | `GPL-2.0` | `GPL-2.0-only`, or as [`license-variant`](#the-variant-nothing-states) says | `variant-default` |
| `Apache-2.0`, and an MIT `LICENSE` | both | none, with a `conflict` and a `WARNING:` | |
| `MIT`, and a `LICENSE` of several licences' texts | `MIT` | none, with one `WARNING:` and a `conflict` that lists the licences of the file | |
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
what is concluded, for the project and for each dependency:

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

It does not act on a model: a Hub model's licence is declared only, and a GPL
text there is declared as LicenseID reads it (`GPL-2.0-only`).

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
Items that name none (`other`, `unknown`, `NOASSERTION`) are left out beside
one that does, with an `INFO:`, and kept in the provenance.

## What Pitloom concludes for a dependency

The same rules hold for each dependency, and for each package of `loom env`,
from what its installed copy states:

- Its `METADATA` headers (`License-Expression`, `License`, the `License ::`
  classifiers) are one statement, compared by [the rule
  above](#a-licence-field-and-classifiers).
- Its installed licence files are each another, but are read only when the
  first of those headers names no SPDX licence. Several classifiers count
  before the text of a `License` header: the files are read when one of them
  names only a family (`BSD License`) that the header does not name, and not
  when each names an SPDX licence
  ([Sources per subject](#sources-per-subject)). So most conclusions rest on
  the headers alone (`sole-statement`).
- With `read-dependency-license-files` on
  (`--read-dependency-license-files`), the files are read whatever the headers
  name, and each is compared with them: `MIT` and an MIT file conclude `MIT`
  by `statements-agree`; `MIT` and an Apache 2.0 file are two declared
  licences, with a `conflict` and none concluded. A package that lists the
  licence files of its bundled libraries at the top loses its conclusion so.
- Of the files it lists, those at the top count. With none there, or when each
  of them only points elsewhere (a line or two that name no other licence),
  those in a `LICENSES` folder count. Files in any other folder are taken for
  another component's. A file at the top that cannot be read may be the
  licence, so no folder is looked at in its place.
- A file that speaks of others (`NOTICE`, `AUTHORS`, `CONTRIBUTORS`, `CREDITS`,
  `ACKNOWLEDGEMENTS`, `THANKS`, `README`, `CHANGES`, `CHANGELOG`,
  `CODE_OF_CONDUCT`, `OPEN_SOURCE_LICENSES`) or of bundled code (a path with
  `vendor`, `bundled`, `dependencies`, `third party` or `3rd party`) never
  counts.
- Its PyPI record is asked when the installed copy states no licence, and when
  it has a licence file in words of its own and names none. It is then read
  with the copy: a licence it states goes before that file, and before a value
  that names none (`Dual`). With no such file, that value stays declared and the
  record is not asked.

| Dependency | Declared | Concluded | `Rule` |
| --- | --- | --- | --- |
| packaging: `Apache-2.0 OR BSD-2-Clause` | it | the same | `sole-statement` |
| colorama: `BSD License`, a BSD-3-Clause file | both | `BSD-3-Clause` | `narrowed` |
| mccabe: `Expat license`, the `MIT License` classifier, an MIT file | `MIT` | `MIT`; an `INFO:` names the value passed over | `statements-agree` |
| `MIT License` and `Apache-2.0` in two headers | the first | none, with a `conflict` and a `WARNING:` | |
| nothing, a GPL-3.0 `LICENSE-GPL` and an MIT `LICENSE-MIT` | both | none, with a `conflict` and a `WARNING:`; `project.license = "MIT OR GPL-3.0-or-later"` states what applies | |
| ply: `BSD`, no file | it, as licence text | none | |

A dependency that states no licence, or only `NOASSERTION`/`UNKNOWN`, and a
library found bundled in a wheel have no concluded licence. The two lines on a
stated value (`metadata-conflict`, `metadata-no-effect/no-license-named`) and
the one on a file that differs (`license-conflict/license-file`) begin with `PACKAGE=<name>` for a dependency.

## How a licence file is read

For a Hub model, Pitloom reads a licence file in this order. A project's or a
dependency's own file is read by steps 1 to 3 alone, without regard to
what is stated elsewhere, and its entry has no `Rule`: the rule is that of the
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
   licence, and the next file is read.
3. **LicenseID ranks the licences the text matches.** A file with an
   `SPDX-License-Identifier:` tag gets the tag's match only: the tag's id
   decides, and the text beside it is not read (an `MIT` tag beside the
   BSD-3-Clause text gives `MIT`). Only the matches ranked first count, and
   only when their score is at least 0.85. A
   licence ranked below the first never wins, even when it is stated: the
   verbatim MIT text stays `MIT` beside a stated `FSL-1.1-MIT`. For a project or
   a dependency, LicenseID must also find the whole text of a licence that is
   more than a notice, and [its words must be the
   licence's](licence-files.md#a-changed-licence-text), but for matters of form.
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

How the text of a licence file decides its licence, the first that fits:

| # | Rule | When | Gives |
| --- | --- | --- | --- |
| 1 | `stated-in-file` | A licence file is one line that looks like an SPDX id or expression, or a `CITATION.cff`/`codemeta.json` `license` field is one id, or in `codemeta.json` an address of a licence. | That id or expression, as written; a value that names no licence is licence text (a `WARNING:` when it looks like an expression). |
| 2 | `single-text` | One whole licence text ranked first, a text no other List id shares; or an `SPDX-License-Identifier:` tag in the file, whatever text is beside it. | That licence, stated or not: an `MIT` tag beside the Apache 2.0 notice gives `MIT`. |
| 3 | `variant-default` | One whole text two ids share (`GPL-2.0-only`, `GPL-2.0-or-later`), nothing stated names either, and the text states no variant. | LicenseID's default, the one it ranks first (`GPL-2.0-only` for the GPL 2.0 text, with LicenseID's `variant not stated` note). |
| 4 | `text-variant` | The file states the variant ([a notice above a text](#a-notice-above-a-gnu-text)): "or (at your option) any later version", or "only"; or the file is a notice alone and the stated licence names the other variant; or an `SPDX-License-Identifier:` tag names an `-only` or `-or-later` id. | That variant, whatever the stated licence says: an LGPL 2.1 "or later" notice gives `LGPL-2.1-or-later` beside a stated `LGPL-2.1-only`, so the two licences differ visibly. |
| 5 | `stated-twin` | One whole text two ids share, the text states no variant, and the stated licence names one of the two. | The stated one: the GPL 2.0 text with `GPL-2.0-or-later` stated gives `GPL-2.0-or-later`. |
| 6 | `stated-agrees` | Only a notice or fragment of the licence ranked first, and the stated licence is that licence or shares its text; the notice states no other variant. | The stated one: the Apache 2.0 notice with `Apache-2.0` stated gives `Apache-2.0`; the one-line MPL 2.0 header with `MPL-2.0-no-copyleft-exception` stated gives that id. |
| 7 | `stated-tie` | Two texts ranked first alike; the stated licence is one of them (or a twin of one), and the file is more than a fragment of it. | The stated one. |

### No licence

These give no licence from the file. The last column is for a Hub model:
every licence file of a project or a dependency is read.

| Case | Said | Next licence file read |
| --- | --- | --- |
| The file holds the whole texts of several licences (numpy's `LICENSE.txt`: BSD-3-Clause, BSD-3-Clause-Open-MPI and GPL-3.0), stated or not | [`license-ambiguous/several-texts`](message-codes-licences.md#license-ambiguousseveral-texts) | no: a later file would name one licence of several |
| A notice of the licence ranked first beside the whole text of another licence (python-dateutil's Apache 2.0 notice, then the BSD-3-Clause text), stated or not; when the other text ranks first, the rules above decide as for that text (BSD-3-Clause: `single-text`; GPL 2.0: `variant-default`), and its score can fall under the gate (the notice before the MIT text: 0.845, no licence) | [`license-ambiguous/several-texts`](message-codes-licences.md#license-ambiguousseveral-texts) | no |
| A notice or fragment, and nothing stated agrees with it; for a project or a dependency, one that is [not the whole file](#worked-examples) (none stated, another stated, or a name read as no id) | [`license-ambiguous/notice`](message-codes-licences.md#license-ambiguousnotice) | yes |
| Two texts ranked first alike (a tie), and nothing stated picks one, or the file is only a fragment of the one stated (for a Hub model, the two-sentence Apache 2.0 grant ties `Apache-2.0` and `FSL-1.1-ALv2`) | as below | yes |
| The score ranked first is below 0.85, or (a project, a dependency) the licence's whole text is not found or has a word changed; [none is concluded](licence-files.md#a-changed-licence-text), stated or not | [`license-ambiguous/near-miss`](message-codes-licences.md#license-ambiguousnear-miss), or as below | yes |
| The text is under 100 characters | as below | yes |

Each `INFO:` line is said once per file, text and outcome per process
([what is said of each file](licence-files.md#what-is-said-of-each-file)). A file that
names licences here and gives none declares nothing. Where a project or a
dependency declares another licence, its [conflict
record](metadata-provenance-licences.md#the-conflict-record) lists each licence
the file names, `passed-over`, with the `reason` (`several-texts`,
`partial-notice`, `near-miss`, `tie-unbroken`). A file whose words name no
licence is in no record beside one that states one.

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

## A notice above a GNU text

The texts of the GPL, LGPL and AGPL do not say whether a later version may be
used. A licence file often says it itself, in a notice above the text: "either
version 2 of the License, or (at your option) any later version", "GPLv2+",
"GPL version 2 only". The file then states `GPL-2.0-or-later` or `GPL-2.0-only`,
as the metadata could: a stated licence of the other variant is a conflict, with
both declared and none concluded.

Nothing is read from:

- the text itself, whose "How to Apply These Terms" shows such a notice as an
  example, and what stands below it;
- "version 2 of the License" with neither "only" nor a later version;
- a sentence about files or parts, or with a `not`, `except` or the like;
- notices that differ from each other, or that name another licence or version
  than the text. The variant is then one that
  [nothing states](#the-variant-nothing-states).

## Worked examples

A project states `GPLv2` and ships the GPL 2.0 text as `LICENSE`:

- declared `GPL-2.0`: `GPLv2` re-spelt, and the text, which states no
  variant; a bare deprecated id stays as written, its provenance noting the
  two ids it could mean;
- concluded `GPL-2.0-only`, rule `variant-default`: nothing states the
  variant, so it is that of [`license-variant`](#the-variant-nothing-states),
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
