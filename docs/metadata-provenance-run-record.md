---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: the run record

See also: [Metadata provenance](metadata-provenance.md) for the
provenance annotations and the claim form,
[Metadata provenance: source outcomes](metadata-provenance-source-outcomes.md)
and [PyPI URLs](pypi-urls.md).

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
    "model_extract_size": "536870912 B",
    "model_reader": "all",
    "reader_field_limit": "fixed",
    "reader_model_limit": "fixed",
    "size_number_limit": "fixed"
  }
}
```

- `setting` lists every setting in every run (but the Hub's, below), also one that cannot act on
  the route (`model_extract_size` in a project SBOM), with what was in force.
  `dataset_hash_size` is `max-dataset-hash-bytes`; `model_extract_size` is
  `max-model-extract-bytes`; `model_reader` is `all` or `safe-only` (a wheel
  or Git route without `--trust-model-files`); `size_number_limit` is `fixed`
  (2^53-1, not a setting a user can change). `reader_field_limit` and
  `reader_model_limit` are `fixed` too: each stands for the model readers'
  built-in limits on one field or part of a model file, and on a whole
  model file ([the caps](ai-model-scan-limits-caps.md)); a
  [source outcome](metadata-provenance-source-outcomes.md) that gives one
  as its reason names the limit reached in its `Note`. A run that reads a
  Hugging Face Hub model adds the Hub route's two: `hub_fetch_limit`
  (`fixed`) and `hub_timeout`, the time one socket operation of each
  request Pitloom makes to the Hub may take, as in force (`30 s`; not the
  overall deadlines, nor the library's own request); no other run writes
  them.
- `asked`, only when the SBOM differs from what was asked for: the address
  asked for (`target`), without credentials, query and fragment, and
  - PyPI: the version as the address spelled it (`version`), when that differs;
    see [the download record](#the-download-record-a-file-read-from-a-pypi-url).
  - Git: `target` alone for a repository the server moved; with `revision` for
    an Azure DevOps `version` that named no branch, tag or commit, or the id
    of an annotated tag; see
    [the commit in the SBOM](git-urls-behaviour.md#the-commit-in-the-sbom).
  - Hugging Face Hub: the model's address and the `revision` it named, which
    is not read yet (files are read at the default branch); no key when that is
    the commit read.
- `default` says what a value has when its field has no entry of its own.
  `verified_using`: a hash with no entry was measured by Pitloom (asserter
  `sbom-tool`, method `derived`, technique `content-hash`, basis `measured`).
  `applies_to` names the element kinds the default holds for: the words of
  the ID registry's element kinds, plus those it lacks (`file`, `model`,
  `dataset`, `package`); a word is added only when a default needs it. They
  are Pitloom's own words, not a format's type names. Today's default names
  `file` and `model` only; a package's hash has an entry of its own
  ([a dependency's](metadata-provenance-dependencies.md#a-packages-hash)):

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
  unknown key, a setting's value of the wrong shape, a forged default, an
  old plural key such as `settings`, `defaults` or `scope.elements`, or no
  `scope`) is not adopted: it is left out of the merge, no default reaches
  its run's elements, and a `WARNING:` with `[fragment-invalid/provenance]`
  says so.
  A setting a later Pitloom added does not make a record malformed: a new setting
  keeps the schema's version, so the record is adopted, the setting kept as
  written, and an `INFO:` with `[fragment-unsupported/setting]` names it (the
  first ten, when there are more). Its name is snake_case, of at most 64
  characters, and its value printable text of 1 to 2048; anything else is
  malformed. A new or changed key is a new version of the schema.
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
[claims](metadata-provenance.md#content-facts-the-claim-form) about two values
the main package holds because the file was downloaded: its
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
  wheels passed over are in no element, so have no entry (gap FG-15). The
  run's `INFO:` lines say which release and wheel were read and a yank
  ([Messages](pypi-urls.md#messages)).
- When the URL names the project otherwise than PyPI was asked for it
  (`Flask_SQLAlchemy` or `DEMO` for `demo`), or spells the version
  differently (`1.0` for `1.0.0`), the run record keeps what was asked
  for: `"asked": {"target": "<the URL without query and fragment>"}`, with
  `"version": "1.0"` when the version differs. Each is compared as text, as
  typed and as read.
- `detail = "minimal"` keeps both.
