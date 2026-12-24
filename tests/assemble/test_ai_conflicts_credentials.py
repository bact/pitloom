# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in the name of a base model, or in a word of relation to
one, is written masked in the records of a model's base models, in who
agrees and in each ``Note``, as in every other conflict record.

See also: tests/assemble/test_ai_conflicts.py (the records) and
tests/test_credential_surfaces_conflicts.py (the routes).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from dataclasses import replace
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_statements import BaseStatement
from pitloom.core.credential_policy import CredentialPolicy, full_fingerprint
from tests._assembling import build_model
from tests._author_routes import CREATED
from tests._base_model_steps import Steps, claims_in, met, read_model

pytestmark = pytest.mark.platform  # a card written and read

_S = "Zq7SECRET"
_BASE = f"https://u:{_S}@h.example/o/a"
_CARD = f"https://h.example/o/b?token={_S}2"
_WORD = f"https://h.example/how?token={_S}3"
_GONE = f"https://u:{_S}4@h.example/o/z"
_WARN = CredentialPolicy()
_REFUSE = CredentialPolicy(refuse=True)
_ACCEPT = CredentialPolicy(
    accepted=frozenset(map(full_fingerprint, (_BASE, _CARD, _WORD))), refuse=True
)


def _model(tmp_path: Path) -> AiModelMetadata:
    """Bases of a file and a card, a card's word of relation beside a tag's,
    a source that agrees, and the tags of a base model a caller took out."""
    model = read_model(_BASE)
    steps = [
        Steps.tags(_BASE, "finetune", "quantized"),
        Steps.card(f"base_model: ['{_BASE}', '{_CARD}']\nbase_model_relation: {_WORD}"),
    ]
    model = met(tmp_path, model, *steps)
    claim = replace(
        claims_in(model, "base_model")[0],
        source=cm.SourceRef(label=f"see {_BASE}", kind=cm.KIND_CARD),
    )
    model.base_model_conflicts += (BaseStatement(_BASE, claim),)
    (tags,) = model.base_model_relation_conflicts
    model.base_model_relation_conflicts += (tags._replace(base=_GONE),)
    return model


@pytest.mark.parametrize("policy", [_WARN, _ACCEPT], ids=["warn", "accept"])
def test_no_credential_of_a_base_model_is_written(
    tmp_path: Path, policy: CredentialPolicy, caplog: pytest.LogCaptureFixture
) -> None:
    exporter = build_model(_model(tmp_path), CREATED)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        text = exporter.to_json(credentials=policy)
    assert _S not in text and _S not in caplog.text
    said = [
        json.loads(one["statement"])
        for one in json.loads(text)["@graph"]
        if one["type"] == "Annotation"
    ]
    of_bases, of_relation = (one for one in said if one["kind"] == "conflict")
    second, first = of_bases["candidate"]
    masked = "https://***:***@h.example/o/a"
    assert (first["value"], second["value"]) == (
        masked,
        "https://h.example/o/b?token=***",
    )
    assert f"see {masked}" in [one["source"] for one in first["agrees"]]
    found = of_relation["candidate"]
    assert {one["note"] for one in found} == {f"of the base model {masked}"}
    assert "https://h.example/how?token=***" in [one["value"] for one in found]
    (fields,) = [one["field"] for one in said if one["kind"] == "fields"]
    assert "of the base model https://***:***@h.example/o/z, which" in json.dumps(
        fields["base_model_relation"]
    )


def test_a_credential_of_a_base_model_is_refused_when_asked(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    exporter = build_model(_model(tmp_path), CREATED)
    with pytest.raises(ValueError) as refused:
        exporter.to_json(credentials=_REFUSE)
    assert _S not in str(refused.value) and _S not in caplog.text
