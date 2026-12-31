---
Created: 2026-12-09
Last-Modified: 2026-12-30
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
`SpdxDocument`, with the id `<namespace>#Annotation-run-1`. It records what was in force in the run, which a value
elsewhere in the SBOM cannot say. A [fragment](fragments.md) of the `loom`
library has no `SpdxDocument` and no run record. The statement is kind `run`,
schema `https://bact.github.io/pitloom/provenance/run/1`:

```json
{
  "default": {
    "extra_data.hf.url": {
      "applies_to": ["model"],
      "asserter": "sbom-tool",
      "basis": "inferred",
      "method": "synthesized",
      "technique": "identifier-composition"
    },
    "package_url": {
      "applies_to": ["dataset", "model", "package"],
      "asserter": "sbom-tool",
      "basis": "inferred",
      "method": "synthesized",
      "technique": "identifier-composition"
    },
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
    "namespace": "https://spdx.org/spdxdocs/llama-bd7306e5-bc70-53d4-ad54-12aee82e24f2"
  },
  "setting": {
    "content_type_detection": "off",
    "content_type_detector": "auto",
    "dataset_hash_size": "4294967296 B",
    "dependency_license_file_read": "off",
    "download_size": "536870912 B",
    "file_header_read": "on",
    "id_registry": "off",
    "license_file_limit": "fixed",
    "license_variant": "only",
    "local_enrichment": "off",
    "lock_file_use": "on",
    "model_extract_size": "536870912 B",
    "model_reader": "all",
    "model_usage_scan": "off",
    "network_access": "on",
    "project_build": "off",
    "provenance_detail": "minimal",
    "provenance_format": "both",
    "provenance_scan": "off",
    "reader_field_limit": "fixed",
    "reader_model_limit": "fixed",
    "relationship_description": "off",
    "size_number_limit": "fixed",
    "source_metadata": "auto",
    "source_metadata_size": "unbounded"
  }
}
```

- `setting` lists the settings that shape the SBOM
  ([below](#the-settings-that-shape-the-sbom)) and the limits of the run, in
  every run (but the Hub's two, below), also one that cannot act on the route
  (`model_extract_size` in a project SBOM), with what was in force.
  `dataset_hash_size` is `max-dataset-hash-bytes`; `model_extract_size` is
  `max-model-extract-bytes`; `model_reader` is `all` or `safe-only` (a wheel
  or Git route without `--trust-model-files`); `size_number_limit` is `fixed`
  (2^53-1, not a setting a user can change). `reader_field_limit` and
  `reader_model_limit` are `fixed` too: they stand for the readers'
  built-in limits, the first on one field or part of a file (a model file, or
  the metadata headers of an [installed
  package](metadata-provenance-dependencies.md)), the second on a whole
  model file ([the caps](ai-model-scan-limits-caps.md)); a
  [source outcome](metadata-provenance-source-outcomes.md) that gives one
  as its reason names the limit reached in its `Note`. So is
  `license_file_limit`, for the size of a licence file, the number read of
  one package, the time those of a Hub model may take and the text compared ([its records](metadata-provenance-licence-claims.md#a-source-that-gave-no-licence)).
  A run that reads a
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
  Every run record lists all three:

  | Field | A value with no entry | `applies_to` |
  | --- | --- | --- |
  | `verified_using` | a hash Pitloom measured (`derived`, `content-hash`, `measured`) | `file`, `model` |
  | `package_url` | a Package URL Pitloom composed from a name, version, checksum or address (`synthesized`, `identifier-composition`, `inferred`) | `dataset`, `model`, `package` |
  | `extra_data.hf.url` | the page of the model read from the Hub, composed from its id (the same words as `package_url`) | `model` |

  Each has asserter `sbom-tool`. A default never says that a value exists.
  `extra_data.hf.url` is the `altWebPage` reference of the model Pitloom read
  from the Hub, `https://huggingface.co/<its name>`, on a model with no hash.
  It is not the address of a base model a source names: a reference whose
  comment is `Base model repository` has no `extra_data.hf.url`, also in the
  record's scope; the `base_model` entry of the model that names it says where
  that address came from. Nor is it a page a model file states. A merge that
  keeps another name for the model writes its page an entry of its own.
  `applies_to` names the element kinds the default holds for: the words of
  the ID registry's element kinds, plus those it lacks (`file`, `model`,
  `dataset`, `package`); a word is added only when a default needs it. They
  are Pitloom's own words, not a format's type names. A package's hash has
  an entry of its own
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
  of the kinds a default applies to (files, models, datasets and packages),
  not Annotations or Relationships. A key is left out when empty. Every run
  record carries `scope`: an empty `{}` means the record reaches nothing, so
  no default applies to any element (a `loom merge` of fragments none of
  which has a record writes its own record with `"scope":{}`). A record read
  from a fragment without `scope` is malformed and not read. An element from
  a fragment with no run record (a `loom` run's, where each hash it measured
  has an entry of its own, another tool's, or a fragment of Pitloom 0.25.2 or
  earlier) is in no scope and gets no default.
- A [merge](fragments.md) puts each fragment's record on the merged document,
  under the id `<document>#Annotation-run-<16 hex>`, the start of the SHA-256
  of its statement as the fragment holds it: two runs of one document id (a
  wheel read with and without `--trust-model-files`) keep two records, and a
  merged SBOM can be merged again. The merge's own record (`#Annotation-run-1`)
  lists the limits and `model_reader` only, none of the settings that shape an
  SBOM: the runs that wrote the fragments chose those. Records equal scope
  aside fold into one, whose scope reaches the elements of each run; a record
  that differs stays, with its scope, so two runs with different settings keep
  both values. An element with a value a default stands for, and any file or
  model, is in the scope of one record at most (one with none, a dataset with
  no Package URL, can be in several, as no default says anything of it): one
  that differing records reach (a file, model or package that two runs with
  different settings wrote) leaves the scope of each, the values a default
  stood for get their entry written out as below, and one `INFO:` per merge with `[fragment-conflict/run-record]`
  says how many. It stays out in a later merge of the merged SBOM, unless no
  entry was written on it (it had no value a default stood for, or its hashes
  had an entry before, as a Git LFS pointer file's): a later merge can then
  put it in one record's scope again. A record reaches
  only the elements that came in with it: a scope naming an element outside its
  own fragment reaches none of it. A record that is not well formed (an unknown
  key, a setting's value of the wrong shape, a known default that breaks its
  rules, a plural
  key such as `settings`, `defaults` or `scope.elements`, no `scope`, or an id
  in `scope` with a control, invisible or non-ASCII space character or of over
  2048 characters) is not adopted: it is left out of the merge, no default
  reaches its run's elements, and a `WARNING:` with
  `[fragment-invalid/provenance]` says so. Two of Pitloom's own records are
  refused so: of a model file or project with a non-ASCII space in its name
  (U+00A0, U+1680, U+2000 to U+200A, U+202F, which macOS writes in the names of
  screenshots, U+205F, U+3000), and with a name so long that the document's id
  is over the 2048. A setting a later Pitloom added does not make a record
  malformed: a new setting keeps the schema's version, so the record is
  adopted, the setting kept as written, and an `INFO:` with
  `[fragment-unsupported/setting]` names it (the first ten, when there are
  more). Its name is snake_case, of at most 64 characters, and its value
  printable text of 1 to 2048; anything else is malformed. A default of a
  field this version knows no default of does not either: it is
  [left out](fragments-later-pitloom.md#a-default-of-a-later-pitloom) of the merged record,
  with an `INFO:` `[fragment-unsupported/default]`; if that leaves no default
  for the hashes of files and models (its name was misspelt, say), the
  `WARNING:` below says so too. A new or changed key
  is a new version of the schema. A valid record whose scope reaches none of
  its fragment's hashed files or models (an empty scope, or one naming only
  packages) is adopted; when no record of the fragment reaches one, those files
  have no entry of their hashes and no earlier merge took one out of a scope,
  each gets a `WARNING:` of the same code (a merged SBOM's own record reaches
  nothing by design, beside those that do). Each such line names the fragment's
  file (`FILE=`) before `ELEMENT=`.
- A default reaches a value only if the run that wrote the record wrote it.
  When a merge folds two elements into one and the hashes of a file or model
  are not those either run wrote (another tool adds a SHA-1 to a file, under
  the same id), or it gains a Package URL or Hub page from a run whose record
  has no default for it, the element leaves every scope. The values a default
  stood for get their entry written out, a claim with the default's words and
  a `Value`: each hash (`sha256:<hex>, sha512:<hex>`), the Package URL, the
  page. A value from a fragment with no run record, or with no default for it
  (an SBOM of Pitloom 0.25.2 or earlier), gets none: what is not known stays
  unknown. An entry the `loom` SDK wrote (`Tool: pitloom.loom`) stays beside
  the one written out. The entry is written in the forms the element's
  provenance already takes (a `fields` Annotation, a `Metadata
  provenance/1:` comment line, or both), one Annotation and line per field;
  an element with neither takes the forms of the merged document's
  provenance, and with none there, both. An entry an earlier merge wrote out
  goes again when its element folds into one that keeps another Package URL,
  or that one record's default covers. A merge of SBOMs written with
  `format = "comment"` adds no Annotation: a merge reads no configuration, so
  the format comes from the SBOMs. Only these values are compared: a merge
  that fills in or joins another field of an element leaves it in its scope.

## The settings that shape the SBOM

Two SBOMs of one input that differ by a setting differ in the run record
too. Each setting is a word or a size, the same on every surface (a flag, a
`[tool.pitloom]` key, a library argument, the Hatchling hook, an input of the
GitHub Action) and on every machine:

| `setting` | What it records | Values |
| --- | --- | --- |
| `content_type_detection` | `content-type.enabled` | `on`, `off` |
| `content_type_detector` | `content-type.detector` | `auto`, `magika`, `extension`; also with detection off, as it steers whether and how a dependency's authors file is fetched and typed |
| `dependency_license_file_read` | `read-dependency-license-files` | `on`, `off` |
| `download_size` | `max-download-bytes` | a size, `536870912 B` |
| `file_header_read` | `extract-file-header` | `on`, `off` |
| `id_registry` | `id-registry` | `on`, `off` (no registry was used) |
| `license_variant` | `license-variant` | `only`, `or-later`, `none`; also for a model |
| `local_enrichment` | `enrich` | `on`, `off` |
| `lock_file_use` | `use-lockfile` | `on`, `off` |
| `model_usage_scan` | `scan-model-usage` | `on`, `off` |
| `network_access` | `offline` | `on`, `off` (`offline = true`) |
| `project_build` | `--allow-build`, `--no-build-isolation` | `off`, `isolated`, `environment` (the running one): what was allowed; a project whose file list is found without a build (Hatchling) runs none |
| `provenance_detail` | `provenance.detail` | `minimal`, `full` |
| `provenance_format` | `provenance.format` | `annotation`, `comment`, `both` |
| `provenance_scan` | `--provenance-scan` | `on`, `off` |
| `provenance_scan_timeout` | `--provenance-scan-timeout` | `600 s`; only when the scan is on |
| `relationship_description` | `describe-relationship` | `on`, `off` |
| `source_metadata` | `provenance.preserve-source-metadata` | `auto`, `always`, `never` |
| `source_metadata_size` | `provenance.max-source-metadata-bytes` | `unbounded` (0, the default), else a size, `65536 B` |

- The word is the one asked for, not what came of it: `auto` is `auto` with
  and without `magika` installed; which detector read a file is in that
  file's own entry.
- A setting that cannot act on the target (`lock_file_use` for a wheel, the
  Hatchling hook or an embedded SBOM) is listed as configured. An optional
  step the target never takes (`local_enrichment` for an installed
  environment, `relationship_description` from the Hatchling hook or in an
  embedded SBOM) is `off`, whatever a key says. A flag left out with a "has no
  effect" `WARNING:` is not recorded, on any surface; `--offline` on a local
  model file, which has no effect "except in the run record", is
  (`network_access` is `off`).
- No path, command, address, credential, time of day or environment variable
  is in the record: an ID registry is `on`, the kit's scan is `on`.
- Not listed: what the creation information says already (creators, tools,
  time, comment), what leaves the SBOM as it is (`pretty`, the output's
  name, URL credentials), and a content type override, which is on its
  file's own entry.

## The download record: a file read from a PyPI URL

A wheel or sdist that Pitloom downloaded from a PyPI URL
([SBOM from a PyPI URL](pypi-urls.md)) carries one more provenance record, on
the main package, written last so that no other id changes. It holds the
[claims](metadata-provenance.md#content-facts-the-claim-form) about three values
the main package holds because the file was downloaded: its
`software_downloadLocation`, the exact URL of the file fetched, its
version as PyPI lists the release, and the file's SHA-256 in `verifiedUsing`.
They read, for example:

```text
download_url: Source: PyPI JSON API | Kind: registry | Location: #/urls/0/url | Asserter: other-party | Basis: declared
version: Source: PyPI JSON API | Kind: registry | Location: #/info/version | Asserter: originator | Basis: declared | Rule: latest
verified_using: Source: demo-1.0.0-py3-none-any.whl | Kind: artifact-content | Asserter: sbom-tool | Method: derived | Technique: content-hash | Basis: measured | Agrees: PyPI JSON API | Value: sha256:<hex> | Note: SHA-256 of the archive file
verified_using: Source: PyPI JSON API | Kind: registry | Location: #/urls/0/digests/sha256 | Asserter: other-party | Basis: detected | Value: sha256:<hex>
```

- `Rule: running-environment`: the wheel was picked for the running
  environment over at least one other compatible wheel; `Rule: latest`: the
  URL named no version.
- `Note` and `Value` tell the file's hash from a wheel's Merkle root, which is
  in `verifiedUsing` too. PyPI's is always the same: a mismatch is refused.
- A yanked file: `software_sourceInfo` says so and why, with the entry
  `source_info: Source: PyPI JSON API | Kind: registry | Location:
  #/urls/0/yanked | Asserter: originator | Basis: declared`.
- The release page, a pre-release status, a wheel's tags and the
  count of wheels passed over are in no element, so have no entry. The
  run's lines on stderr say which release and wheel were read, and a yank
  ([Messages](pypi-urls.md#messages)).
- When the URL names the project otherwise than PyPI was asked for it
  (`Flask_SQLAlchemy` or `DEMO` for `demo`), or spells the version
  differently (`1.0` for `1.0.0`), the run record keeps what was asked
  for: `"asked": {"target": "<the URL without query and fragment>"}`, with
  `"version": "1.0"` when the version differs. Each is compared as text, as
  typed and as read.
- `detail = "minimal"` keeps them all.
