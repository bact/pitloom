---
Created: 2026-12-09
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: dependencies and lock files

See also: [Metadata provenance](metadata-provenance.md) (the statement, the
comment lines and the `detail` levels),
[Project metadata](metadata-provenance-project.md),
[Source outcomes](metadata-provenance-source-outcomes.md),
[Dependency sources and precedence](dependency-sources.md).

> **Note:** The schema is in beta and can change without notice between
> releases.

The provenance of a project's dependency list, of its lock or pin file and
of each dependency package is recorded in the claim form: a claim record
under `field` in the [`fields/1` statement](metadata-provenance.md#provenance-examples),
and a claim string on the `Metadata provenance/1:` comment line when the
`minimal` detail keeps it. So are its
[licences and copyright text](metadata-provenance-licences.md). Every key is singular, also
where it holds a list.

## Fields

On the main package:

| Field | What it says |
| --- | --- |
| `dependency` | where the declared dependency list is stated: one claim per file, its keys a location (`project.dependencies`, `project.optional-dependencies`) |
| `locked_dependency` | the lock or pin file the locked versions come from: kind `lock-file` (`pylock.toml`, `uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock`) or `pin-file` (`requirements.txt`); `Note: supersedes poetry.lock` when a higher-priority lock replaced it |

On each dependency package:

| Field | What it says |
| --- | --- |
| `dependency` | how the package came to be listed: the main package's claim of its declared list, or, for a package only the lock lists, the lock's claim with `Package: <name>` |
| `version` | where `software_packageVersion` came from (below) |
| `verified_using` | where the package's SHA-256 came from ([below](#a-packages-hash)) |
| `license` | a claim for each licence declared, with the source that states it, and one for the licence Pitloom concludes ([the licence claims](metadata-provenance-licence-claims.md)); none is concluded when the dependency states none or its statements differ ([what is concluded](licence-decision-rules.md#what-pitloom-concludes-for-a-dependency)) |
| `author` | the installed metadata (`installed metadata`, kind `environment`) or the PyPI JSON API (kind `registry`) that named the authors, `Package: <name>`; `Method: parsed`, `Technique: list-split` when the fields name several people |
| `attribution_text` | the authors file the text was read from, for an `Organization` originator (`see AUTHORS`, `et al.`) with a repository URL on `github.com` or `gitlab.com`: `Source: AUTHORS` (the file the author field names), `Kind: repository`, `Container: <repository URL>`, `Rule: default-branch` (read at `HEAD`); `Change: cut` when only its first 64 KiB are kept |

A text read from a file is the only one with an entry. Otherwise (`--offline`,
`--content-type-detector extension`, another host, a `gitlab.com` URL that is
not `http(s)`, a file the host does not have, an empty one, or a fetch that
failed or was refused) the text is a sentence Pitloom composes, `Attribution:
This package includes contributions from additional authors detailed in the
AUTHORS file at <repository URL>.`, with no entry: it has no source, and the
run record states no default for it yet. A fetch that failed adds a source
outcome of the file, `Outcome: failed` with `Reason: access-denied` (HTTP 401
or 403), `download-timeout` (10 seconds for the whole fetch, with the look-up of the
host's name and every address of it) or
`download-network-failed` (also for an answer shorter than the length it
declared, and for an HTML page answered in place of the file: an `AUTHORS.html`
is not read either). A redirect that leaves the file, as the sign-in page of a
private GitLab project does, is not followed: `Outcome: refused` with `Reason:
address-refused`; one to the same file of a renamed project is. Each says one
`WARNING:` that ends in `no attribution text read from it`
(`[access-denied]`, `[download-network-failed]`, `[download-timeout]` or
`[url-unsafe]`). After 3 fetches in a row, or 10 in all, that time out or lose
the connection (an HTTP error status is an answer), the host is asked for no
other file in the run: each has the outcome `download-network-failed`, and one
`WARNING:` gives their number. An HTTP
404 (the repository has no such file, or does not show it, as a private GitHub
one does) or 410, and an empty file, add no outcome and no line. A file cut at
64 KiB says so once, `WARNING: PACKAGE=<name> FILE=AUTHORS: larger than the
65536-byte authors-file cap; the first 65536 bytes kept [over-cap]`, and a
character the cut splits is dropped whole. In the sentence, the claim and the
outcome, a credential in the repository URL is masked
(`https://***:***@github.com/o/r`) and a control character or bidi mark is
escaped (a line break, TAB or lone surrogate in the sentence as `\uXXXX`).

The version claim follows the way the version was chosen
([Dependency sources and precedence](dependency-sources.md)):

| Way | Claim |
| --- | --- |
| an exact pin of the requirement (`six==1.0.0`) | the declared list's claim, `Method: parsed`, located at the list's key (no index of the item) |
| the lock's version | the lock's claim, `Location: version` (a pin file names no key), `Package: <name>` |
| the environment Pitloom runs in | `Source: installed metadata`, `Kind: environment`, `Asserter: sbom-tool`, `Method: derived`, `Technique: environment-inspection`, `Basis: measured`; the source is the metadata file for [a folder of two names](#a-folder-of-two-names) |
| none, or an installed one that is none of the several the lock holds | no entry, and no `software_packageVersion` (Pitloom 0.25.2 wrote `unknown`, also for a bundled library) |

`Rule: explicit-pin` is on the version claim when the version stood over
another one the project states: see the next section.

## Version conflicts

Where the declared list and the lock file disagree on a dependency's version
([when](metadata-provenance.md#how-a-dependency-version-source-is-chosen)),
its package has one `conflict` Annotation (`conflict/1`, field `version`), in
every format and at every `detail`. For `idna>=4`, with `idna` 3.6 in
`pylock.toml`:

```json
{
  "candidate": [
    {"asserter": "originator", "basis": "declared", "kind": "lock-file", "location": "version",
     "package": "idna", "rule": "explicit-pin", "slot": "version", "source": "pylock.toml",
     "status": "selected", "value": "3.6"},
    {"asserter": "originator", "basis": "declared", "kind": "manifest",
     "location": "project.dependencies", "method": "parsed", "source": "pyproject.toml",
     "status": "passed-over", "value": ">=4", "value_type": "specifier"}
  ],
  "field": "version",
  "kind": "conflict",
  "rule": {"version": "explicit-pin"},
  "schema": "https://bact.github.io/pitloom/provenance/conflict/1"
}
```

It is read as [any `conflict/1` record](metadata-provenance-project.md#conflicts):

- The `selected` candidate is the claim of the package's `version` entry, with
  the value as its source spells it. The package's version can be another
  spelling of the same release (`3.6` for `3.6.0`), of another requirement of
  the package. A lock's candidate also has the `note` of the lock it
  supersedes, which the entry leaves to `locked_dependency`.
- `explicit-pin`: one exact version stands over what was passed over: the
  project's own pin over the lock's version, or the version the lock pins over
  a range. It does not say that the version meets the range.
- `source-order`: the installed version stands over a range it does not meet,
  as no pin and no lock gives one. That candidate is the installed one
  (`Kind: environment`; `Source: installed metadata`, or the metadata file of
  [a folder of two names](#a-folder-of-two-names)).
- `value_type: specifier` marks a range; a candidate with none is a version.
- Where a pin and the lock agree, and another requirement of the package is a
  range that version does not meet (`idna==3.6` and `idna[x]>=4`), the pin is
  `selected` and names the lock in `agrees`.
- For a dependency list read from two files (`setup.py` and `setup.cfg`, or
  `pyproject.toml` and either, where the list or the extras are dynamic),
  the `version` entry and the candidate name the file that states the
  requirement, and `dependency` each file that states the package. A
  requirement both state alike, marker and extra included, names the other
  file in `agrees`.
- A dependency list, or a locked one, that a library caller gives with no
  provenance is a claim of the caller: `kind: caller`, the calling script as
  `source`. One given with several claims does not say which of them states
  the requirement: that conflict has no record, with a `WARNING:`
  ([`claim-invalid/record`](message-codes-claims.md#claim-invalidrecord)).

A package the lock pins at several versions, for the project's dependencies or
for its extras, is left out of the lock's versions, with a `WARNING:`
(`lock-entry-conflict`). Its package then has the version installed where
Pitloom runs, if that is one of the locked ones (PEP 440), whatever the marker it
is locked for, or the one a requirement of the project pins. If it is another, the
package has no version, and no licence, author or URL from the installed copy,
which is of another release (online, PyPI's latest release may give them, as for
any package with no version); a `WARNING:` says so (`dependency-pin-conflict/not-locked`), and the package's `conflict/1`
record of `version` has each locked version and the installed one as
`passed-over`, with the rule `no-rule`. The main package has a
`conflict/1` record of it, field `locked_dependency`: each version is a
`passed-over` candidate with `value_type: version` and the package's name in
`package`, no candidate is `selected`, and the `rule` is `no-rule`. A
`requirements.txt` with such a package is not used at all, so it has no
record, and the installed version is taken as with no lock. Two versions that differ only in a credential, which the SBOM masks,
are one; a package left with one version has no record. The versions for the
project's dependencies and for its extras count together: a project and its
extra never hold two versions in one environment, so two mean the lock forks by
marker. In `uv.lock` the candidates are the versions the project's own
references state, directly or through another package, whatever their markers:
one that only a dependency group's own reference states is none. One version
from two indexes is pinned, with no hash from the lock.

## A package's hash

A dependency's `verifiedUsing` holds the SHA-256 of one file of the release
(a wheel first, then the lowest file name), and its `verified_using` entry
names that file's place, so the file can be found again:

| Way | Claim |
| --- | --- |
| the lock lists it | `Source: uv.lock`, `Kind: lock-file`, `Location: package[4].wheels[0].hash`, `Package: <name>`, `Asserter: other-party`, `Basis: declared` |
| no lock hash, and the run is online | `Source: PyPI JSON API`, `Kind: registry`, `Location: #/urls/1/digests/sha256`, `Package: <name>`, `Asserter: other-party`, `Basis: detected` |

A place counts from 0 over every entry of the file, whether Pitloom used it
or not. It is a TOML key (`packages[0].wheels[0].hashes.sha256` in
`pylock.toml`, `package[0].files[1].hash` in `poetry.lock` and `pdm.lock`,
`metadata.files."ruamel.yaml"[0].hash` in an older `poetry.lock`), or a JSON
Pointer in a JSON document (`#/default/requests/hashes/0` in `Pipfile.lock`).
The digest is as stated there: Pitloom does not download the file to check
it. A lock's hash is used only with the lock's version; with another version,
no hash and no entry come from the lock. A `sha256` value that is no SHA-256 is
not used, with a `WARNING:` (`lock-entry-malformed`). A `--hash` in a
`requirements.txt` is not recorded: the file does not say which file of the
release it is of.

## The requirement text

The declared requirement text (`requests>=2.0; extra == "dev"`) gets no
entry: no element of the SBOM holds it, and an entry is about a value the
SBOM holds. An extra still gives the relationship `hasOptionalDependency`
with its `extras:` comment. So a credential in a dependency's direct URL
(`demo @ https://user:secret@example.org/demo.tar.gz`) is written nowhere
in the SBOM, on any route (a project, a lock file, a wheel's or an sdist's
`Requires-Dist`): no `credentials-unsafe` line fires for it, and the
refusing mode writes the SBOM.

## A package of an environment

`loom env` names each package and its version by pipdeptree, which reads
the installed environment: the active one (`VIRTUAL_ENV`, else `CONDA_PREFIX`),
else the one Pitloom runs in. The licence, author and files of each package are
read there too. One `INFO:` line of every run that reads it names the Python of
the one described:

```text
INFO: FILE=<python>: Python of the active environment, not the one Pitloom runs in; the active environment is described [environment-ambiguous]
INFO: FILE=<python>: the Python Pitloom runs in; its environment is described; to describe another, activate that one alone and run again
```

The second is what `uvx` and `pipx` give with no environment active: Pitloom's
own packages, not yours. It is also said when `VIRTUAL_ENV` is Pitloom's own and
`CONDA_PREFIX` another: leave the first (`deactivate`) and run again. A variable
that names a folder without a Python is passed over, with a `WARNING:`
(`[environment-unreadable/no-python]`). One that names a folder that is not
there ends the run with an `ERROR:` (`[environment-unreadable]`): no other
environment is described in its place.

Of a package installed more than once, the copy pipdeptree lists is described,
the first Python finds; a `WARNING:` names each other one
(`[installed-metadata-ambiguous/package]`). The `.egg-info` of a source tree,
which an editable install leaves beside its `.dist-info`, is not said. A folder
with no metadata, as an uninstall leaves, gives way to a later copy.

The entries are `name` (`Source: pipdeptree`, `Kind:
environment`, `Asserter: originator`, `Basis: declared`) and `version`
(`Asserter: sbom-tool`, `Method: derived`, `Technique:
environment-inspection`, `Basis: measured`), each with `Package: <name>`
and `Tool: pipdeptree <version>`. The name is the distribution's own,
written in its PEP 503 form (`PyYAML` is `pyyaml`): `Change: form` where
the two differ. Each package's `dependency` says why it is listed: required
by another package (pipdeptree matched a requirement of that package's
metadata to it: `Method: matched`, `Technique:
installed-requirement-match`, `Basis: detected`), else required by none, so
listed under the root (`Method: derived`, `Basis: measured`, no
technique); the root's `dependency` is that same finding. An `author`
entry reads `Source: deployed package metadata`. Metadata that states no
version, or only `UNKNOWN`, gives the package no version and no `version`
entry, as for a project; unlike there, no line says so.

A package whose metadata headers are not UTF-8 or name no package, or whose
metadata file cannot be opened or is not there, is not in the SBOM: pipdeptree
gives nothing to state of it (tried with 4.2.3 and 4.2.23), so its dependencies
are not known. Pitloom
reads the headers up to a cap (16 MiB, 10000 headers): when they go on and
nothing is wrong up to there, the cause is not known, and the outcome says so
(`Reason: over-reader-field-limit`, the cap in the `Note`). A `WARNING:` names the file
([`installed-metadata-unusable/package`](message-codes-metadata.md#installed-metadata-unusablepackage)),
and the root package has a source outcome for it:

```text
Source outcome/1: Source: acme-1.0.dist-info/METADATA | Kind: environment | Outcome: failed | Reason: source-malformed | Reason-Class: fault | Note: not UTF-8
```

The reason is `file-unreadable` for a file that cannot be opened or is not
there. A package that pipdeptree lists under no usable name, when no such file
says why, has the source `pipdeptree` and its own line, and so has a version it
gives with U+FFFD, which is not stated
([`environment-unreadable/package`](message-codes-dependencies.md#environment-unreadablepackage)).
The version of a project's dependency whose installed metadata is not
UTF-8 is read all the same, what does not decode as U+FFFD, with a `WARNING:`
([`text-malformed/not-utf8`](message-codes-text.md#text-malformednot-utf8)),
which also says when a name or version did not decode, so is not stated. When
its `RECORD` cannot be read in full, a `WARNING:` says that a licence file may be
left out ([`text-malformed/record`](message-codes-text.md#text-malformedrecord)). A
wheel's `METADATA` and an sdist's `PKG-INFO` are read so too. One without any
header, or a damaged one in a ZIP archive Python imports from, gives no value,
with a `WARNING:`
([`text-malformed/no-headers`](message-codes-text.md#text-malformedno-headers)). One that
cannot be opened, is not there or is empty leaves the dependency without a
version, unless a pin or the project's lock gives it, and without a licence or
authors from it; a `WARNING:` (`installed-metadata-unusable/package`) names the
file. So does one for a `RECORD`, its list of files, that cannot be opened: the
dependency is kept without its licence files.

### A folder of two names

An installed folder can be named for one package while its metadata states
another (`other-1.0.dist-info` with `Name: notother`). Which of the two is
installed is not known, so Pitloom chooses neither, and says so in a `WARNING:`
([`installed-metadata-unusable/name`](message-codes-metadata.md#installed-metadata-unusablename));
nothing is said when a copy installed under the dependency's own name is found
before the folder is met. For a project that depends on `other` or on `notother`:

- a copy installed under the dependency's own name, a pin or the project's lock
  gives the version, as without such a folder
- else, where the folder and its metadata give one version (compared as PEP 440
  versions: `1.0` is `1.0.0`; [one of the lock's](#version-conflicts), if it has
  several), the dependency has that version, and no licence,
  author or URL from the folder; the claim names both:

```text
version: Source: other-1.0.dist-info/METADATA | Kind: environment | Package: notother | Asserter: sbom-tool | Method: derived | Technique: environment-inspection | Basis: measured | Agrees: other-1.0.dist-info | Note: directory named for other 1.0, metadata states notother 1.0
```

- else it has no version, and a source outcome that says why: the two versions
  differ, one is missing, is not a version or is not read (it comes after the
  cap on the headers, or the folder is in a ZIP archive), a requirement of the
  project pins the dependency (for another environment, say), the project
  names both, as itself, a dependency or in its lock (the folder can be only one
  of them), or several such folders do not agree

A folder in a ZIP archive or an `.egg` on the search path is found only by the
name it has, not by the name its metadata states.

`loom env` lists such a package as pipdeptree does, by the name and version its
metadata states.

## A bundled library

A shared library of a wheel (a file whose name ends `.so`, also with an ABI
version as in `libz.so.1`, `.dylib` or `.dll`) is a package of its own. An
extension module, told by its tag before `.so` (`_c.cpython-313-darwin.so`,
`_rust.abi3.so`, a PyPy or GraalPy one) or by `.pyd`, is none. `loom env` looks
for no such file. The `name` is the file name less the suffix, but the whole
file name when an ABI version follows `.so` (`libz.so.1`); that is no release,
so no version is stated (`Kind: artifact-name`, `Method: synthesized`,
`Technique: file-name-stem`, `Basis: inferred`). When it is in a directory a
vendoring tool writes (`<package>.libs/` by auditwheel or delvewheel,
`.dylibs/` by delocate), the main package `dependsOn` it (scope `runtime`) and
its `dependency` is `Technique: bundled-library`. One found by its suffix alone
elsewhere may be the project's own file: the main package `contains` it, and it
has no `dependency` entry. In both cases its `primary_purpose` (`library`) is
told by the file name's suffix (`Method: synthesized`, `Technique:
library-file-suffix`, `Basis: inferred`). Its `verified_using` is of its bytes:
`Source: <the file's path>`, `Kind: artifact-content`, `Method: derived`,
`Technique: content-hash`, `Basis: measured`.

Such packages come from the wheel routes (`loom wheel`, `embed-wheel`) and
from the Hatchling build hook, which looks at the files the build selects.
`loom project` and the library's `generate_project_sbom()` on a project
directory or an sdist do not add them: there the shared library is a file
only, so a
Source SBOM and the hook's Build SBOM of one directory differ here.

## A lock entry Pitloom does not support

A lock entry with no registry pin to record (a directory, path, VCS or URL
source, a `Pipfile.lock` version that is no exact pin)
is skipped with its `WARNING:` (`lock-entry-unsupported`), and the lock source
records it on the main package: one `partial` [source
outcome](metadata-provenance-source-outcomes.md) per package (by its PEP 503
name), reason `entry-unsupported`, the package in `Note`. A
`requirements.txt` with such a line is not read at all, so it records none.
A package pinned at several versions in one lock (one per marker, say) is not
this outcome but a [conflict record](#version-conflicts); a `uv.lock` reference
to a version the lock has no entry of is only said (`lock-entry-malformed`).

## Examples

From the offline run of `real-world-locks/uv/flask-3.1.3` (`uv.lock`),
`detail = "full"`, the main package:

```json
"dependency": {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": ["project.dependencies", "project.optional-dependencies"], "source": "pyproject.toml"},
"locked_dependency": {"asserter": "originator", "basis": "declared", "kind": "lock-file", "source": "uv.lock"}
```

Its dependency `jinja2`, declared `jinja2>=3.1.2`, its version from the
lock, and its authors from the installed metadata:

```json
"dependency": {"asserter": "originator", "basis": "declared", "kind": "manifest", "location": ["project.dependencies", "project.optional-dependencies"], "source": "pyproject.toml"},
"version": {"asserter": "originator", "basis": "declared", "kind": "lock-file", "location": "version", "package": "jinja2", "source": "uv.lock"},
"author": {"asserter": "originator", "basis": "declared", "kind": "environment", "package": "jinja2", "source": "installed metadata"}
```
