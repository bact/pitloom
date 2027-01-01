---
Created: 2026-12-21
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Proposals to SPDX: evidence, provenance, licences and creation

See also: [README.md](README.md) (what Pitloom is, how to read a proposal,
the summary table), [packages-and-files.md](packages-and-files.md) (the
facts these qualify).

How sure a value is and where it came from, why a value is absent, which
element stands in for another, and the licence and creation facts that
SPDX 3.0.1 states without their basis. Pitloom records all of these in its
own provenance `Annotation`; none has an SPDX property.

## Hash origin

- **Fact**: a digest was copied from a statement, not computed from bytes
  read: a Git LFS pointer's `oid` is the SHA-256 of content not
  downloaded ([Git LFS pointer specification][lfs-spec]); a package
  index states a file's digest. A digest built over such digests (a
  Merkle root over a package's files) is only as true as they are.
- **SPDX 3.0.1**: a [`Hash`][hash-301] has `algorithm`, `hashValue` and
  `comment`; nothing says who produced the value or how.
- **SPDX 3.1-dev**: no change.
- **Proposed**: an origin property on [`IntegrityMethod`][im-301]
  (*hashOrigin*: `computed`, or `stated` with the stating source, an
  `Element` or a URI), and for a digest of digests, whether any input was
  stated.
- **Pitloom today**: the `oid` as `hashValue` with the comment
  `Git LFS pointer oid; content not read; size N bytes`, and a claim in
  its provenance annotation with technique `pointer-oid` (taken from a
  pointer file's `oid`) and basis `declared` (stated, not measured).
- **Ledger**: [FG-10][fg10] ([GitHub][fg10-gh]), [FG-11][fg11]
  ([GitHub][fg11-gh]).

Today:

```json
{
  "type": "Hash",
  "algorithm": "sha256",
  "hashValue": "4d7a2146...",
  "comment": "Git LFS pointer oid; content not read; size 1048576 bytes"
}
```

## Evidence level of a value

- **Fact**: how a value was obtained: measured by reading, measured from
  the file system, declared by metadata (and by whom), a lower bound, or
  not measured and why (a hash skipped for a file over a size cap); and,
  a special case, a value a tool derived from another stated value (a
  GGUF converter writes a base model's `version` `2` from the name
  `microsoft/phi-2`, and the organisation `Mistralai` from `mistralai`).
- **SPDX 3.0.1**: no property on any value. A skipped hash is no `Hash`
  at all, which reads as "no hash known".
- **SPDX 3.1-dev**: no change.
- **Proposed**: a small Core vocabulary of evidence levels (*measured*,
  *declared*, *derived*, *lowerBound*, *notMeasured*) that can qualify a
  property value or an `IntegrityMethod`, with an optional source and
  reason. Whether SPDX qualifies single property values at all (it has no
  reification of a value today) is the first question.
- **Motivation**: the GGUF specification defines the keys
  `general.base_model.count` and `general.base_model.{id}.*` but not how
  a converter fills them ([GGUF specification][gguf-source]); llama.cpp's
  converter fills them from the base model id in the source
  model's card, taking the version from a fragment of the name and
  title-casing the owner as the organisation
  ([gguf-py `metadata.py`][gguf-py-meta]).
- **Pitloom today**: claims with `Basis:` and `Reason:` in its provenance
  comment and annotation.
- **Ledger**: [FG-13][fg13] ([GitHub][fg13-gh]), [FG-43][fg43]
  ([GitHub][fg43-gh]).

## Source outcomes and reasons for absence

- **Fact**: what became of each source consulted for a value (used,
  refused, a reader not run, over a size limit), and why a property has
  no value, in a class (`fault`, `limit`, `policy`, `denied`,
  `reference`, `unable`; names ruled).
- **SPDX 3.0.1**: absence states nothing. The nearest terms are narrow:
  [`security_justificationType`][just-301] for a VEX status only;
  [`NoAssertionElement`][noassert-301] and `NoneElement` wherever the
  value is an `Element` (a relationship's `to`, with
  [`completeness`][compl-301]). `NoAssertionElement` folds three reasons
  (not determinable, not attempted, withheld) into one value and does not
  say which.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a general "why this property is absent" statement
  (property name, reason class from a closed list, free-text reason) on
  an element.
- **Pitloom today**: source outcomes (`refused`, `partial`, `failed`) of the
  model files, licence files, lock entries, Hub requests and other sources that
  gave nothing or not all, with the reason and its class, in its provenance
  comment and annotation; a source that was used is not listed.
- **Ledger**: [FG-22][fg22] ([GitHub][fg22-gh]), [FG-26][fg26]
  ([GitHub][fg26-gh]).

## Run settings

- **Fact**: the settings of the generating run that changed what the SBOM
  holds (size caps, which model readers ran), and the defaults that apply
  to a value with no entry of its own (a hash with no provenance entry
  was computed by the generator).
- **SPDX 3.0.1**: [`CreationInfo`][ci-301] has a `comment` only; no
  structured place for a tool's settings.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a structured settings property on `CreationInfo` or on
  the `Tool` in `createdUsing` (*toolSetting*, a `DictionaryEntry` list).
- **Pitloom today**: one run-record `Annotation` on the `SpdxDocument`.
- **Ledger**: [FG-21][fg21] ([GitHub][fg21-gh]).

## Stand-in element

- **Fact**: a package is a stub for an element the document does not
  describe (a base model named by a model card, no content read).
- **SPDX 3.0.1**: [`ExternalMap`][extmap-301] needs only
  `externalSpdxId` (`definingArtifact` and `locationHint` are optional).
  It declares an id defined outside the document, so it replaces a local
  element rather than marking one, and cannot carry the stub's name,
  version or `ExternalRef`. Nothing marks a local element as a reference
  only.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a "reference only" flag on `Artifact` (illustrative
  *isReferenceOnly*, `xsd:boolean`), or a way to give an `ExternalMap`
  entry a name and a locator.
- **Pitloom today**: an `ExternalRef` with the comment
  `Base model repository` on the stub.
- **Ledger**: [FG-18][fg18] ([GitHub][fg18-gh]).

## Name not stated

- **Fact**: the source states no name; the element's name is a
  placeholder (`unknown`).
- **SPDX 3.0.1**: [`name`][name-301] is optional on `Element` but
  required (1..1) on a [`software_Package`][pkg-301] and a `software_File`
  by their class definitions (the published SHACL shapes do not enforce
  it; the [SPDX Lite profile][lite-301] also lists it as mandatory). It
  has no "not stated" value.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a way to say a name is not stated by its source: a
  `NOASSERTION`-like value for `name`, or a flag marking the name given
  as a placeholder.
- **Pitloom today**: the name `unknown`, no `software_packageUrl`, and a
  provenance mark `stand-in-name`.
- **Ledger**: [FG-19][fg19] ([GitHub][fg19-gh]).

## Licence as written

- **Fact**: the author wrote `Apache2`; the SBOM's `Apache-2.0` is a
  resolver's reading of it.
- **SPDX 3.0.1**: [`simplelicensing_LicenseExpression`][le-301] holds the
  expression only; declared-as-text plus concluded-as-expression would
  stretch "concluded" and lose the declared reading.
- **SPDX 3.1-dev**: no change.
- **Proposed**: an optional as-written string on a declared licence or
  on its relationship (*declaredText*).
- **Pitloom today**: the expression, with the value as written in its
  provenance comment and annotation.
- **Ledger**: [FG-6][fg6] ([GitHub][fg6-gh]).

## Licence identification method

- **Fact**: how a licence was identified (exact id, alias, name, text
  match), by which tool and data version, and whether an `-or-later` or
  `-only` qualifier was stated or inferred.
- **SPDX 3.0.1**: [`simplelicensing_licenseListVersion`][llv-301] names
  the List version, not the method.
- **SPDX 3.1-dev**: no change.
- **Proposed**: an identification method and a confidence on the licence
  relationship, from a small vocabulary.
- **Pitloom today**: the claim's method and technique and its `Resolution`
  steps, in its provenance comment and annotation.
- **Ledger**: [FG-7][fg7] ([GitHub][fg7-gh]).

## Generator among creation tools

- **Fact**: which `Tool` generated the SBOM, and which tools that
  generator used (a licence resolver, a model reader).
- **SPDX 3.0.1**: [`createdUsing`][cu-301] is an unordered list of equals.
- **SPDX 3.1-dev**: no change.
- **Proposed**: a convention, not a property: the generator alone in
  `createdUsing`, each tool it used linked from it by `usesTool`.
- **Pitloom today**: one `Tool`, Pitloom.
- **Ledger**: [FG-8][fg8] ([GitHub][fg8-gh]).

[hash-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Classes/Hash/
[im-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Classes/IntegrityMethod/
[just-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Security/Properties/justificationType/
[noassert-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Individuals/NoAssertionElement/
[compl-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Properties/completeness/
[ci-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Classes/CreationInfo/
[cu-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Properties/createdUsing/
[extmap-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Classes/ExternalMap/
[name-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Properties/name/
[lite-301]: https://spdx.github.io/spdx-spec/v3.0.1/annexes/spdx-lite/
[pkg-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Software/Classes/Package/
[le-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/SimpleLicensing/Classes/LicenseExpression/
[llv-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/SimpleLicensing/Properties/licenseListVersion/
[lfs-spec]: https://github.com/git-lfs/git-lfs/blob/main/docs/spec.md
[gguf-source]: https://github.com/ggml-org/ggml/blob/master/docs/gguf.md#source-metadata
[gguf-py-meta]: https://github.com/ggml-org/llama.cpp/blob/master/gguf-py/gguf/metadata.py
[fg6]: ../sbom-format-gaps.md#fg-6-a-licence-value-as-written-has-no-place-beside-its-spdx-reading
[fg6-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-6-a-licence-value-as-written-has-no-place-beside-its-spdx-reading
[fg7]: ../sbom-format-gaps.md#fg-7-how-a-licence-was-identified-and-how-sure-has-no-property
[fg7-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-7-how-a-licence-was-identified-and-how-sure-has-no-property
[fg8]: ../sbom-format-gaps.md#fg-8-createdusing-cannot-say-which-tool-is-the-generator
[fg8-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-8-createdusing-cannot-say-which-tool-is-the-generator
[fg10]: ../sbom-format-gaps.md#fg-10-a-hash-copied-from-a-statement-looks-like-a-computed-one
[fg10-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-10-a-hash-copied-from-a-statement-looks-like-a-computed-one
[fg11]: ../sbom-format-gaps.md#fg-11-nothing-marks-a-merkle-root-built-partly-from-stated-hashes
[fg11-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-11-nothing-marks-a-merkle-root-built-partly-from-stated-hashes
[fg13]: ../sbom-format-gaps.md#fg-13-no-property-states-how-sure-a-value-is-or-that-a-hash-was-skipped
[fg13-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-13-no-property-states-how-sure-a-value-is-or-that-a-hash-was-skipped
[fg18]: ../sbom-format-gaps.md#fg-18-nothing-marks-an-element-as-a-stand-in-for-one-described-elsewhere
[fg18-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-18-nothing-marks-an-element-as-a-stand-in-for-one-described-elsewhere
[fg19]: ../sbom-format-gaps.md#fg-19-nothing-marks-a-package-name-as-a-placeholder
[fg19-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps.md#fg-19-nothing-marks-a-package-name-as-a-placeholder
[fg21]: ../sbom-format-gaps-provenance.md#fg-21-nothing-records-the-settings-and-defaults-a-run-used
[fg21-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-provenance.md#fg-21-nothing-records-the-settings-and-defaults-a-run-used
[fg22]: ../sbom-format-gaps-provenance.md#fg-22-a-values-source-outcomes-have-no-place-beside-it
[fg22-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-provenance.md#fg-22-a-values-source-outcomes-have-no-place-beside-it
[fg26]: ../sbom-format-gaps-provenance.md#fg-26-nothing-says-why-a-field-is-absent-or-in-what-class
[fg26-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-provenance.md#fg-26-nothing-says-why-a-field-is-absent-or-in-what-class
[fg43]: ../sbom-format-gaps-ai-models.md#fg-43-a-base-models-version-and-organization-a-converter-guessed
[fg43-gh]: https://github.com/bact/pitloom/blob/main/working-docs/design/sbom-format-gaps-ai-models.md#fg-43-a-base-models-version-and-organization-a-converter-guessed
