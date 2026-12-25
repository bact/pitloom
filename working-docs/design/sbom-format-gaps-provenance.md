---
Created: 2026-12-09
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# SBOM format gaps: the provenance claim model

See also: [sbom-format-gaps.md](sbom-format-gaps.md) (the ledger, its
rules for an entry, and FG-1 to FG-20).

The ledger's entries from FG-21 on: FG-21 and FG-22 about what the
provenance claim model records that no SPDX 3.0.1 property carries, and
from FG-23 on others met in the wiring steps, kept here because the
ledger's main page is near its size limit. The rules of an entry are the
ledger's.

### FG-21 Nothing records the settings and defaults a run used

- Format and version: SPDX 3.0.1
- Element or property: `SpdxDocument` (nearest: `CreationInfo` `comment`,
  `createdUsing`; neither has a structured form)
- Fact to record: the settings in force in the run that changed what the
  SBOM holds (`dataset_hash_size`, `model_extract_size`, `model_reader`:
  `all` or `safe-only`, `size_number_limit`: `fixed`), also those that could
  not act on the route, and the defaults a value has when it has no entry of
  its own (a hash with no entry was measured by Pitloom: asserter `sbom-tool`,
  method `derived`, technique `content-hash`, basis `measured`, for the
  element types in `applies_to`: `file`, `model`)
- Pitloom today: one `Annotation` on the `SpdxDocument` in every SBOM built
  (id `<namespace>#Annotation-run-1`), statement kind `run`, schema
  `https://bact.github.io/pitloom/provenance/run/1`; a merge folds a run
  record equal to the merged document's and keeps a differing one with a
  `scope` (`namespace`, `element`); the loom library's fragment has no
  `SpdxDocument` and none
- Why imprecise: no property carries run settings or defaults, so a reader
  of a bare SBOM cannot tell an absent hash from one skipped by a setting,
  nor the basis of a hash that has no entry
- Proposal: a way to attach tool settings and per-type defaults to a
  document or its creation (for example a structured creation property), to
  SPDX 3.1 [maintainer to add link and wording]
- Evidence: [wiring-step-2/flip.md](provenance-taxonomy/wiring-step-2/flip.md)
  (the run record, RR-1 to RR-8)
- Status: noted
- Date: 2026-12-09

### FG-22 A value's source outcomes have no place beside it

- Format and version: SPDX 3.0.1
- Element or property: any element property filled from a source Pitloom
  tried (nearest: `comment`, an `Annotation`)
- Fact to record: what became of each source consulted for a value: used,
  refused, a reader not run (`reader-not-run`, paired with the setting
  `model_reader`) or over a limit (`over-model-extract-size`), so a missing
  value says which source was not read and why
- Pitloom today: written for two cases only (PR 2.4): a model file over
  `max-model-extract-bytes` and a model file whose reader is not run, as a
  string in the `source_outcome` list (ruled by the owner, 2026-12-09) of the model's
  `fields/2` statement and a `Source outcome/1:` line of its comment; on the element, not on a value
  (every other unread or failed source still records nothing, and no `used`
  source is listed yet)
- Why imprecise: no property lists the sources tried and their outcomes;
  absence of a value cannot state that a source was not read
- Proposal: with FG-13, a way to record a source outcome on a value or an
  element, to SPDX 3.1 [maintainer to add link and wording]
- Evidence: [wiring-step-2/flip.md](provenance-taxonomy/wiring-step-2/flip.md)
  ("PR 2.4: two source outcomes")
- Status: noted
- Date: 2026-12-09

### FG-23 A download location that names a repository or a home page

- Format and version: SPDX 3.0.1, Software profile (perhaps only
  Pitloom's mapping: unsure whether a format gap, so entered, as the
  ledger's rules ask; SPDX has `externalRef` of type `vcs` for a
  repository)
- Element or property: `software_downloadLocation` of a
  `software_Package`, an AI package or a `dataset_DatasetPackage`
- Fact to record: where the artefact the element describes can be
  downloaded, told apart from where the project's source or home page is
- Pitloom today (read 2026-12-09): the main package gets the project URL
  labelled `Source`, else `Homepage`
  (`src/pitloom/assemble/spdx3/_document_main_package.py`, line 84; set
  at line 111); an installed dependency its core metadata `Download-URL`,
  else a project URL labelled `download`
  (`src/pitloom/assemble/spdx3/deps_installed.py`, lines 430 to 434); a
  dataset the `download_url` its reader gives
  (`src/pitloom/assemble/spdx3/dataset.py`, lines 89 and 90): a Hub
  dataset page stated in a card or composed from a bare id
  (`src/pitloom/core/hub_dataset_id.py`, lines 114 and 120), a GGUF
  dataset's repository URL (`extract/ai_model/_gguf_datasets.py`), a
  Croissant `url` (`extract/dataset/croissant.py`, line 177)
- Ruled for one route (owner, 2026-12-09, step 6 question Q6 of
  [wiring-step-6/questions.md](provenance-taxonomy/wiring-step-6/questions.md)):
  on the PyPI address route the download location is the exact file URL
  fetched (PR 6.2; not built). The owner's words: "in the end the SBOM
  has to describe actual artifact". On the Git route it holds the
  commit (FG-24)
- Why imprecise: a repository or home page URL is where a project
  lives, not a download of the artefact the element describes; a reader
  cannot tell which of the two the property holds
- Proposal (planned work, not ruled beyond the PyPI address route; the
  owner asked to note the distinction and a potential update in the
  other places): review each writer above by the same test (does the URL
  give the artefact the element describes?); the project `Source` URL
  could become an `externalRef` of type `vcs`. Related: FG-20 (a
  package stands for a release; one file's URL, like one file's digest,
  is of one file of it)
- Evidence: the code lines above; [roadmap.md](roadmap.md)
- Status: noted
- Date: 2026-12-09

### FG-24 SPDX 3 fixes no syntax for a version control download location

- Format and version: SPDX 3.0.1
- Element or property: `software_downloadLocation`
- Fact to record: the repository a Git fetch cloned, the commit read and
  the folder taken
- Pitloom today: the Git route writes
  `git+https://<host>/<path>@<commit>#subdirectory=<folder>` (the PURL
  Annex B and pip syntax) beside an `externalIdentifier` of type `swhid`
  (owner, 2026-12-09, step 6 question Q8 of
  [wiring-step-6/questions.md](provenance-taxonomy/wiring-step-6/questions.md);
  built 2026-12-23)
- Why imprecise: the property's definition gives no format for a
  version control location, so a reader cannot rely on parsing it; the
  `swhid` holds the commit and repository in a typed form, not the folder.
  A model file's own name has no place in the syntax (the element's `name`
  has it), and a repository whose commit ids are SHA-256 gets no `swhid`
  (`swh:1:rev:` holds a SHA-1)
- Proposal: a stated syntax for a version control download location, to
  SPDX
- Evidence: [source.md](provenance-taxonomy/source-revision.md#where-spdx-3-can-hold-a-git-commit-read-2026-11-22)

### FG-25 A wheel's name has no one spelling

- Format and version: PEP 427 file names, as a source outcome's
  `Container` (a string in an Annotation)
- Fact to record: the wheel that holds a model file
- Pitloom today: the name rebuilt from the wheel's own metadata, its
  compressed tags sorted (PR 2.4); an index may publish the same wheel
  with its tags in another order (auditwheel's) or case, or a build tag
  `07` for `7`, so the two strings differ for one wheel
- Why imprecise: a compressed tag set is a set written as a string; no
  rule fixes its order, so string equality does not tell wheels apart
- Proposal: compare as the ecosystem does (name, version, build, the set
  of tags); in SBOM terms, a typed reference to the archive rather than
  its name
- Evidence: [wiring-step-2/flip-source-outcome.md](provenance-taxonomy/wiring-step-2/flip-source-outcome.md)
- Status: noted
- Date: 2026-12-09

### FG-26 Nothing says why a field is absent, or in what class

- Format and version: SPDX 3.0.1 and 3.1 (read in the bindings)
- Element or property: none general; nearest: `security_justificationType`
  (closed list `VexJustificationType`) and the free texts
  `security_impactStatement`, `security_actionStatement` and
  `security_statusNotes`, all of VEX
- Fact to record: why a field has no value or no source (a file over a
  size cap, a library missing, a file outside the project, a host
  refused), and the class of that reason (`fault`, `limit`, `policy`,
  `denied`, `reference`, `unable`, `inconclusive`; names ruled)
- Pitloom today: the reason is recorded in the claim and source-outcome
  records of an Annotation, with its class beside it (owner, 2026-12-09,
  Q12 of step 9)
- Why imprecise: justification exists in SPDX only for a vulnerability
  status; no property of the core or software profiles says why a
  property is absent, so a reader needs the Annotation and Pitloom's own
  terms
- Proposal: a general "why this property is absent" with a closed class
  list, to SPDX [maintainer to add link and wording]
- Evidence: [wiring-step-9/questions-12-to-18.md](provenance-taxonomy/wiring-step-9/questions-12-to-18.md)
  (Q12); [reason.md](provenance-taxonomy/reason.md)
- Status: noted
- Date: 2026-12-09

### FG-27 A package's Python requirement has no property

- Format and version: SPDX 3.0.1, Software profile
- Element or property: `software_Package`; nearest: none (a `dependsOn`
  relationship names packages, not an interpreter range)
- Fact to record: the Python versions a project declares it supports
  (`requires-python`, `python_requires`, Core Metadata `Requires-Python`)
- Pitloom today: read for its own checks and not written; since step 4 of
  the claim-model wiring no provenance entry and no conflict record names
  it (an entry is about a value the SBOM holds)
- Why imprecise: no property
- Proposal: a property for a runtime or interpreter requirement of a
  package, to SPDX [maintainer to add link and wording]
- Evidence: [wiring-step-4/questions.md](provenance-taxonomy/wiring-step-4/questions.md)
  (Q8, point 2)
- Status: noted
- Date: 2026-12-09

### FG-28 A package's keywords have no property

- Format and version: SPDX 3.0.1, Software profile
- Element or property: `software_Package`; no profile has a keyword
  property, in 3.0.1 or 3.1-dev (corrected 2026-12-21)
- Fact to record: the keywords a project declares (`keywords`, Core
  Metadata `Keywords`)
- Pitloom today: read and not written, with no provenance entry (step 4 of
  the claim-model wiring)
- Why imprecise: no property on a software package
- Proposal: a keyword property on `Artifact`, for packages and datasets
  [maintainer to add link and wording]
- Evidence: as FG-27
- Status: noted
- Date: 2026-12-09

### FG-29 A package's readme has no property

- Format and version: SPDX 3.0.1, Software profile
- Element or property: `software_Package` `description` ("a detailed
  description"; `summary` is "a short description"); `hasDocumentation`
  to the readme file (corrected 2026-12-21)
- Fact to record: the readme a project names (`readme`,
  `long_description`), its file or its text
- Pitloom today: read and not written, with no provenance entry (step 4 of
  the claim-model wiring)
- Why imprecise: Pitloom's mapping, not the format: the one-line summary
  goes in `description`, where `summary` fits it and `description` fits
  the readme; only "this file is the readme" has no term
- Proposal: none to SPDX; map the summary to `summary` and the readme to
  `description` (not built)
- Evidence: as FG-27
- Status: noted
- Date: 2026-12-09

### FG-30 A model file's framework has no property

- Format and version: SPDX 3.0.1, AI and Software profiles (read in the
  bindings: no `ai_*` or `software_*` property for either; `framework` is
  only a `SoftwarePurpose` value)
- Element or property: `ai_AIPackage`; none
- Fact to record: two values a model reader finds in the file: the
  framework that wrote it (`framework`: Safetensors `format`, CRFsuite
  magic, Keras) and that framework's version (`framework_version`: Keras
  `keras_version`, PT2 `torch_version`); the file format's version is
  written now (FG-39)
- Pitloom today: kept in `AiModelMetadata`, written nowhere, and with no
  provenance entry (owner's ruling, question Q3 of wiring step 3: an entry
  only for a value the SBOM holds); until then each had an entry citing
  where it was read
- Why imprecise: no property
- Proposal: the framework and its version, on `ai_AIPackage` or a
  software artefact, beside the format of FG-39, to SPDX 3.1
  [maintainer to add link and wording]
- Evidence: [wiring-step-3/claims.md](provenance-taxonomy/wiring-step-3/claims.md)
  ("Goes (question Q3)"); `docs/ai-model-formats-fields.md` (the last table)
- Status: noted
- Date: 2026-12-09

### FG-31 A dependency's declared requirement has no property

- Format and version: SPDX 3.0.1, Software profile
- Element or property: `software_Package` and the `dependsOn` or
  `hasOptionalDependency` relationship to it (nearest: the relationship's
  `comment`, which holds the extras only)
- Fact to record: the requirement a project declares for a dependency, as
  written: its version range (`requests>=2.0`), its marker
  (`python_version < "3.11"`), a direct reference's URL
- Pitloom today: the version chosen (an exact pin, the lock's, the
  environment's) in `software_packageVersion` with a `version` claim; the
  extras in the edge's comment; the requirement text itself no longer
  written (step 5 of the claim-model wiring dropped the
  `declared_constraint` entry: an entry is about a value the SBOM holds)
- Why imprecise: no property for a version constraint or an environment
  marker of a dependency relationship
- Proposal: a constraint property on a dependency relationship (a version
  range and a condition), to SPDX [maintainer to add link and wording]
- Evidence: [wiring-step-5/questions.md](provenance-taxonomy/wiring-step-5/questions.md)
  ("Settled by a page", `declared_constraint`);
  [wiring-step-4/questions.md](provenance-taxonomy/wiring-step-4/questions.md)
  (Q8, point 2, the rule for every area)
- Status: noted
- Date: 2026-12-09

### FG-46 No licence expression says "some licence of this family"

- Format and version: SPDX 3.0.1, and the SPDX licence expression syntax
- Element or property: `simplelicensing_LicenseExpression`; a relationship
  between two licences
- Fact to record: a package states a family of licences (`BSD License`, a
  trove classifier), not which one; its licence file is one of them
- Pitloom today: the family is a `LicenseRef-loom-text-<hash>` with its name
  as text, `hasDeclaredLicense`; the member (`BSD-3-Clause`) is
  `hasConcludedLicense`, with a claim of `BSD License` beside the member's
  in the provenance of the package
- Why imprecise: a consumer sees two unlike licences; that one is of the
  other is only in a comment and an Annotation of Pitloom's own schema
- Proposal: a relationship from a licence to its family, or registered
  `LicenseRef-` ids for the classifier families
- Evidence:
  [licence-families-built.md](../implementation/licenseid/licence-families-built.md)
- Status: noted
- Date: 2026-12-23

### FG-47 No property holds a value another source states

- Format and version: SPDX 3.0.1
- Element or property: every property with one value (`name`,
  `software_packageVersion`, `description`, `software_homePage`); a list
  such as `originatedBy`, where a second entry says "also", not "or"
- Fact to record: two of a project's metadata files state the field
  differently; one value is kept, by a rule, and the other is known
- Pitloom today: the property has the value kept; every value, with its
  source, its `status` and the `rule`, is in an `Annotation` whose
  `statement` is Pitloom's JSON (`conflict/2`)
- Why imprecise: a consumer that does not read that schema sees one value
  and no sign that it was disputed
- Proposal: a way to state a property's rejected value and why it was
  rejected, to SPDX [maintainer to add link and wording]
- Evidence:
  [metadata-conflicts-as-built.md](provenance-taxonomy/wiring-step-8/metadata-conflicts-as-built.md)
- Status: noted
- Date: 2026-12-24

### FG-48 No string can hold a file name that is not UTF-8

- Format and version: SPDX 3.0.1 (JSON-LD), and CycloneDX 1.x (JSON)
- Element or property: `software_File` `name`, and every string that
  repeats it (a model's name, its PURL, provenance, an `spdxId`)
- Fact to record: a file's name is a sequence of bytes on POSIX and in a
  tar archive, and these bytes are not UTF-8
- Pitloom today: each undecodable byte is written as the six characters
  `\udcXX` (`XX` the byte in hex), with a `WARNING:` (`text-malformed`);
  digests are of the content, and an ID registry file does not take the name
- Why imprecise: no property holds bytes, and nothing marks the text as an
  escape, so a file literally named with those six characters has the same
  `name`; the two stay separate elements, and the export says so when both
  are in one graph
- Proposal: to SPDX, an optional byte form of a file name (percent-encoded
  or base64), beside `name`
- Evidence: `tests/test_undecodable_name_routes.py`
- Status: noted
- Date: 2026-12-24

### FG-49 `publishedBy` is not for a dataset

- Format and version: SPDX 3.0.1 and the 3.1-dev model, Core profile
- Element or property: `RelationshipType` `publishedBy`
- Fact to record: who published a `dataset_DatasetPackage`
- Pitloom today: `publishedBy` from the dataset to an Agent
  (`add_dataset_creator_agent`, `src/pitloom/assemble/spdx3/dataset.py`); the
  SBOM does not say it departs from the definition
- Why imprecise: wrong meaning. The released 3.0.1 prose defines
  `publishedBy` for a `from` Vulnerability, so this is Pitloom's departure;
  no shape of 3.0.1 refuses it, the 3.1 draft's rule does
- Proposal: Pitloom could write the dataset's `originatedBy`, a property of
  every Artifact, as it does for a model. To SPDX: widen `publishedBy` to any
  Artifact, or name the property a dataset's publisher goes in (see FG-5)
- Evidence: [validator-limits.md](../implementation/validator-limits.md),
  `tests/test_spdx31_relationship_ends.py`
- Status: noted
- Date: 2026-12-25

### FG-50 `hasInput` is not from a dataset

- Format and version: SPDX 3.0.1 and the 3.1-dev model, Core profile
- Element or property: `RelationshipType` `hasInput`
- Fact to record: a `loom.run` made an output dataset from input datasets
- Pitloom today: `hasInput` from the output `dataset_DatasetPackage` to the
  inputs (`_loom_active_run.py`); no Build element is written
- Why imprecise: wrong meaning. The 3.0.1 prose says the `from` of
  `hasInput` is a Build. The 3.1 draft's prose says "`from` Element", while
  its rule still asks for a Build, DefinedProcess or Action
- Proposal: Pitloom could write `descendantOf` from the output to the inputs,
  or `generates` from an input to the output: neither needs a Build, and
  `descendantOf` is what it writes for a model made from a model. To SPDX:
  make the draft's prose and rule for `hasInput` agree
- Evidence: [validator-limits.md](../implementation/validator-limits.md),
  `tests/test_spdx31_relationship_ends.py`
- Status: noted
- Date: 2026-12-25
