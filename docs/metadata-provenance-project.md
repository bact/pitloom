---
Created: 2026-12-09
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: project metadata

See also: [Metadata provenance](metadata-provenance.md) (the statement, the
comment lines and the `detail` levels), [Authors](metadata-provenance-authors.md),
[Licences and copyright](metadata-provenance-licences.md).

> **Note:** The schema is in beta and can change without notice between
> releases.

The main package's name, version, description, authors and URLs are
recorded in the claim form: a claim record under `field` in the
[`fields/1` statement](metadata-provenance.md#provenance-examples), and a
claim string on the `Metadata provenance/1:` comment line when the
`minimal` detail keeps it. Its licences and copyright text are in
[Licences and copyright](metadata-provenance-licences.md), the dependencies and
the lock file in
[Dependencies](metadata-provenance-dependencies.md).

## Fields

| Field | The value it is about |
| --- | --- |
| `name` | `name` |
| `version` | `software_packageVersion` |
| `description` | `description` |
| `author` | `originatedBy` (one agent per author) |
| `project_url.<label>` | the URL of that label of the project's URL table, one entry per label the package uses |

An entry is about a value the SBOM holds. The Python requirement
(`requires-python`), the keywords and the readme are read and have no
property in the SBOM: they get no entry, and a disagreement on the Python
requirement between two files (`setup.py` and `setup.cfg`, a project and
its installed metadata) is neither recorded nor warned about. A merge
leaves them out of a merged comment line too
([fragments](fragments.md)).

The package's download location and home page come from the URL table by a
fixed mapping:

| Property | URL label |
| --- | --- |
| `software_downloadLocation` | `Source`, else `Homepage`; from a [Git URL](git-urls-behaviour.md#the-commit-in-the-sbom), the repository and commit read |
| `software_homePage` | `Homepage` |

Labels are matched by their exact spelling. So `project_url.Source` stands
behind the download location when it is there, `project_url.Homepage`
behind the home page and, with no `Source`, the download location too; no
other label gets an entry. A file read from a PyPI URL is the exception:
its download location is the URL of the file fetched, with the claim of
[the download record](metadata-provenance-run-record.md#the-download-record-a-file-read-from-a-pypi-url),
so `project_url.Source` has no entry there (`Homepage` keeps its own for
the home page).

A project that states no version gets no `software_packageVersion`
(Pitloom 0.25.2 wrote `unknown`).

### An `attr:` version

A setuptools version given as `attr: package.__version__` (`setup.cfg`, or
`attr` in `[tool.setuptools.dynamic]`) is read as setuptools reads it when it
does not import the module:

- **Which file**: the module in the `package_dir` the project declares
  (`setup.py`, `setup.cfg`, `tool.setuptools.package-dir`) or in the `where`
  folder its packages are found in (`packages = find:`,
  `[tool.setuptools.packages.find]`). With neither, beside the project file;
  when no packages or modules are listed either, under `src` if there is one.
  `attr: __version__` is the `__init__.py` there. A module not found so is
  looked for beside the project file, as an import finds it, only in a project
  that names no `build-backend`, or has its own folder in `backend-path`:
  in another, the build does not find it.
- **Which value**: the first one assigned outside any function, class or
  block (`if`, `try`), when it is a literal: a string, a number, or a tuple or
  list of them, joined with `.`. Text in a docstring or a comment is not read,
  and a value that is no [PEP 440](https://peps.python.org/pep-0440/) version,
  which no build accepts, is none. One of more than 256 characters is not
  read, with a `WARNING:` ([`over-cap`](message-codes-files.md#over-cap)).

Anything else needs the project's code to run, which Pitloom does not do: a
computed value, a `package_dir` that `setup.py` computes, or several `where`
folders in `pyproject.toml` (of those in `setup.cfg` the first is taken, as
setuptools does). A `package_dir`, `packages` or `where` of `setup.cfg` with
interpolation is not read. The SBOM states no version, one `WARNING:` says so
([`dynamic-field-needs-build`](message-codes-dynamic-fields.md#dynamic-field-needs-build)),
and no version is guessed from another file, such as `__about__.py`. The same
holds for a `file:` version that cannot be read. Installed metadata, and an
unpacked sdist's `PKG-INFO` beside a `[project]` table, still give the version
([setup files](#setup-files) with no such table: fewer cases).

### A Hatchling version file

`[tool.hatch.version]`, or the `[version]` table of a `hatch.toml`, which Hatchling
takes whole in its place, says where the version is. Its `path` is read as
Hatchling reads it: the first line that Hatchling's own pattern matches
(`__version__ = "1.2"` or `VERSION = "1.2"`, at the start of the line). With `source = "code"`, Hatchling runs the
file; Pitloom takes the name in `expression` (`__version__` with none) only
where the file binds it once, outside any block, to a string that is a PEP 440
version, with no `import *` after it: else there is no version. A
`pattern` of the project's own is applied, as Hatchling applies it, only with
[`--allow-build`](allow-build.md): without it the SBOM states no version, and
the `WARNING:` names the flag; one that is not a string gives none, as Hatchling
refuses it. Nor is there a version, and a `WARNING:` says so, with no `path`, or
with another `source`: an environment variable (`env`) or a plugin (`vcs`) gives
it only to the build. No version is guessed from another file.

### Setup files

- The `setup()` calls that count are plain `setup()` and that of a setuptools,
  distutils, `numpy.distutils` or scikit-build module, in code that may run:
  not in a function that nothing in `setup.py` names, a `lambda` or an
  `if False:`. With none, the first call found is read.
- Where several calls may run (an `if` and its `else`), a keyword counts only
  when all of them give it alike, however spelled; one call may state the name
  for all. Of calls that name different projects, those of one are read (the
  first outside a function, else the first), with a `WARNING:`.
- A `license_expression` or `license` that `setup.py` computes is not read, and
  `setup.cfg`'s value of the same key is not taken for it. What else states a
  licence, such as a classifier, is declared; a licence file that nothing else
  agrees with is declared, and
  [none is concluded](licence-decision-rules.md#what-pitloom-concludes-for-a-project).
- The version of an unpacked sdist is taken from the `PKG-INFO` of the project
  beside the files where `setup.py` computes it, which the `WARNING:` says, or
  where setuptools-scm finds it and neither file has one.
- With no `[project]` table, `setup.cfg` is read with interpolation, as
  setuptools reads it: `100%%` is `100%`, and a stray `%`, as in `a%20b`, is an
  `ERROR:` ([`config-malformed`](message-codes-config.md#config-malformed)), as
  it stops the build too. Read as written are `license_expression`, an older
  spelling (`home-page`, `author-email`) and all that `[project]` `dynamic`
  leaves to `setup.cfg`: one with a `%` is not read, with a `WARNING:`. Nor is
  a licence that is a `file:`, which setuptools refuses.
- A `file:` version that holds more than a version, such as a comment, gives
  none. A `file:` description is the first line of the text, as in a wheel.

### Dynamic fields of a setuptools project

A field in `[project] dynamic` with no key in `[tool.setuptools.dynamic]` is
taken from `setup.cfg` and `setup.py`, as setuptools takes it: the
description, readme, Python requirement, licence, classifiers, authors,
keywords and URLs. A `setup.cfg` value with a `%` is not read for them, with a
`WARNING:` ([`metadata-invalid`](message-codes-metadata.md#metadata-invalid)).

## Claims

A wheel or an sdist is named, as the `Container` of its claims and of its
licence entries, by the file name its own metadata gives: PEP 427 for a
wheel (`METADATA` and `WHEEL`), PEP 625 for an sdist
(`{name}-{version}.tar.gz`, or with the suffix the file has, such as `.zip`; from
`PKG-INFO`, else its `pyproject.toml`), never by the rest of the file name it was
given, so an archive renamed before its suffix gives the same SBOM; one
`INFO:` line (`wheel-name-conflict`,
`wheel-name-conflict/sdist`) says so when the two differ. Where a wheel's
file name names no `.dist-info` directory of the wheel, one `WARNING:` line
(`dist-info-conflict`) says so instead. Metadata that
gives no such name gives the word `wheel` or `sdist`, and so does a name
longer than 255 characters, with one `WARNING:` line (`over-cap`).

A claim names its `Source` (a file, by its [path in the
project](metadata-provenance.md#paths-in-source)), `Kind`, `Location` (the
key, field or header read), `Container` (the archive or folder holding the
file), `Asserter`, `Basis` and, for a value Pitloom or a build backend's
library worked out, `Method`, `Technique` and `Tool`. A plain statement of
a manifest reads:

```text
name: Source: pyproject.toml | Kind: manifest | Location: project.name | Asserter: originator | Basis: declared
```

| Source | `Kind` | `Location` |
| --- | --- | --- |
| `pyproject.toml` (`[project]`, `[tool.poetry]`) | `manifest` | the TOML key, a key that is not bare quoted as TOML quotes it (`project.urls."Bug Tracker"`) |
| `setup.cfg` | `manifest` | the section and option (`metadata.author`) |
| `setup.py` | `manifest` | the keyword of `setup()` (`author`), with `Method: parsed`, `Technique: call-keyword` |
| `PKG-INFO` of an sdist, `METADATA` of a wheel, `Container` the archive's canonical name (below) | `core-metadata` | the header (`Summary`, `Project-URL`) |
| `PKG-INFO` beside the project's files in an unpacked sdist (a version they compute or leave to an SCM), no `Container` | `core-metadata` | `Version` |
| `PKG-INFO` or `METADATA` of an `.egg-info` or `.dist-info` folder beside a project, `Container` the folder | `core-metadata` | the header |
| `Hatchling build backend` (the Hatchling build hook), `Tool: hatchling <version>` | `build-backend` | the `[project]` key |
| a project file named by a version directive or a backend (`pkg/__init__.py`, `VERSION`) | `package-file` | the attribute (`__version__`), none for a whole file |
| `scm` (a PDM version made from the repository's tags) | `repository` | none |

An sdist whose `PKG-INFO` lacks the version and whose `pyproject.toml`
states one has that version, and so a package URL. Pitloom 0.25.2 did not
read it there; the version is an input of the document's id, so that id and
every element id differ from those in its SBOM of the same sdist.

An sdist's `pyproject.toml` is the source with the archive as `Container`
where its authors are taken (they keep their list form) and where
`PKG-INFO` lacks the name, version, description or URL table: `PKG-INFO`
is read first for every other field.

One value read from several keys of one file has a list as its location in
the record (`["metadata.author", "metadata.author_email"]`; the comment
joins them with a comma). A value built from both files (the authors, when
`setup.py` states one author option and `setup.cfg` the other) has two claims,
one per file, a list in the record and two
entries of the field on the comment line. An author field Pitloom split
into several authors has `Method: parsed`, `Technique: list-split`.

## Techniques

| `Technique` | `Method` | Meaning |
| --- | --- | --- |
| `module-attribute` | `parsed` | The value assigned to a module attribute (`__version__`), found in the source without running it ([an `attr:` version](#an-attr-version) has the rule): `attr:` and `[tool.setuptools.dynamic]`, `tool.hatch.version.path`, the conventional version files, Flit and PDM `source = "file"` (with a `pattern` of the project's own, what it picks out). For Flit and PDM, `Tool` names the backend. |
| `module-docstring` | `parsed` | The first line of a module's docstring, found without running it: Flit's computed description. |
| `file-directive` | (read) | The content of the file a `file:` directive names. |
| `call-keyword` | `parsed` | A literal keyword argument of `setup()`. |
| `list-split` | `parsed` | One author field split into several authors. |
| `vcs-tag` | `synthesized` | A version a build backend made from the nearest tag of a repository (PDM `source = "scm"`); `Asserter: sbom-tool`, `Basis: inferred`. |

```text
version: Source: src/sampleproject_flit/__init__.py | Kind: package-file | Location: __version__ | Asserter: originator | Method: parsed | Technique: module-attribute | Tool: flit-core 4.2.0 | Basis: declared
```

## Files

What a project file's own header states, and how its `contentType` was
told, is a claim on that file's element:

| Field | Claim |
| --- | --- |
| `license`, `copyright_text`, `file_type`, `file_contributor` | `Source: <the file> \| Kind: artifact-content \| Location: <the tag> \| Asserter: originator \| Basis: declared`, the tag `SPDX-License-Identifier`, `SPDX-FileCopyrightText`, `SPDX-FileType` or `SPDX-FileContributor` |
| `copyright_text`, from a `Copyright (c) ...` line with no tag | no `Location`, and `Method: parsed \| Technique: copyright-lines` |
| `content_type`, from the content | `Kind: artifact-content \| Asserter: sbom-tool \| Method: matched \| Technique: content-type \| Tool: magika <version> \| Basis: detected` |
| `content_type`, `application/octet-stream` for a binary model that `magika` takes for text | `Kind: artifact-content \| Asserter: sbom-tool \| Method: derived \| Technique: format-signature \| Basis: measured` |
| `content_type`, from the file name's extension | `Kind: artifact-name \| Asserter: sbom-tool \| Method: synthesized \| Technique: file-extension \| Basis: inferred` |
| `content_type`, set by an [override](configuration-subtables.md#toolpitloomcontent-typeoverride) | `Source: pyproject.toml \| Kind: config \| Location: tool.pitloom.content-type.override \| Asserter: sbom-author \| Basis: declared` |

An override's `Source` is the configuration file it was read from:
`pyproject.toml`, `setup.cfg` (`Location: tool:pitloom:content-type:override`)
or the one given with `--config`, by its path in the project, else by
[its name alone](metadata-provenance.md#paths-in-source). For an override
built in Python code it is the calling script, `Kind: caller`. A model file's
[registered type](ai-model-formats.md) is told by its signature. A file's
licence tag is described with
[the licences](metadata-provenance-licences.md).

## Stand-ins

A value Pitloom writes because the format wants one and no source gives it
is no claim. The statement marks it in its own map, `stand_in`, field to
technique, and the comment line as `<field>: Technique: <technique>`:

| Technique | Where |
| --- | --- |
| `stand-in-root` | the name, version and description of the root package of `loom env` |
| `stand-in-name` | the name `unknown` of a wheel or sdist that states none, or of a project that states only `UNKNOWN` |

```json
{"field": {"dependency": {"asserter": "sbom-tool", "basis": "measured", "kind": "environment", "method": "derived", "source": "pipdeptree", "tool": "pipdeptree 4.2.5"}}, "kind": "fields", "schema": "https://bact.github.io/pitloom/provenance/fields/1", "stand_in": {"description": "stand-in-root", "name": "stand-in-root", "version": "stand-in-root"}}
```

A copyright text of `NOASSERTION` is the format's own word, written on
purpose: no stand-in, no mark.

## The `minimal` detail

A claim that only says where a manifest stated its value (`Kind: manifest`
or `build-backend`, `Asserter: originator`, `Basis: declared`, no method or
technique) is left out at `detail = "minimal"`, and from the comment line
at every level. A claim from Core Metadata (`PKG-INFO`, `METADATA`) is kept
at `minimal`. A stand-in mark is always kept, and so is the entry of a field whose
[`conflict/1` record](#conflicts) has a `selected` value, where the entry
names the rule that chose it: `source-order`, `basis-order` or `strength`. A
claim that has another `Rule` already keeps that one, and its entry is kept
or left out as with no record: a file of a Hub model read at no known commit
(`default-branch`).

## Conflicts

Where the project's metadata states a field in two ways (`setup.py` against
`setup.cfg`, a manifest against the `PKG-INFO` or `METADATA` beside it; for a
licence also a [`license` field against a
classifier](licence-decision-rules.md#a-licence-field-and-classifiers)), the
package has the value Pitloom keeps, and a `conflict` Annotation
(`conflict/1`) lists every value stated, in every format and at every
`detail`. Its field is `name`, `version`, `license`, `description`, `author`,
`project_url.Homepage` or `project_url.Source`:

```json
{
  "candidate": [
    {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": "version",
     "method": "parsed", "rule": "source-order", "slot": "version", "source": "setup.py",
     "status": "selected", "technique": "call-keyword", "value": "2.0.0"},
    {"asserter": "originator", "basis": "declared", "kind": "manifest",
     "location": "metadata.version", "source": "setup.cfg", "status": "passed-over",
     "value": "1.0.0"}
  ],
  "field": "version",
  "kind": "conflict",
  "rule": {"version": "source-order"},
  "schema": "https://bact.github.io/pitloom/provenance/conflict/1"
}
```

To read one:

- Find it by its `kind` (`conflict`) and `schema`, not by its id.
- `status` says what became of a value: `selected`, the one the build that
  wrote the record kept; `passed-over`, one stated and not kept. The selected
  one comes first. A merged SBOM holds the records of every build merged, and
  two may have kept different values: compare with the element. Where the
  files merged differ, the merge adds [a record of its
  own](fragments.md#a-field-two-files-state-differently), whose candidates
  name their `fragment`.
- `slot` says where the selected value stands: the field itself, or
  `license_declared` for a licence. A value passed over has none.
- `rule` says why, by slot: `source-order`, the source, or the key, that comes
  first in Pitloom's order for the field stands ([what is
  kept](stated-values.md#what-is-kept-and-said)): `license` of `setup.cfg`
  before a classifier of `setup.py`. It does not say that the value is right,
  or newer.
  With several `.dist-info`/`.egg-info` folders of the project in its directory,
  the version of each one left out is listed too when it differs; the rule is
  `tie-break` when the version kept is that of the folder used, picked by an
  order of Pitloom's own (`.dist-info` first, then by name). At most 1,000
  are listed, up to 1,048,576 characters; a `WARNING:` says when there were
  more, and the `note` of the version that stands counts them. When no version
  stands there is no record.
- The record of a licence also lists the project's own files, and what
  Pitloom concludes: [the conflict
  record](metadata-provenance-licences.md#the-conflict-record).
- The other keys of a candidate are those of a claim: who states the value,
  and where.

The package's own entry of the field is the selected candidate's claim, with
the same `rule` (`Rule: source-order` on a comment line).
`author` and `author_email` are kept each by itself, so
an author can have two records, both of the field `author`.

The Annotations are numbered apart from those of
[another kind](metadata-provenance.md#provenance-examples): their ids end in
`Annotation-conflict-<n>`. A merge gives one whose id is taken the next free
number.

The record of a model's [base models](ai-model-formats-base-models.md#conflict-records)
and [a dependency's version](metadata-provenance-dependencies.md#version-conflicts)
are `conflict/1` too. So is that of each field of a dataset that two references
of a model state differently (a file that lists it twice, a file and its card):
the first value is `selected` by `tie-break`, each other `passed-over`. A list is
written as a JSON array with `"value_type": "list"`, a size with `"integer"`. Of
several licences that stand each is `coexisting`. One dataset's records list
at most 1,000 other values (each licence of a list is one), up to 1,048,576 characters; a `WARNING:` says when
there were more, and the `note` of the value that stands counts those of its
field that are not listed. A field with none listed has no record, and nor has
one the SBOM does not hold (`keywords`, a size it cannot state).

A version stated as `UNKNOWN` (exactly, in upper case; surrounding white
space is stripped) states none, in
every format: `setup.py`, `setup.cfg`, `[tool.poetry]`, an `.egg-info` or
`.dist-info` beside the project, an sdist's `PKG-INFO` or `[project]`
table, a wheel's `METADATA`. Another source's version is written, with
no conflict record and no message. With none, the main package has no
`software_packageVersion` and no `software_packageUrl` at all (not one
without a version part), and one `INFO:` names the first file, once
per process
([`project-version-missing`](message-codes-metadata.md#project-version-missing)).
A wheel's file name and `.dist-info` folder keep the word: `embed-wheel`
puts the SBOM in that folder, and `verify-wheel` reports the version as
not cross-checked (`wheel-sbom-unusable`), naming the wheel's
`UNKNOWN` as no PEP 440 version.

Any other stated version is written as stated, `0.0.0` and `unknown`
included. The PURL is not checked against PEP 440: it is left out only
for a version spelt exactly `unknown`, the word Pitloom itself uses
for a missing version, and such a version gives the same document id as
no version.
