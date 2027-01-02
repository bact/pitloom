# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rows of the table of licence lists for AI models and datasets: cards,
model files, and what a Hub shows beside them.

See also: :mod:`pitloom.core._licence_list_rows` (projects and packages).
"""

from __future__ import annotations

from typing import Final

from pitloom.core._licence_list_types import (
    NOT_READ,
    ONE,
    UNSTATED,
    ListReading,
    Spec,
)

_READ_ON: Final = "2026-12-24"
_NO_SPEC: Final = "There is no official specification"

_MODEL_CARD_FIELDS: Final = (
    "https://github.com/huggingface/hub-docs/blob/main/modelcard.md"
)
_DATASET_CARD_FIELDS: Final = (
    "https://github.com/huggingface/hub-docs/blob/main/datasetcard.md"
)
_CARD_DATA: Final = (
    "https://github.com/huggingface/huggingface_hub/blob/main/src/"
    "huggingface_hub/repocard_data.py"
)
_NAME_WORDS: Final = (
    "If license = other (license not in "
    "https://hf.co/docs/hub/repositories-licenses), specify an id for it here ..."
)

MODEL_ROWS: Final = (
    ListReading(
        kind="huggingface-model-card",
        source="Hugging Face model card",
        field="license",
        reading=UNSTATED,
        applied=UNSTATED,
        note="read on the Hub; in a local folder with `--enrich`, declared "
        "beside the licence of the model file where the two differ. An item that "
        "names none (`other`, `unknown`) is left out beside one that does, but "
        "for an `other` that `license_name` names",
        spec=Spec(
            title="Model cards",
            url="https://huggingface.co/docs/hub/model-cards#specifying-a-license",
            read=_READ_ON,
            words='license: "any valid license identifier"',
        ),
        reader="pitloom.extract.card_licence.card_licences",
    ),
    ListReading(
        kind="huggingface-dataset-card",
        source="Hugging Face dataset card",
        field="license",
        reading=UNSTATED,
        applied=UNSTATED,
        note="read for a dataset that a Hub model lists, and for a dataset "
        "directory that a `loom` library call such as `loom.add_dataset()` "
        "names; `loom project` reads no dataset card",
        spec=Spec(
            title="huggingface_hub, DatasetCardData",
            url=_CARD_DATA,
            read=_READ_ON,
            words="License(s) of this dataset.",
        ),
        reader="pitloom.extract.dataset.card.read_dataset_card",
    ),
    ListReading(
        kind="huggingface-dataset-license-name",
        source="Hugging Face dataset card",
        field="license_name, license_link",
        reading=ONE,
        applied=ONE,
        note="read when the licence is `other` alone, in a card read as above",
        spec=Spec(
            title="Dataset card metadata",
            url=_DATASET_CARD_FIELDS,
            read=_READ_ON,
            words=_NAME_WORDS,
        ),
        reader="pitloom.extract.dataset.licence.dataset_licence",
    ),
    ListReading(
        kind="huggingface-model-license-name",
        source="Hugging Face model card",
        field="license_name, license_link",
        reading=ONE,
        applied=ONE,
        note="read when the licence is `other`, alone or in a list, in "
        "a card read as above: the name with the link (`Acme (LICENSE.md)`), or "
        "the name alone when it is an SPDX licence that the link does not "
        "contradict; the text of a licence file in words of its own goes before "
        "the name of an `other` alone",
        spec=Spec(
            title="Model card metadata",
            url=_MODEL_CARD_FIELDS,
            read=_READ_ON,
            words=_NAME_WORDS,
        ),
        reader="pitloom.extract.card_licence.card_licences",
    ),
    ListReading(
        kind="huggingface-hub-tags",
        source="Hugging Face Hub tags",
        field="license:*",
        reading=UNSTATED,
        spec=Spec(
            title="Hub tags",
            url=None,
            read=_READ_ON,
            words=f"{_NO_SPEC}: the Hub makes these tags from the card.",
        ),
        status=NOT_READ,
    ),
    ListReading(
        kind="huggingface-config-json",
        source="config.json of a model",
        field="none",
        reading=UNSTATED,
        spec=Spec(
            title="config.json",
            url=None,
            read=_READ_ON,
            words=f"{_NO_SPEC}, and no licence key is documented.",
        ),
        status=NOT_READ,
    ),
    ListReading(
        kind="gguf",
        source="GGUF",
        field="general.license, general.license.name",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        note="the name when the first field is absent or a placeholder such as `other`",
        spec=Spec(
            title="GGUF",
            url="https://github.com/ggml-org/ggml/blob/master/docs/gguf.md",
            read=_READ_ON,
            words="License of the model, expressed as a SPDX license expression ...",
            version="3",
        ),
        reader="pitloom.extract.ai_model._gguf_licence.read_gguf_license",
    ),
    ListReading(
        kind="gguf-license-link",
        source="GGUF",
        field="general.license.link",
        reading=ONE,
        spec=Spec(
            title="GGUF",
            url="https://github.com/ggml-org/ggml/blob/master/docs/gguf.md",
            read=_READ_ON,
            words="general.license.link: string: URL to the license.",
            version="3",
        ),
        status=NOT_READ,
    ),
    ListReading(
        kind="safetensors-modelspec",
        source="Safetensors",
        field="modelspec.license",
        reading=ONE,
        applied=ONE,
        spec=Spec(
            title="Stability AI Model Metadata Standard",
            url="https://github.com/Stability-AI/ModelSpec/blob/master/README.md",
            read=_READ_ON,
            words="If the model is under any form of license terms or restrictions, "
            "they should be clearly identified here.",
            version="1.0.1",
        ),
        reader="pitloom.extract.ai_model.safetensors.read_safetensors",
    ),
    ListReading(
        kind="safetensors",
        source="Safetensors",
        field="license",
        reading=ONE,
        applied=ONE,
        note="read when there is no `modelspec.license`",
        spec=Spec(
            title="Safetensors metadata",
            url=None,
            read=_READ_ON,
            words=f"{_NO_SPEC} of the key: it holds one text.",
        ),
        reader="pitloom.extract.ai_model.safetensors.read_safetensors",
    ),
    ListReading(
        kind="onnx",
        source="ONNX",
        field="model_license",
        reading=ONE,
        applied=ONE,
        spec=Spec(
            title="ONNX intermediate representation",
            url="https://github.com/onnx/onnx/blob/main/docs/IR.md",
            read=_READ_ON,
            words="The well-known name or URL of the license under which the model is "
            "made available.",
        ),
        reader="pitloom.extract.ai_model._onnx_properties.resolve_onnx_license",
    ),
    ListReading(
        kind="coreml",
        source="Core ML, in the model's metadata",
        field="license",
        reading=ONE,
        applied=ONE,
        spec=Spec(
            title="Core ML model format",
            url="https://github.com/apple/coremltools/blob/main/mlmodel/format/"
            "Model.proto",
            read=_READ_ON,
            words="Model metadata, consisting of a short description, a version "
            "string, an author, a license, and any other user defined key/value "
            "meta data.",
        ),
        reader="pitloom.extract.ai_model.coreml.read_coreml",
    ),
    ListReading(
        kind="tflite",
        source="TensorFlow Lite, in the model's metadata",
        field="license",
        reading=ONE,
        applied=ONE,
        spec=Spec(
            title="TensorFlow Lite model metadata schema",
            url="https://github.com/tensorflow/tflite-support/blob/master/"
            "tensorflow_lite_support/metadata/metadata_schema.fbs",
            read=_READ_ON,
            words="Licenses that may apply to this model. license:string;",
        ),
        reader="pitloom.extract.ai_model.tflite.read_tflite",
    ),
    ListReading(
        kind="pytorch-pt2",
        source="PyTorch PT2 archive",
        field="extra/license",
        reading=ONE,
        applied=ONE,
        spec=Spec(
            title="PT2 extra files",
            url=None,
            read=_READ_ON,
            words=f"{_NO_SPEC} of the file's name: it holds one text.",
        ),
        reader="pitloom.extract.ai_model.pytorch_pt2.read_pytorch_pt2",
    ),
    ListReading(
        kind="croissant",
        source="Croissant",
        field="license",
        reading=UNSTATED,
        applied=UNSTATED,
        note="read only when a `loom` library call passes `croissant=` with a "
        "local file; `loom project` reads no Croissant file",
        spec=Spec(
            title="Croissant format specification",
            url="https://docs.mlcommons.org/croissant/docs/croissant-spec.html",
            read=_READ_ON,
            version="1.0",
            words="The license of the dataset.",
        ),
        reader="pitloom.extract.dataset.croissant.read_croissant",
    ),
)
