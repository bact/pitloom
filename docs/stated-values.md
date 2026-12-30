---
Created: 2026-12-22
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# How Pitloom reads a stated value

Before Pitloom compares what two sources say, it asks what kind of statement
each one makes. A source that says `UNKNOWN` does not say the same thing as a
source that says nothing, or one that says `NONE`.

See also: [Dependency sources](dependency-sources.md),
[Metadata provenance, licences and copyright](metadata-provenance-licences.md)
and [Message codes: Dependencies](message-codes-dependencies.md).

## The four classes

| Class | Meaning | Example (a licence) |
| --- | --- | --- |
| absent | No source stated it. An empty or blank value is absent too, where the format gives empty no meaning. | no `license` key, or `license = {text = ""}` |
| placeholder | The source wrote a word that says "no information". It is not a claim. | `license = {text = "NOASSERTION"}` |
| none | The source states that there is nothing. | `license = {text = "NONE"}` |
| real | An actual value. | `license = "MIT"` |

An empty `License:` or `Version:` in installed metadata is absent in the same
way. Only a licence has words for "none": for any other field, `NONE` is an
ordinary value.

## What the SBOM holds

| Class | SPDX 3 output |
| --- | --- |
| absent | the property or relationship is left out |
| placeholder | a licence: a licence relationship to the `NoAssertionLicense` individual, when nothing better is stated; other fields: see below |
| none | a licence: a licence relationship to the `NoneLicense` individual |
| real | the value |

Pitloom does not write `NoAssertionElement` or `NoneElement`.

One field is an exception to "left out": when Pitloom finds no copyright
notice for the main package or a dependency, the package's
`software_copyrightText` is `NOASSERTION`.

What a placeholder leaves when no real value or none follows it:

| Field | SBOM |
| --- | --- |
| licence | `NoAssertionLicense` |
| dataset field | left out. The exception is your own `license_declared="NOASSERTION"`, written as `NoAssertionLicense` |
| project version from `setup.py`, `setup.cfg`, Poetry, a wheel or an sdist | left out, with one `INFO:` ([`project-version-missing`](message-codes-metadata.md#project-version-missing)) |
| project name (`setup.py`, `setup.cfg`, `pyproject.toml`, a wheel, an sdist) | the stand-in `unknown`, with no PURL and no ID registry entry |
| author, e-mail (`[project].authors`, `[tool.poetry].authors`, `setup.py`, `setup.cfg`, package metadata) | left out: no Person of that name, no e-mail identifier |
| project URL (`Homepage` or `Source` in `[project.urls]`, `url` in `setup()` or `setup.cfg`, a wheel's `Home-page`) | left out: no `software_homePage` and no `software_downloadLocation` from it |
| dependency URL | left out |
| dependency pin (`===UNKNOWN`), no lock file | the package has no version; no line |

A version of `UNKNOWN` in `[project].version` is not a PEP 440 version, so the
run stops with [`metadata-invalid`](message-codes-metadata.md#metadata-invalid).

## The placeholder words

Surrounding white space is ignored in every row.

| Field | Placeholder words | Letter case |
| --- | --- | --- |
| licence | `NOASSERTION`, `UNKNOWN` (none: `NONE`) | any |
| project name | `UNKNOWN` | exact, upper case |
| author, maintainer | `UNKNOWN` | exact, upper case |
| e-mail | `UNKNOWN` | exact, upper case |
| URL (project or dependency) | `UNKNOWN` | exact, upper case |
| project version | `UNKNOWN` | exact, upper case |
| description (compared between `setup.py` and `setup.cfg` only) | `UNKNOWN` | exact, upper case |
| dependency pin (`===`) | `UNKNOWN` | any |
| dataset text field (card, Croissant) | `unknown`, `noassertion`, `n/a` | any |

So `unknown` is a real project name and a real version, and `0.0.0` is a real
version. Two unrelated project directories stated as `UNKNOWN`, at one version
and with the same files, share one document namespace.

A `Source` URL of `UNKNOWN` gives way to a real `Homepage` as the download
location.

When two sources can each state a field and one states only `UNKNOWN`, the
other source's value is written, whichever of the two holds `UNKNOWN`. An
empty URL is treated like `UNKNOWN`. These are the pairs:

| Sources | Name | Version | Authors | E-mail | URLs | Licence |
| --- | --- | --- | --- | --- | --- | --- |
| `setup.py` and `setup.cfg` | yes | yes | yes | yes | yes, per label | yes |
| `url` and `project_urls` `Homepage` in `setup()` | - | - | - | - | yes | - |
| a wheel's `Home-page` and `Project-URL` | - | - | - | - | yes | - |
| `[project]` and `[tool.poetry]`, built with poetry-core | `[project]` only | (1) | yes, whole list | (2) | yes, per label | yes |
| an sdist's `PKG-INFO` and its `pyproject.toml` | yes | yes | yes, whole list | yes, whole list | yes, per label | (3) |
| declared metadata and an in-tree `.egg-info` or `.dist-info` | - | yes | (4) | (4) | yes, per label | yes |
| the stated licence and the project's licence file | - | - | - | - | - | yes, read last (6) |
| a wheel and `embed-wheel --project-dir` | - | - | yes, whole list | yes, whole list | - | (5) |

"Per label" means each URL label (`Homepage`, `Source`) separately; a label
only the second source has is not added. "Whole list" means an author list
whose every entry is `UNKNOWN` states nothing, so the next source's list is
used; `authors = []` still states that there are none.

1. `version = "UNKNOWN"` in `[project]` is not a valid version, so the
   project is refused.
2. An e-mail belongs to an author entry: `{name = "Ann", email = "UNKNOWN"}`
   is Ann with no address. Pitloom does not match another list's address to
   her by name.
3. An sdist's `pyproject.toml` licence is read beside `PKG-INFO`: a
   `License: UNKNOWN` gives way to it, then to a licence file in the archive.
4. An installed `.egg-info` or `.dist-info` is not read for authors.
5. The wheel's licence is not compared with the project's manifest; the
   project's licence files are declared beside it (6).
6. The licence file is read after the sources above have settled the
   licence, so it replaces `UNKNOWN` only when no source states a licence.
   A licence file that states only `UNKNOWN` states nothing.

A pinned version of `===UNKNOWN` names no release: it neither conflicts with
the lock file nor is kept alone. In a dataset reference, a placeholder is
filled by a later reference that states the field.

## When two values conflict

A conflict needs two sources that Pitloom compares. For project, dependency,
dataset and lock file metadata, these are:

- `setup.py` against `setup.cfg`: name, version, licence, description,
  `author`, `author_email` and the `Homepage` and `Source` URLs;
- declared metadata against an installed `.egg-info` or `.dist-info`: version
  and licence;
- several installed `.egg-info` or `.dist-info` folders of the project in its
  directory: version, against the one that stands;
- a licence field against a `License ::` classifier of one source;
- the project's stated licence against the licence Pitloom detects in its
  files;
- a dependency's licence, stated as free text, against its installed licence
  files;
- a dependency's declared requirement against the lock file;
- two references to one dataset;
- two entries of one lock file for one package.

AI models have their own comparisons, such as
[`model-field-conflict/card-base-models`](message-codes-model-fields.md#model-field-conflictcard-base-models)
and
[`base-model-conflict`](message-codes-provenance-match.md#base-model-conflict);
see [AI model formats, base models](ai-model-formats-base-models.md).

Where sources are only tried in turn, a later real value or none still
replaces a placeholder, for example a PyPI licence after an installed
`UNKNOWN`.

| Pair | Conflict? | What Pitloom keeps and says |
| --- | --- | --- |
| absent, absent | no | nothing is stated |
| absent, placeholder | no | an absent source is never a candidate: the placeholder stands, see [What the SBOM holds](#what-the-sbom-holds) |
| absent, none | no | the none |
| absent, real | no | the real value |
| placeholder, placeholder | no | one of them, in source order |
| placeholder, none | no | the none |
| placeholder, real | no | the real value; for a pin or a detected licence, with one `INFO:`, below |
| none, none | no | the none |
| none, real | yes, for a licence | the stated side, see below |
| real, real | only when they differ | see below |

### When a placeholder gives way

A placeholder never conflicts, and in most places nothing is said when it
gives way. Two cases say one `INFO:`:

- **A dependency pin.** `six===UNKNOWN` against a lock at `1.16.0` takes
  `1.16.0`, with one `INFO:`
  ([`dependency-pin-conflict/placeholder`](message-codes-dependencies.md#dependency-pin-conflictplaceholder)).
  A locked `===UNKNOWN` is dropped with the same code. With no lock and no
  other pin, the lone placeholder is held, silently.
  [Dependency sources](dependency-sources.md) gives the other cases.
- **A licence detected from the project's files.** A declared `NOASSERTION`
  or `UNKNOWN` beside a licence file stating `Apache-2.0` gives
  `hasDeclaredLicense` and `hasConcludedLicense` to `Apache-2.0`, with one `INFO:`
  ([`metadata-no-effect/placeholder`](message-codes-metadata-no-effect.md#metadata-no-effectplaceholder)),
  as a dependency's placeholder gives way to its own licence files. A
  declared `NONE` stays, in conflict with the file's licence. A licence file
  that states only `NOASSERTION` or `UNKNOWN` is passed over for a later
  file that states a licence, and a declared placeholder never gives way to
  it. The licence files are read only after every metadata source has been
  compared, so a file replaces `UNKNOWN` only when no source states a
  licence.

By default, a dependency's installed licence files are read only when its
stated licence is absent, a placeholder, free text that LicenseID does not
read as an SPDX id or expression, or several classifiers of which one names
no SPDX licence (`BSD License`). Where LicenseID identifies a licence there,
an absent or placeholder licence gives way to it, and free text that names a
different licence is a conflict. A stated SPDX id is compared with the files
only with
[`read-dependency-license-files`](licence-decision-rules.md#what-pitloom-concludes-for-a-dependency)
on.

### A pin for another environment

An exact pin whose environment marker is false in the Python interpreter
Pitloom runs in (`six==1.10; python_version < "3"`) does not apply here, so
the lock's version is used, with one `INFO:`
(`dependency-pin-conflict/marker`) and no conflict. When another pin of the
package certainly applies here and differs from the lock, that pin stands, and
this requirement joins its package. A range of the package still takes the
lock's version, a package of its own. With no locked version the pin is kept
as declared, and so is one whose marker cannot be decided (it names an extra);
an extra's pin takes no other requirement with it.

A range whose marker is false here (`six<2; python_version < "3"`) is not
compared with the lock's version, nor with the installed one: no line, no
conflict.

The SBOM of such a project can therefore differ between two Python
versions or platforms.

### How real values are compared

| Field | "Differ" means |
| --- | --- |
| project name | not the same PEP 503 name (`Demo_x` and `demo-x` agree) |
| project version | not the same PEP 440 release (`1.0` and `1.0.0` agree) |
| licence | not the same licence once both are read (`mit`, `MIT` and `MIT License` agree) |
| description | not the same words in the same order; white space is ignored |
| `author`, `author_email` | not the same set of names and addresses (letter case counts), unless the two files' options together name what `setup.cfg` names alone |
| project URL | not the same text once stripped, under one label |
| exact dependency pin | the locked version is not allowed by the pin |
| dependency range | the locked version does not satisfy it; with no pin and no one locked version, the installed one |
| lock file entries | not the same PEP 440 release |
| dataset download URL | not the same text ignoring letter case; two spellings of one Hub dataset page agree |
| dataset licence | not the same licence once both are read (`mit` and `MIT` agree) |
| other dataset field | the two texts are not identical (`Alice` and `alice` differ) |

Between `setup.py` and `setup.cfg`, a `file:` description of `setup.cfg` is
not compared, as Pitloom does not read the file. Only the `Homepage` and
`Source` URLs, which the package holds, are compared, under the same label
spelling; the record's field is `project_url.Homepage` or
`project_url.Source`. A record holds each option's text, which can name no
author the SBOM holds (an invalid address). `embed-wheel --project-dir` takes only the authors
from the project, so only the `authors` record reaches its SBOM, though the
warnings for the project's other fields are printed too.

### What is kept and said

| Comparison | Kept | Said |
| --- | --- | --- |
| `setup.py`, `setup.cfg` | `setup.py`'s; for a licence, a `license` field beats a classifier; for a URL label, the one the merged table holds | a [conflict annotation](metadata-provenance-project.md#conflicts) and one `WARNING:` (`metadata-conflict`) |
| declared, installed | the declared value | the same |
| a family of licences (`BSD License`), a licence of it, from two sources of a project or a dataset | the licence of the family | one `INFO:` (`license-ambiguous/family`) |
| project's stated licence, different licence in its files | both, each `hasDeclaredLicense`; none concluded | a conflict annotation and one `WARNING:` (`license-conflict/license-file`); with only the family stated, the files' is `hasConcludedLicense`, with no conflict |
| licence files of a project or a dependency that differ, its metadata with neither | both, each `hasDeclaredLicense`; none concluded | a conflict annotation and one `WARNING:` (`license-conflict/license-file`) that names the first two; none for the `COPYING.LESSER` and `COPYING` of the LGPL, nor when each file states a licence of a list of classifiers |
| `PKG-INFO`, `pyproject.toml` of an sdist (licence) | `PKG-INFO`'s | a conflict annotation and one `WARNING:` (`metadata-conflict`) |
| the `license` field and a `License ::` classifier of one source | the field's | the same, when each names a licence that the other does not; a field of free text that names only some of several classifiers' licences: each is declared, one `WARNING:` (`license-ambiguous`) |
| an SPDX license expression (`project.license`, `License-Expression`) and `License ::` classifiers of one source | the expression; it can still be concluded | when they differ, a conflict annotation that lists each classifier left out, and one `WARNING:` (`license-conflict`); in a `pyproject.toml` on disk the `WARNING:` also when they agree |
| two headers of a dependency that name different licences | the first, `hasDeclaredLicense`; none concluded | a conflict annotation and one `WARNING:` (`metadata-conflict`) |
| a dependency's family of licences, a licence outside it in its files | both, each `hasDeclaredLicense`; none concluded | a conflict annotation and one `WARNING:` (`license-conflict/license-file`) |
| a model file's licence, its card's (`--enrich`, `loom enrich`) | [both](metadata-provenance-licences.md#a-model-file-and-its-card), each `hasDeclaredLicense`; none concluded | a conflict annotation and one `WARNING:` (`license-conflict/license-file`) |
| exact pin, lock | the declared pin | a conflict annotation and one `WARNING:` (`dependency-pin-conflict`) |
| range, lock | the locked version | the same |
| exact pin whose marker is false here, lock | the locked version | one `INFO:` (`dependency-pin-conflict/marker`) |
| dataset references | the first | one `WARNING:` (`dataset-conflict`) and a [conflict record](metadata-provenance-project.md#conflicts) |
| lock file entries | neither: the package is left out of the transitive list | one `WARNING:` (`lock-entry-conflict`) |
| lock file entries, another version installed, no pin | none | a conflict annotation and one `WARNING:` (`dependency-pin-conflict/not-locked`) |

A `NONE` against a real licence is a conflict where licences are compared.
By default a dependency's stated `NONE` is final: its licence files are not
read for a second opinion. With `read-dependency-license-files` on they are
read, and a licence they state conflicts with it.

For example, `setup.py` states `license='NONE'` and `setup.cfg` states
`license = MIT` (standard error only):

```text
$ loom project /path/to/demo --offline -o out.spdx3.json
WARNING: DIR=/path/to/demo: license: setup.py and setup.cfg disagree; kept setup.py's 'NONE', dropped setup.cfg's 'MIT' [metadata-conflict]
```
