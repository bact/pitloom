---
Created: 2026-07-08
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance

> **Note:** This is reference documentation for auditing or debugging a
> generated SBOM -- not needed to just generate one. The schema described
> below is still in beta and can change without notice between releases.

Pitloom tracks the source of each metadata field in the SBOM, so questions
like "why does the SBOM say the concluded licence is MIT?" or "where did
the version number come from?" have a traceable answer.

Provenance is recorded as SPDX 3 Core `Annotation` elements -- structured,
machine-readable JSON keyed by field name -- with the original human-readable
`comment` form kept alongside for back-compat. The `format`, `detail`,
`preserve-source-metadata` and `max-source-metadata-bytes` keys of
`[tool.pitloom.provenance]` control it; their values, defaults and flags are
in [Configuration](configuration-subtables.md#toolpitloomprovenance).

By default (`detail = "minimal"`), a field only gets a provenance
Annotation when it adds something the native SPDX value can't already
convey -- e.g. the value was inferred or detected rather than read
verbatim. A value with a real native SPDX home (the licence itself, the
package version, a dependency edge) is never restated in the Annotation;
only *how it was determined* is. Set `detail = "full"` for an exhaustive
per-field source map instead. A field of the main package built from
more than one file has one claim per file ([Project
metadata](metadata-provenance-project.md)).

The provenance reference is split by topic:

- [Preserved artefact metadata](metadata-provenance-artifact-metadata.md)
  -- an artefact's own metadata kept in one annotation, and its size
  bound.
- [Licences and copyright](metadata-provenance-licences.md) -- how a
  licence source is chosen, how a licence value is recorded, and how the
  copyright text is found; the rules that decide a licence from a licence
  file are in [Licence decision rules](licence-decision-rules.md).
- [Authors](metadata-provenance-authors.md) -- how authors and a
  dependency's originators are read.
- [Project metadata](metadata-provenance-project.md) -- the claims of the
  main package's name, version, description, authors and URLs, the fields
  that get none, and the stand-in marks.
- [What an enrichment run added](metadata-provenance-model-claims.md#what-an-enrichment-run-added)
  -- the `enrichment/2` record.
- [Source outcomes](metadata-provenance-source-outcomes.md) -- why a model
  file was not read, as its provenance records it.
- [What changed since 0.25.2](metadata-provenance-changes.md) -- the old
  key or form of each provenance statement and the new one.

## Provenance examples

An `Annotation` on a package whose licence was detected (not
author-declared):

```json
{
  "type": "Annotation",
  "annotationType": "other",
  "contentType": "application/json",
  "subject": "https://spdx.org/spdxdocs/mypackage-.../#Package-1",
  "statement": "{\"kind\":\"fields\",\"legacy\":{\"license\":{\"method\":\"licenseid_detection\",\"source\":\"LICENSE\",\"tool\":\"licenseid==0.10.5\"}},\"schema\":\"https://bact.github.io/pitloom/provenance/fields/2\"}"
}
```

The `schema` address identifies the statement's schema, its kind and
version. Statements written by earlier versions of Pitloom (`fields/1`)
carry another address and are not read as Pitloom's by this version; only the
[credential check](url-credentials.md#fields-read) reads them.

The Annotation's id says the kind too, with a count of its own for each:
`<document>#Annotation-fields-1`. A record a merge writes or moves can end in
16 hex digits instead. Find a record by its `schema` or `kind`, not its id.

A `fields/2` statement has up to three maps and a list. `field` holds
the claim records of a [content fact](#content-facts-the-claim-form) (a
parameter count, an array length, an archive's member count, a hash or
size of a dataset), of [a file's header and content
type](metadata-provenance-project.md#files), of the main package's
[project metadata](metadata-provenance-project.md) (name, version,
description, authors, URLs), of the dependencies, of the Hub and PyPI URL
routes' entries and of
[a dataset](python-api-tracking.md#where-a-datasets-values-come-from) but its
licence; a field two files state has a list of two records. `legacy` holds
the entries that have no claim record yet (a licence, a copyright text) in
the form above.
`stand_in` marks a value Pitloom made up where the format wants one
([stand-ins](metadata-provenance-project.md#stand-ins)). A source that
gave nothing adds a list, `source_outcome`
([source outcomes](metadata-provenance-source-outcomes.md)). A map or list
with nothing in it is left out. An element can carry more than one `fields`
statement, and its comment more than one `Metadata provenance/2:` line (a
dependency whose authors and version both come from the installed
environment has two, as in 0.25.2): read them all. A content fact reads,
for example:

```json
{
  "field": {
    "parameter_count": {
      "asserter": "sbom-tool",
      "basis": "declared",
      "kind": "artifact-content",
      "location": "tensor_infos",
      "method": "derived",
      "source": "stories260K.gguf",
      "technique": "tensor-element-sum"
    }
  },
  "kind": "fields",
  "schema": "https://bact.github.io/pitloom/provenance/fields/2"
}
```

The legacy `comment` form of the same information (present when `format`
includes `"comment"`, the default `"both"` does):

```json
{
  "type": "software_Package",
  "name": "mypackage",
  "software_packageVersion": "1.2.3",
  "comment": "Metadata provenance: license: Source: pyproject.toml | Field: project.license"
}
```

Both one-line forms, this one and the claim string below, write a value
the same way: a backslash as `\\` first, then a `|` as `\u007c`, a
line break as `\u000a` or `\u000d`, and white space at either end
of a value as its `\uXXXX`. So no value adds a segment, the text is
one line, and two names never read alike: the files `src/a|b.py` and
`src/a/b.py` are written `Source: src/a\u007cb.py` and
`Source: src/a/b.py`. The JSON form (the `legacy` map, a claim record,
a conflict candidate) holds each value as named (`src/a|b.py`); the
notes of an entry are a list there, each note exact
(`"note": ["a |", "b"]`). A
control character stays escaped in both forms
([reading back](metadata-reading-back.md)).

A claim is written in the comment on a second line,
`Metadata provenance/2: `, as `field: <claim string>` entries joined by `; `
(the counts of the real line of the GGUF fixture `stories260K.gguf`, in
the reader's order; the line holds its other claims too):

```text
Metadata provenance/2: property.tokenizer.ggml.scores.length: Source: stories260K.gguf | Kind: artifact-content | Location: tokenizer.ggml.scores | Asserter: originator | Technique: stated-count | Basis: declared; property.tokenizer.ggml.token_type.length: Source: stories260K.gguf | Kind: artifact-content | Location: tokenizer.ggml.token_type | Asserter: originator | Technique: stated-count | Basis: declared; property.tokenizer.ggml.tokens.length: Source: stories260K.gguf | Kind: artifact-content | Location: tokenizer.ggml.tokens | Asserter: sbom-tool | Method: derived | Technique: element-count | Basis: measured; parameter_count: Source: stories260K.gguf | Kind: artifact-content | Location: tensor_infos | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: declared
```

That line holds only the claims `detail = "minimal"` keeps, at every
`detail`; the comment form alone therefore holds less than the Annotation
(which keeps every entry at `detail = "full"`). Read the Annotation for the
whole record.

The provenance information shows:

- **Licence**: Detected from a `LICENSE` file, not author-declared

This transparency is crucial for:

- **Auditability**: Understanding where SBOM data comes from
- **Trust**: Verifying the accuracy of metadata, and distinguishing
  extracted facts from inferred/detected ones
- **Machine consumption**: Automated tools can parse provenance
- **Human review**: Manual inspection of data sources

## What the `method` values mean

The `method` field in a provenance entry says *how* Pitloom arrived at a
value, not just where it read it from:

| `method` | Meaning |
| --- | --- |
| `dynamic_extraction` | Written by an earlier release for a version read from a project's version file (`__about__.py`, `tool.hatch.version.path`); now `Technique: module-attribute` ([project metadata](metadata-provenance-project.md#techniques)). |
| `file_directive` | Written by an earlier release for a value read from the file a `file:` directive names; now `Technique: file-directive` ([project metadata](metadata-provenance-project.md#techniques)). |
| `attr_directive` | Written by an earlier release for a version read from a module attribute an `attr:` directive names; now `Technique: module-attribute` ([project metadata](metadata-provenance-project.md#techniques)). |
| `synthetic` | Written by an earlier release for the root package of `loom env`; now a stand-in mark, `stand-in-root` ([project metadata](metadata-provenance-project.md#stand-ins)). |
| `pdm_dynamic_version` | Written by an earlier release for a PDM dynamic `version` (`pdm_dynamic_version(file)`, `(scm)`); now `Technique: module-attribute` or `vcs-tag` ([project metadata](metadata-provenance-project.md#techniques)). |
| `flit_dynamic_metadata` | Written by an earlier release for a Flit dynamic `version` or `description`; now `Technique: module-attribute` or `module-docstring` ([project metadata](metadata-provenance-project.md#techniques)). |
| `licenseid_detection` | Licence text matched against a known SPDX licence using the [LicenseID](https://pypi.org/project/licenseid/) library -- detected, not author-declared. |
| `licenseid_resolution` | A declared licence value read as one SPDX id by LicenseID (`Apache2` as `Apache-2.0`) -- the resolver's reading of what the author wrote, not the author's own words; the value as written stays in `Normalized-From`. |
| `copyright_notice_lines` | The main package's copyright text: the copyright notice lines of the named licence files, as written (see [How the copyright text is found](metadata-provenance-licences.md#how-the-copyright-text-is-found)). |
| `inspect_caller` | The licence a script gave a `loom` dataset (`license_declared=`), with the script and function that called the SDK, found by Python stack inspection. The SDK's other entries are [claims](python-api-tracking.md#provenance-of-a-run). |
| `resolved_lockfile` | Written by an earlier release for a dependency list or version from a lock file; now `Kind: lock-file` ([dependencies](metadata-provenance-dependencies.md#fields)). |
| `pinned_requirements` | Written by an earlier release for a dependency list or version from a pinned `requirements.txt`; now `Kind: pin-file` ([dependencies](metadata-provenance-dependencies.md#fields)). |
| `yaml_frontmatter` | A licence read from a local README/model card's YAML frontmatter block during enrichment. |

A field with **no** `method` -- just a `source` -- was read verbatim from
the named file with no interpretation involved. In `detail = "minimal"`
(the default), these no-`method` entries are dropped entirely when the
source is a well-known, re-readable manifest (`pyproject.toml`,
`setup.cfg`/`setup.py`; for a claim, a source of the kind `manifest`,
`build-backend`, or a Hugging Face Hub `card` or `repository` file) --
they add no signal beyond what's already implied by the native field. Set
`detail = "full"` to see every field's source regardless. How the main
package's version is computed by a build backend is a technique of its
claim ([project metadata](metadata-provenance-project.md#techniques)). A dataset's
element also keeps, at `minimal`, what a local Croissant file or card states
([the `loom` SDK](python-api-tracking.md#where-a-datasets-values-come-from)).

## Content facts: the claim form

A content fact is a number, hash or other value Pitloom reads from the content
of a file, or states for it: a model's parameter count, a GGUF array's
length, a ZIP model archive's member count, the Hub's parameter count, the
hash and size of a `loom` dataset, the hash of a file Git LFS stands in for.
Every entry of the Hugging Face Hub route but its licence entries and the
one `extra_data` entry for the whole table, and the [download record](metadata-provenance-run-record.md#the-download-record-a-file-read-from-a-pypi-url) of a file
read from a PyPI URL, take the same form. Each one has a claim record
under `field` in a [`fields/2` statement](#provenance-examples) and a claim
string in the `Metadata provenance/2` line of the comment. An AI model
reader writes every value it records in this form, not only its content
facts ([what a model reader records](metadata-provenance-model-claims.md)).
Both say the same things, in this order of segments:

| Segment | Meaning |
| --- | --- |
| `Source` | The file (or service) the value is from, as named when read. |
| `Kind` | What kind of source it is: `artifact-content` (the file's own bytes), `pointer` (a Git LFS pointer file), `registry` (the Hub's API, a package index), `card` (a model or dataset card, a Croissant file), `repository` (another file of a Hub repository, such as `config.json`), `companion-file` (a config or tokenizer file [beside a local model](metadata-provenance-model-claims.md#files-beside-a-model), not part of it). |
| `Location` | Where in the source: `tensor_infos`, `tokenizer.ggml.scores`, `oid`; a JSON pointer into an API answer, a card's YAML or a JSON file (`#/author`, `#/urls/0/url`). Absent when the field says it. |
| `Container` | What holds the source: the Hub repository's page for a card or a file of it. |
| `Listed` | Only when it differs from `Source`: a file's name as its directory lists it ([paths](#paths-in-source)). |
| `Asserter` | Who brought the value in: `sbom-tool` (Pitloom), `originator` (the file's own claim), `other-party` (a service), `sbom-author` (the user, who typed it: a Hub model's id kept as its name, `Source: command line \| Kind: config \| Location: target`, or through the library the calling script, `Kind: caller`; a notebook cell's file name changes per kernel, so that label can differ between runs, as for `loom`). |
| `Method`, `Technique` | What Pitloom did to get it (`derived`, `parsed`, `matched`) and the named technique. |
| `Tool` | The tool Pitloom got it with, and its version (`fickling <version>`, `cisco-ai-provenance-kit 1.2.0`). |
| `Reference` | Only with `Method: matched`: what identifies the reference set the value was matched against, when the tool's version alone does not ([Model Provenance Kit](model-provenance-kit.md#the-reference-set)). |
| `Basis` | What the value rests on: see below. |
| `Agrees` | Another source that states the same value: the label of its claim (a match the weights confirm, pointing at the card's base model; a pin the lock agrees with, pointing at the lock). |
| `Reason` | Only with `Basis: not-measured`: why. |
| `Reason-Class` | With `Reason`: its [class](metadata-provenance-reasons.md#reason-classes). |
| `Rule` | The rule that chose the value: `latest` (the URL named no version), `running-environment` (a wheel picked for the running environment), `default-branch` (the Hub repository's default branch: its commit, or a file read there when no commit is known), `source-order` ([project metadata](metadata-provenance-project.md#conflicts)), `explicit-pin` ([a dependency's version](metadata-provenance-dependencies.md#version-conflicts)). |
| `Value` | A fact no SPDX property holds, such as the hashes a merge writes out, or those the `loom` library measured. |

`Technique` values of the content facts:

| `Technique` | Meaning |
| --- | --- |
| `tensor-element-sum` | An AI model's parameter count: the sum of the element counts of its tensors (GGUF `tensor_infos`, Safetensors tensor shapes, ONNX `graph.initializer` and `graph.sparse_initializer`, PT2 `data/weights/model_weights_config.json` sizes, TensorFlow Lite tensor shapes over `subgraphs.tensors, buffers`, each buffer once, Core ML ML Program constant tensor shapes, settings left out, each weight blob once). All stored tensors count, but for Core ML: [what that means](ai-model-formats.md#what-the-count-counts). |
| `element-count` | A count of things Pitloom met one by one (`Basis: measured`): the length (`<key>.length`) of a GGUF array of strings or of arrays, a ZIP model archive's member count (`archive_member_count`, central directory). |
| `stated-count` | A count a header states, taken as it is (`Asserter: originator`, `Basis: declared`; Pitloom counted nothing): the length of a GGUF array of numbers or booleans, or of an array not read to its end; a CRFsuite model's parameter count (`FEAT` feature count, one weight each). |
| `content-hash` | A hash of the content. A hash Pitloom measured has no entry of its own where [the run record](metadata-provenance-run-record.md#the-run-record) says so; an entry says it was not measured or came from elsewhere, or names in its `Value` the hashes that were (a `loom` run, whose `Tool` is `pitloom.loom`, or a merge). |
| `merkle-root` | A project's or a wheel's own hash: the SHA-256 Merkle root over its files' hashes, each measured by Pitloom ([Package hash](wheel-sbom.md#package-hash)); it has no `Source`. Also a `loom` dataset directory's, whose `Source` is the directory. |
| `byte-count` | A size counted from the bytes read. |
| `file-stat` | A size taken from the file system without reading the content. |
| `caller-frame` | The script and function that made a [`loom` call](python-api-tracking.md#provenance-of-a-run), found on the Python call stack. |
| `url-path`, `tag-prefix`, `first-paragraph` | (`Method: parsed`) An id read from a URL's path; a Hub tag after its prefix (`doi:`, `dataset:`); a card's first prose paragraph. |
| `pointer-oid` | A file's SHA-256 is the `oid` its Git LFS pointer states: the file is a pointer in the checkout and its content was not read (see [Git URLs](git-urls-behaviour.md)). |

The Hub's parameter count (`safetensors.total`, or `gguf.total` when there is
no `safetensors` field) has no technique: the Hub computed it, and the claim
reads `Source: Hugging Face Hub API | Kind: registry | Location:` then
`#/safetensors/total` (or `#/gguf/total`) and `| Asserter: other-party |
Basis: detected`.

| `Basis` | Meaning |
| --- | --- |
| `measured` | Pitloom read or counted the thing itself: content (`byte-count`, `content-hash`, entries counted) or the file system (`file-stat`). |
| `declared` | Stated by the source and not checked (a file's own metadata, an archive header, a Git LFS pointer, a Hub card, a registry's record), or [derived by Pitloom from one](metadata-provenance-model-claims.md#measured-or-declared). |
| `detected` | Found by another party's service (the Hub's parameter count, a tag the Hub adds). |
| `lower-bound` | A read stopped at its limit: "at least N". |
| `not-measured` | Not read, and nothing declared; always with a `Reason`. |

`Reason` is a short code, never free text: the
[table of reasons](metadata-provenance-reasons.md) lists each one this
version can write, with the run-record setting that caused it.

For a dataset in `loom` (a file or a directory; the
[Python API](python-api-tracking.md)), a fact is written as follows. The
fragment of a run has no run record, so each hash it measured has an entry:

- A file over `max-dataset-hash-bytes` has no hash, and its `verified_using`
  entry reads `Source: data.csv | Kind: artifact-content | Asserter:
  sbom-tool | Method: derived | Technique: content-hash | Basis:
  not-measured | Reason: over-dataset-hash-size | Reason-Class: limit`. Its size is recorded from
  `stat()`, and `byte_size` reads `... | Technique: file-stat | Basis:
  measured`.
- A dataset file hashed in full: its `verified_using` entry reads `Source:
  data.csv | Kind: artifact-content | Asserter: sbom-tool | Method: derived |
  Technique: content-hash | Tool: pitloom.loom | Basis: measured | Value:
  sha256:<hex>, sha512:<hex>` (a hash another tool adds in a merge is not
  among them), and so do those of its `software_File`, the run's script and a
  model's `path=`. Its size is counted from the bytes read, with `Technique:
  byte-count`.
- A directory hashed in full: the same with `Technique: merkle-root`, and
  no size. With a Git LFS pointer among its files the root rests on a hash
  Pitloom did not check: `Basis: declared`.
- A directory over the cap has no hash and no size, and the
  `verified_using` entry of a file over the cap (`Technique: content-hash`).
- An over-cap file under 1,024 bytes (it might be a Git LFS pointer, and
  Pitloom never reads past the cap to tell) gets no size, and `byte_size`
  reads `Technique: file-stat | Basis: not-measured | Reason:
  over-dataset-hash-size | Reason-Class: limit`. A size above 2^53-1 gets none either, with
  `Reason: over-size-number-limit`.
- A Git LFS pointer gets no size (its own is not the content's), and its hash
  reads `Source: data.bin | Kind: pointer | Location: oid | Asserter:
  originator | Technique: pointer-oid | Basis: declared`. That entry is on
  the dataset, not on its `software_File`.
- A file the system refuses to read has no hash, and its `verified_using`
  entry reads `... | Technique: content-hash | Basis: not-measured | Reason:
  file-unreadable | Reason-Class: fault`; its size is from `stat()`, or, under 1,024 bytes,
  `byte_size` reads the same `not-measured` entry. A path whose `stat()` is
  refused gets the `verified_using` entry only.
- A directory holding a file it cannot read, or a subdirectory it cannot
  list: the `verified_using` entry with `file-unreadable` or
  `dir-unlistable`, and no size.
- A file or directory gone while it was read is absent: no entry.

A `byte_size` above 2^53-1 that a library caller states is not written; its
entry names the caller (or the source a typed claim gives) and reads `Basis:
not-measured | Reason: over-size-number-limit`, with the caller's own provenance text as `Note`.

`detail = "minimal"` (the default) filters both forms of an entry. It leaves
out an entry only when it is a plain statement of a transparent source (a
manifest such as `pyproject.toml`, a Hub card or file): in a claim string, an `originator` claim,
`declared`, with no method, technique, change or superseded value, not read
from the `classifiers`; in an old-form string, one with no `Method`,
`Evidence`, `Normalized-From`, `Narrowed-From`, `Deprecated-License-Id` or
`classifiers` location. Anything else is kept, so a claim from a manifest that says how its
value was got or changed stays, and so does a string that cannot be read
whole. An entry holding a claim that a kept claim names in `Agrees` is kept
too, so `Agrees` names a claim in the statement (the card's
`base_model` claim beside a weight match that agrees with it), but for a
dependency's version: the lock it names is the main package's
`locked_dependency` claim. A claim is
named when its source label and each facet the `Agrees` entry records (kind,
asserter, basis) are its own. A `base_model` or `version` entry whose own
claim has `Agrees` is kept too. `detail = "full"` keeps every entry.

## Paths in `Source`

A `Source` (or `Container`) that names a file read from disk never says
where that file is on the machine that ran Pitloom:

- A file inside the project is named by its path from the project
  directory, with `/` between the parts on every operating system.
- A file outside the project is named by its file name alone.
- It is never an absolute path and never a path as one operating system
  writes it: no drive letter (`C:\`), no network share (`\\server\share`),
  no home or temporary directory, no `..`.

With the project directory `D:\work\myproj`:

| File read | `Source` |
| --- | --- |
| `D:\work\myproj\src\pk\a.py` | `src/pk/a.py` |
| `D:\work\myproj\data\ds.json` | `data/ds.json` |
| `C:\Users\me\Downloads\ds.json` | `ds.json` |
| `\\server\share\models\m.gguf` | `m.gguf` |

A model file given alone (`loom model m.gguf`, or `generate()` in the
library) is named by its file name. A file given to a `loom` run, and a
dataset directory or a Croissant file given to the library's dataset
readers, has no project directory: the current
directory stands for it, so a file below the current directory is named by
its path from there, and any other by its name (a dataset directory by its
name, its card as `<name>/README.md`). A label the caller gives
(`read_croissant(..., label=...)`) is written as given.

The path is judged as a path, never as text. A file the project scan
finds is spelt as its directory lists it; a path a manifest states (a
licence file, a version file) as the manifest spells it. A Croissant file
or a dataset directory the library is given is found below the current
directory by what the file is, not by how its path was typed (a symbolic
link, another letter case, macOS `/tmp` for `/private/tmp`), and each
part is spelt as its directory lists it. On Linux and macOS a backslash
can be part of a file name (`c\d.py`); it stays, and is not read as a
separator. A `Source` is in Unicode normalisation form C (NFC), as an ID
registry key is, when it names a model file read from disk, the project
file a version was read from, or what a dataset reader of the library
(`read_croissant`, `read_dataset_card`) was given; other entries of a
project file and the labels of a `loom` run are not yet: they are written
as listed or typed. In NFC a name one file system stores decomposed (`e`
and a combining accent) and another composed is one `Source`; two files
of one Linux directory whose names differ only in that form share a
`Source`. A claim keeps the name as the directory lists it beside it, as
`Listed`, only when the two differ:
`"source": "caf\u00e9.py", "listed": "cafe\u0301.py"` (the dataset
readers write none). On a volume that stores names decomposed, as older
macOS volumes do, the listed form is the volume's and may not be what
the author typed.

The escaping of a one-line form ([provenance examples](#provenance-examples))
applies after the path is made: the file `data/c\d.json` is
`Source: data/c\\d.json` on a comment line and `data/c\d.json` in the
JSON.

A file inside a wheel or an sdist is named as Pitloom's archive reader
lists the member, not by this rule: with `/` between the parts, a member
with an absolute name, a drive or a `..` left out with a `WARNING:`.

The cost: two files outside the project with one name (`a/config.json`,
`b/config.json`) have the same `Source`. The file's own element and its
hash, where the SBOM has them, tell the two apart; the `Source` does not.

## A model file not read, or not in full: its source outcome

A model file in a wheel over `max-model-extract-bytes`, a model file whose
reader is not run (`model_reader` `safe-only`), a model file over a
built-in limit of its reader, and one whose read failed record why in the
model's provenance: a string in the list `source_outcome` of its `fields/2`
statement, and a `Source outcome/1:` line of its comment; so does a
failed Hub request. See [Source outcomes](metadata-provenance-source-outcomes.md).

## How a dependency-version source is chosen

A project can state a dependency's version twice: in its declared list, and
in its lock file (see [Dependency sources and
precedence](dependency-sources.md)). The two disagree when

- an exact pin (`requests==2.31.0`) is not the version the lock has, or
- the version the lock has does not meet a declared range (`requests>=2.0`).

The precedence does not change: a declared exact pin wins, unless its
environment marker is false for the Python that runs Pitloom; otherwise the
lock file's version wins
([how versions are compared](dependency-sources.md#version-comparison-pep-440-not-semver)).
The dependency's package then has a `conflict` Annotation (`conflict/2`)
listing the version kept and each version or range passed over: [how to read
it](metadata-provenance-dependencies.md#version-conflicts).

The declared strings of a dependency get no entry (no element holds them).
Every route spells a dependency alike: the package name is the PEP 503 name its `pkg:pypi` PURL uses
(`Foo_Bar` is `foo-bar`), and each declared string is spelt as `packaging`
writes it, whether the source kept the spelling (a setuptools wheel) or
not. `loom env` names each installed distribution the same way (`PyYAML` is
`pyyaml`), whatever its `.dist-info` spells. The SBOM's own root package
keeps the name the project declares (`Foo_Bar`), on every route; only its
PURL is PEP 503.

## Conflict candidate roles

Each candidate of a `conflict/1` Annotation (for `conflict/2`, see
[Project metadata](metadata-provenance-project.md#conflicts) and
[Dependencies](metadata-provenance-dependencies.md#version-conflicts)) has a `role`: whose
determination it is, from the asserter of the candidate's own claim.

| Asserter of the claim | `role` |
| --- | --- |
| `originator` | `declared` |
| `sbom-tool` (Pitloom), on any basis | `detected` |
| `other-party` (a registry, a hub) | `externalReported` |
| `sbom-author` | `sbomAuthorSupplied` |
| `ai-agent` | `inferred` |

The asserter alone decides the role; the claim's basis and method do
not. A claim with no asserter is `declared`, and an `originator` claim is
`declared` even where its field's provenance basis reads `detected` (a
value read as stated).

A candidate whose source is no single claim (an entry string not in the
claim form, or one that keeps several claims) takes the role of the slot
its value sits in: a licence's declared slot gives `declared`, its
concluded slot `detected`; a candidate of
any other field is `declared`. A licence whose provenance keeps one claim
takes that claim's role, whatever its slot: a library caller's
`license_concluded` (asserter `sbom-author`) is `sbomAuthorSupplied`.

## See also

- [Metadata provenance: the run record](metadata-provenance-run-record.md)
  -- the run record and the download record of a file read from a PyPI URL.

`[tool.pitloom.provenance]` is read the same way regardless of entry
point -- see [Command line flags](cli-flags.md#configuration), [Hatchling build
hook](hatchling-build-hook.md), and [Python API](python-api.md) for where
to set it.

- [Dependency sources and precedence](dependency-sources.md) -- how
  resolved lock files feed into Source SBOM dependencies and provenance.
- [Reading values back](metadata-reading-back.md) -- the layers a value
  passes through (caps, scalar text, display escape, RFC 8785) and the
  order to undo them.
