---
Created: 2026-11-30
Last-Modified: 2026-11-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# MLflow run extractor: dependencies, usage and test plan

See also: [../mlflow-extractor.md](../mlflow-extractor.md) (the
proposal: overview, motivation, mapping),
[class-design.md](class-design.md). Status: design; nothing is built.

## Optional dependencies

MLflow and stav are heavyweight and optional. They must not be imported
at module level; all imports are deferred inside functions.

### Additions to `pyproject.toml`

```toml
[project.optional-dependencies]
gguf = ["gguf>=0.10.0"]
mlflow = ["mlflow>=2.0.0", "stav>=0.1.0"]
model = ["onnx>=1.14.1", "safetensors[numpy]>=0.4.0", "gguf>=0.10.0"]
onnx = ["onnx>=1.14.1"]
safetensors = ["safetensors[numpy]>=0.4.0"]
```

Users who need MLflow extraction install:

```bash
pip install "pitloom[mlflow]"
```

## End-to-end usage example

```python
import mlflow
import stav
from pitloom import loom

# --- Training script (train.py) ---

mlflow.set_tracking_uri("http://mlflow.example.com")

with mlflow.start_run(run_name="bert-finetune-v3") as mlflow_run:
    mlflow.set_tag(stav.MODEL_TYPE, "transformer")
    mlflow.set_tag(stav.INFO_TRAINING, "Fine-tuned on multilingual NLI dataset")
    mlflow.set_tag(stav.AI_PROVIDER, "Acme AI Lab")
    mlflow.log_param("learning_rate", 2e-5)
    mlflow.log_param("batch_size", 32)
    mlflow.log_param("epochs", 5)
    mlflow.log_metric(stav.METRICS_ACCURACY, 0.91)
    mlflow.log_metric(stav.ENERGY_CONSUMPTION_TRAINING, 2.3)

    train_model(...)

    # Emit SPDX fragment after training completes
    loom.from_mlflow_run(
        mlflow_run.info.run_id,
        output_file="fragments/bert-finetune-v3.spdx3.json",
    )
```

The resulting fragment can then be listed under
`[tool.pitloom.fragment] files` so it is merged into the wheel SBOM
at build time.

## New files and changes

### New source files

```text
src/pitloom/
└── extract/
    └── mlflow.py           <- MlflowExtractor, extract_from_mlflow_run
tests/
└── extract/
    └── test_mlflow.py
```

### Changes to existing files

| File | Change |
| :--- | :--- |
| `src/pitloom/loom.py` | Add `from_mlflow_run()` top-level function |
| `pyproject.toml` | Add `mlflow` optional-dependency group |

## Test plan

| Test | Description |
| :--- | :--- |
| `test_extract_basic_tags` | Mock `mlflow.get_run`; assert SPDX fields are populated from stav-keyed tags. |
| `test_extract_fallback_aliases` | Use non-stav tag keys; assert field mapping still works. |
| `test_params_become_hyperparameters` | Assert all `log_param` entries appear in `ai_hyperparameter`. |
| `test_metrics_become_annotations` | Assert metrics produce Annotation elements in the fragment. |
| `test_energy_consumption_promoted` | Assert `energyConsumptionTraining` metric maps to `ai_energyConsumption`. |
| `test_missing_mlflow_import_error` | Import extractor without mlflow installed; assert `ImportError` with install hint. |
| `test_stav_not_required` | Run extraction without stav installed; assert fallback alias mapping works. |
| `test_output_file_written` | Pass `output_file`; assert JSON file is created at the path. |
| `test_loom_from_mlflow_run_delegates` | Assert `loom.from_mlflow_run()` calls `extract_from_mlflow_run()`. |

## References

- STAV ontology: <https://w3id.org/stav>
- STAV GitHub: <https://github.com/bact/stav>
- MLflow tracking API: <https://mlflow.org/docs/latest/ml/tracking/tracking-api/>
- SPDX 3.0 AI profile: <https://spdx.github.io/spdx-spec/v3.0/>
- SPDX AI BOM example: <https://github.com/bact/sentimentdemo>
