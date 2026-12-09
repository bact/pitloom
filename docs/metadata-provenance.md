---
Created: 2026-07-08
Last-Modified: 2026-12-09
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
per-field source map instead. A field built from more than one file names
them all, comma-separated, with each `Field` in the same order (`Source:
setup.py, setup.cfg | Field: setup(url=...), metadata.url/project_urls`);
when every one is a manifest, `minimal` leaves it out like a single
manifest read.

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
- [Source outcomes](metadata-provenance-source-outcomes.md) -- why a model
  file was not read, as its provenance records it.

## Provenance examples

An `Annotation` on a package whose licence was detected (not
author-declared):

```json
{
  "type": "Annotation",
  "annotationType": "other",
  "contentType": "application/json",
  "subject": "https://spdx.org/spdxdocs/mypackage-.../#Package-1",
  "statement": "{\"kind\":\"fields\",\"legacy\":{\"license\":{\"method\":\"licenseid_detection\",\"source\":\"LICENSE\",\"tool\":\"licenseid==0.10.1\"}},\"schema\":\"https://bact.github.io/pitloom/provenance/fields/2\"}"
}
```

The `schema` address identifies the statement's schema, its kind and
version. Statements written by earlier versions of Pitloom (`fields/1`)
carry another address and are not read as Pitloom's by this version.

A `fields/2` statement has two maps. `field` holds the claim record of a
[content fact](#content-facts-the-claim-form) (a parameter count, an array
length, an archive's member count, a hash or size of a dataset, a digest
read from a PyPI URL); `legacy` holds every other entry (name, licence,
version and so on) in the form above. A model file Pitloom did not read
adds a list, `source_outcome` ([source outcomes](metadata-provenance-source-outcomes.md)).
A map or list with nothing in it is left out. A content fact reads, for
example:

```json
{
  "field": {
    "parameter_count": {
      "asserter": "sbom-tool",
      "basis": "measured",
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
  "comment": "Metadata provenance: version: Source: src/mypackage/__about__.py | Method: dynamic_extraction"
}
```

A content fact is written in the comment on a second line,
`Metadata provenance/2: `, as `field: <claim string>` entries joined by `; `
(the real line of the GGUF fixture `stories260K.gguf`, in the order the
reader records them):

```text
Metadata provenance/2: properties.tokenizer.ggml.scores.length: Source: stories260K.gguf | Kind: artifact-content | Location: tokenizer.ggml.scores | Asserter: sbom-tool | Method: derived | Technique: element-count | Basis: measured; properties.tokenizer.ggml.token_type.length: Source: stories260K.gguf | Kind: artifact-content | Location: tokenizer.ggml.token_type | Asserter: sbom-tool | Method: derived | Technique: element-count | Basis: measured; properties.tokenizer.ggml.tokens.length: Source: stories260K.gguf | Kind: artifact-content | Location: tokenizer.ggml.tokens | Asserter: sbom-tool | Method: derived | Technique: element-count | Basis: measured; parameter_count: Source: stories260K.gguf | Kind: artifact-content | Location: tensor_infos | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: measured
```

That line holds only the claims `detail = "minimal"` keeps, at every
`detail`; the comment form alone therefore holds less than the Annotation
(which keeps every entry at `detail = "full"`). Read the Annotation for the
whole record.

The provenance information shows:

- **Version**: Dynamically extracted from `src/mypackage/__about__.py`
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
| `dynamic_extraction` | Read from a Python file at build time (e.g. a `__version__` or `__about__.py` variable), not from `pyproject.toml` directly. |
| `licenseid_detection` | Licence text matched against a known SPDX licence using the [LicenseID](https://pypi.org/project/licenseid/) library -- detected, not author-declared. |
| `licenseid_resolution` | A declared licence value read as one SPDX id by LicenseID (`Apache2` as `Apache-2.0`) -- the resolver's reading of what the author wrote, not the author's own words; the value as written stays in `Normalized-From`. |
| `copyright_notice_lines` | The main package's copyright text: the copyright notice lines of the named licence files, as written (see [How the copyright text is found](metadata-provenance-licences.md#how-the-copyright-text-is-found)). |
| `parsed_author_list` | A dependency's originators, when its author fields name more than one (several address-field entries, several mailboxes in a name field, or a name beside them). |
| `file_directive` | A `pyproject.toml` dynamic field pointed at a file (`{file = "..."}`); the value was read from that file. |
| `attr_directive` | A dynamic field pointed at a Python attribute (`pyproject.toml` `{attr = "..."}`, `setup.cfg` `attr:`); the string assigned to it was read from the module's source, which is never imported. |
| `inspect_caller` | Recorded automatically by the `pitloom.loom` tracking SDK via Python stack inspection -- identifies which script/function called the SDK. |
| `synthetic` | The element is Pitloom's own synthesised placeholder root package for an installed environment (`loom env`), not extracted from any source file. |
| `magika_content_detection` | Per-file content type resolved by the [`magika`](https://pypi.org/project/magika/) content-detection library. |
| `extension_guess` | Per-file content type resolved by a filename-extension fallback (no `magika`, or no confident result). |
| `file_name_stem` | An AI model's name is its file name without the last extension: the file names no model (or only a tool's default graph name). |
| `semver_bit_packed` | An ONNX integer `model_version` decoded as bit-packed SemVer (`MAJOR.MINOR.PATCH`). |
| `crfsuite_model_type` | A CRFsuite model's type of model, `conditional random field`, derived from the header's model type (`FOMC`, a first-order Markov CRF, the only type CRFsuite writes). |
| `generated_from_labels` | A CRFsuite model's description, written by Pitloom from the model's labels (the file has no description): the label count and the first 20 labels, each cut to 64 characters. |
| `derived_from_format` | A value the file does not state but its format fixes: a fastText model's domain (from `args.model`) and output (`label_probabilities`, supervised models), and a CRFsuite model's output (`label_sequence`, one label per input item). |
| `resolved_lockfile` | A dependency version pinned by a lock file (`pylock.toml`, `uv.lock`, `poetry.lock` and similar), not by the project's own requirement specifier. |
| `pinned_requirements` | A dependency version pinned with `==` or `===` in a `requirements.txt`; weaker evidence than a real lock file, so tagged separately. |
| `pdm_dynamic_version` | A PDM dynamic `version`, resolved from `[tool.pdm.version]` with PDM's own resolver; the tag ends with the declared source in parentheses, e.g. `pdm_dynamic_version(file)`. |
| `flit_dynamic_metadata` | A Flit dynamic `version` or `description`, read from the module's `__version__` and docstring with flit-core's own AST scan. |
| `yaml_frontmatter` | Read from a local README/model card's YAML frontmatter block during enrichment. |
| `hub_dataset_id` | A GGUF or local model card training dataset's name (a Hub model card's, read from a page URL, is `Method: parsed \| Technique: url-path`): the Hub id a Hub dataset page names, or the one llama.cpp split into its model-path `repo_url`; for the latter, also its download location, that dataset's page. |
| `comma_list` | An ONNX model's originators, split on commas because the `model_author` property is a comma-separated list; set only when the text has a comma. A name that holds a comma (`Doe, Jane`) is split too. |

A field with **no** `method` -- just a `source` -- was read verbatim from
the named file with no interpretation involved (e.g. `project.name` from
`pyproject.toml`). In `detail = "minimal"` (the default), these
no-`method` entries are dropped entirely when the source is a
well-known, re-readable manifest (`pyproject.toml`, `setup.cfg`/`setup.py`,
wheel metadata, an sdist's `PKG-INFO`, a Hugging Face Hub card or file) -- they
add no signal beyond what's already implied by the native field. Set
`detail = "full"` to see every field's source regardless.

## Content facts: the claim form

A content fact is a number, hash or other value Pitloom reads from the content
of a file, or states for it: a model's parameter count, a GGUF array's
length, a ZIP model archive's member count, the Hub's parameter count, the
hash and size of a `loom` dataset, the hash of a file Git LFS stands in for.
Every entry of the Hugging Face Hub route but its licence entries, and the
[download record](#the-download-record-a-file-read-from-a-pypi-url) of a file
read from a PyPI URL, take the same form. Each one has a claim record
under `field` in a [`fields/2` statement](#provenance-examples) and a claim
string in the `Metadata provenance/2` line of the comment. Both say the same
things, in this order of segments:

| Segment | Meaning |
| --- | --- |
| `Source` | The file (or service) the value is from, as named when read. |
| `Kind` | What kind of source it is: `artifact-content` (the file's own bytes), `pointer` (a Git LFS pointer file), `registry` (the Hub's API, a package index), `card` (a Hub model or dataset card), `repository` (another file of a Hub repository, such as `config.json`). |
| `Location` | Where in the source: `tensor_infos`, `tokenizer.ggml.scores`, `oid`; a JSON pointer into an API answer, a card's YAML or a JSON file (`#/author`, `#/urls/0/url`). Absent when the field says it. |
| `Container` | What holds the source: the Hub repository's page for a card or a file of it. |
| `Asserter` | Who brought the value in: `sbom-tool` (Pitloom measured it), `originator` (the file's own claim), `other-party` (a service). |
| `Method`, `Technique` | What Pitloom did to get it (`derived`, `parsed`) and the named technique. |
| `Basis` | How sure the fact is: see below. |
| `Reason` | Only with `Basis: not-measured`: why. |
| `Rule` | The rule that chose the value: `latest` (the URL named no version), `running-environment` (a wheel picked for the running environment), `default-branch` (the Hub repository's default branch: its commit, or a file read there when no commit is known). |
| `Value` | A fact no SPDX property holds, such as the hashes a merge writes out. |

`Technique` values of the content facts:

| `Technique` | Meaning |
| --- | --- |
| `tensor-element-sum` | An AI model's parameter count: the sum of the element counts of its tensors (GGUF `tensor_infos`, Safetensors tensor shapes, ONNX `graph.initializer` and `graph.sparse_initializer`, PT2 `data/weights/model_weights_config.json` sizes). All stored tensors count: [what that means](ai-model-formats.md#what-the-count-counts). |
| `element-count` | A count of elements Pitloom reached the end of: a GGUF array's length (property `<key>.length`), a CRFsuite model's parameter count (the feature count of its `FEAT` chunk, each feature storing one weight), a ZIP model archive's member count (`archive_member_count`, from the central directory). |
| `stated-length` | A GGUF array length its header states, the array not read to its end (`Basis: declared`). |
| `content-hash` | A hash of the content. A hash Pitloom measured has no entry of its own where [the run record](#the-run-record) says so; an entry says it was not measured, or came from elsewhere. |
| `byte-count` | A size counted from the bytes read. |
| `file-stat` | A size taken from the file system without reading the content. |
| `url-path`, `tag-prefix`, `first-paragraph` | (`Method: parsed`) An id read from a URL's path; a Hub tag after its prefix (`doi:`, `dataset:`); a card's first prose paragraph. |
| `pointer-oid` | A file's SHA-256 is the `oid` its Git LFS pointer states: the file is a pointer in the checkout and its content was not read (see [Git URLs](git-urls-behaviour.md)). |

The Hub's parameter count (`safetensors.total`, or `gguf.total` when there is
no `safetensors` field) has no technique: the Hub computed it, and the claim
reads `Source: Hugging Face Hub API | Kind: registry | Location:` then
`#/safetensors/total` (or `#/gguf/total`) and `| Asserter: other-party |
Basis: detected`.

| `Basis` | Meaning |
| --- | --- |
| `measured` | Pitloom measured it: from the content (`byte-count`, `content-hash`, `element-count`, `tensor-element-sum`) or from the file system (`file-stat`). |
| `declared` | Stated by the source and not checked (a file's own metadata, an archive header, a Git LFS pointer, a Hub card, a registry's record). |
| `detected` | Found by another party's service (the Hub's parameter count, a tag the Hub adds). |
| `lower-bound` | A read stopped at its limit: "at least N". |
| `not-measured` | Not read, and nothing declared; always with a `Reason`. |

`Reason` is a short code, never free text. A reason is paired with the
[run-record](#the-run-record) setting that caused it, where there is one:

| `Reason` | Setting | Meaning |
| --- | --- | --- |
| `over-dataset-hash-size` | `dataset_hash_size` | A dataset file or directory over `max-dataset-hash-bytes`. |
| `over-size-number-limit` | `size_number_limit` | A size or count above 2^53-1, the largest integer canonical JSON writes. |
| `over-model-extract-size` | `model_extract_size` | A model file in a wheel over `max-model-extract-bytes`: a [source outcome](metadata-provenance-source-outcomes.md). |
| `reader-not-run` | `model_reader` | A model reader that did not run, `model_reader` being `safe-only`: a [source outcome](metadata-provenance-source-outcomes.md). |
| `over-hub-timeout`, `over-hub-fetch-limit` | `hub_timeout`, `hub_fetch_limit` | A Hugging Face Hub request or file past the route's fixed limits: a [source outcome](metadata-provenance-source-outcomes.md). |
| `file-unreadable`, `dir-unlistable` | -- | The system refused to read the file, or to list the directory. |
| `lfs-pointer`, `download-timeout`, `download-network-failed` | -- | The code of the `WARNING:` that said why. |

A reason over a setting's limit is `over-` and the setting's name, and the
`WARNING:` says it as a variant of `[over-cap]`: `[over-cap/dataset-hash-size]`
and `[over-cap/size-number-limit]` (a wheel's model over
`max-model-extract-bytes` is `[over-cap/model-extract-size]`).

For a dataset in `loom` (a file or a directory; the
[Python API](python-api-tracking.md)), a fact is written as follows; a hash
read in full has no entry:

- A file over `max-dataset-hash-bytes` has no hash, and its `verified_using`
  entry reads `Source: data.csv | Kind: artifact-content | Asserter:
  sbom-tool | Method: derived | Technique: content-hash | Basis:
  not-measured | Reason: over-dataset-hash-size`. Its size is recorded from
  `stat()`, and `byte_size` reads `... | Technique: file-stat | Basis:
  measured`.
- A file hashed in full has its size, counted from the bytes read, and a
  `byte_size` entry with `Technique: byte-count | Basis: measured`.
- A directory over the cap: the same `verified_using` entry, and no size.
- An over-cap file under 1,024 bytes (it might be a Git LFS pointer, and
  Pitloom never reads past the cap to tell) gets no size, and `byte_size`
  reads `Technique: file-stat | Basis: not-measured | Reason:
  over-dataset-hash-size`. A size above 2^53-1 gets none either, with
  `Reason: over-size-number-limit`.
- A Git LFS pointer gets no size (its own is not the content's), and its hash
  reads `Source: data.bin | Kind: pointer | Location: oid | Asserter:
  originator | Technique: pointer-oid | Basis: declared`.
- A file the system refuses to read has no hash, and its `verified_using`
  entry reads `... | Technique: content-hash | Basis: not-measured | Reason:
  file-unreadable`; its size is from `stat()`, or, under 1,024 bytes,
  `byte_size` reads the same `not-measured` entry. A path whose `stat()` is
  refused gets the `verified_using` entry only.
- A directory holding a file it cannot read, or a subdirectory it cannot
  list: the `verified_using` entry with `file-unreadable` or
  `dir-unlistable`, and no size.
- A file or directory gone while it was read is absent: no entry.

`detail = "minimal"` (the default) filters both forms of an entry. It leaves
out an entry only when it is a plain statement of a transparent source (a
manifest such as `pyproject.toml`, a Hub card or file): in a claim string, an `originator` claim,
`declared`, with no method, technique, change or superseded value, not read
from the `classifiers`; in an old-form string, one with no `Method`,
`Evidence`, `Normalized-From`, `Deprecated-License-Id` or `classifiers`
location. Anything else is kept, so a claim from a manifest that says how its
value was got or changed stays, and so does a string that cannot be read
whole. `detail = "full"` keeps every entry.

## A model file not read: its source outcome

A model file in a wheel over `max-model-extract-bytes`, and a model file
whose reader is not run (`model_reader` `safe-only`), record why in the
model's provenance: a string in the list `source_outcome` of its `fields/2`
statement, and a `Source outcome/1:` line of its comment; so does a
failed Hub request. See [Source outcomes](metadata-provenance-source-outcomes.md).

## The run record

Every SBOM Pitloom builds (a project, a model, an installed environment, a
`loom merge`) has one more `Annotation` whose subject is the
`SpdxDocument`, with the id `<namespace>#RunRecord-1` and its own counter, so
no other id moves. It records what was in force in the run, which a value
elsewhere in the SBOM cannot say. A [fragment](fragments.md) of the `loom`
library has no `SpdxDocument` and no run record. The statement is kind `run`,
schema `https://bact.github.io/pitloom/provenance/run/1`:

```json
{
  "default": {
    "verified_using": {
      "applies_to": ["file", "model"],
      "asserter": "sbom-tool",
      "basis": "measured",
      "method": "derived",
      "technique": "content-hash"
    }
  },
  "kind": "run",
  "schema": "https://bact.github.io/pitloom/provenance/run/1",
  "scope": {
    "namespace": "https://spdx.org/spdxdocs/llama-b53e9a01-56ba-5c33-a348-a7e135d058b5"
  },
  "setting": {
    "dataset_hash_size": "4294967296 B",
    "hub_fetch_limit": "fixed",
    "hub_timeout": "30 s",
    "model_extract_size": "536870912 B",
    "model_reader": "all",
    "size_number_limit": "fixed"
  }
}
```

- `setting` lists every setting in every run, also one that cannot act on
  the route (`model_extract_size` in a project SBOM), with what was in force.
  `dataset_hash_size` is `max-dataset-hash-bytes`; `model_extract_size` is
  `max-model-extract-bytes`; `model_reader` is `all` or `safe-only` (a wheel
  or Git route without `--trust-model-files`); `size_number_limit` is `fixed`
  (2^53-1, not a setting a user can change). `hub_fetch_limit` (`fixed`) and
  `hub_timeout` (`30 s`) are the Hugging Face Hub route's fixed limits.
- `asked`: see [the download record](#the-download-record-a-file-read-from-a-pypi-url).
- `default` says what a value has when its field has no entry of its own.
  `verified_using`: a hash with no entry was measured by Pitloom (asserter
  `sbom-tool`, method `derived`, technique `content-hash`, basis `measured`).
  `applies_to` names the element kinds the default holds for: the words of
  the ID registry's element kinds, plus those it lacks (`file`, `model`,
  `dataset`, `package`); a word is added only when a default needs it. They
  are Pitloom's own words, not a format's type names. Today's default names
  `file` and `model` only; a package's hash has neither an entry nor a default
  yet:

  | `applies_to` | SPDX 3 type |
  | --- | --- |
  | `file` | `software_File` |
  | `model` | `ai_AIPackage` |
  | `dataset` | `dataset_DatasetPackage` |
  | `package` | `software_Package` |

- `scope` says which elements the record reaches, so a default holds only for
  the elements of the run that wrote it. `namespace` is the id of the
  document; `element` lists the run's element ids outside it, only elements
  of the kinds the default applies to (files and models today), not
  Annotations or Relationships. A key is left out when empty. Every run
  record carries `scope`: an empty `{}` means the record reaches nothing, so
  no default applies to any element (a `loom merge` of fragments none of
  which has a record writes its own record with `"scope":{}`). A record read
  from a fragment without `scope` is malformed and not read. An element from
  a fragment with no run record (another tool's, or a 0.25.x fragment) is in
  no scope and gets no default.
- A [merge](fragments.md) puts each fragment's record on the merged
  document, under the id `<document>#RunRecord-<16 hex>`, the start of the
  SHA-256 of its statement: two runs of one document id (a wheel read with
  and without `--trust-model-files`) keep two records, and a merged SBOM can
  be merged again. Records equal scope aside fold into one (the merged
  document's own, when equal to it), whose scope reaches the elements of
  each run; a record that differs stays, with its scope. A record reaches
  only the elements that came in with it: a scope naming an element outside
  its own fragment reaches none of it. A record that is not well formed (an
  unknown key or setting, a value of the wrong shape, a forged default, an
  old plural key such as `settings`, `defaults` or `scope.elements`, or no
  `scope`) is not adopted: it is left out of the merge, no default reaches
  its run's elements, and a `WARNING:` with `[fragment-invalid/provenance]`
  says so.
  A valid record whose scope reaches none of its fragment's hashed files or
  models (an empty scope, or one naming only packages) is adopted, with a
  `WARNING:` of the same code. Each such line names the fragment's file
  (`FILE=`) before `ELEMENT=`.
- A default reaches a hash only if the run that wrote the record wrote it.
  When a merge folds two elements into one and the hashes of the result are
  not those either run wrote (another tool adds a SHA-1 to a file, under
  the same id), the element leaves every scope. The hashes a default stood
  for get their entry written out, a claim whose `Value` names each
  (`sha256:<hex>, sha512:<hex>`); a hash from a fragment with no run record
  gets none: what is not known stays unknown. The entry is written in the
  forms the element's provenance already takes (its `fields` Annotation, its
  `Metadata provenance/2:` comment line, or both); an element with neither
  takes the forms of the merged document's provenance, and with none there,
  both. A merge of SBOMs written with `format = "comment"` adds no
  Annotation: a merge reads no configuration, so the format comes from the
  SBOMs.

## The download record: a file read from a PyPI URL

A wheel or sdist that Pitloom downloaded from a PyPI URL
([SBOM from a PyPI URL](pypi-urls.md)) carries one more provenance record, on
the main package, written last so that no other id changes. It holds two
[claims](#content-facts-the-claim-form) about two values the main package holds because the file was downloaded: its
`software_downloadLocation`, the exact URL of the file fetched, and its
version as PyPI lists the release. They read, for example:

```text
download_location: Source: PyPI JSON API | Kind: registry | Location: #/urls/0/url | Asserter: other-party | Basis: declared
version: Source: PyPI JSON API | Kind: registry | Location: #/info/version | Asserter: originator | Basis: declared | Rule: latest
```

- `Rule: running-environment`: the wheel was picked for the running
  environment over at least one other compatible wheel; `Rule: latest`: the
  URL named no version.
- No entry holds a value of its own. The release page, the file's SHA-256
  (measured, and checked against the one PyPI declares: a mismatch is
  refused), a pre-release or yanked status, a wheel's tags and the count of
  wheels passed over are in no element, so have no entry (gap FG-15).
  The run's `INFO:` lines say which release was read when the URL named
  none, that a file read is yanked, and which wheel was picked among several
  ([Messages](pypi-urls.md#messages)); a pre-release shows in its PEP 440
  version.
- When the URL spelled the version differently from PyPI (`1.0` for
  `1.0.0`), [the run record](#the-run-record) keeps what was asked for:
  `"asked": {"target": "<the URL without query and fragment>", "version": "1.0"}`.
- `detail = "minimal"` keeps both.

## How a dependency-version source is chosen

The disagreement detection of [a licence
source](metadata-provenance-licences.md#how-a-licence-source-is-chosen) also
applies to a dependency's resolved version, once a project lock file is in play
(see [Dependency sources and precedence](dependency-sources.md)). Unlike
licence, there's no independent-detection procedure here -- both candidates are
the project's own stated claims, just from two different files, so **both are
`role: "declared"`**, not a `declared`/`detected` pair:

- A direct dependency pinned exactly (e.g. `requests==2.31.0`) whose
  pinned version doesn't match what the lock file separately resolved to.
- A direct dependency declared as a range or left unpinned (e.g.
  `requests>=2.0`) whose declared constraint the lock file's resolved
  version doesn't satisfy.

Either way, the resolved `software_packageVersion` still follows the
same "explicit pin beats local environment" precedence described in
[Dependency sources and precedence](dependency-sources.md#version-comparison-pep-440-not-semver)
(a declared exact pin always wins; otherwise the lock file's version
wins), and Pitloom adds a `conflict` Annotation (`field:
"dependency_version"`) on the dependency package recording both values:

```json
{
  "candidates": [
    {"role": "declared", "source": "Source: pyproject.toml | Field: project.dependencies", "value": ">=2.0"},
    {"role": "declared", "source": "Source: requirements.txt | Method: pinned_requirements", "value": "1.5.0"}
  ],
  "field": "dependency_version",
  "kind": "conflict",
  "schema": "https://bact.github.io/pitloom/provenance/conflict/1"
}
```

Note the declared candidate's `value` is a PEP 440 specifier expression
(e.g. `">=2.0"`), not a version, when the dependency was declared as a
range rather than pinned exactly -- the exact-pin case instead has a
concrete version on both sides.

A dependency's `declared_constraint` annotation holds every string declared
for that package, extras included (see [Extras and the optional
edge](dependency-sources.md#extras-and-the-optional-edge)), sorted and
joined by ` | `, each one a note: one holding a `:` (a direct URL, a
marker) is written after a `Note:` key. Every route spells a dependency
alike: the package name is the PEP 503 name its `pkg:pypi` PURL uses
(`Foo_Bar` is `foo-bar`), and each declared string is spelt as `packaging`
writes it, whether the source kept the spelling (a setuptools wheel) or
not. `loom env` names each installed distribution the same way (`PyYAML` is
`pyyaml`), whatever its `.dist-info` spells. The SBOM's own root package
keeps the name the project declares (`Foo_Bar`), on every route; only its
PURL is PEP 503.

## See also

`[tool.pitloom.provenance]` is read the same way regardless of entry
point -- see [Command line flags](cli-flags.md#configuration), [Hatchling build
hook](hatchling-build-hook.md), and [Python API](python-api.md) for where
to set it.

- [Dependency sources and precedence](dependency-sources.md) -- how
  resolved lock files feed into Source SBOM dependencies and provenance.
- [Reading values back](metadata-reading-back.md) -- the layers a value
  passes through (caps, scalar text, display escape, RFC 8785) and the
  order to undo them.
