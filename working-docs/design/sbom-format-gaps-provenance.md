---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# SBOM format gaps: the provenance claim model

See also: [sbom-format-gaps.md](sbom-format-gaps.md) (the ledger, its
rules for an entry, and FG-1 to FG-20).

The ledger's entries from FG-21 on, about what the provenance claim model
records that no SPDX 3.0.1 property carries. The rules of an entry are the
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
  (id `<namespace>#RunRecord-1`), statement kind `run`, schema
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
- Pitloom today: nothing written yet; designed as the `source_outcome` list (proposed, not ruled) of a
  `fields/2` statement, one string per source, a `used` source no claim cites
  listed too (PR 2.4); until then an unread model source is a stub with no
  record of the outcome
- Why imprecise: no property lists the sources tried and their outcomes;
  absence of a value cannot state that a source was not read
- Proposal: with FG-13, a way to record a source outcome on a value or an
  element, to SPDX 3.1 [maintainer to add link and wording]
- Evidence: [wiring-step-2/flip.md](provenance-taxonomy/wiring-step-2/flip.md)
  ("PR 2.4: two source outcomes")
- Status: noted
- Date: 2026-12-09

### FG-23 A package's Python requirement has no property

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

### FG-24 A package's keywords have no property

- Format and version: SPDX 3.0.1, Software profile
- Element or property: `software_Package` (the Dataset profile has
  `dataset_keyword`; the Software profile has none)
- Fact to record: the keywords a project declares (`keywords`, Core
  Metadata `Keywords`)
- Pitloom today: read and not written, with no provenance entry (step 4 of
  the claim-model wiring)
- Why imprecise: no property on a software package
- Proposal: a keyword property on `software_Package`, as datasets have
  [maintainer to add link and wording]
- Evidence: as FG-23
- Status: noted
- Date: 2026-12-09

### FG-25 A package's readme has no property

- Format and version: SPDX 3.0.1, Software profile
- Element or property: `software_Package`; nearest: `description` (a
  summary), a `software_File` with a documentation purpose
- Fact to record: the readme a project names (`readme`,
  `long_description`), its file or its text
- Pitloom today: read and not written, with no provenance entry (step 4 of
  the claim-model wiring)
- Why imprecise: no property for a package's long description; listing the
  file as documentation loses that it is the project's readme
- Proposal: a long-description property, or a documentation-file purpose
  for the readme [maintainer to add link and wording]
- Evidence: as FG-23
- Status: noted
- Date: 2026-12-09
