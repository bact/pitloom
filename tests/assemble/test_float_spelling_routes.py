# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A float has one spelling on every route into an SBOM, and stays a float
in the library API.

See also: tests/core/test_scalar_text.py (the spelling itself).
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterator
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import FragmentMergeError, generate_merged_sbom
from pitloom.assemble.spdx3 import _ai_package
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.canonical_json import canonical_json
from pitloom.core.scalar_text import scalar_text
from pitloom.core.source_metadata import source_element_text, value_text
from pitloom.extract.ai_model.hf_config import config_fields
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform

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


_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_AGENT = "https://spdx.org/spdxdocs/frag/agent"
# Each decimal property, with an element type that has it and its other values.
_ELEMENTS: dict[str, tuple[str, dict[str, Any]]] = {
    "ai_energyQuantity": (
        "ai_EnergyConsumptionDescription",
        {"ai_energyUnit": "kilowattHour"},
    ),
    "security_percentile": (
        "security_EpssVulnAssessmentRelationship",
        {"security_probability": "0.5"},
    ),
    "security_probability": (
        "security_EpssVulnAssessmentRelationship",
        {"security_percentile": "0.5"},
    ),
    "security_score": (
        "security_CvssV2VulnAssessmentRelationship",
        {"security_vectorString": "AV:N/AC:L/Au:N/C:P/I:P/A:P"},
    ),
}
_DECIMALS = sorted(_ELEMENTS)


def _write_fragment(path: Path, name: str, stated: str) -> None:
    kind, others = _ELEMENTS[name]
    element: dict[str, Any] = {"type": kind, name: stated, **others}
    if kind.startswith("security_"):
        element.update(
            spdxId="https://spdx.org/spdxdocs/frag/assessment",
            creationInfo="_:c",
            relationshipType="hasAssessmentFor",
            to=[_AGENT],
        )
        element["from"] = _AGENT
        graph = [element]
    else:  # a blank node, held by the model it describes
        element["@id"] = "_:energy"
        graph = [
            {
                "type": "ai_AIPackage",
                "spdxId": "https://spdx.org/spdxdocs/frag/model",
                "creationInfo": "_:c",
                "name": "m",
                "ai_energyConsumption": {
                    "type": "ai_EnergyConsumption",
                    "ai_trainingEnergyConsumption": [element],
                },
            }
        ]
    info = {
        "type": "CreationInfo",
        "@id": "_:c",
        "specVersion": "3.0.1",
        "created": "2026-01-01T00:00:00Z",
        "createdBy": [_AGENT],
    }
    agent = {"type": "Agent", "spdxId": _AGENT, "creationInfo": "_:c", "name": "a"}
    path.write_text(
        json.dumps({"@context": _CONTEXT, "@graph": [info, agent, *graph]}),
        encoding="utf-8",
    )


def _values(node: Any, name: str) -> Iterator[Any]:
    """The values of every *name* key in the JSON *node*, nested ones too."""
    if isinstance(node, dict):
        if name in node:
            yield node[name]
        node = list(node.values())
    if isinstance(node, list):
        for item in node:
            yield from _values(item, name)


def _hyperparameter(value: Any) -> str:
    package = spdx3.ai_AIPackage()
    model = AiModelMetadata(hyperparameters={"x": value})
    # pylint: disable-next=protected-access
    _ai_package._populate_ai_pkg_hyperparameters(package, model)
    entry = package.ai_hyperparameter[0]
    assert isinstance(entry, spdx3.DictionaryEntry)
    return str(entry.value)


@pytest.mark.parametrize("route, shape", _ROUTES)
@pytest.mark.parametrize("value, text", _FLOATS, ids=[t for _, t in _FLOATS])
def test_every_route_spells_a_float_the_same(
    route: Any, shape: str, value: float, text: str
) -> None:
    special = not math.isfinite(value)
    # RFC 8785 has no number for NaN or an infinity: quoted inside JSON.
    expected = f'"{text}"' if special and shape != "{}" else text
    assert route(value) == shape.format(expected)


@pytest.mark.parametrize(
    "value, text",
    [
        (["a\ud800", 1e-7], '["a\\\\ud800",1e-7]'),
        ({"\ud800": ("\udfff",)}, '{"\\\\ud800":["\\\\udfff"]}'),
        ({"\ud800"}, '["\\\\ud800"]'),
        (MappingProxyType({"a": math.inf}), '{"a":"INF"}'),
        (MappingProxyType({"a": "\ud800"}), '{"a":"\\\\ud800"}'),
    ],
    ids=["list", "nested", "set", "mapping", "mapping-surrogate"],
)
def test_a_hyperparameter_collection_of_any_kind_is_its_json_text(
    value: Any, text: str
) -> None:
    assert _hyperparameter(value) == text


@pytest.mark.parametrize(
    "rows, text",
    [([1e-7, math.nan], '[1e-7,"NaN"]'), ([[1, 2]], "[[1,2]]")],
    ids=["floats", "2d"],
)
def test_a_numpy_array_hyperparameter_is_its_json_text(rows: Any, text: str) -> None:
    numpy = pytest.importorskip("numpy")
    assert _hyperparameter(numpy.array(rows)) == text


def test_the_library_keeps_a_float_a_float() -> None:
    config = {"rope_theta": math.inf, "sliding_window": [math.nan]}
    values = config_fields(config, {}, {}).hyperparameters
    stated = {key: found.value for key, found in values.items()}
    assert stated == {"rope_theta": math.inf, "sliding_window": [math.nan]}


@pytest.mark.parametrize("stated", ["INF", "-INF", "NaN", "Infinity", "1e999"], ids=str)
@pytest.mark.parametrize("name", _DECIMALS)
def test_a_fragment_with_no_finite_decimal_is_not_merged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, stated: str
) -> None:
    _write_fragment(tmp_path / "f.json", name, stated)
    with pytest.raises(FragmentMergeError):
        generate_merged_sbom(tmp_path, output_path=tmp_path / "out.spdx3.json")
    assert f"{name} is" in caplog.text
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert "fragment-invalid" in codes
    assert not (tmp_path / "out.spdx3.json").exists()


@pytest.mark.parametrize(
    "stated, written",
    [
        ("0.0000001", "0.0000001"),
        ("10000000000000000000000", "10000000000000000000000"),
        ("-0.000000025", "-0.000000025"),
        ("0.5", "0.5"),
    ],
)
@pytest.mark.parametrize("name", _DECIMALS)
def test_a_merged_decimal_is_written_without_an_exponent(
    tmp_path: Path, name: str, stated: str, written: str
) -> None:
    fragments = tmp_path / "fragments"
    fragments.mkdir()
    _write_fragment(fragments / "f.json", name, stated)
    out = tmp_path / "out.spdx3.json"
    generate_merged_sbom(fragments, output_path=out)
    graph = json.loads(out.read_bytes())["@graph"]
    assert list(_values(graph, name)) == [written]
    assert_spdx3_valid(out)
