# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""When a model card's licence differs from the model file's: not in another
spelling, a more or a less exact name, or a term of it; never a placeholder.

See also: tests/assemble/test_model_card_licence.py (what the SBOM holds).
"""

from __future__ import annotations

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract._model_licence_conflict import (
    differing_licences,
    model_licence_record,
)


@pytest.mark.parametrize(
    ("own", "card"),
    [
        ("MIT", "MIT License"),
        ("Apache License 2.0", "apache-2.0"),
        ("GPL-2.0-only", "gpl-2.0"),
        ("BSD", "bsd-3-clause"),
        ("bsd-3-clause", "BSD"),
        ("MIT/X11", "mit"),
        ("MIT OR Apache-2.0", "mit"),
        ("My own  terms", "my own terms"),
        ("CreativeML Open RAIL-M", "creativeml-openrail-m"),
        ("FLUX.1 [dev] Non-Commercial License", "flux-1-dev-non-commercial-license"),
        ("Gemma License", "gemma"),
        ("OpenRAIL++ License", "openrail++"),
        ("Llama 3.1", "llama3.1"),
        ("MIT", "unknown"),
        ("MIT", "other"),
        ("MIT", "NOASSERTION"),
    ],
)
def test_no_difference(own: str, card: str) -> None:
    assert not differing_licences([own], [card])


@pytest.mark.parametrize(
    ("own", "card"),
    [
        ("MIT", "apache-2.0"),
        ("GPL-2.0-only", "gpl-2.0-or-later"),
        ("NONE", "mit"),
        ("mit", "none"),
        ("My own terms", "mit"),
        ("Llama 3", "llama3.1"),
        ("OpenRAIL++ License", "openrail"),
        ("Llama 3.1", "llama31"),
        ("BigScience OpenRAIL", "bigscience-openrail+"),
        ("(+)", "(-)"),
        ("()", "[]"),
        ("MIT", "openrail"),
        ("MIT OR Apache-2.0", "gpl-3.0"),
    ],
)
def test_a_difference(own: str, card: str) -> None:
    assert differing_licences([own], [card]) == (card,)


def test_each_licence_is_held_to_each() -> None:
    card = ["mit", "gpl-3.0", "other", "isc"]
    assert differing_licences(["MIT", "ISC"], card) == ("gpl-3.0",)


def test_no_record_without_a_card() -> None:
    assert model_licence_record(AiModelMetadata(license="MIT"), []) is None
