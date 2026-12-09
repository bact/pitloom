---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Provenance taxonomy on one page

See also: [README.md](README.md) (the full model: rules, keys, examples).

## What it is

A **claim** is one value recorded for one field of one element. Its
provenance says who says this value, from what, how, and how sure. In
SPDX 3 a claim is written, by default in both forms, in an
`Annotation` that holds a JSON statement with a versioned `schema`
(`fields/2`), and as one line `Key: value | Key: value` in the
element's `comment` (`Metadata provenance/2:`). It is the provenance of a value, not the
lineage of an artefact.

## Structure

| Key | Holds | Values | Question |
| --- | --- | --- | --- |
| `Source`, `Kind` | what Pitloom read | a label; 18 kinds (`manifest`, `registry`, ...) | Where was it read? |
| `Asserter` | whose statement it is | 5: `originator`, `sbom-tool`, `sbom-author`, `other-party`, `ai-agent` | Who brought it in? |
| `Basis` | how the asserter knows it | 6: `declared`, `measured`, `detected`, `inferred`, `lower-bound`, `not-measured` | How is it known? |
| `Method`, `Technique`, `Tool` | what Pitloom did | 5 classes: `read`, `parsed`, `matched`, `derived`, `synthesized`; registered techniques | What did the tool do? |
| `Change` | how the written value differs | 6: `form`, `respelled`, `expanded`, `cut`, `escaped`, `split` | Is it as written? |
| `Reason`, `Reason-Class` | why a source gave nothing | a closed list; 6 classes (the class: not built) | Why no value? |

Beside the claim:

- **Value strength**: `absent`, `placeholder`, `none`, `real`.
- **Source outcome**: one record per source that was `refused`,
  `failed`, `inconclusive` or `partial`, with a reason; `used` is the
  claim, `unavailable` stays silent.
- **Run record** (`run/1`, one per SBOM): the settings in force and a
  `default` per field. Lookup: own entry, else default, else silent.
- **Conflict record**: several claims for one field; which stood, by
  which `Rule`; grade `compatible` or `incompatible`.
- **Enrichment**: a field a fragment changed on an element.
- **Unification**: elements a merge made one, and why.
- **Artifact metadata**: a model file's own metadata, kept as read.

## Example

Real output for `stories260K.gguf` (the `field` map, then the line;
[flip-example.md](wiring-step-2/flip-example.md), (iii); #694):

```text
"parameter_count":{"asserter":"sbom-tool","basis":"measured","kind":"artifact-content","location":"tensor_infos","method":"derived","source":"stories260K.gguf","technique":"tensor-element-sum"}
parameter_count: Source: stories260K.gguf | Kind: artifact-content | Location: tensor_infos | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum | Basis: measured
```

## Design principles

1. One question per facet; no word in two vocabularies; facets vary
   apart (README rules 1, 2).
2. `Asserter`, `Basis` and `Kind` are always written (README rule 7).
3. Absent is silent; a source tried and not read leaves a record with
   its reason ([basis.md](basis.md#outcome-of-a-source)).
4. A reason never travels without its class (step 9 Q12).
5. Closed lists; a released term is never renamed or reused; a new key
   is a new version (README rules 4, 10; step 9 Q5).
6. Format-neutral words: no tool or format name in a value; slot words
   are never SPDX names (README rule 6; step 8 Q2 g).
7. Keys snake_case and singular; values kebab-case (README rule 3).
8. The taxonomy leads; messages follow ([reason.md](reason.md)).

## Status

Nothing of this is in a release; no release is cut from `main` before
step 9.

| Area (step) | Built on `main` | Ruled, not built |
| --- | --- | --- |
| Content facts, run record (2) | both, in the claim form (#679 to #683, #694) | - |
| Source outcomes (2.4) | a refused model file (#705) | others, by area |
| Model readers (3) | typed claims, same output (#699) | output (3.2 to 3.5) |
| Project metadata (4) | typed claims, same output (#691) | output (4.2) |
| Dependencies (5) | typed claims, same output (#693) | output (5.2) |
| Remote routes (6) | typed claims, same output (#701) | 6.0, 6.2, 6.3 |
| Licences (7) | typed modules, no writer calls them (#676 to #678) | 7.0 to 7.3 |
| Conflict, other records (8) | `conflict/1` escape (#702), `unification/2` (#703) | `conflict/2`, the rest |
| Final switch, release 0.26.0 (9) | nothing | 16 of 18 questions |

Open: the six class names (step 9 Q17), the class of two reasons
(Q18), the owner's ledger of names (Q6).
