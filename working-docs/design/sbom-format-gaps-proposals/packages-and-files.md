---
Created: 2026-12-21
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Proposals to SPDX: packages, files and datasets

See also: [README.md](README.md) (what Pitloom is, how to read a proposal,
the summary table), [ai-model-files.md](ai-model-files.md) (facts of a
model file).

Facts of a Python package, its distribution files and its dependencies,
and of files and datasets, that SPDX 3.0.1 has no precise term for.

## Byte size

- **Fact**: the size in bytes of a file or a package: measured (Pitloom
  reads every file it hashes), or stated by a Git LFS pointer for content
  not read.
- **SPDX 3.0.1**: no property on `software_File`, `software_Package` or
  `ai_AIPackage`. [`dataset_datasetSize`][dsize-301] is on
  `dataset_DatasetPackage` only.
- **SPDX 3.1-dev**: covered: [`byteSize`][bytesize-31]
  (`xsd:nonNegativeInteger`, 0..1) on [`SoftwareArtifact`][swart-31], so
  on files and on every package class, aligned with DCAT `byteSize`;
  `datasetSize` is deprecated in its favour. Added as `artifactSize` by
  spdx-3-model pull request [#966][pr966], renamed by [#1463][pr1463].
  Whether a size was measured or declared (an LFS pointer) is the
  [evidence level](evidence-and-provenance.md#evidence-level-of-a-value)
  proposal.
- **Proposed**: nothing more.
- **Pitloom today**: a Git LFS pointer's size in the `Hash` comment
  (`Git LFS pointer oid; content not read; size N bytes`); a measured
  size nowhere.
- **Ledger**: [FG-9][fg9] ([GitHub][fg9-gh]).

## Dataset record count

- **Fact**: the number of records or items a dataset states.
- **SPDX 3.0.1**: none. [`dataset_datasetSize`][dsize-301] is "measured in
  bytes"; a count written there would be a false size.
- **SPDX 3.1-dev**: none merged. An open upstream proposal adds
  `itemCount`, `tokenCount` and `contentDuration` beside `byteSize`
  ([spdx-3-model #1258][is1258], pull request [#1259][pr1259]); it would
  cover this.
- **Proposed**: support for #1258 and #1259; nothing new.
- **Motivation**: #1258 cites the EU AI Act template for the public
  summary of training content, which asks for sizes in tokens, items and
  duration.
- **Pitloom today**: not recorded.
- **Ledger**: [FG-12][fg12] ([GitHub][fg12-gh]).

## Access mode of a data file

- **Fact**: whether code reads a data file (an AI model file), writes it,
  or both, as a static scan of the code finds, without a claim about when
  (build or run).
- **SPDX 3.0.1**: [`hasDataFile`][rel-301] has no direction of access.
  `hasInput` and `hasOutput` are from a `Build`, and `generates` says the
  code made the file; a static scan knows neither.
- **SPDX 3.1-dev**: no change.
- **Proposed**: an access-mode property on a file relationship
  (*accessMode*: `read`, `write`, `readWrite`, `unknown`), or read and
  write data-file relationship types that imply no lifecycle stage.
- **Pitloom today**: `hasDataFile` in a `LifecycleScopedRelationship`
  with `scope` `runtime`, the access in the comment (`read access`,
  `write access`, `read and write access`, `unknown access`).
- **Ledger**: [FG-14][fg14] ([GitHub][fg14-gh]).

## Distribution archive and file digests

- **Fact**: a package is a release (a name and a version) distributed as
  several files (wheels and an sdist), each with its own digest; Pitloom
  downloads one of them, checks it against the digest the index states,
  and knows why it chose that file and whether the release is yanked.
- **SPDX 3.0.1**: partly covered:
  [`hasDistributionArtifact`][rel-301] ("The `from` Element is distributed
  as an artifact in each `to` Element (e.g. an RPM or archive file)") from
  the package to one element per file, each with its own `verifiedUsing`
  [`Hash`][hash-301]. In 3.0.1 only a `software_Package` has
  `software_downloadLocation`; in 3.1-dev it moves to
  [`SoftwareArtifact`][swart-31], so a file element can carry its own
  URL. Not covered: that a digest was stated by the index rather than
  computed (the [hash origin](evidence-and-provenance.md#hash-origin)
  proposal), why a file was chosen, and a release's status (yanked, and
  why).
- **SPDX 3.1-dev**: as above.
- **Proposed**: an *acquisitionReason* or selection note on the
  distribution relationship, and a status property on a package or a
  distribution file (a yanked file: [PEP 592][pep592]; per release and per
  file in the [PyPI JSON API][pypi-json], with `yanked_reason`).
- **Pitloom today**: the file URL as the package's
  `software_downloadLocation` and one file's digest as the package's
  `verifiedUsing`; a yanked file's status and reason as text in
  `software_sourceInfo`; no element per distribution file. Using
  `hasDistributionArtifact` is Pitloom's work to do.
- **Ledger**: [FG-15][fg15] ([GitHub][fg15-gh]), [FG-20][fg20]
  ([GitHub][fg20-gh]).

A candidate in SPDX 3.0.1 already (digest shortened):

```json
[
  {
    "type": "software_File",
    "spdxId": "https://example.org/spdx/file-wheel",
    "name": "requests-2.32.3-py3-none-any.whl",
    "verifiedUsing": [
      {"type": "Hash", "algorithm": "sha256", "hashValue": "70761cfe..."}
    ]
  },
  {
    "type": "Relationship",
    "spdxId": "https://example.org/spdx/rel-5",
    "from": "https://example.org/spdx/package-requests",
    "relationshipType": "hasDistributionArtifact",
    "to": ["https://example.org/spdx/file-wheel"]
  }
]
```

## Version control download location

- **Fact**: the repository a Git fetch cloned, the commit read and the
  folder taken.
- **SPDX 3.0.1**: [`software_downloadLocation`][dl-301] is an
  `xsd:anyURI` with no syntax for a version control location;
  [`ExternalRefType`][extref-301] `vcs` names a repository, not a commit
  and a folder.
- **SPDX 3.1-dev**: no change.
- **Proposed**: restore the SPDX 2.3 syntax as a stated form of
  `downloadLocation`. [SPDX 2.3.1, section 7.7][spdx23-dl] gives it as
  `<vcs_tool>+<transport>://<host_name>[/<path_to_repository>][@<revision_tag_or_branch>][#<sub_path>]`.
  pip uses a similar form, with the folder as `#subdirectory=<path>`
  ([pip VCS support][pip-vcs]).
- **Pitloom today**: `git+https://<host>/<path>@<commit>`, with
  `#subdirectory=<folder>` for a folder, in `software_downloadLocation`, and
  the commit as an `externalIdentifier` of type `swhid`.
- **Ledger**: [FG-24][fg24] ([GitHub][fg24-gh]).

## Runtime requirement

- **Fact**: the Python versions a project declares it supports (Core
  Metadata `Requires-Python`).
- **SPDX 3.0.1**: none; a `dependsOn` names an element, not a version
  range of an interpreter.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a property on a package for a runtime or interpreter
  requirement (*runtimeRequirement*: a runtime name and a version
  range).
- **Motivation**: [Core Metadata][core-metadata] `Requires-Python`; the
  same holds for Node.js `engines` and others.
- **Pitloom today**: read for its own checks, not written.
- **Ledger**: [FG-27][fg27] ([GitHub][fg27-gh]).

## Keywords

- **Fact**: the keywords a project declares (Core Metadata `Keywords`), or
  a dataset's.
- **SPDX 3.0.1**: no keyword property in any profile (checked in the
  3.0.1 bindings).
- **SPDX 3.1-dev**: no change.
- **Proposed**: *keyword* (`xsd:string`, 0..*) on `Artifact` or on
  `SoftwareArtifact`.
- **Motivation**: [Core Metadata][core-metadata] `Keywords`; DCAT
  `dcat:keyword` for datasets.
- **Pitloom today**: read and not written, for packages and datasets.
- **Ledger**: [FG-28][fg28] ([GitHub][fg28-gh]).

## Long description

- **Fact**: a project's readme, the long description it publishes.
- **SPDX 3.0.1**: largely covered:
  [`description`][desc-301] is "a detailed description of the Element"
  and [`summary`][summary-301] "a short description", so a project's
  one-line summary fits `summary` and its readme text `description`.
  [`hasDocumentation`][rel-301] can link the package to the readme file
  (with [`SoftwarePurpose`][purpose-301] `documentation`), though not
  say that it is *the* readme.
- **SPDX 3.1-dev**: no change.
- **Proposed**: none. Moving the one-line summary to `summary` and the
  readme to `description` is Pitloom's mapping to change.
- **Motivation**: [Core Metadata][core-metadata] `Summary` and
  `Description`.
- **Pitloom today**: the one-line summary in `description`; the readme
  read and not written.
- **Ledger**: [FG-29][fg29] ([GitHub][fg29-gh]).

## Dependency constraint

- **Fact**: the requirement a project declares for a dependency, as
  written: its version range (`requests>=2.0`), its environment marker
  (`python_version < "3.11"`).
- **SPDX 3.0.1**: [`dependsOn` and `hasOptionalDependency`][rel-301] say
  that a dependency exists, not on which versions or under which
  condition.
- **SPDX 3.1-dev**: no change.
- **Proposed**: properties on a dependency relationship, a version
  range (*versionConstraint*) and a condition (*condition*), in the
  ecosystem's own syntax.
- **Motivation**: [dependency specifiers][dep-spec] (PEP 508).
- **Pitloom today**: the version chosen in `software_packageVersion`;
  extras in the relationship's comment; the requirement text not written.
- **Ledger**: [FG-31][fg31] ([GitHub][fg31-gh]).

[rel-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Vocabularies/RelationshipType/
[dsize-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Dataset/Properties/datasetSize/
[hash-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Classes/Hash/
[dl-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Software/Properties/downloadLocation/
[extref-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Vocabularies/ExternalRefType/
[purpose-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Software/Vocabularies/SoftwarePurpose/
[desc-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Properties/description/
[summary-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Properties/summary/
[bytesize-31]: https://github.com/spdx/spdx-3-model/blob/develop/model/Software/Properties/byteSize.md
[swart-31]: https://github.com/spdx/spdx-3-model/blob/develop/model/Software/Classes/SoftwareArtifact.md
[pr966]: https://github.com/spdx/spdx-3-model/pull/966
[pr1463]: https://github.com/spdx/spdx-3-model/pull/1463
[is1258]: https://github.com/spdx/spdx-3-model/issues/1258
[pr1259]: https://github.com/spdx/spdx-3-model/pull/1259
[spdx23-dl]: https://spdx.github.io/spdx-spec/v2.3.1/package-information/#77-package-download-location-field
[pip-vcs]: https://pip.pypa.io/en/stable/topics/vcs-support/
[core-metadata]: https://packaging.python.org/en/latest/specifications/core-metadata/
[dep-spec]: https://packaging.python.org/en/latest/specifications/dependency-specifiers/
[pep592]: https://peps.python.org/pep-0592/
[pypi-json]: https://docs.pypi.org/api/json/
[fg9]: ../sbom-format-gaps.md#fg-9-a-file-has-no-size-property
[fg9-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-9-a-file-has-no-size-property
[fg12]: ../sbom-format-gaps.md#fg-12-a-datasets-record-count-has-no-property
[fg12-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-12-a-datasets-record-count-has-no-property
[fg14]: ../sbom-format-gaps.md#fg-14-hasdatafile-does-not-distinguish-read-access-from-write-access
[fg14-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-14-hasdatafile-does-not-distinguish-read-access-from-write-access
[fg15]: ../sbom-format-gaps.md#fg-15-no-property-says-how-a-packages-archive-was-obtained-and-verified
[fg15-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-15-no-property-says-how-a-packages-archive-was-obtained-and-verified
[fg20]: ../sbom-format-gaps.md#fg-20-a-package-element-stands-for-a-release-while-its-digest-is-of-one-file
[fg20-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-20-a-package-element-stands-for-a-release-while-its-digest-is-of-one-file
[fg24]: ../sbom-format-gaps-provenance.md#fg-24-spdx-3-fixes-no-syntax-for-a-version-control-download-location
[fg24-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-provenance.md#fg-24-spdx-3-fixes-no-syntax-for-a-version-control-download-location
[fg27]: ../sbom-format-gaps-provenance.md#fg-27-a-packages-python-requirement-has-no-property
[fg27-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-provenance.md#fg-27-a-packages-python-requirement-has-no-property
[fg28]: ../sbom-format-gaps-provenance.md#fg-28-a-packages-keywords-have-no-property
[fg28-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-provenance.md#fg-28-a-packages-keywords-have-no-property
[fg29]: ../sbom-format-gaps-provenance.md#fg-29-a-packages-readme-has-no-property
[fg29-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-provenance.md#fg-29-a-packages-readme-has-no-property
[fg31]: ../sbom-format-gaps-provenance.md#fg-31-a-dependencys-declared-requirement-has-no-property
[fg31-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-provenance.md#fg-31-a-dependencys-declared-requirement-has-no-property
