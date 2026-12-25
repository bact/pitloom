# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A source outcome that breaks a rule, which only a library caller can set,
is written as given with one ``WARNING:``; Pitloom's own writers give none
(``tests/conftest.py`` fails any other test that sees the line).

See also: :mod:`pitloom.assemble.spdx3.provenance`,
``test_model_source_outcome.py`` (the outcomes as written).
"""

from __future__ import annotations

import logging

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.logging_config import CODE_ATTR
from tests._assembling import build_model

_SOURCE = cm.SourceRef(label="m.gguf", kind="artifact-content")
_BAD = cm.SourceOutcome(source=_SOURCE, outcome="failed", reason="unheard-of")
_GOOD = cm.SourceOutcome(source=_SOURCE, outcome="failed", reason="no-reader")


@pytest.mark.handed_in_bad_data
def test_a_caller_s_bad_outcome_is_written_and_said_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Both forms are written, in one run that says one ``WARNING:``."""
    assert not cm.outcome_problems(_GOOD)
    model = AiModelMetadata(name="m", source_outcome=[_GOOD, _BAD])
    caplog.set_level(logging.WARNING)
    creation = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
    sbom = build_model(model, creation).to_json()
    assert "unheard-of" in sbom
    said = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert [(getattr(r, CODE_ATTR, None), r.getMessage()) for r in said] == [
        (
            "claim-invalid/source-outcome",
            "FILE=m.gguf: source outcome breaks a rule (reason-not-of-outcome); "
            "written as given",
        )
    ]
