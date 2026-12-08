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
- Pitloom today: written for two cases only (PR 2.4): a model file over
  `max-model-extract-bytes` and a model file whose reader is not run, as a
  string in the `source_outcome` list (proposed, not ruled) of the model's
  `fields/2` statement and a `source_outcome` entry of its
  `Metadata provenance/2:` comment line; on the element, not on a value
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
