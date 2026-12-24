# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A float has one spelling on every route into an SBOM, and stays a float
in the library API.

See also: tests/core/test_scalar_text.py (the spelling itself).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import _ai_package
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.canonical_json import canonical_json
from pitloom.core.scalar_text import scalar_text
from pitloom.core.source_metadata import source_element_text, value_text
from pitloom.extract.ai_model.hf_config import config_fields

# (value, its one spelling)
_FLOATS = [
    (math.inf, "INF"),
    (-math.inf, "-INF"),
    (math.nan, "NaN"),
    (1e-7, "1e-7"),
]
_ROUTES = [
    pytest.param(scalar_text, "{}", id="scalar"),
    pytest.param(value_text, "{}", id="property"),
    pytest.param(source_element_text, "{}", id="source-metadata-element"),
    pytest.param(lambda v: canonical_json([v]), "[{}]", id="collection"),
    pytest.param(lambda v: _hyperparameter(v), "{}", id="hyperparameter"),
    pytest.param(lambda v: _hyperparameter([v]), "[{}]", id="listed"),
    pytest.param(lambda v: _hyperparameter((v,)), "[{}]", id="tuple"),
    pytest.param(lambda v: _hyperparameter({"a": v}), '{{"a":{}}}', id="mapping"),
]


def _hyperparameter(value: Any) -> str:
    package = spdx3.ai_AIPackage()
    model = AiModelMetadata(hyperparameters={"x": value})
    # pylint: disable-next=protected-access
    _ai_package._populate_ai_pkg_hyperparameters(package, model)
    return str(package.ai_hyperparameter[0].value)


@pytest.mark.parametrize("route, shape", _ROUTES)
@pytest.mark.parametrize("value, text", _FLOATS, ids=[t for _, t in _FLOATS])
def test_every_route_spells_a_float_the_same(
    route: Any, shape: str, value: float, text: str
) -> None:
    special = not math.isfinite(value)
    # RFC 8785 has no number for NaN or an infinity: quoted inside JSON.
    expected = f'"{text}"' if special and shape != "{}" else text
    assert route(value) == shape.format(expected)


def test_the_library_keeps_a_float_a_float() -> None:
    config = {"rope_theta": math.inf, "sliding_window": [math.nan]}
    values = config_fields(config, {}, {}).hyperparameters
    stated = {key: found.value for key, found in values.items()}
    assert stated == {"rope_theta": math.inf, "sliding_window": [math.nan]}


def test_no_decimal_property_is_written() -> None:
    """``xsd:decimal`` holds neither NaN nor an infinity: Pitloom writes none
    of SPDX 3.0.1's four."""
    source = Path(_ai_package.__file__).parents[2]
    names = (
        "ai_energyQuantity",
        "security_percentile",
        "security_probability",
        "security_score",
    )
    written = [
        (path.name, name)
        for path in sorted(source.rglob("*.py"))
        for name in names
        if name in path.read_text(encoding="utf-8")
    ]
    assert written == []
