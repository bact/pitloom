---
Created: 2026-12-20
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Base models from a GGUF header and a card: the rulings

See also: [README.md](README.md) (the study the rulings rest on),
[worked-examples.md](worked-examples.md),
[../slice-5.md](../slice-5.md) (the decisions and the questions these
rule; its section "Ruled by the owner (2026-12-20)" lists them, and
"Ruled by the owner (2026-12-20, second batch)" the later rulings, one
of them on this study's Hub relation tags) and
[../../../design/provenance-taxonomy/conflict.md](../../../design/provenance-taxonomy/conflict.md)
(the conflict record).

On 2026-12-20 the owner ruled six of the questions slice 5 left open
(numbers are slice 5's before the ruling). Three accepted the default.
Three changed it: 3 and 5 on the evidence of [the study](README.md), 9
for one claim shape. The code for 3, 5 and 9 follows in a separate pull
request; this page records what was decided and why.

## The rulings

| Question | Ruling | Not taken |
|---|---|---|
| 1. Fold spellings in extraction? | default kept: one claim per spelling, folded in assembly | one claim per model, folded in extraction |
| 2. Run the kit once per base? | default kept: one compare, with the first base that names a Hub model | a run (and a model download) per base |
| 3. A card and a GGUF header that differ | **union, made visible**: below | file wins; a silent union (the default); `conflict/1` with the header kept |
| 5. A GGUF count of 0 beside a card | **reversed**: the card's bases are linked, the conflict recorded | the file stands, the card's bases only conflict candidates (the default) |
| 9. `Value` on a kit compare claim | on every compare claim | only when the model states several bases (the default) |
| 13. A GGUF `version` and `organization` | default kept: as declared, recorded as the converter's guess (ledger FG-43) | dropping them; rewriting them from the `repo_url` |

### 3: union, made visible

- Every base either source states gets a `descendantOf` edge. SPDX 3.0.1
  defines `descendantOf` as "The `from` Element is a descendant of each
  `to` Element": it does not claim a direct parent, so an edge to a base
  one generation up stays true.
- The card's `base_model_relation` (`quantized`, `finetune`, ...) goes
  only on the edges to the card's bases. It is the card's statement about
  its own bases; on an edge to a grandparent it would be false.
- When one source names a base the other does not, a `conflict/1` record
  on `base_model` lists both sources' statements. Bases only the header
  names are labelled as probable bases of the conversion source.
- One coded `WARNING:` says so.

### 5: a count of 0 is no veto

A GGUF `general.base_model.count` of 0 beside a card naming bases is
treated as any other disagreement: the card's bases are linked and the
conflict is recorded (and warned, as in 3).

### 9: one claim shape

`Value` is on every kit compare claim, not only with several bases, so a
machine reader meets one shape whatever the model states.

## How the ruling on 3 was reached

1. **The default was union with nothing visible** (slice 5, decision 6):
   a second source adds a relationship and never retypes the first; two
   lists that differ were not read as two answers to one question.
2. **Should conflicts be visible in general?** The owner asked, and asked
   whether "file wins, but record the conflicts and links" was possible.
   The SBOM for it was sketched: a package per base of either source; a
   `descendantOf` edge to each base the file states; an `other`
   relationship, with a comment, to each base only the card states; a
   `conflict/1` record on `base_model`; one `WARNING:`.
3. **Hypothesis: most disagreements are no contradiction.** Each would be
   one of four things: two generations of one chain, a later edit of the
   card, a converter that lost the card's data, or a README that
   describes the repo rather than this file. If so, the two lists answer
   different questions, and "which one wins" is the wrong frame.
4. **The cost of each error is not symmetric.** Under file wins, a true
   base the header lacks drops to a weak link, and the licence it carries
   (the obligation an SBOM most exists to show) drops from the lineage a
   consumer follows. Under union, an extra base is still a real ancestor,
   and its claim names its only source, so a reader can weigh it.
5. **The precedent did not fit.** In a dependency-version conflict one
   value wins, which suits a field with one value. A model's base models
   are a set; a set from two sources has no winner to pick.
6. **Settled on data.** The study ([README.md](README.md)) measured 328
   repos. It found the generation gap is the main mechanism: llama.cpp's
   gguf-py copies the converted model's own card `base_model` into the
   header, so the header names the bases of the file's source. That gave
   the refinements (the relation only on the card's bases' edges; the
   header-only bases labelled) and reversed question 5.

## The evidence behind each ruling

### 3 (combined sample, 328 repos read)

- The lists differ in 268 repos (82%); where both are non-empty they are
  disjoint in 98 of 119 and never partly overlap. A rule for "differ" is
  a rule for the common case, not an edge case.
- 163 of the 268 (61%) are the generation gap, proved against the base's
  own card: 88 two-level cases and 75 whose source has no base. Another
  87 (32%) come from an old or foreign writer (53) or a converter that
  never saw the card's base or lost it (34).
- **File wins** drops the true direct base from the strong lineage in 255
  repos (78%), and a licence-bearing family from it altogether in 109
  (33%: Qwen 58, Llama 20, Mistral 10, Gemma 10, ...). **Union** drops it
  in 0.
- Both rules link a grandparent in the same 88 repos (27%): file wins
  links it as the *only* strong base, union beside the true one. Union
  adds no error file wins avoids, and in 24 repos (7%) it surfaces a
  licence family the card omits.
- The direction is the same in each of the three samples (file wins: hub
  122 of 152, public sbomminbench 14 of 19, private 139 of 185; union 0
  in each) and in every stratum where the sources differ.
- Why the relation only on the card's bases: in the 88 two-level repos
  the header's bases are the card base's bases; the card's
  `base_model_relation: quantized` is true of the card base and false of
  them.
- Why visible: the disagreement carries information (which generation a
  base is), a reader cannot recover it from the edges alone, and SPDX 3
  has no relationship type for "direct parent" against "ancestor".

### 5

- 4 of the 328 headers state count 0; 3 of them sit beside a card naming
  bases (all in the private corpus, reported in aggregate only).
- gguf-py writes count 0 when the *source checkout's* card has a
  `base_model` key with no usable entry (an empty list, or neither a
  string nor a list): `Metadata.apply_metadata_heuristic`, then
  `Metadata.set_gguf_meta_model` (gguf-py 0.19.0). The 0 therefore says
  the converted model named no base of its own, not that this file has
  none; for a quantisation, the converted model *is* the card's base.
  Letting it veto the card would repeat the file-wins error in its
  sharpest form.

### 9

No data: a shape choice. One claim shape for one kind of claim lets a
reader rely on `Value` without counting the bases first.

### 1, 2, 13

The defaults stand for the reasons slice 5 gives (decisions 2, 4 and 8).
The study adds to 13: the header's `name`, `organization` and `version`
are the converter's derivations from an id (`Metadata.id_to_title`,
`get_model_id_components`), so "declared, a guess" is the right evidence
level.

## Points for the code pull request

- A header with no `general.base_model.count` states nothing: the card
  alone stands there. Whether the conflict record and the `WARNING:` also
  apply to that case (164 of 328 repos: no count key, card bases), or
  only to two statements that differ, is for the code pull request to
  settle and record.
- The label of a header-only base and the `WARNING:` need a message code
  and wording through `pitloom.messages`;
  `model-field-conflict/card-base-models` is today's code for this event
  (an `INFO:` or `WARNING:`).
- The difference between a direct parent and an ancestor cannot be said
  by an SPDX 3 relationship type: a ledger entry in
  `working-docs/design/sbom-format-gaps-ai-models.md` goes with the code.
- The study also suggests reading the card at the file's revision where
  it is known (80% of READMEs postdate the file), and confirming the chain
  when the card base's own card is at hand. Neither is ruled.
