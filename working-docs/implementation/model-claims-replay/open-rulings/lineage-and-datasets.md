---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: lineage and datasets

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

14 points, R-08 to R-21. Quick confirmations of built defaults come first.

### R-08 Card relation recorded on no edge

When a card states `base_model_relation`, names no base, and every base the SBOM
draws already has a relation, or none is drawn (#776), is the claim still
recorded?

- Built: Yes: the claim is kept on no edge with a Note (`...not applied: each
  base has a relation` or `...no base model drawn`), and the dataset role it
  implies still follows. The ruling named the first case only; the second was
  added so no claim is dropped.
- Suggested alternative: Drop the claim in the second case, or in both.
- Effect on output: One claim and its enrichment field fewer; no edge changes.
- Source: [derivation mapping
  3a](../derivation-mapping.md#3a-a-card-relation-with-no-card-base-owner-ruling-2026-12-21-option-c)

Ruling:

### R-09 A card stating no base model

Does `base_model: []` put the card's relation on no edge, the file's bases
included?

- Built: Yes: the claim is kept with the Note `the card states no base model`.
- Suggested alternative: Apply the relation to the file's bases, as for an
  absent `base_model`.
- Effect on output: A `derivation:` comment on the file's edges against none.
- Source: [derivation mapping
  3a](../derivation-mapping.md#3a-a-card-relation-with-no-card-base-owner-ruling-2026-12-21-option-c)

Ruling:

### R-10 Two Hub relation tags for one base

When the card states no relation and two tags give one stated base two
relations, is the first tag's relation kept, with an INFO and a `conflict/1`
record?

- Built: Yes: first tag in the Hub's order, one INFO per model
  (`base-relation-tags`), one record per base.
- Alternative: Drop both relations, no comment.
- Effect on output: The `descendantOf` comment and one conflict Annotation
  against none.
- Source: [derivation mapping
  5](../derivation-mapping.md#5-a-hub-tag-naming-no-stated-base-question-4)

Ruling:

### R-11 Unknown card relation word

Should a card `base_model_relation` outside the four Hub words stay ignored
silently?

- Built: Ignored silently: an absent fact, not a read failure.
- Suggested alternative: A coded INFO naming the word.
- Effect on output: One stderr line; the SBOM does not change.
- Source: [derivation mapping
  6](../derivation-mapping.md#6-unknown-card-relation-words)

Ruling:

### R-12 Fragment amends the relation edge

After #777, should `loom enrich` write the amended `descendantOf` instead of the
`field-not-recordable/fragment-relation` WARNING for a base the model file
draws?

- Built: The WARNING, once per base; no second edge.
- Alternative: The fragment restates `model descendantOf base` with the
  `derivation: <word>` comment and its claim; the merge keeps the base's edge id
  and joins the comment (the carry-over of the amend work; drop the message
  variant).
- Effect on output: The relation shows on the edge in an enriched SBOM; one
  catalogue variant, its reference page and skill quotes go.
- Source: [derivation mapping
  7](../derivation-mapping.md#7-a-fragment-and-a-base-the-base-document-drew),
  [fragment-relationship-amend](../../fragment-relationship-amend.md#awaiting-the-owner)

Ruling:

### R-13 A library caller's base model text

Should a library caller's own base-model text be an `sbom-author` claim, with a
conflict record against the file and the card (q1(d), #766-10)?

- Built: Not built: the caller's text is `originator`.
- Alternative: The claim and the record, as proposed.
- Effect on output: A claim and possibly a `conflict/1` record on the model
  package.
- Source: [derivation mapping
  9](../derivation-mapping.md#9-follow-ups-not-in-this-pr)

Ruling:

### R-14 Online Hub rename lookup

Should a relation tag's repository be resolved through the Hub's redirect, to
match a renamed stated base?

- Built: No: the INFO of derivation mapping 5 says the relation is on no edge.
- Alternative: An online lookup (network access; offline unchanged).
- Effect on output: The relation lands on the renamed base's edge when online.
- Source: [derivation mapping
  9](../derivation-mapping.md#9-follow-ups-not-in-this-pr)

Ruling:

### R-15 Lineage fetch: name and config

What is the name of the explicit lineage-depth fetch option, and may `--config`
set it?

- Built: Not built (design only).
- Suggested alternative: Name and config key as the note proposes.
- Effect on output: A new option and setting.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)

Ruling:

### R-16 Lineage fetch: who downloads

Does Pitloom download the base model's files (bounded, its own route), or does
the kit download with the Hub online (unbounded bytes, the old behaviour)?

- Built: Not built; the note assumes Pitloom.
- Suggested alternative: The kit downloads.
- Effect on output: Bytes fetched and the bound on them.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)

Ruling:

### R-17 Lineage fetch: where downloads go

Do downloads go to the user's Hugging Face cache (shared, survives the run) or a
private temporary cache removed after the run?

- Built: Not built.
- Suggested alternative: The other of the two.
- Effect on output: Side effects on disk; repeated downloads.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)

Ruling:

### R-18 Lineage fetch: byte cap

What is the byte cap's default, and is it per file, per model or per run?

- Built: Not built.
- Suggested alternative: Any of the three scopes.
- Effect on output: Which downloads are refused as over the cap.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)

Ruling:

### R-19 Lineage fetch: base models per generation

How many base models are fetched per generation at depth 2 and more?

- Built: Not built.
- Suggested alternative: A bound or no bound.
- Effect on output: The size of a fetched lineage.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)

Ruling:

### R-20 Lineage fetch: depth and base model cards

Does depth also govern reading a base model's own card and its datasets (#762
decision 5)?

- Built: Not built; a base model's card is not read for datasets.
- Suggested alternative: Yes, under the same depth.
- Effect on output: Datasets of a derived model.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)

Ruling:

### R-21 Lineage fetch: reason for a depth refusal

Does a base model refused by depth keep the reason `not-cached` or get its own?

- Built: Not built; `not-cached` is the reason for an uncached base.
- Suggested alternative: A reason of its own.
- Effect on output: One reason word.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)

Ruling:
