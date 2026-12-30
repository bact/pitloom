---
Created: 2026-12-09
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Metadata provenance: what changed since 0.25.2

See also: [Metadata provenance](metadata-provenance.md) for the statements
and the claim form, [source outcomes](metadata-provenance-source-outcomes.md)
and [the run record](metadata-provenance-run-record.md).

The provenance annotations and comment lines of Pitloom 0.26.0 differ from
those of Pitloom 0.25.2. No backward compatibility is kept: Pitloom writes
only the new form, and a consumer that reads the 0.25.2 form must change.
Every marker moved from `https://pitloom.dev/provenance/` to
`https://bact.github.io/pitloom/provenance/`, and the numbers start again at 1.
So `fields/1`, `conflict/1`, `enrichment/1` and `unification/1` are names of
0.25.2 too, with another shape: compare the whole address of `schema`, not its
end.

**Generate SBOMs and fragments of 0.25.2 and earlier again with 0.26.0.** Their
provenance is not read. `loom merge` keeps it as text, as it does another tool's:
neither converted nor removed, and no line says so. The [credential
check](url-credentials.md) treats it as such text too. So is a comment line
of the 0.25.2 `sbom-enrich` skill (`Source: AI agent | Role: inferred`):
`loom fragment validate` does not warn about it.

The rows were checked by running 0.25.2 and this version on the same
inputs, except these, read from the code only: `dataset`, `author`,
`archive_content`, the fragment entry key `role`, the unification
record and the `Source` of a dataset file read with no label.

## Statements, comment lines and settings

| What | 0.25.2 | Now |
| --- | --- | --- |
| Schema address | `https://pitloom.dev/provenance/fields/1` | `https://bact.github.io/pitloom/provenance/fields/1`; the other kinds alike |
| `[tool.pitloom.provenance] schema` | `"pitloom/1"` | the same value, which now means the new form: setting it does not keep the old one |
| `fields` statement | one map, `fields`, of entries `source`, `location`, `method`, `note`, `package`, `rule`, `tool` | `field` (claim records: `source`, `kind`, `location`, `container`, `asserter`, `method`, `technique`, `basis`, ...), `stand_in`, `source_outcome` |
| Source part `Listed` (`listed` in a claim record) | none | a file's name as its directory lists it, only when it differs from the NFC `Source`: written for a model file read from disk, for the project file a version was read from and for a project file's header and content type, whose `Source` is now NFC (a name stored decomposed was written as listed); a name already NFC is unchanged |
| Name of an element for a file on disk | as its directory lists it | NFC: the `name` of a project file's and directory's `software_File`, and the file name in a model file's `pkg:generic` PURL (`caf%C3%A9.gguf`, was `cafe%CC%81.gguf`); ids and registry keys do not change; a name already NFC and an archive member's name are unchanged |
| Ids of an SBOM for a file whose name is stored decomposed | made from the name as listed | change once: a model named by its file's stem, a dataset named by its card's directory or by a path given to `loom`, and a `loom` file outside the registry root are named in NFC before the document namespace and ids are made, so one file gives the same ids on every OS; a name already NFC, and a name a file states (`[project] name`, a GGUF `general.name`), are unchanged |
| Ids of a model file's own SBOM (`loom model` and `loom generate`, also of a folder with one model file or a model at a Git URL; `loom enrich` of a file, without `--project-dir`) | made from the model's name and version, so two files of one name and version had the same ids | the file's SHA-256 is added, so they change once, and again when the file does; an id a registry holds for the model by its path stays. A Hub model and a model directory (`.mlpackage`) keep their ids, and so does a project's or a wheel's SBOM |
| Id of a provenance `Annotation` | `Annotation-<n>`, one count for all | `Annotation-<kind>-<n>`, a count for each `kind` of statement: `fields`, `artifact-metadata`, `enrichment`, `conflict`, `run` (`unification` as before); 16 hex digits for `<n>` in some records of a merge |
| A provenance entry that a library caller gives as text (`provenance["version"] = "Source: my notes"`) | written as given | refused: `ERROR: ... [claim-invalid/entry]`; give a claim ([how](python-api.md#provenance-of-your-own-values)) |
| Run record | none | a statement of kind `run`, schema `run/1`: one in each generated SBOM; a merged SBOM can hold more than one |
| Comment line | `Metadata provenance:` | `Metadata provenance/1:` for claims; a source not read in full (a model, a lock entry, a Hub file, a package `loom env` leaves out) adds a `Source outcome/1:` line, such as `Source outcome/1: Source: uv.lock \| Kind: lock-file \| Outcome: partial \| Reason: entry-unsupported \| Reason-Class: unable \| Note: packaging` |
| Comment line at `detail = "full"` | every entry | only the entries `minimal` keeps; the others (at `full`, a project's name, version, author, URLs and `dependency`, a dependency's `dependency`, a plain `license` of a model or a Hub dataset) are in the Annotation only |
| Conflict record of the project's name, version, description, author or URL | `candidates`, each with `value`, `role` and `source` (`Source: setup.py \| Field: setup(name=...)`); id `Annotation-<n>` | each `candidate` with the keys of its claim, a `status` (`selected`, `passed-over`) and `slot`; a `rule`; the field `authors` is `author`, one record per author option; id `Annotation-conflict-<n>`, which a merge can change; the package's entry says the rule too ([how to read it](metadata-provenance-project.md#conflicts)) |
| Conflict record of a package's licence | the declared and the detected licence, each with its `role` and `ref` | one record for the project or a dependency, with every licence stated, `status`, `slot`, `ref`, the conclusion or `no_conclusion` ([how to read it](metadata-provenance-licences.md#the-conflict-record)) |
| Conflict record of a dependency's version | field `dependency_version`; a range, the lock's version and a pin each a candidate with a `role`; id `Annotation-<n>` | field `version`, with `status`, `slot` and the `rule` `explicit-pin`, which the package's `version` entry says too; `no-rule` and none `selected` where the lock has several versions and the installed one is not among them; id `Annotation-conflict-<n>` ([how to read it](metadata-provenance-dependencies.md#version-conflicts)) |
| A package a lock (not `requirements.txt`) pins at several versions | a `WARNING:` only | also a `conflict/1` record of `locked_dependency` on the main package |
| Conflict record of a model's base models, or of its relation to one | none | `conflict/1` ([how to read it](ai-model-formats-base-models.md#conflict-records)) |
| Unification record | key `fragments` | key `fragment` |
| Preserved model metadata | schema `artifact-metadata/2`: keys `valueTypes`, `truncatedKeyCount`, `truncatedKeys`, `maxMetadataBytes`, `maxEntries` | schema `artifact-metadata/1`: `value_type`, `truncated_key_count`, `truncated_key`; the budget is `source_metadata_size` in the run record, and the entry cap in the note of the file's source outcome |
| Enrichment record | `changes`, a list of `field`, `before`, `after`, `role`, `source` | `field`, a map from each field to its claim record with its `value` (a list for several values); `datasets:<name>` is `dataset.<name>`, `base_models:<n>` is `base_model`, `base_model_match:<model>` is `base_model_match`. A credential's fingerprint accepted for a dataset name in the old record must be accepted again: see [what an enrichment run added](metadata-provenance-model-claims.md#what-an-enrichment-run-added) |
| `Method:` words | `resolved_lockfile`, `pinned_requirements`, ... | a `Kind` or `Technique`: see [the words](#method-words-of-0252) |
| A `\|` or `\` in a value of a comment line | `\|` replaced by `/`, so two names could read alike: `src/pk/a\|b.py` and `src/pk/a/b.py` both `Source: src/pk/a/b.py`; `\` written as it is | escaped, not replaced: `\|` as `\u007c`, `\` as `\\`, white space at either end as `\uXXXX`: `Source: src/pk/a\u007cb.py` |
| The same value in a JSON statement | `\|` replaced by `/` in the `fields` entry (`src/pk/a/b.py`) | the exact value in a claim record and a conflict candidate (`src/pk/a\|b.py`) |
| The notes of an entry in a JSON statement (`note`) | one string, the notes joined by ` | `: `"note": "a | b"` (two notes, or one holding `\|`, read alike) | a list, each note exact, always a list when there is a note: `"note": ["a |", "b"]` |
| `Source` of a Croissant file, or of a dataset card, read through the library (`read_croissant`, `read_dataset_card`) with no `label` | the path as the caller gave it: `Source: /home/me/proj/data/ds.json`, on Windows `Source: D:\proj\data\ds.json`; a card with `/` on every OS: `Source: D:/proj/data/corpus/README.md` | its path from the current directory, `/`-separated (`Source: data/ds.json`); outside it, the file name alone (`Source: ds.json`; a card: `Source: corpus/README.md`): see [paths in `Source`](metadata-provenance.md#paths-in-source). A `label` given is written as given, as before |

## Keys

| Element | 0.25.2 key | Now |
| --- | --- | --- |
| Main package of a wheel or sdist | none | `name`, `version`: Core Metadata claims (`Source: METADATA` or `PKG-INFO`, `Kind: core-metadata`, `Container: <archive>`) |
| Main package | `authors` | `author` |
| Main package | `urls` | `project_url.<label>`, one per URL label used (`Homepage`, `Source`) |
| Main package | `dependencies`, `locked_dependencies` | `dependency`, `locked_dependency` |
| Dataset read from a Croissant file through the library | `dataset_types` | `dataset_type` |
| Dataset | `creator` | `originated_by`: the creator is the dataset's `originatedBy`, no longer a `publishedBy` relationship |
| Dataset, from a Croissant file or a dataset card | `Source: c.json \| Field: version` | a claim: `Source: c.json \| Kind: card \| Location: #/version \| ...`; none for `keywords` |
| Dataset a local model card lists | `Method: yaml_frontmatter` or `hub_dataset_id` | a claim: `Kind: card`, `Location: #/datasets/<n>`; `Technique: url-path` for a name picked out of a page's address |
| Main package fetched from PyPI | `download_location` | `download_url` |
| Dependency | `originatedBy` | `author` |
| Dependency | `software_attributionText` (a note) | `attribution_text`, a claim of the authors file read; none for a sentence Pitloom composed |
| Dependency | `dependencies` | `dependency` |
| Dependency | `declared_constraint` | none: no element holds the requirement text |
| Main package, dependency | `license`, of the first licence declared, on the package or the licence element; nothing for the one concluded | `license`, on the package alone: a claim for each licence declared and one for the licence concluded, with the `Rule` that decided it ([the licence claims](metadata-provenance-licence-claims.md)) |
| AI model, dataset, source file | `license`, on the element or on the licence element or the relationship to it: `Source: README.md \| Method: yaml_frontmatter`, `Source: a.py \| Field: SPDX-License-Identifier` | `license`, on the element alone, a claim for each licence declared ([the licence claims](metadata-provenance-licence-claims.md#the-licence-claims-of-a-model-a-dataset-or-a-file)) |
| Main package, dependency | `copyright_text`: `Source: LICENSE, COPYING \| Method: copyright_notice_lines`; none of a dependency | `copyright_text`, a claim for each file: `Source: LICENSE \| Kind: package-file \| Asserter: originator \| Method: parsed \| Technique: copyright-lines \| Basis: declared` |
| Dependency | `version` (a `note`) | `version`, a claim (`Kind: environment`, `lock-file` or `pin-file`; `caller` for a list a library caller gives) |
| AI model | `hyperparameters.<key>`, `properties.<key>` | `hyperparameter.<key>`, `property.<key>` |
| AI model | `inputs`, `outputs`, `datasets`, `originators` | `input`, `output`, `dataset`, `author` |
| AI model | `format_version` | `format_version`: stated in the file (`declared`), looked up from a version it states (a Keras HDF5 generation, `code-lookup`) or implied by its format (`.keras` `v3`, `format-implied`) |
| AI model | none | `model_format`, how Pitloom told the file's format |
| AI model | `framework`, `framework_version` | none |
| AI model named from its file | `name: Source: Pitloom generator \| Method: file_name_stem` | `name: Source: wdemo/stories260K.gguf \| Kind: artifact-name \| Container: wdemo-1.0.0-py3-none-any.whl \| Asserter: sbom-tool \| Method: synthesized \| Technique: file-name-stem \| Basis: inferred` |
| Licence that is one of a family another source names | a conflict record | no record: the licence is concluded, `Rule: narrowed`; between two sources of the metadata, a claim of each on the package ([families](metadata-provenance-licences.md#families-of-licences)) |
| `loom` run | `package: Source: train.py \| Method: inspect_caller (tool: pitloom.loom, function: fit)` | `package: Source: train.py \| Kind: caller \| Location: fit \| Asserter: sbom-tool \| Method: derived \| Technique: caller-frame \| Tool: pitloom.loom \| Basis: measured`; no entry when no caller is found (was `Source: unknown`) |
| `loom` run | `hyperparameters.<key>: Source: train.py \| Method: inspect_caller (...) \| Field: <key>` | `hyperparameter.<key>: Source: train.py \| Kind: caller \| Location: <key> \| Asserter: originator \| Basis: declared \| Note: function fit` |
| File | `copyright_text`, `file_type`, `file_contributors`: `Source: a.py \| Field: SPDX-FileType` (`Field: bare Copyright line` for a notice with no tag) | the same keys, but `file_contributor`: `Source: a.py \| Kind: artifact-content \| Location: SPDX-FileType \| Asserter: originator \| Basis: declared` ([files](metadata-provenance-project.md#files)) |
| File | `content_type`: `Method: magika_content_detection \| Tool: magika==1.0.3`; `Method: extension_guess`; `Source: a.bin \| Role: sbomAuthorSupplied` for an override | `Technique: content-type \| Tool: magika 1.0.3`; `Technique: file-extension`; for an override `Source` is the configuration file and `Asserter` is `sbom-author` |
| Bundled library | `package: Phantom dependency bundled in distribution artifact` (a `note`) | `name` (`Technique: file-name-stem`), `primary_purpose` (`Technique: library-file-suffix`) and, in a vendoring directory, `dependency` (`Technique: bundled-library`) claims |
| Artefact metadata | `labels`, `archive_contents` | `label`, `archive_content` |
| Artefact metadata and `property.<key>` | CRFsuite `num_attributes`, `num_features`; fastText `lossName` | `attribute_count`, `feature_count`; `loss_name` |

## `Method` words of 0.25.2

| 0.25.2 `method` | Written for, and what says it now |
| --- | --- |
| `dynamic_extraction` | A version read from a project's version file (`__about__.py`, `tool.hatch.version.path`); now `Technique: module-attribute` ([project metadata](metadata-provenance-project.md#techniques)). |
| `file_directive` | A value read from the file a `file:` directive names; now `Technique: file-directive` ([project metadata](metadata-provenance-project.md#techniques)). |
| `attr_directive` | A version read from a module attribute an `attr:` directive names; now `Technique: module-attribute` ([project metadata](metadata-provenance-project.md#techniques)). |
| `synthetic` | The root package of `loom env`; now a stand-in mark, `stand-in-root` ([project metadata](metadata-provenance-project.md#stand-ins)). |
| `pdm_dynamic_version` | A PDM dynamic `version` (`pdm_dynamic_version(file)`, `(scm)`); now `Technique: module-attribute` or `vcs-tag` ([project metadata](metadata-provenance-project.md#techniques)). |
| `flit_dynamic_metadata` | A Flit dynamic `version` or `description`; now `Technique: module-attribute` or `module-docstring` ([project metadata](metadata-provenance-project.md#techniques)). |
| `licenseid_detection` | A licence text matched by [LicenseID](https://pypi.org/project/licenseid/); now `Method: matched` with `Technique: license-text` ([licences](metadata-provenance-licences.md)). |
| `licenseid_resolution` | A declared licence value LicenseID read as an SPDX id (`Apache2` as `Apache-2.0`); now the `Written`, `Change` and `Resolution-<n>` keys ([licences](metadata-provenance-licences.md#how-a-licence-value-is-recorded)). |
| `copyright_notice_lines` | The main package's copyright text; now `Technique: copyright-lines` ([How the copyright text is found](metadata-provenance-licences.md#how-the-copyright-text-is-found)). |
| `inspect_caller` | What a script gave the `loom` SDK; now `Technique: caller-frame` or a claim of `Kind: caller` ([the SDK](python-api-tracking.md#provenance-of-a-run)). |
| `resolved_lockfile` | A dependency list or version from a lock file; now `Kind: lock-file` ([dependencies](metadata-provenance-dependencies.md#fields)). |
| `pinned_requirements` | A dependency list or version from a pinned `requirements.txt`; now `Kind: pin-file` ([dependencies](metadata-provenance-dependencies.md#fields)). |
| `yaml_frontmatter` | A licence read from a local model card during enrichment; now `Kind: card`. |

## Roles of a conflict candidate

Each candidate of a 0.25.2 conflict record has a `role`: whose determination it
is. A candidate now has an `asserter`.

| `asserter` now | `role` then |
| --- | --- |
| `originator` | `declared` |
| `sbom-tool` (Pitloom), on any basis | `detected` |
| `other-party` (a registry, a hub) | `externalReported` |
| `sbom-author` | `sbomAuthorSupplied` |
| `ai-agent` | `inferred` |

## Example

A dependency's authors, read from the installed environment. 0.25.2:

```json
{
  "fields": {
    "originatedBy": {
      "package": "requests",
      "source": "installed metadata"
    }
  },
  "kind": "fields",
  "schema": "https://pitloom.dev/provenance/fields/1"
}
```

```text
Metadata provenance: originatedBy: Source: installed metadata | Package: requests
```

Now:

```json
{
  "field": {
    "author": {
      "asserter": "originator",
      "basis": "declared",
      "kind": "environment",
      "package": "requests",
      "source": "installed metadata"
    }
  },
  "kind": "fields",
  "schema": "https://bact.github.io/pitloom/provenance/fields/1"
}
```

```text
Metadata provenance/1: author: Source: installed metadata | Kind: environment | Package: requests | Asserter: originator | Basis: declared
```

## Options and message codes

| What | 0.25.2 | Now |
| --- | --- | --- |
| `loom` SDK argument of the four `add_*dataset` functions | `declared_license=` | `license_declared=`; the old one raises `TypeError`. The licence claim's `Location` names the new one |
| Flag | `--content-type-method` | `--content-type-detector`; the old flag exits 2 (`unrecognized arguments`) |
| Config key | `[tool.pitloom.content-type] method` | `detector`; the old key is not read, and its `[config-unknown-key]` warning names the new one |
| Fragment entry key | `role` | `describes`; the old key is not read, and its `[config-unknown-key]` warning names the new one |
| Message code of a cap the run record names | `[over-cap]` | `[over-cap/<setting>]`: `dataset-hash-size`, `model-extract-size`, `size-number-limit`, `reader-model-limit`, `reader-field-limit` ([files](message-codes-files.md)); a filter on the bare `[over-cap]` misses them |
