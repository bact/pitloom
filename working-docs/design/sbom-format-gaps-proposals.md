---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Proposals to SPDX: the terms the format-gap ledger asks for

See also: [sbom-format-gaps.md](sbom-format-gaps.md) (the ledger: FG-1 to
FG-20 and the entry template),
[sbom-format-gaps-provenance.md](sbom-format-gaps-provenance.md),
[sbom-format-gaps-ai-models.md](sbom-format-gaps-ai-models.md),
[sbom-format-gaps-model-provenance.md](sbom-format-gaps-model-provenance.md),
[model-derivation-relationship-types.md](model-derivation-relationship-types.md)
(the first proposal written out).

The ledger says what Pitloom cannot record precisely and why; this page is
the list of what to ask SPDX for, grouped by the kind of term, so that one
proposal can carry several entries. The ledger entry stays the source of
the gap, the evidence and Pitloom's workaround; a row here names only the
term and points to the entry.

When a change adds a ledger entry whose proposal is a new SPDX term, it adds
a row here too. When a proposal is filed, its row gets the link; when SPDX
answers, the status changes here and in the entry.

Status: as in the ledger (`noted`, `to propose`, `proposed (link)`,
`accepted`, `declined`).

## Enumeration values

| Term | Where | Ledger | Status |
|---|---|---|---|
| A model type kept apart from its architecture (a separate architecture property or a structured value) | `ai_AIPackage` `ai_typeOfModel` | [FG-2](sbom-format-gaps.md#fg-2-model-type-and-architecture-share-one-list) | noted |

## Relationship types

| Term | Where | Ledger | Status |
|---|---|---|---|
| `finetunedOn`, `pretrainedOn`, `validatedOn`, `evaluatedOn` | model to dataset | [FG-44](sbom-format-gaps-ai-models.md#fg-44-a-datasets-fine-tuning-pretraining-or-validation-role-has-no-type) | accepted (SPDX 3.1) |
| `finetunedFrom`, `adapterOf`, `quantizedFrom`, `mergedFrom`, `distilledFrom`, `convertedFrom`, each a more specific form of `descendantOf` | model to base model | [FG-45](sbom-format-gaps-ai-models.md#fg-45-spdx-cannot-say-how-a-model-derives-from-its-base) | to propose |
| A serialisation (alternate-encoding) relationship, or a role on an associated file | model to another file of the same model | [FG-32](sbom-format-gaps-ai-models.md#fg-32-no-relationship-marks-a-file-as-another-serialisation-of-a-model) | noted |
| A configuration and a tokenizer relationship | model to its sidecar files | [FG-34](sbom-format-gaps-ai-models.md#fg-34-no-relationship-marks-a-configuration-or-tokenizer-file-of-a-model) | noted |
| A symmetric "shares weights with" relationship | model to model | [FG-40](sbom-format-gaps-model-provenance.md#fg-40-no-relationship-says-two-models-share-weights) | noted |
| An access mode on a file relationship, or read and write data-file types | software to data file | [FG-14](sbom-format-gaps.md#fg-14-hasdatafile-does-not-distinguish-read-access-from-write-access) | noted |

## Properties

| Term | Where | Ledger | Status |
|---|---|---|---|
| A typed model size (a count and what is counted) | `ai_AIPackage` | [FG-1](sbom-format-gaps.md#fg-1-a-parameter-count-has-no-property) | noted |
| A model file's format and format version; the framework and its version | `ai_AIPackage` or a software artefact | [FG-30](sbom-format-gaps-provenance.md#fg-30-a-model-files-format-version-and-framework-have-no-property) | noted |
| The tool that wrote a model file (name, version, its source) | software artefact | [FG-16](sbom-format-gaps.md#fg-16-the-tool-that-wrote-a-model-file-has-no-property) | noted |
| Tokenizer properties | `ai_AIPackage` | [FG-34](sbom-format-gaps-ai-models.md#fg-34-no-relationship-marks-a-configuration-or-tokenizer-file-of-a-model) | noted |
| A directory content identifier (a digest of a file set) | package | [FG-33](sbom-format-gaps-ai-models.md#fg-33-no-element-says-a-directory-is-the-model) | noted |
| Intended use, input description and output description, apart | `ai_AIPackage` | [FG-3](sbom-format-gaps.md#fg-3-ai_informationaboutapplication-is-read-as-intended-use-preprocessing-and-io) | noted |
| The reference data a detection was made against | relationship or tool result | [FG-41](sbom-format-gaps-model-provenance.md#fg-41-no-property-names-the-reference-set-a-match-was-made-in) | noted |
| A record count | `dataset_DatasetPackage` | [FG-12](sbom-format-gaps.md#fg-12-a-datasets-record-count-has-no-property) | noted |
| A byte size | `software_File` or `Artifact` | [FG-9](sbom-format-gaps.md#fg-9-a-file-has-no-size-property) | noted |
| A runtime or interpreter requirement | package | [FG-27](sbom-format-gaps-provenance.md#fg-27-a-packages-python-requirement-has-no-property) | noted |
| Keywords | `software_Package` | [FG-28](sbom-format-gaps-provenance.md#fg-28-a-packages-keywords-have-no-property) | noted |
| A long description, or a documentation-file purpose for a readme | package | [FG-29](sbom-format-gaps-provenance.md#fg-29-a-packages-readme-has-no-property) | noted |
| A licence value as written, beside its SPDX reading | declared licence | [FG-6](sbom-format-gaps.md#fg-6-a-licence-value-as-written-has-no-place-beside-its-spdx-reading) | noted |
| How a licence was identified, and how sure | licence relationship | [FG-7](sbom-format-gaps.md#fg-7-how-a-licence-was-identified-and-how-sure-has-no-property) | noted |
| Which `Tool` of `createdUsing` is the generator | `CreationInfo` | [FG-8](sbom-format-gaps.md#fg-8-createdusing-cannot-say-which-tool-is-the-generator) | noted |

## Evidence, provenance and absence

| Term | Where | Ledger | Status |
|---|---|---|---|
| A hash's origin (computed, or stated by a named source) | `IntegrityMethod` | [FG-10](sbom-format-gaps.md#fg-10-a-hash-copied-from-a-statement-looks-like-a-computed-one), [FG-11](sbom-format-gaps.md#fg-11-nothing-marks-a-merkle-root-built-partly-from-stated-hashes) | noted |
| An evidence level on a value; an integrity method marked declared or not computed | Core | [FG-13](sbom-format-gaps.md#fg-13-no-property-states-how-sure-a-value-is-or-that-a-hash-was-skipped) | noted |
| A basis for a value a tool derived from another stated value | Core | [FG-43](sbom-format-gaps-ai-models.md#fg-43-a-base-models-version-and-organization-a-converter-guessed) | noted |
| A source outcome on a value or an element | Core | [FG-22](sbom-format-gaps-provenance.md#fg-22-a-values-source-outcomes-have-no-place-beside-it) | noted |
| Why a property is absent, from a closed list of classes | Core | [FG-26](sbom-format-gaps-provenance.md#fg-26-nothing-says-why-a-field-is-absent-or-in-what-class) | noted |
| The settings and defaults a run used | document or its creation | [FG-21](sbom-format-gaps-provenance.md#fg-21-nothing-records-the-settings-and-defaults-a-run-used) | noted |
| An element described elsewhere (a stand-in) | `Artifact` or `ExternalMap` | [FG-18](sbom-format-gaps.md#fg-18-nothing-marks-an-element-as-a-stand-in-for-one-described-elsewhere) | noted |
| A name its source does not state | `Element` `name` | [FG-19](sbom-format-gaps.md#fg-19-nothing-marks-a-package-name-as-a-placeholder) | noted |
| A digest per file of a release | package | [FG-20](sbom-format-gaps.md#fg-20-a-package-element-stands-for-a-release-while-its-digest-is-of-one-file) | noted |
| An archive a package was obtained as, with its own location and hashes | package | [FG-15](sbom-format-gaps.md#fg-15-no-property-says-how-a-packages-archive-was-obtained-and-verified) | noted |
| A syntax for a version control download location | `downloadLocation` | [FG-24](sbom-format-gaps-provenance.md#fg-24-spdx-3-fixes-no-syntax-for-a-version-control-download-location) | noted |

## Not a request to SPDX

These entries need a decision by a mapping's owner, or no change to the format:

- G7 mapping: FG-3 (also above), FG-4 (twenty G7 elements, to group by theme), FG-5.
- FSCT mapping: FG-17.
- No format change: FG-23, FG-25, FG-31, FG-42.
