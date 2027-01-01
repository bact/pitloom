---
Created: 2026-10-15
Last-Modified: 2026-12-31
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: licences and copyright

See also: [Metadata provenance](metadata-provenance.md) for the
provenance annotations, and the other parts:
[Preserved artefact metadata](metadata-provenance-artifact-metadata.md),
[Authors](metadata-provenance-authors.md). How Pitloom decides a licence
from a licence file, rule by rule, is in
[Licence decision rules](licence-decision-rules.md). How each field that names
a licence is read is in [How a list of licences is read](licence-lists.md). What
the SBOM records of each licence of a package is in
[The licence claims of a package](metadata-provenance-licence-claims.md).

## How a licence source is chosen

A project can state its licence in several places: its metadata
(`project.license` in `pyproject.toml`, `[tool.poetry] license`,
`license_expression` or else `license` in `setup.cfg` or `setup.py`, the `License-Expression`/`License` field of an sdist's
`PKG-INFO`) and its own files (`LICENSE`, `CITATION.cff`,
`codemeta.json`). The metadata is one statement and each file another;
Pitloom reads each alone and records each as `hasDeclaredLicense`: all are
the project's own statements, however they were read. Which files, for each subject, is in
[Sources per subject](licence-decision-examples.md#sources-per-subject). A
file's text is matched against known SPDX licences via LicenseID
(`method: matched`, `technique: license-text`).

What is declared is normalised before comparison -- not just casing
(`"mit"` and `"MIT"` are recognised as the same licence), but also
equivalent compound expressions written differently (`"MIT AND MIT"` and
plain `"MIT"`; `"MIT OR Apache-2.0"` and `"Apache-2.0 OR MIT"` all
normalise to the same value) -- so none of these are misreported as a
conflict.

- If they **agree**, or only one source states a licence, there is one
  `hasDeclaredLicense` and one `hasConcludedLicense`, pointing at the same
  licence (but a bare `GPL-2.0` is concluded as `GPL-2.0-only`, and a text
  that names no licence concludes none, nor does a licence file alone beside a
  `license` that [`setup.py` computes](metadata-provenance-project.md#setup-files)).
  A licence name LicenseID reads as
  the other value's id (a classifier's `MIT License` and a detected `MIT`,
  both `MIT`) agrees too.
  Which licence is concluded when one says more than the other is in
  [What Pitloom concludes](licence-decision-rules.md#what-pitloom-concludes-for-a-project).
- If they **disagree**, each is still declared -- pointing at different
  licences --, none is concluded, and Pitloom adds a `conflict` Annotation
  on the package; see [the conflict record](#the-conflict-record).

- A `NOASSERTION` (or `UNKNOWN`) candidate is not a disagreement: it only
  says "not known". A real licence is recorded in its place and no `conflict`
  Annotation is added. `NONE` against a real licence is a conflict.
- A value that names only a family of licences is not in conflict with a
  licence of that family; see [Families of licences](#families-of-licences).

The same rule applies where a project's static metadata is checked against
its installed metadata: an agreeing pair, or a `NOASSERTION`/`UNKNOWN` on
either side, is no conflict, and a real installed licence replaces a
`NOASSERTION`/`UNKNOWN` static one, or the name of its family. The
installed licence is a stated licence like the static one: when the static
metadata states none, it is the declared licence.

The files are read on `loom project` or `generate_project_sbom()` on a
directory or an sdist, in the Hatchling build hook, and by `embed-wheel
--project-dir`. A licence file that gives no licence is covered in
[No licence](licence-decision-rules.md#no-licence). An SBOM from `loom
wheel` has only the wheel's own metadata, one statement.

### The conflict record

When the sources of a package, the project or a dependency, state licences
that differ, one `conflict` Annotation (`conflict/1`) of it lists them, those
declared and those that gave way, in every format and at every `detail`. A
package has at most one in an SBOM that Pitloom generates. For `MIT` in
`pyproject.toml` and an Apache 2.0 `LICENSE` (shortened: the keys that say how
the text was matched are left out):

```json
{
  "candidate": [
    {"asserter": "originator", "basis": "declared", "kind": "package-file",
     "ref": "...#License-2", "slot": "license_declared", "source": "LICENSE",
     "status": "coexisting", "value": "Apache-2.0"},
    {"asserter": "originator", "basis": "declared", "kind": "manifest",
     "location": "project.license", "ref": "...#License-1",
     "slot": "license_declared", "source": "pyproject.toml",
     "status": "coexisting", "value": "MIT"}
  ],
  "field": "license",
  "grade": [{"grade": "compatible", "pair": [0, 1]}],
  "kind": "conflict",
  "no_conclusion": "differs",
  "schema": "https://bact.github.io/pitloom/provenance/conflict/1"
}
```

It is read as [any conflict of project
metadata](metadata-provenance-project.md#conflicts), and:

- `slot` and `ref` say where a candidate stands: `license_declared` or
  `license_concluded`, and the id of its licence element. The candidates of a
  slot are the licences the package's relationship of that slot goes to.
- `status`: `selected`, the one licence of its slot, others gave way to it;
  `coexisting`, it is declared too, or nothing it is compared with names a
  licence; `passed-over`, stated and not declared.
- `rule`, for the declared slot, is `source-order`: the source read first
  stands, and the candidate of that source has the rule too. For the concluded
  slot it is the `Rule` of the conclusion.
- `no_conclusion` says why no licence is concluded: `differs`, two licences
  do; `relation-unknown`, Pitloom cannot compare them; `not-combined`, several
  classifiers do not say which apply; `no-statement`, what is declared names
  only a [family](#families-of-licences) (`BSD License`), and a licence is not
  concluded from that; `statement-blocks`, a licence file is a near miss or
  names only other licences; else the reason a licence file gave, as in `reason`.
  A merge takes it out when the merged package has a concluded licence.
- `agrees` lists the other sources that state the same licence, such as the
  `LICENSE` file that holds it.
- `grade` is about two licences that both stand: `compatible` when both can be
  true, as a file's licence beside the project's, `incompatible` when not.
  It says nothing of whether two licences may legally be combined.
  A record of more than 100 licences has none
  ([why](metadata-provenance-source-outcomes.md)).
- `eligibility_rule: not-comparable` marks a text that names no SPDX licence
  (`Dual`), which cannot be compared; it is listed once, as first written.
  `reason` marks a licence that only a
  part of a file, or one of several texts in it, names.
- `value` is the licence as declared; `written` or `change` says how the
  source spelt it.
- `asserter: sbom-author` with `kind: caller` is a licence a library caller
  gives, `asserter: sbom-tool` in the concluded slot is Pitloom's conclusion.
  A caller's declared licence has no `rule`: no order of sources chose it, and
  every licence read beside it gave way.

There is a record whenever a licence is declared and a source states or
names another, also where the rules conclude one: `MIT` as an SPDX license
expression beside the `Apache Software License` classifier, or `MIT OR ISC` in
`setup.py` beside `MIT` in an installed copy. A text that
names no licence (`Dual`, `see LICENSE`) beside a declared licence gives
none, only its `INFO:`; it is a candidate of a record there is for another
reason. Two such texts that differ, with no licence declared, are recorded. A
less exact name of a declared licence (`BSD`), or its family, gives none.
Where that name was chosen over a licence that differs (`MIT/X11` over `BSD
License`, with an MIT `LICENSE`), the licence it names has the `rule`.

What Pitloom itself detects in a declared text is no other source than the
text, and no candidate beside it.

A record tells of the build it came from. A merge of SBOMs of one package makes
equal records one; those of different inputs each stay, so the package may have
several. A licence element that a merge joins with another takes its `ref`
along. When two such builds gave one id to different licences, both stay, the
later under a new id that its `ref` follows, and the merge says so
([`fragment-id-conflict`](message-codes-fragment-merges.md#fragment-id-conflict)).
When a merged fragment concludes another licence, Pitloom's conclusion leaves
the record with its relationship. A record of another author stays as it is. A record that would break a rule of its
form, such as one of a library caller's own claim, is left out with
`WARNING: PACKAGE=<package>: conflict record of the licence breaks its rules (<broken-rules>); not written [license-record-invalid]`
([code](message-codes-licences.md#license-record-invalid)).

#### A model file and its card

A model file can state a licence (a GGUF's `general.license`, a Safetensors'
`modelspec.license`) and the model card beside it, read with `--enrich` or `loom
enrich`, another. Each is then a `hasDeclaredLicense` of the model, with its own
claim, and one `conflict/1` record of `license` lists them all as `coexisting`,
with the `grade` of each pair that Pitloom can compare and `no_conclusion:
differs`: none is concluded. One `WARNING:` names the card and the file
([`license-conflict/license-file`](message-codes-licence-conflicts.md#license-conflictlicense-file)).

The two do not differ when they are spellings of one licence (`CreativeML Open
RAIL-M` and `creativeml-openrail-m`), when the file states the card's
`license_name` without its link, when one names the
family of the other or a term of it (`MIT` beside `MIT OR Apache-2.0`), or when
one is a placeholder (`unknown`, `other`): the model file's stands alone, or the
card's when the file has the placeholder. A merge keeps each licence that
the base document declares: with a `loom enrich` fragment the placeholder stays declared
too, and the package's comment does not say that the card lists several licences.
`--enrich` has neither limit. A licence that a library caller gives
is never compared with a card. A merge that joins a licence a model's SBOM
concludes with one of a fragment that differs, or whose text or element is in no
document merged, drops the conclusion, with one `WARNING:`
([`license-conflict/fragment`](message-codes-licence-conflicts.md#license-conflictfragment));
so does a merge with an SBOM of the model whose provenance says why it concludes
none (a licence file with a changed text);
a conflict record is written only where the fragment has one, that is where the
model file itself states its licence. On the Hub, Pitloom compares the card with
the licence files of the repository, and does not read the licence in the header of
a model file.

## Families of licences

`BSD License`, the name of a `License ::` classifier, says which family of
licences and not which licence. Beside a licence of the family
(`BSD-3-Clause`) it is no conflict: the member says more. Beside a licence
outside it (`MIT`) it is one. The families and their members are
LicenseID's. The value is the classifier's name, or the whole classifier,
as PyPI spells it. A name LicenseID reads as one licence (`MIT License`) is
that licence, not a family, and a pair LicenseID cannot tell (the family
against `BSD-3-Clause OR MIT`) stays a conflict, but for a project or a
dependency, which concludes the other. So does a family beside a
member when the family's name was already kept over a licence outside it, or
one of two dataset references lists several licences.

| Where the two values meet | What is recorded |
| --- | --- |
| A project's or a dependency's stated licence and its licence files | Both declared, and the member concluded. |
| Two sources of a project's metadata (`setup.py` and `setup.cfg`; the static and the installed metadata) | The member declared, whichever source comes first, with one `INFO:` ([`license-ambiguous/family`](message-codes-licences.md#license-ambiguousfamily)). |
| Two references of a model to one dataset | The member declared, with the same `INFO:`. |

The provenance keeps the value that named only the family. For a package it
is a claim of its own beside the member's. A member concluded says `rule:
narrowed` where the family is declared too, as beside a licence file; between
two sources of the metadata, where only the member is declared, its rule is
that of the member alone (`sole-statement`, `statements-agree`). For a dataset it is a
claim of its own beside the member's too, on the dataset.

## How a licence value is recorded

Every licence value goes through one classification, whichever source it
came from:

| Value | Recorded as |
| --- | --- |
| A valid SPDX expression (`mit`, `Apache-2.0 OR MIT`) | a `LicenseExpression`, in canonical form (listed id case, operators upper-case, terms sorted) |
| A single-line value [LicenseID](https://pypi.org/project/licenseid/) reads as one licence (`Apache2`, `MIT License`, `GPLv3+`), or several of them joined by `AND`, `OR` or `WITH` (`Apache2 OR MIT`) | a `LicenseExpression` of the licence it names (`Apache-2.0`), see below |
| Anything else (a licence text, `BSD`, `MIT -`) | a `SimpleLicensingText`, as written less its leading blank space and final line breaks, and a `LicenseExpression` of one `LicenseRef-loom-text-<hash>` whose `customIdToUri` maps it to the text; the relationship targets the expression, as a relationship accepts only an `AnyLicenseInfo` or one of its subclasses |
| `NOASSERTION`, `UNKNOWN` (any case) | no element: the relationship points at the `NoAssertionLicense` individual |
| `NONE` (any case) | no element: the relationship points at the `NoneLicense` individual |
| A whole Git LFS pointer (a licence file not pulled, read as its text) | nothing, as for an absent value: a pointer is no licence text |
| Absent or blank | nothing: no licence relationship at all |

Every expression is read by LicenseID (`licenseid>=0.11.1,<0.12`), the one
reader of a declared value. A deprecated id ending `+` becomes its
`-or-later` successor (`GPL-2.0+` is `GPL-2.0-or-later`). A bare deprecated `GPL-2.0` stays as
written, because whether `-only` or `-or-later` was meant is unknown; so does
the id of a re-spelt one (`GPLv3` is `GPL-3.0`, `LGPL v3` is `LGPL-3.0`).
Both note the successors they could mean. A licence's prose name (`BSD
3-Clause License`) and a classifier's name (`GNU General Public License v3
(GPLv3)`) read as their id. A licence URL reads as
its id too: `https://opensource.org/licenses/MIT` as `MIT`,
`https://www.apache.org/licenses/LICENSE-2.0` as `Apache-2.0`,
`https://spdx.org/licenses/MIT.html` as `MIT`; the page of a deprecated id
(`https://www.gnu.org/licenses/gpl-3.0.html`) as that id, `GPL-3.0`, with the
note on its successors. A control or format character at either end of a
value (a zero-width space after `MIT`) is dropped, which is no matter of form;
the provenance keeps the value as written, the character escaped
(`MIT\u200b`). Two licences joined by a
slash (`MIT/Apache-2.0`) read as `OR` (`Apache-2.0 OR MIT`); the provenance
keeps the value as written. Licences joined by `;`
(`MIT; Apache-2.0`) name no operator, so no expression: text, as written.
Text that has an operator or parenthesis and an id as written, so looks like
a broken expression (`MIT OR`), is kept as text with one `WARNING:` per value;
the reason in it is LicenseID's (`parse failed: Unexpected 'OR'`).

A value that is not an SPDX expression is read by LicenseID (`resolve`),
in any field. It is accepted when it names exactly one licence, or several
joined by an operator (`Apache2 OR MIT`): another spelling of an id
(`Apache2`, `CC BY 4.0`, `GPLv3+`, `licenseref-foo` as `LicenseRef-foo`), the
licence's List name (`MIT License`; a deprecated id's, `GNU Free
Documentation License v1.3`, as `GFDL-1.3`), a stated qualifier (`GPL 3.0 or later`,
`MIT or later` as `MIT+`) or a renamed id. It is never a guess: a bare
`GPL-3.0` stays as written. A value naming several licences with no operator
(`BSD`) or none stays text. So does a value with a character the reading
would drop (`Apache 2.0?`), one of several lines, and one LicenseID refuses
because a licence is not all it holds: a stray mark (`-MIT`, `.GPL-3.0-only`,
`MIT -`, `MIT...`), a list number (`1. MIT`, `iv. MIT`), a comment word
(`REM MIT`) or a plus after a space (`GPLv3 +`). A reading that changed more
than the case, white space, brackets, a name in brackets after the id, a
zero-width character or a `+` is said once per value per run, and kept in the
provenance (a `License ::` classifier's name is not said: its licence is what
the classifier means):

```text
INFO: FIELD=project.license LICENSE='Apache2': read as Apache-2.0 (separator, version_spelling) [license-expression-invalid/resolved]
INFO: LICENSE='https://opensource.org/licenses/MIT': read as MIT (license_url) [license-expression-invalid/resolved]
```

The reading uses the SPDX License List the `licenseid` wheel ships, not the
LicenseID database: the same value gives the same reading with or without
one. Only licence-text detection needs the database (`licenseid update
--source packaged`), and only for a text long enough to be a licence: a
declared name such as `New BSD` never looks it up, and says nothing of it.
When the project declares a licence and the database is only missing,
`licenseid database not found` (`license-db-missing`) is said once at
`INFO:`: only the `LICENSE`-file check is skipped. A declared full licence
text says it once at `WARNING:`, as it is kept as written, and so does a
`LICENSE` file with no declared licence. An empty, invalid or unreadable
database warns `licenseid database cannot be used` (`license-db-unusable`)
whenever a lookup is needed (a `LICENSE` file, a long text, or no declared
licence). A warning of LicenseID itself is
said once, after `licenseid: ` (`WARNING: licenseid: database: build v14
newer: current v13`; `INFO:` for `variant not
stated`, with the variant [concluded](licence-decision-rules.md#the-variant-nothing-states)). `too few words for text`
(a text too short to match has no licence) is `DEBUG` only.

Some fields hold an SPDX expression only. A value there that is not one
Pitloom reads (`Acme-Terms`, `MIT OR Foo`, a licence text) is still recorded
as text, as written, and gets one `WARNING:` per value per run, naming the
field: `license-expression-invalid` (`not read as an SPDX license
expression`), or `license-expression-malformed` (`malformed SPDX license
expression`) when LicenseID cannot parse its syntax (`MIT OR`):

```text
WARNING: FIELD=project.license LICENSE='Acme-Terms': not read as an SPDX license expression (not found: Acme-Terms); recorded as licence text [license-expression-invalid]
WARNING: FIELD=project.license LICENSE='MIT OR': malformed SPDX license expression (parse failed: Unexpected 'OR'); recorded as licence text [license-expression-malformed]
```

| Field | Read from |
| --- | --- |
| `project.license` (a string, PEP 639) | `pyproject.toml` of a directory or an sdist with no `PKG-INFO`; the Hatchling build hook |
| `License-Expression` | a wheel's `METADATA`, an sdist's `PKG-INFO`, installed metadata |
| `license_expression` | a dependency's PyPI record |
| `SPDX-License-Identifier` | a file's header tag |
| `general.license` | a GGUF model file |

The value shows on one line, control characters escaped, cut after 120
characters. A field that may hold free text (`License`,
`project.license.text`, `[tool.poetry] license`, a Hugging Face card's
`license`) gets no such warning. Whether an id is known comes from the SPDX
License List packaged with LicenseID, so a missing database turns no id
unknown. Hatchling refuses an unknown id in `project.license` itself; the
hook warns only for an id newer than that packaged list.

The claim of a licence records what changed:

| Key | Meaning |
| --- | --- |
| `written` | The value as the source wrote it, when it was `respelled` or `expanded` (`Apache2`, `GPL-2.0+`, `UNKNOWN`). |
| `change` | `form` when only case, white space, brackets or order changed; `respelled` for another spelling or name, words left out (`MIT (MIT License)`), a sign read as `OR`, or an invisible character dropped; `expanded` for a qualifier written out. |
| `resolution` | An object, its key the place of a licence in the value as written, from `"1"`: each licence read as another spelling or name, or with words left out, what it was read as and the steps (`Apache2 -> Apache-2.0 (separator, version_spelling)`). |
| `expansion` | The same object for a qualifier written out: `GPL-2.0+ -> GPL-2.0-or-later (plus_to_or_later)`, `MIT or later -> MIT+ (stated_qualifier)`. |
| `superseded` | A deprecated id kept as written, with the successors it could mean (`GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later)`). |
| `tool` | What read or matched it (`licenseid 0.11.1`; Pitloom for a placeholder). The name alone when its version could not be read, with a `WARNING:` ([`tool-version-unreadable`](message-codes-claims.md#tool-version-unreadable)). |

A licence with no such step has no key in the object and no number in the
comment. The key gives the place, not the order: the JSON sorts its keys as
text (RFC 8785), so `"10"` stands before `"2"`; the comment is in the order
of the numbers. A sign read as `OR` (`MIT/Apache-2.0`) belongs to no licence
and is in `written` only, with `change: ["respelled"]`.
`MIT OR Apache2 OR gpl-2.0+` gives:

```text
"resolution": {"2": "Apache2 -> Apache-2.0 (separator, version_spelling)"}
"expansion": {"3": "gpl-2.0+ -> GPL-2.0-or-later (plus_to_or_later)"}

Resolution-2: Apache2 -> Apache-2.0 (separator, version_spelling)
Expansion-3: gpl-2.0+ -> GPL-2.0-or-later (plus_to_or_later)
```

These keys are kept at the default `detail = "minimal"`.

### Licence rules

How a licence file's text decides its licence, in brief; [Licence decision rules](licence-decision-rules.md#the-rules)
defines each one:

| Rule | In brief |
| --- | --- |
| [`stated-in-file`](licence-decision-rules.md#the-rules) | A file states an SPDX id or expression. |
| [`single-text`](licence-decision-rules.md#the-rules) | One whole licence text no other id shares. |
| [`variant-default`](licence-decision-rules.md#the-rules) | One whole text two ids share, LicenseID's default. |
| [`text-variant`](licence-decision-rules.md#the-rules) | The variant the text itself states. |
| [`stated-twin`](licence-decision-rules.md#the-rules) | One whole text two ids share, the stated one. |
| [`stated-agrees`](licence-decision-rules.md#the-rules) | A notice or fragment of the stated licence. |
| [`stated-tie`](licence-decision-rules.md#the-rules) | Two texts ranked first, the stated one. |

A dependency's licence is looked up in order: installed
`License-Expression`/`License`, installed `License ::` classifiers, then the
PyPI JSON API. `NOASSERTION`/`UNKNOWN` is weak in that order: a later source
that states a licence wins, and the `NoAssertionLicense` individual is
recorded, with the first source's claim, only if none does. `NONE`
ends the lookup.

When the installed metadata names no SPDX licence (absent,
`NOASSERTION`/`UNKNOWN`, or text such as the classifier name `Apache
Software License`, which names no version), the dependency's installed
licence files are read: those its `License-File` headers list, each under
`.dist-info/licenses/` or else at the `.dist-info` root, or, with no
header, the licence files at the `.dist-info` root by name. They are
read beside several `License ::` classifiers too, when one of them names only
a family of licences (`BSD License`): a file's licence is then declared beside
each of them, and whatever the metadata names with
[`read-dependency-license-files`](configuration.md#toolpitloom) on. The rule that reads them is the one for a project's
own licence files: each file LicenseID identifies declares its licence
(claim `source: <RECORD entry>`, `method: matched`), and one
licence is concluded unless they, or the metadata, disagree, one is a [near
miss](licence-files.md#a-changed-licence-text) or one [was not
read](licence-files.md#a-licence-file-that-is-not-read)
([what Pitloom concludes for a
dependency](licence-decision-rules.md#what-pitloom-concludes-for-a-dependency)).
When no file is identified, the metadata's value stands alone. With no
LicenseID database the files give no licence, said once
(`license-db-missing`): `INFO:` when the metadata states a licence by name,
else `WARNING:`, as for a project.

The project's own `License ::` classifiers are read the same way: after
`project.license` in `pyproject.toml` (`location: project.classifiers`, also in
the Hatchling build hook), `license` in `setup.cfg` (`metadata.classifiers`),
`license` in `setup.py` (`classifiers`), or
`License-Expression`/`License` in a wheel, an sdist or installed metadata
(`Classifier`). A Poetry project's (`tool.poetry.classifiers`) are read
too when it states no `license`. `License :: OSI Approved`
is a category, not a licence: it is left out, alone or beside a more specific
classifier under it, as if absent. `setup.cfg` `classifiers` are listed as
setuptools lists them (one per line, else comma-separated). When `setup.py`
and `setup.cfg` both state a licence, see
[setuptools projects](cli.md#setuptools-projects-setuppy-and-setupcfg).
A multi-line licence text in a wheel, an sdist or installed metadata is read
without the indent the build tool folded it with. Several licence classifiers
are each a declared licence of their own, sorted by classifier: the id for a
name LicenseID reads as one licence (`MIT License` is `MIT`), else the name as
written. None is concluded, with one `WARNING:` (`several licence
classifiers, which do not say whether all apply or one may be chosen`,
`license-ambiguous`), as classifiers do not say how they combine. A `pyproject.toml` whose
SPDX `project.license` sits beside `License ::` classifiers (PEP 639
deprecates the classifiers, and a build tool may raise an error on both)
keeps the expression and drops the classifiers, with one `WARNING:`
(`an SPDX license expression and License :: classifiers both state a
licence`, `license-conflict`; when they certainly name another licence, a line of the
same code that names the expression and those classifiers). So a directory, its sdist, its wheel and
the build hook record the same declared licence, except a licence file or text
that Pitloom identifies as a listed licence: each records its id. All four read the
licence files too, a wheel those of its `.dist-info`. A directory's `[project].license` `file`, or
`[project].readme` file, outside the project directory (`..`, an absolute
path or a symlink out) is not read: the field is dropped with a `WARNING:`
naming it. So is a file a dynamic `version` names (`[tool.hatch.version]
path`, a setuptools `attr` or `file`, Flit's module, PDM's `path`), or one
over 1 MiB: no version is read from it.

Whose statement a licence is decides the relationship. The package's own --
its manifest, a file it ships, an AI model file's own metadata, a model card,
its installed metadata or licence files (the project, a `loom env` package,
or a dependency's installed copy read for a project SBOM), its PyPI JSON API
record -- is `hasDeclaredLicense`. So is a licence a library caller gives,
whatever its provenance claim says. The licence Pitloom or a library caller
(`license_concluded=`) concludes for the main package, and the one Pitloom
concludes for a dependency, are `hasConcludedLicense`.

## How the copyright text is found

A package's `copyrightText` is the text of the copyright notices *found*
for it, never generated. For the main package these are the notice lines
of its own [licence files](licence-files.md#names-of-licence-files)
(`LICENSE`, `COPYING.txt`, `LICENSE-MIT`) at the project root, at the sdist's
root, or in the wheel's `.dist-info/licenses/` (else its `.dist-info`
itself) -- the files the licence detection reads, in its order. A
dependency's are those of the `License-File`s its installed metadata
lists.

A notice line is `Copyright` with `(c)`, `©` or a year, or `(c)`/`©`
with a year (`Copyright (c) 2019, Brett Cannon`, `© 2020 Acme`), kept as
written with the rest of its line (`All rights reserved.`). Prose about
copyright (`the copyright holder`) is not a notice, nor is a licence
template's placeholder (`Copyright [yyyy] [name of copyright owner]`),
nor the Free Software Foundation's own notice heading a GNU licence
document (between its title line -- `GNU ... GENERAL PUBLIC LICENSE` or
`GNU Free Documentation License`, any case, alone on its line, a Markdown
heading or an underlined reStructuredText title -- and `Version
N, <date>` lines and its `Everyone is permitted to copy and distribute
verbatim copies` line): a project notice before or after the licence text,
or under such a title written inside a sentence, is kept. Several notices
are joined by a line break in file order, a repeat left out. The provenance
has a claim for each file a notice came from, of the main package and of each
dependency (`Technique: copyright-lines`).

When no file holds a notice, the copyright text is `NOASSERTION`, with no
provenance: Pitloom does not say the package has none (`NONE`). A licence
file that exists but cannot be read (a dangling link too), is over the 1 MiB cap, or resolves
outside the project directory (a symlink out of it) or, for a dependency,
outside its `.dist-info` (a `RECORD` entry with `..`), is skipped with a
`WARNING:` naming it. Such a file, but one outside, can also [leave no licence
concluded](licence-files.md#a-licence-file-that-is-not-read).
