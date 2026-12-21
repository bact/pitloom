# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The set of read formats that store a network
(:mod:`pitloom.extract.ai_model.network_formats`), pinned: a format added
or taken out changes what the variant rule may relate, so the change is made
here too.

See also: tests/extract/model_grouping/test_model_variants.py (the rule
that asks the set).
"""

from __future__ import annotations

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract.ai_model.format_roles import is_unread
from pitloom.extract.ai_model.network_formats import NETWORK_FORMATS


def test_network_formats_are_pinned_and_each_has_a_reader() -> None:
    assert NETWORK_FORMATS == {
        AiModelFormat.COREML,
        AiModelFormat.GGUF,
        AiModelFormat.HDF5,
        AiModelFormat.KERAS,
        AiModelFormat.ONNX,
        AiModelFormat.PYTORCH,
        AiModelFormat.PYTORCH_PT2,
        AiModelFormat.SAFETENSORS,
        AiModelFormat.TFLITE,
    }
    assert not any(is_unread(fmt) for fmt in NETWORK_FORMATS)
