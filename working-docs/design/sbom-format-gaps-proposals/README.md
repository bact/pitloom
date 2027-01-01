---
Created: 2026-12-21
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Proposals to SPDX from the Pitloom format-gap ledger

See also: the proposals by group,
[ai-model-lineage.md](ai-model-lineage.md),
[ai-model-files.md](ai-model-files.md),
[packages-and-files.md](packages-and-files.md) and
[evidence-and-provenance.md](evidence-and-provenance.md);
the ledger they come from, [sbom-format-gaps.md](../sbom-format-gaps.md)
(FG-1 to FG-20 and the entry template), with
[sbom-format-gaps-provenance.md](../sbom-format-gaps-provenance.md),
[sbom-format-gaps-ai-models.md](../sbom-format-gaps-ai-models.md) and
[sbom-format-gaps-model-provenance.md](../sbom-format-gaps-model-provenance.md);
and [model-derivation-relationship-types.md](../model-derivation-relationship-types.md)
(the first proposal written out in full).

## About this page

[Pitloom](https://github.com/bact/pitloom) is an open-source SBOM generator
for Python projects (Hatchling, setuptools, Poetry and others) and for
AI model files (GGUF, ONNX, PyTorch, Safetensors, Keras, Core ML,
TensorFlow Lite and others read; TensorFlow SavedModel, Flax, OpenVINO and
others listed by their files), with the model cards and
configuration files beside them. It writes SPDX 3.0.1 JSON-LD.

Reading packages, model files and model cards, Pitloom meets facts that
SPDX 3.0.1 has no precise term for: a model's parameter count, the way a
model was derived from its base, the role a dataset played, the tool that
wrote a model file, whether a hash was computed or copied from a
statement. Where it can, Pitloom then writes the nearest true SPDX term
and records the precise fact in a free-text `comment`, in an `Annotation`
whose statement is a JSON record in Pitloom's own schema (a claim per
value, with its source, technique and evidence level), or in both; some
facts it reads and does not write yet. Each proposal's "Pitloom today"
says which. Other SPDX consumers read neither form. Each such gap is an
entry (FG-n) in Pitloom's format-gap ledger.

SPDX 3.0.1 offers the Extension profile ([`extension`][ext-301] on
`Element`) for gaps like these, including as a draft for a later SPDX
term. Pitloom does not use it: an extension class is defined by its
author, and a tool that does not know it reads nothing from it. The
proposals aim for terms all SPDX tools share.

This page groups the ledger entries into proposals for new SPDX terms,
so that one upstream proposal can carry several entries. For each it says
the fact, what SPDX 3.0.1 offers and why it falls short, what the SPDX 3.1
development model already has, and the term asked for.

## How to read a proposal

- **Fact**: what Pitloom reads and cannot record precisely.
- **SPDX 3.0.1**: the nearest existing term, linked to the specification,
  and why it falls short.
- **SPDX 3.1-dev**: whether the development model already has it.
- **Proposed**: the term asked for. A term name in *italics*, and the
  values listed with it, are illustrative only, for the SPDX team to
  choose; the derivation types are the names Pitloom's full draft
  proposes.
- **Motivation**: public sources that state the fact.
- **Pitloom today**: what Pitloom writes instead.
- **Ledger**: the Pitloom entry, by relative link and on GitHub.

Sources checked on 2026-12-21:

- SPDX 3.0.1: the specification
  (<https://spdx.github.io/spdx-spec/v3.0.1/>) and the
  `spdx-python-model` 0.0.6 bindings (`bindings.v3_0_1`).
- SPDX 3.1 development model: `spdx/spdx-3-model`, branch `develop`,
  commit `2e89a90` (2026-12-18), linked as the
  [`develop` model files](https://github.com/spdx/spdx-3-model/tree/develop/model).
  SPDX 3.1 is not released; "3.1-dev" means a term there today.

Examples are fragments of SPDX 3.0.1 JSON-LD in compact form (the SPDX
context): required properties such as `creationInfo` are left out, and ids
are under `https://example.org/`. A fragment labelled proposed or 3.1-dev
uses a term SPDX 3.0.1 does not have and is illustrative only.

## Summary

Status: the ledger's (`noted`, `to propose`, `proposed (link)`, `accepted`,
`declined`). "Covered" names an SPDX term that already records the fact,
fully or in part: in 3.0.1 (Pitloom does not use it yet) or in 3.1-dev.

| Proposal | Target | Covered | Status | Ledger |
|---|---|---|---|---|
| [Model derivation relationship types](ai-model-lineage.md#model-derivation-relationship-types) | model to base model | no | to propose | FG-45 |
| [Dataset roles: fine-tuned, pretrained, validated on](ai-model-lineage.md#dataset-roles-fine-tuned-pretrained-validated-on) | model to dataset | 3.1-dev, fully | accepted (3.1-dev) | FG-44 |
| [Shared weights](ai-model-lineage.md#shared-weights) | model to model | no | noted | FG-40 |
| [Reference set of a detection](ai-model-lineage.md#reference-set-of-a-detection) | relationship or tool result | no | noted | FG-41 |
| [Model size](ai-model-files.md#model-size) | `ai_AIPackage` | no | noted | FG-1 |
| [Model architecture](ai-model-files.md#model-architecture) | `ai_AIPackage` | no | noted | FG-2 |
| [Intended use and input and output, apart](ai-model-files.md#intended-use-and-input-and-output-apart) | `ai_AIPackage` | 3.1-dev, partly | noted | FG-3 |
| [Model file format and framework](ai-model-files.md#model-file-format-and-framework) | `ai_AIPackage` or file | no | noted | FG-30 |
| [Tool that wrote a model file](ai-model-files.md#tool-that-wrote-a-model-file) | software artefact | 3.1-dev, partly | noted | FG-16 |
| [Another serialisation of a model](ai-model-files.md#another-serialisation-of-a-model) | model to file | 3.0.1, partly | noted | FG-32 |
| [The same model in another format](ai-model-files.md#the-same-model-in-another-format) | model to model | 3.0.1, partly | noted | FG-36 |
| [Runtime requirements of a model](ai-model-files.md#runtime-requirements-of-a-model) | `ai_AIPackage` | no | noted | FG-37 |
| [State, on-device training inputs and functions of a model](ai-model-files.md#state-on-device-training-inputs-and-functions-of-a-model) | `ai_AIPackage` | no | noted | FG-38 |
| [Format and version of a model file, as properties](ai-model-files.md#format-and-version-of-a-model-file-as-properties) | `ai_AIPackage` or file | no | noted | FG-39 |
| [Configuration and tokenizer of a model](ai-model-files.md#configuration-and-tokenizer-of-a-model) | model to file; `ai_AIPackage` | 3.0.1 and 3.1-dev, partly | noted | FG-34 |
| [Model directory digest](ai-model-files.md#model-directory-digest) | package | 3.0.1, largely | noted | FG-33 |
| [Byte size](packages-and-files.md#byte-size) | software artefact | 3.1-dev, fully | noted | FG-9 |
| [Dataset record count](packages-and-files.md#dataset-record-count) | `dataset_DatasetPackage` | open upstream proposal | noted | FG-12 |
| [Access mode of a data file](packages-and-files.md#access-mode-of-a-data-file) | software to data file | no | noted | FG-14 |
| [Distribution archive and file digests](packages-and-files.md#distribution-archive-and-file-digests) | package | 3.0.1, partly | noted | FG-15, FG-20 |
| [Version control download location](packages-and-files.md#version-control-download-location) | `software_downloadLocation` | no | noted | FG-24 |
| [Runtime requirement](packages-and-files.md#runtime-requirement) | package | no | noted | FG-27 |
| [Keywords](packages-and-files.md#keywords) | `software_Package` | no | noted | FG-28 |
| [Long description](packages-and-files.md#long-description) | package | 3.0.1, largely | noted | FG-29 |
| [Dependency constraint](packages-and-files.md#dependency-constraint) | dependency relationship | no | noted | FG-31 |
| [Hash origin](evidence-and-provenance.md#hash-origin) | `IntegrityMethod` | no | noted | FG-10, FG-11 |
| [Evidence level of a value](evidence-and-provenance.md#evidence-level-of-a-value) | Core | no | noted | FG-13, FG-43 |
| [Source outcomes and reasons for absence](evidence-and-provenance.md#source-outcomes-and-reasons-for-absence) | Core | no | noted | FG-22, FG-26 |
| [Run settings](evidence-and-provenance.md#run-settings) | document or its creation | no | noted | FG-21 |
| [Stand-in element](evidence-and-provenance.md#stand-in-element) | `Artifact` or `ExternalMap` | no | noted | FG-18 |
| [Name not stated](evidence-and-provenance.md#name-not-stated) | `Element` `name` | no | noted | FG-19 |
| [Licence as written](evidence-and-provenance.md#licence-as-written) | declared licence | no | noted | FG-6 |
| [Licence identification method](evidence-and-provenance.md#licence-identification-method) | licence relationship | no | noted | FG-7 |
| [Generator among creation tools](evidence-and-provenance.md#generator-among-creation-tools) | `CreationInfo` | no | noted | FG-8 |

## Not a request to SPDX

These entries need a decision by a mapping's owner, or no change to the
format:

- Mapping to the [G7 SBOM for AI: Minimum Elements][g7]: FG-3 (also
  above), FG-4 (twenty G7 elements with no SPDX 3.0.1 property, to group
  by theme), FG-5 (publisher versus originator of a dataset).
- Mapping to Framing Software Component Transparency (2024), FSCT: FG-17
  (a declared licence for `COMP-007`).
- No format change: FG-23 (Pitloom's own choice of download location),
  FG-25 (comparing wheel names), FG-42 (a configuration value the weights
  contradict, a Pitloom record).
- Already expressible in SPDX 3.0.1, so Pitloom's mapping to change:
  FG-20 (a digest per distribution file), FG-29 (the readme as
  `description`) and FG-33 (a directory SWHID); in the table above for
  the record.

## Keeping this page

When a change adds a ledger entry whose proposal is a new SPDX term, it
adds a proposal to a group file and a row here. When a proposal is filed,
its row gets the link; when SPDX answers, the status changes here and in
the entry.

[ext-301]: https://spdx.github.io/spdx-spec/v3.0.1/model/Core/Properties/extension/
[g7]: https://www.bsi.bund.de/SharedDocs/Downloads/EN/BSI/KI/SBOM-for-AI_minimum-elements.pdf
