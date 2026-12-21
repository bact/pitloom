---
Created: 2026-12-17
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# SBOM format gaps: what a comparison of model weights finds

See also: [sbom-format-gaps.md](sbom-format-gaps.md) (the ledger, its
rules for an entry, and FG-1 to FG-20),
[sbom-format-gaps-ai-models.md](sbom-format-gaps-ai-models.md) (the
entries about model files and directories) and
[../implementation/model-claims-replay/slice-8.md](../implementation/model-claims-replay/slice-8.md)
(the slice that writes these facts).

The ledger's entries about what a run of Cisco's Model Provenance Kit
(`--provenance-scan`) finds, kept here because the ledger's other pages
are near their size limit. The rules of an entry are the ledger's. The
numbers start at FG-40: those before it are left to the slices of the
model claims replay that land first.

### FG-40 No relationship says two models share weights

- Format and version: SPDX 3.0.1, Core and AI profiles
- Element or property: `Relationship` from an `ai_AIPackage` to the
  `ai_AIPackage` of another model. Nearest: `descendantOf` and
  `ancestorOf` (both state a direction), `hasVariant` (a variant of the
  same model)
- Fact to record: that the weights of the model match those of a named
  model, by a tool's measure, with no statement of which came from which
- Measured basis: the Model Provenance Kit compares the weights (a
  similarity score per reference model, a `Matched`/`Not Matched`
  verdict); it measures similarity only, not which model came from which
- Pitloom today: `relationshipType` `other` with the `comment`
  `weight match: sharesWeightsWith` (the proposed type after a prefix a
  tool can match; one row of `WEIGHT_MATCH_EDGES` in
  `src/pitloom/assemble/spdx3/model_matches.py`, on the table shape the
  derivations and dataset roles share, its proposed column holding
  `sharesWeightsWith`), to a stub package of the matched model; none
  when the match is the declared base model (its `descendantOf` stands,
  and the claim says the weights agree). The precise record is the claim
  under `base_model_match` in the model's provenance (the tool, the
  technique, the scores in `Note`) and
  `pitloom.core.ai_metadata.AiModelMetadata.weight_matches`
- Why imprecise: `other` says nothing a consumer can act on without the
  comment; `descendantOf` would state a direction the comparison does not
  prove
- Proposal: `sharesWeightsWith`, a symmetric relationship type: "the
  weights of the `from` Element match those of each `to` Element, by a
  measure that states no direction" (owner ruling 2026-12-21); SPDX 3.0.1
  output keeps `other` plus the comment until a version has it
  [maintainer to add link]
- Evidence: `tests/assemble/test_ai_weight_match.py`,
  `tests/assemble/test_relationship_consistency.py`
- Status: noted
- Date: 2026-12-17; proposal and comment 2026-12-21

### FG-41 No property names the reference set a match was made in

- Format and version: SPDX 3.0.1, Core and AI profiles
  (`simplelicensing_licenseListVersion` does this for a licence
  expression only)
- Element or property: none on a `Relationship`, an `ai_AIPackage` or a
  `Tool`. Nearest unused: a `Tool` element per data set (a data set is no
  tool)
- Fact to record: which fingerprint database the kit matched the weights
  in (its name and a digest), since the same model scanned with another
  database can match another model, or none
- Pitloom today: the claim key `Reference` on the scan's claim in the
  model's provenance comment and annotation
  (`deep-signals-v2 sha256:<hex>`, or `catalog sha256:<hex>`); nothing on
  the relationship
- Why imprecise: the fact is in Pitloom's own provenance statement only,
  which no other SPDX consumer reads
- Proposal: a property for the reference data of a detection, on the
  relationship or on a tool-result element, to SPDX 3.1 [maintainer to
  add link and wording]
- Evidence: `tests/enrich/provenance_kit/test_kit_reference.py`,
  `tests/enrich/provenance_kit/test_enricher.py`
- Status: noted
- Date: 2026-12-17

### FG-42 A stated configuration value the weights contradict is not recorded

- Format and version: SPDX 3.0.1, AI profile; Pitloom's `conflict/1`
  statement
- Element or property: `ai_hyperparameter` (one value per name); a
  `conflict/1` record needs two claims of one field
- Fact to record: that `config.json` states a value (`num_hidden_layers`,
  `vocab_size`) and the weights show another, as the kit lists under
  `config_inconsistent`
- Pitloom today: one `WARNING:` (`model-config-conflict`) naming the keys;
  nothing in the document. Slice 8 writes no claim for a `config.json`
  value (slice 4 does), so there is no kept claim for a conflict record
  to stand beside
- Why imprecise: the finding is on stderr only
- Proposal: a `conflict/1` record per key, the stated value kept, once
  both sides are claims: the `config.json` value and a claim Pitloom
  records itself of the same field (a layer count it reads from the
  weights); the kit's list alone stays a `WARNING:` (owner, 2026-12-21);
  no format change needed
- Evidence: `tests/enrich/provenance_kit/test_enricher.py`
- Status: noted
- Date: 2026-12-17
