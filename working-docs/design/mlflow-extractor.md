---
Created: 2026-03-25
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# MLflow run extractor

See also: [roadmap.md](roadmap.md),
[extractor-integrations.md](sbom-fragments/extractor-integrations.md).
Status: design; nothing is built.

Split for size; the parts:

- [Class and module design](mlflow-extractor/class-design.md): the
  `mlflow.py` module and the `pitloom.loom` integration.
- [Dependencies, usage and test plan](mlflow-extractor/usage-and-tests.md):
  optional dependencies, an end-to-end example, new files, tests,
  references.

## Overview

This document describes the design of `pitloom.extract.mlflow`, a module that
reads a completed or active MLflow run and converts its tags, parameters, and
metrics into an SPDX 3 AI BOM fragment.

The goal is to eliminate double instrumentation. A project already using MLflow
for experiment tracking should be able to produce a compliance-grade SBOM
fragment without adding a second set of `pitloom.loom` calls to the training script.

The initial idea of using MLflow, together with a controlled vocabulary
([STAV][]), as a source of truth for SBOM generation was discussed in
[Accountability Taxonomy for AI Software Bill of Materials][ossna2024]
presentation at Open Source Summit North America 2024.

[stav]: https://github.com/bact/stav
[ossna2024]: https://ossna2024.sched.com/event/1aBNk/accountability-taxonomy-for-ai-software-bill-of-materials-arthit-suriyawongkul-adapt-centre-trinity-college-dublin

## Motivation and the double-instrumentation problem

The current `pitloom.loom` SDK requires explicit calls alongside MLflow:

```python
# Current state -- duplicated effort
import mlflow
from pitloom import loom

with mlflow.start_run():
    mlflow.set_tag("typeOfModel", "transformer")
    mlflow.log_param("learning_rate", 3e-4)
    mlflow.log_metric("accuracy", 0.95)

with loom.run("fragment.spdx3.json") as run:
    run.set_model("my-transformer")
    # The same facts, typed again
```

The MLflow extractor closes this gap. Once an MLflow run exists, Pitloom can read
it and emit the fragment automatically:

```python
# Desired state -- one source of truth
import mlflow
from pitloom import loom

with mlflow.start_run() as mlflow_run:
    mlflow.set_tag("typeOfModel", "transformer")
    mlflow.log_param("learning_rate", 3e-4)
    mlflow.log_metric("accuracy", 0.95)
    # ... training ...

# After training: generate SBOM fragment from the MLflow run record
loom.from_mlflow_run(
    mlflow_run.info.run_id,
    output_file="fragments/train.spdx3.json",
)
```

## STAV as a shared vocabulary layer

[STAV](https://github.com/bact/stav) (System Trustworthiness and Accountability
Vocabulary) is an OWL ontology that maps EU AI Act and SPDX AI Profile concepts
to Python string constants. Projects using STAV constants in MLflow tag keys
get a clean, lossless mapping into SPDX fields with no additional configuration.

```python
import mlflow
import stav

with mlflow.start_run():
    mlflow.set_tag(stav.MODEL_TYPE, "transformer")
    mlflow.set_tag(stav.INFO_TRAINING, "Fine-tuned on FLORES-200 for translation")
    mlflow.log_metric(stav.METRICS_ACCURACY, 0.95)
    mlflow.log_metric(stav.ENERGY_CONSUMPTION_TRAINING, 1.4)  # kWh
```

STAV is an optional dependency. The extractor falls back to string matching
against well-known MLflow tag prefixes and metric names when STAV is not installed.

## Tag and metric mapping

### MLflow tags -> SPDX 3 AI Profile fields

| MLflow tag key (stav constant) | SPDX 3.0 `ai_AIPackage` field | Notes |
| :--- | :--- | :--- |
| `stav.MODEL_TYPE` / `typeOfModel` | `ai_typeOfModel` | Enum or free text |
| `stav.INFO_TRAINING` / `informationAboutTraining` | `ai_informationAboutTraining` | Free text |
| `stav.AI_PROVIDER` / `aiProvider` | `suppliedBy` | Maps to SPDX Agent |
| `stav.USE_SENSITIVE_PERSONAL_INFO` / `sensitivePersonalInformation` | `ai_sensitivePersonalInformation` | Boolean-like enum |
| `stav.AUTONOMY_TYPE` / `autonomyType` | `ai_autonomyType` | Enum |
| `stav.DOMAIN` / `domain` | `ai_domain` | Free text list |
| `mlflow.runName` | `name` | Falls back to run ID |
| `mlflow.source.name` | provenance `comment` | Training script name |
| `mlflow.source.git.commit` | provenance `comment` | Git commit SHA |
| `mlflow.source.git.repoURL` | `software_downloadLocation` | Repository link |

### MLflow params (logged via `log_param`) -> SPDX `ai_hyperparameter`

All `log_param` entries are mapped to the `ai_hyperparameter` list
as `{name: key, value: str(value)}` objects. Individual params with
known stav keys are additionally promoted to their SPDX fields:

| MLflow param key | SPDX field |
| :--- | :--- |
| `stav.HYPERPARAMETER` / any other | `ai_hyperparameter[{name, value}]` |

### MLflow metrics -> SPDX Annotations

MLflow metrics (logged via `log_metric`) do not have a direct scalar
SPDX 3.0 field on `ai_AIPackage`. They are recorded as SPDX `Annotation`
elements attached to the `ai_AIPackage` via an `annotates` relationship:

| MLflow metric key (stav constant) | Annotation type | Notes |
| :--- | :--- | :--- |
| `stav.METRICS_ACCURACY` / `accuracy` | `ai:metric:accuracy` | |
| `stav.METRICS_F1` / `f1` / `f1_score` | `ai:metric:f1` | |
| `stav.METRICS_LOSS` / `loss` | `ai:metric:loss` | |
| `stav.ENERGY_CONSUMPTION_TRAINING` / `energyConsumption` | `ai_energyConsumption` | Promoted to SPDX field |
| Any other metric | `ai:metric:<key>` | Stored in annotation body |
