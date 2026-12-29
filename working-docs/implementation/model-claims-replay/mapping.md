---
Created: 2026-12-16
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Model claims replay: mapping to the claim model

> Superseded in part: 0.26.0 writes no provenance form of 0.25.2 or
> earlier, and only its credential check reads one (to stop too) (the `pitloom.dev` schemas, `conflict/1`, `fields/1`, the
> `Source: X | Method: Y` strings); what follows about them is history.

See also: [README.md](README.md) (the decision log this page was split
from on 2026-12-16; the rulings R1 to R4 and corrections C1 to C6 named
here are defined there), [relationships.md](relationships.md),
[method-model-techniques.md](../../design/provenance-taxonomy/method-model-techniques.md)
(the four techniques),
[conflict.md](../../design/provenance-taxonomy/conflict.md).

What each word and output of the old stack becomes on `main`, what the
Model Provenance Kit's outputs become, the exact shape of the kit's
finding (ruling R4), and what `main` ruled and has not built.

## Mapping of the old stack's words

The table of the replay plan, corrected twice: where a reading of
`main` showed it wrong (2026-12-15, marked **(c)**) and by the design
review (2026-12-16, marked **(d)**; C4). Both sets are explained below
the table.

| Stack today | Claim model |
| --- | --- |
| `Field:` / `File:` / `Evidence:` | `Location` (JSON Pointer or the format's field path) / `Container` / `Basis` |
| sidecar fact (`config.json`, `tokenizer_config.json`) | `Kind: companion-file` (new), `Container` the model folder through `source_names()`, `originator` / `declared`; dropped at `minimal` (R3) |
| the same file fetched from the Hub | `main`'s `file_claim` (`Kind: repository`), unchanged |
| a member file of a directory-format model (`x.mlmodelc/metadata.json`) | **(d1)** `Kind: artifact-content`, `Source` the directory, `Location` `metadata.json#/...`; no companion |
| tokenizer `entry_count` | `derived` / `element-count` (existing), `sbom-tool` / `measured` |
| tokenizer `special_entry_count` | **(d2)** `derived` / `element-count`, `Location` the list counted, the selection (which entries count as special) in `Note` |
| GGUF `array_length` | **(c1)** counted to the array's end, each element met (strings, nested arrays): `derived` / `element-count`, `measured`; any other length is the count the array's head states, taken as it is (fixed-size elements passed as one block, or the array not read to its end): `originator`, `Technique: stated-count`, `declared`, no method (`array_length_claim(walked=)`; ruled 2026-12-17, the technique named `stated-length` until then) |
| TF Lite and Core ML parameter counts | **(d3)** `derived` / `tensor-element-sum`, `declared`: a count summed from shapes the file states rests on those statements, the tensors not being read; so for TF Lite, and for a Core ML ML Program whose `weight.bin` is never opened. `Location` names the tables summed |
| a sidecar-declared count beside one summed from the model file's table | **(d4)** not a second claim: both are `declared`, so source order decides (the model file's own table before a sidecar), and the difference is a conflict by `source-order` |
| Core ML ML Program with compressed weights | **(c2)** no count; a `partial` outcome, reason `weights-undecoded` (R2b) |
| a Core ML model type whose weights Pitloom has no rule to count (neural network, tree ensemble, GLM, pipeline) | **(c2)** no count; a `partial` outcome, reason `format-unsupported` (existing), `Note` naming the part (R2b) |
| Core ML weightless types | **(c2)** no claim and no outcome: there is nothing to count (absent stays silent) |
| `magic_bytes`, `header_prefix_scan`, `marker_file`, name-and-bytes rules, name-only recognition | **(d5)** no claim for any of the five: how a format was recognised is a value no element holds, and `main` writes no claim for one |
| `coreml_model_type` | `derived` / `code-lookup` (existing) |
| `hub_model_id` (a base stated as a Hub page) | `parsed` / `url-path` (existing) |
| `reader-missing` (no reader for the format) | **(c4)** outcome `failed`, reason `no-reader` (new, class `unable`; R1); not `reader-not-run` |
| `model-unreadable` | outcome `failed`, with the reason `failure_of` gives: `source-malformed`, `format-unsupported`, **(c5)** `file-unreadable`, `tool-missing` or `tool-incompatible` |
| `over-cap` on a read | `over-reader-field-limit` (`partial`, and `not-measured` on a count not summed) / `over-reader-model-limit` (`refused`) (existing) |
| `weight-reader-missing` | outcome `partial`, reason **(c6)** `weights-undecoded` (new) for compressed weights, `format-unsupported` for a type with no counting rule (R2b) |
| a directory the reader could not read, or has no reader for | **(d6)** a source outcome whose `Source` is the directory, kind `artifact-content` (its definition widened by one sentence, source.md; accepted by the owner, 2026-12-16) |
| base model from a card or GGUF header | `main`'s `card_claim` / `model_claim`, one claim per base (`Location` by index) |
| a base model's card, read for the derived model's datasets | **(d7)** `Kind: linked-document`, `other-party` (source.md, rule 9); not `card` |
| dataset role from a base model's relation | `synthesized` / `relation-implied` (new), `inferred`; on the dataset's package, field `relationship_type` (slice 6) |
| kit finding (a scan's best match) | **(d8)** its own field key, `sbom-tool`, `matched`, `detected`, `Tool`, technique `weight-comparison` or `architecture-comparison` (new); `Kind: artifact-content` with the model as `Source`; the score in `Note`, the reference set under the claim key `Reference` ("The Model Provenance Kit", below) |
| the kit's command line | **(d8)** no `Method`: the run is `Tool` |
| kit run on an untested version | `Note` on the claim, beside the existing WARNING |
| variants (`hasVariant`): "these files are one model" | `synthesized`, `inferred`, technique `same-folder-grouping` (new); on each variant's package under `variant_of`, the relationship with no comment (slice 7, [slice-7.md](slice-7.md)) |
| "files of the model" (the listing of a directory) | **(d9)** no claim: a listing is no judgement (C2) |
| relationship comments (`base_model_relation:`, `dataset_role:`, kit scores) | **(c7)** a claim on an element under a field key (`base_model`, `base_model_relation`, `dataset`), not on the Relationship; the free-text comment kept only where `main` keeps one (`base_model_relation:<relation>`) |

Corrected on 2026-12-15, by a reading of `main`:

- **(c1)** `main` has two cases (`extract/ai_model/_content_claims.py`,
  `array_length_claim`): a count Pitloom made by reaching the array's
  end, and a length the header states (`stated-length` then,
  `stated-count` since 2026-12-17; class `read`,
  the originator's, `declared`). The second is no measurement.
- **(c2)** A type that stores no weights has nothing unread, so by
  `main`'s rule (absent source data is silent; wiring step 3: a fact
  that cannot be computed gets no claim) it gets nothing.
- **(c3)** The plan gave `file-name-stem` or `file-extension` for a
  format recognised by name. Neither fits (`file-name-stem` is "a name
  made from the file name"; `file-extension` is "content type looked up
  from the file name's extension"). Settled by (d5): no claim, so no
  word is needed.
- **(c4)** The plan gave `refused` with `reader-not-run`. That reason is
  class `policy`, is written only behind a gate (`extract/scanner.py`,
  `read_model_candidate`: `candidate.gate`), and the user docs pair it
  with the run-record setting `model_reader`. A format Pitloom has no
  reader for is read by no option. Ruled by the owner: first
  `reader-absent` on `refused` (2026-12-15), then `no-reader` on
  `failed` (R1, 2026-12-16).
- **(c5)** The plan named two reasons for a failed read; `failure_of`
  (`extract/_source_outcomes.py`) gives five.
- **(c6)** A model whose weights are in a file outside the file read is
  not in this row and has no word.
- **(c7)** Settled by reading: [relationships.md](relationships.md).

Corrected on 2026-12-16, by the design review (C4):

- **(d1)** A directory-format model is one artefact; its members are
  inside it. Wiring step 3, "Locations": a value inside a document that
  another part holds is addressed by the part, `#`, and a JSON Pointer.
- **(d2)** The row put both counts under one cell. A count of selected
  entries is still a count; what was selected is not a technique.
- **(d3)** Ruled 2026-12-17
  ([basis-who-says.md](../../design/provenance-taxonomy/basis-who-says.md)):
  a shape is a statement, and a derived value takes the weakest basis
  among its inputs (until then `measured`, by "The part that carries
  the fact" of 2026-11-23). The row of `tensor-element-sum` in
  method.md must name each new table and its counting rule in the
  change that adds the reader (slices 9 and 10).
- **(d4)** Ruled 2026-12-17, the same page, point 5; conflict.md, rule
  5 (until then `basis-order`, rule 3, the sum being `measured`).
- **(d5)** The earlier table gave the first two `format-signature`.
  `main` writes that technique once, where an element holds the value:
  the property `format_detail` of a PyTorch raw pickle
  (`extract/ai_model/pytorch.py`). A recognition that sets no property
  has nothing to claim.
- **(d6)** A source outcome names a source, and a bundle with no reader
  (`Model.mlpackage`) is a directory.
- **(d7)** The base model's card is outside the element and its
  repository, reached by the link the derived model's card gives.
- **(d8)**, **(d9)** Below, and method-model-techniques.md.

## Weights not counted: three cases (R2b)

Ruled by the owner (2026-12-16). `format-unsupported` (and
`entry-unsupported`) are alike: the content is there, its bytes can be
read, and Pitloom does not know how to interpret it.
`weights-undecoded` differs: the bytes of the weights can be read too,
but they are not the weights yet; a further operation stands between
the stored bytes and the weights, and Pitloom does not perform it.

| Case | Outcome | Reason |
| --- | --- | --- |
| a Core ML ML Program with compressed weights | `partial` | `weights-undecoded` |
| a model type whose weights Pitloom has no rule to count (Core ML neural network, tree ensemble, GLM, pipeline, ...) | `partial` | `format-unsupported` (the existing word), with a `Note` naming the part |
| a recognised format with no reader at all | `failed` | `no-reader` |

So `partial` is widened by two reasons, not one. `format-unsupported`
on `partial`: the source was read and gave claims while one part of it
is in a form Pitloom does not interpret. On `failed` it keeps its
present meaning: the reader could not read the file.

## The Model Provenance Kit (C3)

`matched` is "the value names its best match in a reference set", so
`weight-comparison` and `architecture-comparison` are for the kit's
**scan** mode only. Each output of the kit, and its form:

| Output | Form |
| --- | --- |
| scan mode: the model, among a reference set, that best matches | a claim: `sbom-tool`, `matched`, `detected`, `Tool`, technique `weight-comparison` or `architecture-comparison`, under its own field key (R4, below) |
| compare mode: does model A agree with a named model B | agreement, no best match: the existing key `agrees` on the card's claim of `base_model` (`core/claim/_agrees.py`; the string key `Agrees`). No writer sets `agrees` on `main` yet (only the parsers build it), so the first writer is this one |
| a value the kit relays from `config.json` (`model_info.*`) | `originator` / `declared` from that file (`companion-file`, or `repository` from the Hub); no match, and not the kit's claim: a relay does not change the asserter |
| the score of a match | `Note` |
| the identity of the reference set | the claim key `Reference`, on a scan's claim (restored by the owner; basis.md, "What a reader can check again"); its value: [slice-8.md](slice-8.md) |
| the command line | nothing: the run is `Tool: cisco-ai-provenance-kit <version>` |
| a scan that ran and matched nothing | a source outcome `inconclusive`, reason `no-match` (existing): `Source: model.safetensors \| Kind: artifact-content \| Outcome: inconclusive \| Reason: no-match` (passes `outcome_problems`) |
| a kit that could not run | a source outcome `failed`, reason `tool-missing` (not installed) or `tool-incompatible` (present, does not behave) (existing) |

## The kit's finding and the model card (R4)

Ruled by the owner (2026-12-16). No producer is written in slice 2;
the slice that writes one (the kit slice) writes exactly this.

1. **The card's claim stays the value of `base_model`**, as `main`
   writes it (`card_claim("base_model", pointer, repo)`,
   `extract/remote/huggingface_field.py`).
2. **The kit's scan match is a claim under its own field key**, on the
   model's package. Proposed key: **`base_model_match`**. Why that
   name: `main` names a field key in snake_case for what the value is,
   and a second fact about one subject by the subject and a suffix
   (`base_model` and `base_model_relation`; `dependency_version`;
   `parameter_count`, `layer_count`; the parts `hf.base_model`). The
   value is the model that matched, so the subject and `_match`. Not
   taken: `detected_base_model` and `matched_base_model` (a basis word
   and a method-class word in a key, which the claim's facets already
   say); `kit_base_model` (a tool's name; the tool is `Tool`). One key
   for both techniques: a weight match and an architecture match are
   two claims of the one entry (`claims_entry(*claims)`). The claim
   (written by the code of this branch; no problem from
   `claim_problems`):

   ```text
   base_model_match: Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | Method: matched | Technique: weight-comparison | Tool: cisco-ai-provenance-kit 1.2.0 | Reference: <set name> sha256:<hex> | Basis: detected | Note: score 0.97
   ```

   ```json
   "base_model_match":{"asserter":"sbom-tool","basis":"detected","kind":"artifact-content","method":"matched","note":"score 0.97","reference":"<set name> sha256:<hex>","source":"model.safetensors","technique":"weight-comparison","tool":"cisco-ai-provenance-kit 1.2.0"}
   ```

   `main` writes a claim only for a value an element holds: the kit
   slice must say where the matched model sits on the model's package
   before it writes the claim.
3. **Where the two differ, a conflict record** in the form `main`
   writes today, `conflict/1`, on the model's package, field
   `base_model`, the card first:

   ```json
   {
     "candidates": [
       {"role": "declared", "source": "Source: README.md | Kind: card | Location: #/base_model/0 | Container: https://huggingface.co/o/m | Asserter: originator | Basis: declared", "value": "org/base"},
       {"role": "declared", "source": "Source: model.safetensors | Kind: artifact-content | Asserter: sbom-tool | Method: matched | Technique: weight-comparison | Tool: cisco-ai-provenance-kit 1.2.0 | Basis: detected", "value": "other/base"}
     ],
     "field": "base_model",
     "kind": "conflict",
     "schema": "https://bact.github.io/pitloom/provenance/conflict/1"
   }
   ```

   Built with `core/field_conflict.py`: `source_order_conflict(field,
   kept, dropped)` with the card's side kept. Probed on this branch: a
   typed record of these two candidates with the rule `source-order`
   breaks no rule of `conflict_problems`. `role` is `declared` for
   both, since the one printer writes that for every candidate of a
   typed conflict (`_ROLE`); the candidate's `source` string says whose
   value it is and how it was got. Where the two agree no record is
   written. Where the card states no base model there is one claim,
   the kit's, and no conflict.
4. **What conflict.md must gain, with the producer** (it is at 30,251
   of 30,720 bytes: split first):
   - a `source-order` entry for these two fields, in rule 5's row and
     in the order table that rule asks for ("one table per field and
     surface"): for a base model, the card's `base_model` before the
     kit's `base_model_match`;
   - one sentence under "Rules", beside "a model file and its card
     both stand": the kit's match is another asserter's (`sbom-tool`)
     and does not stand in the slot `base_model`; it is the
     `passed-over` candidate of the record and keeps its own claim;
   - whether a difference between the weight match and the
     architecture match of one scan is a conflict of its own (not
     ruled; the review did not ask).

## Ruled on `main`, not built

Owner rulings on one page, [open-rulings.md](open-rulings.md): R-78 to R-81
([vocabulary and schema](open-rulings/vocabulary-and-schema.md)).

Each of these is ruled in the taxonomy and is not in the code of
`main` (read at the merge of 2026-12-16). No later slice may depend on
one; a slice that needs it builds it, or asks.

| Ruled | State on `main` | What a slice uses |
| --- | --- | --- |
| `Reason-Class` (the class written beside the reason; JSON key `reason_class`) | not written: no printer or reader has either key (reason.md, "the reason class is written") | the reason alone; `reason_class()` is a lookup for tests |
| `conflict/2` | the constant and the JSON form exist in `core/claim` (`CONFLICT_SCHEMA`, `_conflict_json.py`); every conflict Annotation written is `conflict/1` (`assemble/spdx3/provenance.py`, `CONFLICT_SCHEMA_URL`) | `conflict/1`, through `core/field_conflict.py` |
| a claim on a Relationship | none is written in the claim form ([relationships.md](relationships.md)) | a claim on an element, under a field key |
| a reader that skips a word it does not know (step 9, Q5) | a word outside its vocabulary is a problem today (`reason-unknown`, `technique-unregistered`); the generated schemas accept it (Q19 ruled B, 2026-12-21: the lists open; built) | every word registered before it is written; no reliance on an older reader |
| the licence claim form | a licence stays in today's form until wiring step 7 | `record_licence_claim` (`extract/ai_model/_content_claims.py`) |
| the enrichment record in the claim form | `enrichment/1`, with `role` | `enrichment/1`; a record of the kit has the role `detected`, never `externalReported` (that role is another party's determination relayed as given; the kit's finding is Pitloom's own, decision 2) |
