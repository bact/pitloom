---
Created: 2027-01-02
Last-Modified: 2027-01-02
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# An SBOM that lets the Model Openness Framework be checked (1.0)

See also: [roadmap.md](roadmap.md#10),
[model-derivation-relationship-types.md](model-derivation-relationship-types.md)
(model to model), [g7-ai-sbom-coverage.md](g7-ai-sbom-coverage.md) and
[ai-model-licence-clauses.md](../implementation/sbom-generator-field-notes/ai-model-licence-clauses.md)
(terms that make a model's licence less open than its name says).

**Status:** a goal for 1.0 (owner, 2027-01-02); to be designed, nothing is built. It
depends on how the relationships between a model and another model, its software,
its documentation and its datasets are written.

## What the framework asks

The [Model Openness Framework](https://arxiv.org/abs/2403.13784) (MOF; read as
version 6, 2024-10-18) names 17 components of a model. A class is met when **every**
component it requires is released, **each** under an open licence accepted for its
kind: code, data or documentation. Each class includes the one before.

| Class | Components it adds |
| - | - |
| III, Open Model | Model architecture; final parameters; technical report or research paper; evaluation results; model card; data card; sample outputs (optional) |
| II, Open Tooling | Training, validation and testing code; inference code; evaluation code; evaluation data; supporting libraries and tools |
| I, Open Science | Research paper; datasets; data preprocessing code; intermediate checkpoints; model metadata (optional) |

A `MOF.JSON` file in the distribution lists the components, with the licence and the
path of the licence file of each. The producer asserts the class.

So a check needs three facts for each component: that it is there, which part it
plays for this model, and its licence. An SBOM has places for the first and the
third. The second is the gap.

## What SPDX 3.0.1 offers, and what is written today

The types were read from the SPDX 3.0.1 binding, and "written" from `src/pitloom`.
The middle column holds candidates, not decisions.

| From the model to | Candidate relationships | Written by Pitloom |
| - | - | - |
| another model | `descendantOf`, `hasVariant`, `generates` | All three |
| a dataset | `trainedOn`, `testedOn`, `hasInput` | `trainedOn`, `testedOn`; not which is for preprocessing |
| software | `usesTool`, `dependsOn`, `generates`, `hasTest` | No one that tells training, inference and evaluation code apart |
| documentation | `hasDocumentation`, `hasEvidence`, `hasMetadata`, `hasExample` | No `hasDocumentation`; a card is read for its values |

## To decide

1. How the part a component plays is said where a relationship type is too wide:
   training, inference and evaluation code are all software; a model card, a data card
   and a technical report are all documentation. A fixed word in the relationship's
   `comment`, as for `derivation:`, or a vocabulary to propose (BOM first, SPDX after)?
2. Whether a checkpoint is a variant, an ancestor, or a file of the same model.
3. Whether the architecture is an element of its own, and of which kind.
4. One document that plays two parts: the framework lets evaluation results be in the
   card or the report. One element with two relationships, or a statement?
5. How "not released" differs from "not found": a check must not read a gap of
   Pitloom's as a closed component. Relationship `completeness` is a candidate.
6. Where the facts come from: a `MOF.JSON`, the card, the repository's files, the
   `loom` SDK, `[tool.pitloom]`. A `MOF.JSON` is a claim of the producer.
7. Whether Pitloom only gives the facts, or a command or skill also says which class
   they meet. The framework has the producer assert the class, so Pitloom should not
   write one as its own finding.

Agree on 1 to 4 with the work on
[spdx-3-model #1529](https://github.com/spdx/spdx-3-model/pull/1529) and the BOM
vocabulary, so that generators and checkers read the same.
