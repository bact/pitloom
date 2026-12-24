---
Created: 2026-12-21
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Open model-provenance rulings: lineage and datasets

See also: [open-rulings.md](../open-rulings.md) (the index, how to rule, and what
is settled since) and the other groups listed there.

14 points, R-08 to R-21. Quick confirmations of built defaults come first.

Re-checked 2026-12-22 against `main` at 5b98faa3 (after #792, #795, #796 and
#797): R-08 to R-11 probed with a local card, the others read against the
code and the design note. One stale line reference is fixed (R-11); no
recommendation changes its option. Notes are at R-09, R-11, R-12, R-13, R-17,
R-20 and R-21. R-15 to R-21 are not built, so only their design note is
checked.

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
- Recommended: keep as built -- record precisely, map loosely: the card's
  statement stays as a claim though no edge can carry it; dropping it in the
  second case loses what a card naming only itself recorded before. Confidence:
  high.

Ruling: keep as built (owner, 2026-12-23).

### R-09 A card stating no base model

Does `base_model: []` put the card's relation on no edge, the file's bases
included?

- Built: Yes: the claim is kept with the Note `the card states no base model`.
- Suggested alternative: Apply the relation to the file's bases, as for an
  absent `base_model`.
- Effect on output: A `derivation:` comment on the file's edges against none.
- Source: [derivation mapping
  3a](../derivation-mapping.md#3a-a-card-relation-with-no-card-base-owner-ruling-2026-12-21-option-c)
- Recommended: keep as built -- `base_model: []` is empty-but-present, an
  authoritative statement (AGENTS.md: absent against empty); applying the
  relation to the file's bases would contradict the card. Confidence: high.
  (re-checked 2026-12-22: unchanged. #795 counts an empty or blank *text* as
  absent, and the code agrees: probed, `base_model: ""` and `[""]` read as
  absent and take the Note `...not applied: no base model drawn`, while `[]`
  keeps `the card states no base model`
  (`card_base_models`, `core/base_models.py:171`). An empty list is the
  case value-strength rule 1 keeps as a statement, and derivation mapping 3
  already compares "a count of 0" with the file's bases.)

Ruling: keep as built (owner, 2026-12-23).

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
- Recommended: keep as built -- a stable tie-break (the Hub's tag order), said
  in an `INFO:`, and the `conflict/1` record keeps the relation passed over;
  dropping both loses two stated facts. Confidence: high.

Ruling: keep as built (owner, 2026-12-23).

### R-11 Unknown card relation word

Should a card `base_model_relation` outside the four Hub words stay ignored
silently?

- Built: Ignored silently: an absent fact, not a read failure.
- Suggested alternative: A coded INFO naming the word.
- Effect on output: One stderr line; the SBOM does not change.
- Source: [derivation mapping
  6](../derivation-mapping.md#6-unknown-card-relation-words)
- Recommended: third option: keep the word as stated -- record precisely: write
  the card's word as the table's "another word" row does for every other source
  (`derivation: <word>`, through the field writers, derivation mapping 1), with
  its claim and no implied dataset role; at the least the coded `INFO:`.
  `card_base_model_relation` (`core/base_models.py:235`) drops a stated fact
  today. A blank word stays absent and silent (#795: an empty or blank text
  is absent). Confidence: medium.
  (re-checked 2026-12-22: line reference fixed, 202 to 235; probed,
  `base_model_relation: distill` gives no comment, no claim and no line. The
  blank case is added. No placeholder word is read for this field
  (`core/value_strength.py:99` has no row), so `base_model_relation: unknown`
  would be written `derivation: unknown` under this option; say if that word
  should be left out instead.)

Ruling: C, record the word: `derivation: distill` in the edge's comment with its
claim, no implied dataset role; a blank word stays absent (owner, 2026-12-23).
Built (#820).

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
- Recommended: alternative (the fragment restates the edge) -- the owner ruled
  on 2026-12-21 that a fragment amends the existing edge, and #777 built the
  fold that makes it possible; the `WARNING:` is now a deviation from that
  ruling. Drop the `fragment-relation` variant with its page and skill quotes in
  the same change. Confidence: high.
  (re-checked 2026-12-22: unchanged; the variant is still written,
  `messages/_model_field_fragment.py:134`. The unmerged branch
  `base-model-rulings-r03-r05-r07` builds an element's id from its masked
  name; the restated edge must find the base by that same id. Not verified:
  the branch is not merged.)

Ruling: B, the fragment restates `descendantOf` with the comment
`derivation: <word>` and the merge joins it; the `WARNING:` variant goes
(owner, 2026-12-23). Built (#820).

### R-13 A library caller's base model text

Should a library caller's own base-model text be an `sbom-author` claim, with a
conflict record against the file and the card (q1(d), #766-10)?

- Built: Not built: the caller's text is `originator`.
- Alternative: The claim and the record, as proposed.
- Effect on output: A claim and possibly a `conflict/1` record on the model
  package.
- Source: [derivation mapping
  9](../derivation-mapping.md#9-follow-ups-not-in-this-pr)
- Recommended: alternative (an `sbom-author` claim and the record) -- the
  caller's text is the caller's statement; writing it as `originator` passes one
  asserter off as another (evidence levels: a declared value keeps its source).
  `sbom-author` is in `ASSERTERS` (`core/claim/_vocab.py:57`). Confidence:
  medium.
  (re-checked 2026-12-22: unchanged. Under the "mask every URL" ruling a
  `code` or `model_key` value in the caller's text is written `***` in the
  claim and in the record's candidates, and by R-05 two texts that differ
  only there are one base, so no record.)

Ruling: B, `Asserter: sbom-author`, and a conflict record where it differs from
the file or the card (owner, 2026-12-23). Built (#820).

### R-14 Online Hub rename lookup

Should a relation tag's repository be resolved through the Hub's redirect, to
match a renamed stated base?

- Built: No: the INFO of derivation mapping 5 says the relation is on no edge.
- Alternative: An online lookup (network access; offline unchanged).
- Effect on output: The relation lands on the renamed base's edge when online.
- Source: [derivation mapping
  9](../derivation-mapping.md#9-follow-ups-not-in-this-pr)
- Recommended: keep as built -- the `INFO:` already says the relation is on no
  edge; a redirect lookup adds network access for one comment, and a guess is
  not a claim. Revisit with the lineage fetch (R-15), which would own that
  reach. Confidence: medium.

Ruling: keep as built (owner, 2026-12-24).

### R-15 Lineage fetch: name and config

What is the name of the explicit lineage-depth fetch option, and may `--config`
set it?

- Built: Not built (design only).
- Suggested alternative: As the note proposes: `--base-model-depth`, a CLI flag
  and library keyword only, no `--config` key at first.
- Effect on output: A new option and setting.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)
- Recommended: as the note proposes -- `--base-model-depth` (library
  `base_model_depth`), CLI flag and library keyword only, no `--config` key at
  first: a download of repositories a card names is the runner's security
  decision, as `--provenance-scan` is. This is a ruled exception to the
  configuration cascade, so say it in the docs. Confidence: medium.

Ruling: `--base-model-depth`, a CLI flag and library keyword only, no `--config`
key (owner, 2026-12-24).

### R-16 Lineage fetch: who downloads

Does Pitloom download the base model's files (bounded, its own route), or does
the kit download with the Hub online (unbounded bytes, the old behaviour)?

- Built: Not built; the note assumes Pitloom.
- Suggested alternative: The kit downloads.
- Effect on output: Bytes fetched and the bound on them.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)
- Recommended: as the note assumes (Pitloom downloads) -- caps bound reading:
  only Pitloom's own Hub route has a byte cap, a timeout and the endpoint
  refusal; the kit online is the unbounded read kit-19 removed. Confidence:
  high.

Ruling: Pitloom downloads, with its own limits (owner, 2026-12-24).

### R-17 Lineage fetch: where downloads go

Do downloads go to the user's Hugging Face cache (shared, survives the run) or a
private temporary cache removed after the run?

- Built: Not built.
- Suggested alternative: The other of the two.
- Effect on output: Side effects on disk; repeated downloads.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)
- Recommended: the user's Hugging Face cache -- the kit's compare reads that
  cache (kit-19) and the note's "a model already cached is never fetched again"
  needs it; resource efficiency (cache to limit network access). The user asked
  for the download by giving a depth; say each file written in an `INFO:`.
  Confidence: medium.
  (re-checked 2026-12-22: unchanged. Every such line, and every locator the
  fetch records, takes the masking of the "mask every URL" ruling once its
  branch merges; fetch by the repository id, never by a stated URL's query.)

Ruling: the user's Hugging Face cache (owner, 2026-12-24).

### R-18 Lineage fetch: byte cap

What is the byte cap's default, and is it per file, per model or per run?

- Built: Not built.
- Suggested alternative: Any of the three scopes.
- Effect on output: Which downloads are refused as over the cap.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)
- Recommended: per model, a setting of its own -- `max-base-model-bytes`,
  counted on the bytes received, never on a size the Hub declares (a declared
  value gates no cap); the run is then bounded by depth times the count of R-19.
  Default: a few GiB (8 GiB suggested), since 512 MiB refuses most base models;
  the number is the owner's. Confidence: low.

Ruling: per model, 8 GiB by default, a setting of its own, counted on bytes
received (owner, 2026-12-23). Not built.

### R-19 Lineage fetch: base models per generation

How many base models are fetched per generation at depth 2 and more?

- Built: Not built.
- Suggested alternative: A bound or no bound.
- Effect on output: The size of a fetched lineage.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)
- Recommended: depth 0 and 1 only for now -- nothing consumes a base model of
  generation 2 yet (a compare runs with the declared base only), so accept 0 and
  1 and refuse more with a coded line; when a consumer exists, a bound per
  generation with an `over-cap` line, never no bound. Confidence: low.

Ruling: depth 0 and 1 only for now, more is refused with a coded line (owner,
2026-12-23). Not built.

### R-20 Lineage fetch: depth and base model cards

Does depth also govern reading a base model's own card and its datasets (#762
decision 5)?

- Built: Not built; a base model's card is not read for datasets.
- Suggested alternative: Yes, under the same depth.
- Effect on output: Datasets of a derived model.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)
- Recommended: alternative (yes, the same depth) -- one shared, explicit
  mechanism for one cross-cutting choice (AGENTS.md, usage surfaces): how far
  Pitloom reaches over the network for base models. Decide it when #762 decision
  5 is built; until then the depth governs the compare only. Confidence: low.
  (re-checked 2026-12-22: unchanged. A base model's card read for datasets
  would go through the `dataset` row of #795
  (`core/value_strength.py:119`): a name `unknown`, `noassertion` or `n/a`
  is a placeholder and draws no dataset.)

Ruling: yes, the same depth (owner, 2026-12-23). Not built.

### R-21 Lineage fetch: reason for a depth refusal

Does a base model refused by depth keep the reason `not-cached` or get its own?

- Built: Not built; `not-cached` is the reason for an uncached base.
- Suggested alternative: A reason of its own.
- Effect on output: One reason word.
- Source: [lineage fetch, open
  questions](../../../design/base-model-lineage-fetch.md#open-questions)
- Recommended: keep `not-cached` -- the word is final and still true of a base
  model not fetched (it is not in the cache); the depth is in the run record,
  and a `Note` can name it. R-78 is ruled B since (the schemas' lists are
  open), so a word of its own can be added later without breaking a reader,
  while a released word is never renamed: nothing is lost by waiting.
  Confidence: medium.
  (re-checked 2026-12-22: same option; the reason no longer rests on closed
  lists.)

Ruling: alternative: a reason of its own (owner, 2026-12-24). By the rule for
`over-` reasons (the name of the setting) it is `over-base-model-depth`.
