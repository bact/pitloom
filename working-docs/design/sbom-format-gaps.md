---
Created: 2026-10-21
Last-Modified: 2026-11-28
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
[AGENTS.md](../../AGENTS.md) ("SPDX / Output Specifics").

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
- Proposal: an optional byte size on `software_File` (or on `Artifact`, so a
  package that stands for a file can carry it)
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
  provenance `Method: lfs_pointer` on the file; no SHA-512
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
- Proposal: a `counts` property in SPDX 3.1 [maintainer to add link and
  wording]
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
- Pitloom today: the Pitloom provenance `Annotation` (`fields`) and the
  element `comment` carry `Evidence:` and `Reason:` segments. An omitted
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
- Pitloom today: one provenance record on the main package (the
  `pitloom/1` `fields` Annotation and the `comment`, as the provenance
  settings say), with `Value:` segments for the URLs, the digests, the
  tags and the count, `Evidence: measured_read` beside `Evidence:
  declared` (`Source: PyPI JSON API`) for the two digests, and the release as
  `Source: PyPI JSON API | Value: <version>` (`| Normalized-From: <spelling>`
  when the URL spelled the version differently, `Method: latest-release` when
  it named none)
- Why imprecise: no property for the archive a package was read from as
  distinct from the package, for a digest's evidence level (see FG-10,
  FG-13) or for the reason a distribution was selected
- Proposal: a distribution-artifact element or property on a package
  (an archive with its own location, hashes and their source), and a
  selection-reason or acquisition property, to SPDX 3.1 [maintainer to add
  link and wording]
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
  Pitloom concludes nothing about a dependency), so `COMP-007` reports every
  dependency as `missing`; the `sbom-enrich` skill's FSCT row says this is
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

### FG-18 No relationship marks a file as a model's tokenizer

- Format and version: SPDX 3.0.1, AI and Software profiles
- Element or property: `Relationship` (`contains`, `hasAssociatedFile`
  ...) from an `ai_AIPackage` to a `software_File`; `ai_hyperparameter`
  for the facts
- Fact to record: that `tokenizer.json`, `tokenizer_config.json`,
  `vocab.json`, `merges.txt`, `spiece.model`, `special_tokens_map.json` or
  `added_tokens.json` is the tokenizer of the model, with its digest; and
  the tokenizer's class, algorithm (`BPE`, `WordPiece`, `Unigram`),
  pre-tokenizer, maximum length, vocabulary, merge, added-token and
  special-token counts, and special tokens
- Pitloom today: a `contains` relationship from the model package to each
  tokenizer file's `software_File` (a measured SHA-256 and SHA-512), with the
  comment `Tokenizer files of the model`; each fact an `ai_hyperparameter`
  entry under a `tokenizer.` key prefix (`tokenizer.class`,
  `tokenizer.vocab_size`, ...). The precise record keeps more than is written
- Why imprecise: no relationship or property says "tokenizer"; `contains`
  only says the package holds the file, and a hyperparameter is a training
  setting, not a tokenizer property
- Proposal: a tokenizer relationship or a role for an associated file, and
  a typed tokenizer description (class, algorithm, vocabulary size), to SPDX
  3.1 [maintainer to add link and wording]
- Evidence: `tests/assemble/test_ai_tokenizer.py`,
  `tests/extract/test_tokenizer_facts.py`
- Status: noted
- Date: 2026-11-28

### FG-19 A base model's derivation kind has no property

- Format and version: SPDX 3.0.1, Core and AI profiles (also the 3.1
  development model)
- Element or property: `Relationship` `descendantOf` from an `ai_AIPackage`
  to its base model's `ai_AIPackage`; nearest is the relationship's
  `comment`
- Fact to record: how a model was derived from each base model, as a source
  states it (Hugging Face `base_model_relation` or a `base_model:<kind>:`
  tag: `finetune`, `quantized`, `merge`, `adapter`); and the model a GGUF
  file was converted from (`general.source.url`, `.repo_url`), which states
  no derivation at all
- Pitloom today: one `descendantOf` per base model with the comment
  `base_model_relation:<kind>` when a source states the kind, none when it
  does not; the converted-from model is an `altWebPage` external reference
  (`Source model page`, `Source model repository`) on the model package,
  never a relationship. The precise record keeps the kind per base model
- Why imprecise: `descendantOf` says only that the model derives from the
  other; no property or relationship type says fine-tuned, quantised,
  merged, adapted or converted. The 3.1 development model's `finetunedOn`
  ("the from Element has been finetuned on the to Element(s)", the `to` end
  untyped) could link a fine-tune to its base, but covers no other kind
- Proposal: a derivation-kind property on `descendantOf` (or relationship
  types for quantised, merged, adapter and converted-from), to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: `tests/assemble/test_ai_lineage.py`,
  `tests/extract/ai_model/test_gguf_lineage.py`
- Status: noted
- Date: 2026-11-28

### FG-20 A model family has no property

- Format and version: SPDX 3.0.1, AI profile (checked also against the 3.1
  development model, 2026-11-28: its `AIPackage` adds only
  `isoAutomationLevel`)
- Element or property: `ai_AIPackage`; nearest are `ai_hyperparameter` and
  `ai_typeOfModel`
- Fact to record: the model family as its source states it, with that
  source (GGUF `general.basename`, else a Hugging Face `config.json`
  `model_type`)
- Pitloom today: an `ai_hyperparameter` entry `model_family` (a stated
  `model_family` hyperparameter is kept instead); the provenance names the
  key read. `ai_typeOfModel` is not used for it (FG-2: that list already
  holds two meanings)
- Why imprecise: a hyperparameter is a training setting, not a family
- Proposal: a model-family property on `AIPackage`, to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: `tests/assemble/test_ai_lineage.py`
- Status: noted
- Date: 2026-11-28

### FG-21 `finetunedOn`, `pretrainedOn` and `validatedOn` are not in 3.0.1

- Format and version: SPDX 3.0.1, AI and Dataset profiles (the 3.1
  development model adds all three)
- Element or property: `Relationship` from an `ai_AIPackage` to a
  `dataset_DatasetPackage`; 3.0.1 has `trainedOn` and `testedOn` only
- Fact to record: the precise role of a dataset: fine-tuning, pre-training
  or validation data (a dataset a fine-tune's card names is its
  fine-tuning data, derived from the base model's kind `finetune`)
- Pitloom today: `finetunedOn` and `pretrainedOn` are written as
  `trainedOn` (both are training, so a reader keyed on `trainedOn` keeps the
  edge) with the comment `dataset_role:<role>`; `validatedOn` (neither
  training nor testing) as `other` with a comment naming the role. One
  role-to-type table per SPDX version
  (`assemble/spdx3/dataset.py: ROLE_TO_RELATIONSHIP_V3_0_1`), so 3.1 output
  switches the three roles on without touching extraction
- Why imprecise: the 3.0.1 vocabulary is too coarse; `trainedOn` cannot
  tell fine-tuning from pre-training
- Proposal: none needed for 3.1 (the types exist there); Pitloom adds a 3.1
  table when it writes 3.1
- Evidence: `tests/assemble/test_spdx3_dataset_relationships.py`,
  `tests/assemble/test_enrich_readme_lineage.py`
- Status: noted
- Date: 2026-11-28

### FG-22 No relationship type says two models share weights

- Format and version: SPDX 3.0.1, Core and AI profiles (also the 3.1
  development model)
- Element or property: `Relationship` between two `ai_AIPackage` elements;
  nearest are `descendantOf` and `other` with a `comment`
- Fact to record: a Model Provenance Kit finding that a model and another
  share weights (`weights_agree`, `Confirmed Match`), with its scores; the
  kit proves the shared weights, not which model came from which, and an
  `exact` match can be the same model
- Pitloom today: when the other model is a base model the model declares, a
  second `descendantOf` to it under the kit's `CreationInfo` (the declared
  direction, corroborated); otherwise a relationship `other` whose comment
  starts `shares-weights-with`, then the verification, decision, match
  kinds and scores in a fixed order, to a stub package for the other model.
  Never a `descendantOf` the kit did not corroborate. The precise record
  keeps every candidate, confirmed or not (`pitloom.core.provenance_finding`)
- Why imprecise: no relationship type states shared weights (a similarity
  without a direction); `other` with a comment is the nearest true mapping.
  The scores are confidence values, which no property holds either (FG-13)
- Proposal: a relationship type for shared weights (or a weight-similarity
  relationship with a score property), to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: `tests/assemble/test_ai_provenance_kit.py`,
  `tests/fixtures/provenance-kit/`
- Status: noted
- Date: 2026-11-28

### FG-23 A Model Provenance Kit report states no digest of the weights

- Format and version: mapping Model Provenance Kit 1.2.0 report (`compare`
  and `scan --json`) to SPDX 3.0.1; a gap in the report format, not in SPDX
- Element or property: the kit's `model_info.model_path`, `model_a` and
  `model_b`; SPDX `verifiedUsing` on the model package, which Pitloom fills
  from the model file it reads itself
- Fact to record: which bytes a kit finding is about: the digest of each
  weight file the kit examined, so a finding can be bound to the model
  package's own `verifiedUsing`
- Pitloom today: binds a report by its subject only (the model's Hugging
  Face id, or the directory of its file), records the report file's SHA-256
  in the provenance (`Value: sha256:<hex>`) and in the kit's annotation,
  and never writes the subject's path to the SBOM; the user docs say to
  keep the report beside the model it describes
- Why imprecise: the report names its subject by a typed path or id only;
  the same path can hold other weights by the time Pitloom reads it, and
  nothing in the report can show it
- Proposal: a digest of each weight file examined (and the reference
  model's full Hub id and revision) in the kit's JSON output, to the kit's
  maintainers (working-docs/design/model-provenance-kit.md section 7)
- Evidence: `tests/fixtures/provenance-kit/README.md` (the captured
  reports), `tests/enrich/provenance_kit/test_binding.py`
- Status: noted
- Date: 2026-11-28
