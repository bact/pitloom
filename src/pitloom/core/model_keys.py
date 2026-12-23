# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance keys an AI model reader writes into the SBOM.

A key is singular, also when its field holds a list or a map (the naming
rule of the provenance taxonomy, owner, 2026-12-09); the field names of
:class:`~pitloom.core.ai_metadata.AiModelMetadata` and of a warning that
names a field keep their spelling. A sub-key of :data:`PROPERTY_PREFIX` or
:data:`HYPERPARAMETER_PREFIX` is the file's own key, or Pitloom's name of a
property, as the property is named.

See also: :mod:`pitloom.core.model_originators` (the originators' key).
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ARCHIVE_CONTENT_PROPERTY",
    "DATASET_KEY",
    "ENRICHED_DATASET_PREFIX",
    "HYPERPARAMETER_PREFIX",
    "INPUT_KEY",
    "LABEL_PROPERTY",
    "MODEL_FORMAT_KEY",
    "MODEL_FORMAT_VERSION_KEY",
    "OUTPUT_KEY",
    "PROPERTY_PREFIX",
    "property_key",
]

#: The key of a model's training datasets (``datasets``).
DATASET_KEY: Final = "dataset"
#: What starts the key of one dataset, before its name, in the record of
#: what an enrichment run added (``dataset.squad``).
ENRICHED_DATASET_PREFIX: Final = f"{DATASET_KEY}."
#: The key of a model's inputs (``inputs``).
INPUT_KEY: Final = "input"
#: The key of a model's outputs (``outputs``).
OUTPUT_KEY: Final = "output"
#: The key of the model file's format (``format_info.model_format``) and
#: of its version (``format_info.format_version``).
MODEL_FORMAT_KEY: Final = "model_format"
MODEL_FORMAT_VERSION_KEY: Final = "format_version"
#: The prefix of a hyperparameter's key (``hyperparameters``).
HYPERPARAMETER_PREFIX: Final = "hyperparameter"
#: The prefix of a property's key (``properties``).
PROPERTY_PREFIX: Final = "property"

#: Pitloom's own names of a property that holds a list, singular in the
#: artifact-metadata record and in its provenance key alike (owner,
#: 2026-12-09): a model's labels and an archive's member listing.
LABEL_PROPERTY: Final = "label"
ARCHIVE_CONTENT_PROPERTY: Final = "archive_content"


def property_key(name: str) -> str:
    """The key of the property *name*: ``property.<name>``."""
    return f"{PROPERTY_PREFIX}.{name}"
