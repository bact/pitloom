# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry of a name made from a model file's name
(:mod:`pitloom.core.model_name_entry`): its source named as the model's
other claims name it, and the name it was made from in ``Note`` when that
is not its source's.

See also: tests/core/test_model_format_entry.py (the format's claim, which
names a renamed file alike) and tests/test_model_format_surfaces.py (a
renamed file in a project scan).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo
from pitloom.core.model_name_entry import cut_name_entry, file_name_entry

_RENAMED = "named m.onnx in the distribution"


def _note(entry: str) -> str | None:
    return cm.parse_claim_string(entry, field="name").claim.note


@pytest.mark.parametrize(
    ("label", "source", "note"),
    [
        (None, "m.onnx", None),
        ("pkg/m.onnx", "pkg/m.onnx", None),
        ("assets/m.bin", "assets/m.bin", _RENAMED),
        ("assets/M.onnx", "assets/M.onnx", _RENAMED),
    ],
    ids=["no-label", "same-name", "renamed", "renamed-case"],
)
def test_a_name_made_from_another_name_than_the_sources_says_so(
    label: str | None, source: str, note: str | None
) -> None:
    info = AiModelFormatInfo(
        file_name="m.onnx", model_format=AiModelFormat.ONNX, source_label=label
    )
    entry = file_name_entry(info)
    parsed = cm.parse_claim_string(entry, field="name").claim
    assert parsed.technique == "file-name-stem"
    assert parsed.source is not None
    assert parsed.source.label == source
    assert parsed.note == note


def test_a_cut_name_keeps_its_note() -> None:
    info = AiModelFormatInfo(
        file_name="m.onnx",
        model_format=AiModelFormat.ONNX,
        source_label="assets/m.bin",
    )
    entry = cut_name_entry(file_name_entry(info))
    assert "Change: cut" in entry
    assert _note(entry) == _RENAMED
