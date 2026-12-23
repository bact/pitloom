---
Created: 2026-10-21
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# SBOM format gaps: what a standard cannot record precisely

See also: [roadmap.md](roadmap.md),
[generation-gaps-extraction-and-recording.md](generation-gaps-extraction-and-recording.md)
(this ledger holds the recording gaps; the ladder of ways to record one),
[g7-honesty-and-non-recordable.md](g7-honesty-and-non-recordable.md) (the G7
view and the honesty rules),
[external-references-to-review.md](external-references-to-review.md),
[AGENTS.md](../../AGENTS.md) ("SPDX / Output Specifics"),
[sbom-format-gaps-provenance.md](sbom-format-gaps-provenance.md) (FG-21
on: the entries of the provenance claim model, then later entries),
[sbom-format-gaps-proposals/](sbom-format-gaps-proposals/README.md) (the
SPDX terms the entries ask for, grouped for upstream proposals).

The ledger of places where an SBOM format (SPDX today, CycloneDX when Pitloom
writes it) or a mapping to a standard cannot record something precisely. It is
the input to change proposals to those standards: review it, group the
entries, write the proposal, and note the outcome here.

## When to add an entry

Add one in the same change, whenever Pitloom meets a mismatch or a gap that
makes it impossible to record a fact precisely:

- the format has no property for the fact;
- a property exists but its meaning is broader, narrower or different, so
  Pitloom would have to stretch it, or does and says so;
- one property holds two meanings that a reader cannot tell apart;
- a mapping (G7, BSI, CISA, FSCT, NTIA, a checker rule) reads a different
  property than the format's own semantics call for;
- a required value has no way to say "not known" or "known to be none";
- a vocabulary term is too coarse (an enumeration, a relationship type, an
  agent type).

Not an entry: a limit of Pitloom's extraction (data the source does not
carry), a Pitloom bug, a checker bug. Those go in
[known-bugs.md](known-bugs.md) or the extractor's design doc. If unsure
whether it is a format gap, add the entry and say so.

Never work around a gap silently. The honesty rules still apply: the SBOM
records the weaker form and says so (a comment, a provenance annotation), and
the entry names that.

## Entry template

```text
### FG-<n> <short title>

- Format and version: SPDX 3.0.1 | CycloneDX 1.x | mapping <name>
- Element or property: the class and property, or the standard's element id
- Fact to record: what Pitloom knows and cannot record precisely
- Pitloom today: what it writes instead, and how the SBOM says so
- Why imprecise: no property / wrong meaning / two meanings / ...
- Proposal: the change that would fix it (new property, new enumeration
  value, a profile, a clarified definition), to which standard or mapping
- Evidence: the doc, test, rule id or example that shows it
- Status: noted | to propose | proposed (link) | accepted | declined
- Date: YYYY-MM-DD
```

Number entries in order of discovery, never reuse a number, and keep a
declined or fixed entry with its outcome.

## Entries

### FG-1 A parameter count has no property

- Format and version: SPDX 3.0.1, AI profile
- Element or property: `ai_AIPackage`; nearest is `ai_hyperparameter`
- Fact to record: a model's parameter count, and what it counts (stored tensor
  elements of a file, or a Hub total)
- Pitloom today: an `ai_hyperparameter` entry `parameters`, with a package
  comment that it is a count of elements, not a hyperparameter
- Why imprecise: a hyperparameter is a training setting; a size is not
- Proposal: a typed model-size property (count, and what is counted), or a
  clarified use of `ai_hyperparameter`
- Evidence: [g7-honesty-and-non-recordable.md](g7-honesty-and-non-recordable.md)
- Status: noted
- Date: 2026-10-21

### FG-2 Model type and architecture share one list

- Format and version: SPDX 3.0.1 / G7 mapping (MDL-009.2)
- Element or property: `ai_typeOfModel`
- Fact to record: the model type, and separately its architecture
- Pitloom today: the architecture is appended to `ai_typeOfModel` after the
  type, as the mapping names that property
- Why imprecise: one list holds two meanings that a reader cannot tell apart
- Proposal: a separate architecture property, or a structured value
- Evidence: [g7-honesty-and-non-recordable.md](g7-honesty-and-non-recordable.md)
- Status: noted
- Date: 2026-10-21

### FG-3 `ai_informationAboutApplication` is read as intended use, preprocessing and I/O

- Format and version: mapping (G7 MDL-006.4, MDL-010.4, SLP-008.3) to SPDX 3.0.1
- Element or property: `ai_informationAboutApplication`
- Fact to record: an input/output signature is not an intended-use statement
  or a modality
- Pitloom today: a model's signature is written there when the file states it;
  the rules read the property's presence, not its content
- Why imprecise: one free-text property carries three meanings in the mapping
- Proposal: separate properties for intended use, input description and
  output description, or a clarified mapping
- Evidence: [g7-honesty-and-non-recordable.md](g7-honesty-and-non-recordable.md)
  ("Presence is not meaning")
- Status: noted
- Date: 2026-10-21

### FG-4 Twenty G7 elements have no SPDX 3.0.1 property

- Format and version: SPDX 3.0.1 against G7 SBOM for AI 2026
- Element or property: the mapping rows whose comment starts `GAP`
  (`g7ai2026-to-spdx30.sssom.tsv`); five more elements are catalogue-only
  (INF-001, SP-003, SP-004, KPI-001, KPI-002)
- Fact to record: what each element asks for
- Pitloom today: recorded only where the honesty doc lists a recording, else
  not recorded
- Why imprecise: no native field
- Proposal: group the rows by theme (data provenance, training, infrastructure,
  security, KPIs) and propose properties or profile extensions per theme
- Evidence: [g7-honesty-and-non-recordable.md](g7-honesty-and-non-recordable.md),
  [g7-ai-sbom-coverage.md](g7-ai-sbom-coverage.md)
- Status: to propose
- Date: 2026-10-21

### FG-5 A dataset's publisher and its originator are different roles

- Format and version: mapping (G7 DP-006.1) to SPDX 3.0.1
- Element or property: `dataset_DatasetPackage` `originatedBy`, `suppliedBy`
- Fact to record: who published a dataset, which a Hub dataset owner is
- Pitloom today: `publishedBy`; the rule reads `originatedBy`, so it stays
  missing (an owner is not shown to be the originator)
- Why imprecise: the mapping treats the two roles as one
- Proposal: decide with the mapping's owner whether `publishedBy` counts, or
  add a way to state "publisher, originator unknown"
- Evidence: [roadmap-backlog.md](roadmap-backlog.md) ("G7 dataset creator")
- Status: noted
- Date: 2026-10-21

### FG-6 A licence value as written has no place beside its SPDX reading

- Format and version: SPDX 3.0.1, Licensing and SimpleLicensing profiles
- Element or property: `hasDeclaredLicense` to one `AnyLicenseInfo`;
  `simplelicensing_LicenseExpression`
- Fact to record: the author wrote `Apache2`; the SBOM's `Apache-2.0` is a
  resolver's reading of it, not the author's spelling
- Pitloom today: the expression, with the value as written in the
  provenance `comment` and `Annotation` (`Normalized-From`)
- Why imprecise: no property; declared-as-text plus concluded-as-expression
  would stretch "concluded" and lose the declared id
- Proposal: an optional "as written" string on a declared licence (or on the
  relationship)
- Evidence: [license-resolution-categories.md](license-resolution-categories.md)
- Status: noted
- Date: 2026-10-26

### FG-7 How a licence was identified, and how sure, has no property

- Format and version: SPDX 3.0.1
- Element or property: `hasDeclaredLicense`/`hasConcludedLicense`
  `Relationship`; nearest is `simplelicensing_licenseListVersion`
- Fact to record: the method (exact, alias, name, text detection), the tool
  and data version, and whether an `-or-later`/`-only` qualifier was stated
  or inferred
- Pitloom today: `Method: licenseid_resolution`, `Resolution-1` and
  `Expansion-1` (the whole value; per operand in
  [licence-resolution-provenance.md](licence-resolution-provenance.md)),
  `Tool` in the provenance `comment` and `Annotation`
- Why imprecise: no property; the List version alone does not say how
- Proposal: identification method and confidence on the licence
  relationship, from a small vocabulary
- Evidence: [license-resolution-categories.md](license-resolution-categories.md)
- Status: noted
- Date: 2026-10-26

### FG-8 `createdUsing` cannot say which Tool is the generator

- Format and version: SPDX 3.0.1
- Element or property: `CreationInfo.createdUsing` (`Tool`, 0..*), the
  `usesTool` relationship
- Fact to record: which Tool generated the SBOM, and which Tools that
  generator used (a licence resolver, a model reader)
- Pitloom today: one `Tool` "Pitloom" (more only when a caller sets
  `tools`, e.g. Lumina); no order is defined for the list
- Why imprecise: `createdUsing` is an unordered list of equals; a reader
  cannot tell the generator from a helper
- Proposal (design): the generator alone in `createdUsing`; each Tool it
  used hangs from it by `usesTool` (Pitloom, then LicenseID). A convention,
  not a property
- Evidence: [license-resolution-categories.md](license-resolution-categories.md)
- Status: noted
- Date: 2026-10-26

### FG-9 A file has no size property

- Format and version: SPDX 3.0.1, Software profile
- Element or property: `software_File`; nearest is `dataset_datasetSize`,
  on `dataset_DatasetPackage` only
- Fact to record: the size in bytes a Git LFS pointer states for the content
  it stands in for (the content itself was not read); and the measured size
  in bytes (`stat()`) of any file Pitloom hashes, a model file above all (the
  Keras fixture is 19,215 bytes), which a `loom model` SBOM describes by an
  `ai_AIPackage` with no `software_File`
- Pitloom today: the pointer's size only in the `Hash` `comment` ("Git LFS
  pointer oid; content not read; size N bytes"); a model file's size nowhere
  in the SBOM (its SHA-256 and SHA-512 are in `verifiedUsing`)
- Why imprecise: no property, on `software_File`, on `ai_AIPackage` or on
  `Artifact`
- Proposal: an optional byte size on files and packages; the SPDX 3.1-dev
  `byteSize` on `SoftwareArtifact` is one (spdx-3-model #966, #1463)
- Evidence: `tests/assemble/test_document_files_lfs.py`;
  `tests/fixtures/aimodels/details/keras.md` (size listed, not recordable)
- Status: noted
- Date: 2026-10-29 (extended to model files 2026-11-09)

### FG-10 A hash copied from a statement looks like a computed one

- Format and version: SPDX 3.0.1, Core profile
- Element or property: `Hash` in `verifiedUsing`
- Fact to record: the SHA-256 is a Git LFS pointer's `oid`, copied from the
  pointer, not computed from bytes Pitloom read
- Pitloom today: the `oid` as `hashValue`, the `Hash` `comment`, and
  a claim in the `field` map of the provenance Annotation (`Technique:
  pointer-oid | Basis: declared`) on the file; no SHA-512
- Why imprecise: no property says whether a hash was computed or stated, and
  by whom
- Proposal: a hash-origin property (computed / stated by a named source)
- Evidence: `tests/assemble/test_document_files_lfs.py`
- Status: noted
- Date: 2026-10-29

### FG-11 Nothing marks a Merkle root built partly from stated hashes

- Format and version: SPDX 3.0.1, Core profile
- Element or property: the main `software_Package`'s `verifiedUsing` `Hash`
  (a Merkle root over its files' SHA-256)
- Fact to record: some leaves are pointer `oid`s, not digests Pitloom
  computed. The root does not change across `git lfs pull` (an `oid` is the
  content's SHA-256), but it is only as true as the pointers
- Pitloom today: the root's `comment` says it is over the payload files,
  not which leaves were stated
- Why imprecise: no property (see FG-10, one level up)
- Proposal: with FG-10, a way to say a digest is built from stated hashes
- Evidence: `tests/assemble/test_document_files_lfs.py`
  (`test_pull_keeps_the_sha256`)
- Status: noted
- Date: 2026-10-29

### FG-12 A dataset's record count has no property

- Format and version: SPDX 3.0.1, Dataset profile (also 3.1-dev)
- Element or property: `dataset_DatasetPackage`; nearest is
  `dataset_datasetSize`, which is a size in bytes (3.1: `byteSize`)
- Fact to record: the number of records or items a dataset states
- Pitloom today: not recorded. Croissant has no standard key for it
  (`totalItems` is not a Croissant term), and writing a count into
  `dataset_datasetSize` would be a false size in bytes
- Why imprecise: no property
- Proposal: an item count, as the open spdx-3-model issue #1258 and pull
  request #1259 add (`itemCount`); not in 3.1-dev (read 2026-12-21)
- Evidence: `tests/extract/dataset/test_croissant.py`
  (`test_read_croissant_ignores_total_items`),
  `tests/conformance/test_g7ai_dataset_size.py`
- Status: noted
- Date: 2026-10-29

### FG-13 No property states how sure a value is, or that a hash was skipped

- Format and version: SPDX 3.0.1, Core profile (also 3.1-dev)
- Element or property: `verifiedUsing` (`IntegrityMethod`) and any size or
  count property, such as `dataset_datasetSize` (3.1: `byteSize`)
- Fact to record: the evidence level of a value (measured by reading,
  measured from the file system, declared by metadata, a lower bound, not
  measured), and that a hash was deliberately not computed (a file over the
  read cap) and why
- Pitloom today: the Pitloom provenance `Annotation` (`fields/2`, the
  claim records) and the element `comment` (`Metadata provenance/2` line)
  carry `Basis:` and `Reason:` segments. An omitted
  hash is no `Hash` at all, so an element without one reads as "no hash
  known", not "hash skipped over the cap"
- Why imprecise: no property says how a value was obtained, or lets an
  integrity method be marked as declared or not computed; absence cannot
  state a reason
- Proposal: a way to mark an integrity method as declared or not computed
  (with FG-10), and an evidence level on size and count properties, to SPDX
  3.1 [maintainer to add link and wording]
- Evidence: `tests/core/test_loom_dataset_size.py`
- Status: noted
- Date: 2026-10-29

### FG-14 `hasDataFile` does not distinguish read access from write access

- Format and version: SPDX 3.0.1, Core profile
- Element or property: `LifecycleScopedRelationship` with `relationshipType`
  `hasDataFile`
- Fact to record: whether a Python script discovered by static AST scanning
  reads an AI model file, writes it, does both, or passes its path to an
  unknown callable, without claiming build/training vs runtime intention
  (`generates` and `hasInput` imply a build step, which static `open(p, "w")`
  cannot know)
- Pitloom today: `hasDataFile` with `scope: runtime` and the access direction
  in `comment` (`read access`, `write access`, `read and write access` or
  `unknown access`)
- Why imprecise: vocabulary term too coarse; the access direction is only in
  a free-text `comment`
- Proposal: an access-mode qualifier on file relationships, or distinct
  read/write data-file relationship types that do not imply lifecycle stage
- Evidence: [model-usage-ast-scan.md](../implementation/model-usage-ast-scan.md),
  `tests/core/generator/test_generator_model.py`
- Status: noted
- Date: 2026-10-31

### FG-15 No property says how a package's archive was obtained and verified

- Format and version: SPDX 3.0.1, Core and Software profiles
- Element or property: the main `software_Package`; nearest are
  `software_downloadLocation` (a URL, with no digest or how it was chosen)
  and `verifiedUsing` (here the Merkle root over the package's files, not a
  hash of the archive)
- Fact to record: for a wheel or sdist downloaded from a PyPI URL: the
  release page and the file URL it was obtained from, the archive's file
  name, its SHA-256 measured from the bytes and the SHA-256 the index
  declared that it was verified against, why this file was chosen (the
  wheel best matching the running environment, with how many other
  compatible wheels were skipped; the latest release when the URL named
  none), and the release's status (a pre-release, yanked and why)
- Pitloom today: the file URL is the package's
  `software_downloadLocation`, with the index's claim of it and of the
  version on the main package (`download_location`, `version`; `Rule:
  latest` when the URL named no version, `Rule: running-environment` for a
  wheel picked among several); a version the URL spelled otherwise is the
  run record's `asked`. Not recorded, as no element holds the value: the
  release page, the archive's file name, its two SHA-256 values (the
  download is still verified against the declared one), the wheel's tags,
  the count of wheels passed over, and the release's status and yank
  reason (said on stderr only, where a line exists)
- Why imprecise: no property for a digest's evidence level (see FG-10,
  FG-13), the reason a distribution was selected or a release's status.
  The archive itself fits SPDX 3.0.1 `hasDistributionArtifact` to an
  element of its own, not used yet (corrected 2026-12-21)
- Proposal: a selection-reason or acquisition property and a release
  status, to SPDX [maintainer to add link and wording]
- Evidence: `tests/assemble/test_generate_pypi_provenance.py`
- Status: noted
- Date: 2026-11-10

### FG-16 The tool that wrote a model file has no property

- Format and version: SPDX 3.0.1, AI and Software profiles
- Element or property: `ai_AIPackage`; nearest are `comment`, a `Tool`
  element with a `generates` relationship, and `CreationInfo.createdUsing`
  (which names the tool that wrote the SPDX element, not the model file)
- Fact to record: the exporter or converter that wrote the model file and
  its version, as the file names them (ONNX `producer_name`,
  `producer_version`: `pytorch`, `tf2onnx`, `skl2onnx`), which is neither
  the model's producer (`originatedBy`) nor, for a converter, its framework
- Pitloom today: a line of the package `comment`, `Model file written by:
  <tool> <version>`, with `writing_tool` provenance naming the field
- Why imprecise: no property for the tool that serialised an artefact; a
  `Tool` with `generates` would claim the tool made the model, not only the
  file
- Proposal: a serialising-tool property on a software artefact (name,
  version, its source), to SPDX 3.1 [maintainer to add link and wording]
- Evidence: `tests/assemble/test_ai_package_comment.py`
- Status: noted
- Date: 2026-11-21

### FG-17 FSCT counts only a concluded licence, and a dependency's is declared

- Format and version: mapping FSCT 2024 (Framing Software Component
  Transparency) to SPDX 3.0.1
- Element or property: FSCT `COMP-007` License, mapped to
  `hasConcludedLicense` only (not `NoAssertionLicense`)
- Fact to record: a dependency's licence, read from its installed
  metadata, its licence files or its PyPI record: the originator's
  statement
- Pitloom today: since #569, `hasDeclaredLicense` (asserter-licence.md:
  Pitloom concludes nothing about a dependency, except the member of a
  licence family its metadata names, FG-46), so `COMP-007` reports every
  other dependency as `missing`; the `sbom-enrich` skill's FSCT row says this is
  expected, not a defect in the SBOM
- Why imprecise: the mapping reads FSCT's licence element as concluded
  only, so it undercounts declared licences
- Proposal: decide whether FSCT accepts a declared licence for `COMP-007`;
  if so, map it to `hasDeclaredLicense` or either relationship (the user
  owns the mapping)
- Evidence: `skills/sbom-enrich/references/minimum-elements.md` (FSCT
  table), `tests/fixtures/conformance/fsct3-expected.tsv`
- Status: noted (trade-off accepted by the user, 2026-11-28)
- Date: 2026-11-28

### FG-18 Nothing marks an element as a stand-in for one described elsewhere

- Format and version: SPDX 3.0.1
- Element or property: `ai_AIPackage` (the `to` of a `descendantOf`)
- Fact to record: the package is a stub for a base model the document does
  not describe (a name from the model card, no content read), not the
  model's own package
- Pitloom today: every stub carries an `ExternalRef` whose `comment` is
  `Base model repository` (`core.model_stub.BASE_MODEL_REF_COMMENT`), with
  the repository as `altWebPage` locator when the card states a Hub id or a
  URL, and with no type and no locator otherwise; the ID registry reads
  that comment to leave the stub out
- Why imprecise: no property; a comment string is a convention only
  Pitloom reads, and an `ExternalRef` with no locator refers to nothing.
  The mark is all that identifies a stub (`is_base_model_stub` does not read
  the graph, so not that the package is the `to` of a `descendantOf`): an
  SBOM from elsewhere whose real model package carries that comment loses
  that model's registry entry (its id is not pinned), silently but for a
  `DEBUG` line. One guard: a package that states a digest (`verifiedUsing`)
  is never a stub, since a stub's content was never read
- Proposal: a way to state that an element is described elsewhere (an
  `ExternalMap` entry to the base model's own SBOM when one is known), or
  a "reference only" flag on `Artifact`, to SPDX
- Evidence: `tests/assemble/test_ai_base_model.py`,
  `tests/id_registry/test_hub_model_identity.py`
- Status: noted
- Date: 2026-12-02

### FG-19 Nothing marks a package name as a placeholder

- Format and version: SPDX 3.0.1
- Element or property: `software_Package` `name` (the document's root)
- Fact to record: the wheel or sdist states no name (no `Name` header, a
  blank one or the legacy `UNKNOWN`); `unknown` is Pitloom's placeholder
- Pitloom today: names the package `unknown` and writes it no
  `software_packageUrl` (a placeholder is no PyPI project); `loom id import`
  reads a root package named `unknown` (PEP 503) with no PURL as the
  placeholder and leaves it out (`core.document.placeholder_identity`);
  since step 4 of the claim-model wiring the package's provenance marks the
  name (`"stand_in": {"name": "stand-in-name"}`), a Pitloom record, not a
  property of the format
- Why imprecise: no property; the absence of a PURL is the only mark. Any
  root package named `unknown` (as PEP 503 compares it) or with no name,
  and with no PURL, is read as a placeholder and not imported: one that
  really is named `unknown` but states no version, or the root of a
  third-party SBOM that writes no PURL. A PURL is a known identity, however
  the name is spelt (a directory project named `UNKNOWN` has one)
- Proposal: a way to state that an element's name is unknown, not stated
  by its source (or `name` left out of a package), to SPDX
- Evidence: `tests/id_registry/test_registry_import_placeholder.py`
- Status: noted
- Date: 2026-12-03

### FG-20 A package element stands for a release while its digest is of one file

- Format and version: SPDX 3.0.1
- Element or property: `software_Package` `verifiedUsing` (a `Hash`)
- Fact to record: a dependency package is a release (a name and a
  version), and a lock or the index lists one digest for each file of
  it (many wheels and an sdist); the digest is of one of those files
- Pitloom today: states the digest of one file (a wheel first, then the
  lowest file name) as the package's; the claim's location names the file
  entry used (ruled 2026-12-09, no conflict record, no `tie-break`:
  [wiring-step-5/questions.md](provenance-taxonomy/wiring-step-5/questions.md),
  question Q3)
- Why imprecise: a reader takes the digest as the package's, though
  another file of the release has another digest. Pitloom's mapping, not
  the format (corrected 2026-12-21): SPDX 3.0.1 `hasDistributionArtifact`
  relates the package to an element per file, each with its own digest
- Proposal: none to SPDX; write each file with `hasDistributionArtifact`
  (not built)
- Evidence: [wiring-step-5/hashes.md](provenance-taxonomy/wiring-step-5/hashes.md)
  (H1, H2)
- Status: noted
- Date: 2026-12-09

### FG-21 to FG-31

New in this change, recorded in
[sbom-format-gaps-provenance.md](sbom-format-gaps-provenance.md) (the run
record's settings and defaults; a value's source outcomes), to keep this page
within its size; the numbering goes on there.
FG-23 (a download location that names a repository or a home page) and
FG-24 (no syntax for a version control download location), FG-25 (a wheel's
name has no one spelling), FG-26 (nothing says why a field is absent) and
FG-27 to FG-29 (a package's Python requirement, keywords and readme, which
no property holds) are there too, and FG-30 (a model file's framework)
and FG-31 (a dependency's declared requirement).

FG-32 (no relationship marks a file as another serialisation of a model),
FG-33 (no element says a directory is the model), FG-34 (no relationship
marks a configuration or tokenizer file of a model), FG-36 (a `hasVariant`
does not say "the same model in another format"), FG-37 (a model's runtime
requirements), FG-38 (a model's state, on-device training inputs and
functions), FG-39 (a model file's format and format version), FG-43 (a base
model's version and organization a converter guessed), FG-44 (a dataset's
fine-tuning, pretraining or validation role has no type) and FG-45 (SPDX
cannot say how a model derives from its base) are in
[sbom-format-gaps-ai-models.md](sbom-format-gaps-ai-models.md).
FG-40 to FG-42 (what a comparison of model weights finds) are in
[sbom-format-gaps-model-provenance.md](sbom-format-gaps-model-provenance.md).

### FG-46 No licence expression says "some licence of this family"

- Format and version: SPDX 3.0.1, and the SPDX licence expression syntax
- Element or property: `simplelicensing_LicenseExpression`; a relationship
  between two licences
- Fact to record: a package states a family of licences (`BSD License`, a
  trove classifier), not which one; its licence file is one of them
- Pitloom today: the family is a `LicenseRef-loom-text-<hash>` with its name
  as text, `hasDeclaredLicense`; the member (`BSD-3-Clause`) is
  `hasConcludedLicense`, with `Narrowed-From: BSD License` in the
  provenance of that relationship
- Why imprecise: a consumer sees two unlike licences; that one is of the
  other is only in a comment and an Annotation of Pitloom's own schema
- Proposal: a relationship from a licence to its family, or registered
  `LicenseRef-` ids for the classifier families
- Evidence:
  [licence-families-built.md](../implementation/licenseid/licence-families-built.md)
- Status: noted
- Date: 2026-12-23
