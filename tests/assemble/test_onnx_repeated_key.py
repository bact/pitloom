# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A key an ONNX file repeats with different values: the last stands, as
protobuf keeps it, and one ``conflict/1`` record of the property lists them.

See also: tests/extract/ai_model/test_onnx_mocked.py (the ``WARNING:``).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.extract.ai_model import _onnx_properties
from tests._author_routes import CREATED
from tests._license_graph import license_targets
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform  # a model file written and read

_KEY = "property.metadata_props."


def _write(path: Path, *props: tuple[str, str]) -> Path:
    onnx = pytest.importorskip("onnx")
    make, kind = onnx.helper, onnx.TensorProto.FLOAT
    ends = [make.make_tensor_value_info(name, kind, [1]) for name in "xy"]
    node = make.make_node("Identity", ["x"], ["y"])
    graph = make.make_graph([node], "g", ends[:1], ends[1:])
    model = make.make_model(graph)
    for key, value in props:
        entry = model.metadata_props.add()
        entry.key, entry.value = key, value
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(model.SerializeToString())
    return path


def _statements(sbom: str) -> list[dict[str, Any]]:
    graph = json.loads(sbom)["@graph"]
    return [json.loads(e["statement"]) for e in graph if e["type"] == "Annotation"]


def _records(sbom: str) -> dict[str, dict[str, Any]]:
    found = [one for one in _statements(sbom) if one["kind"] == "conflict"]
    return {one["field"].removeprefix(_KEY): one for one in found}


def _candidates(record: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [
        (one["value"], one["status"], one["location"]) for one in record["candidate"]
    ]


def _model(path: Path) -> str:
    return generate_model_sbom(path, creation_metadata=CREATED)


def _project(path: Path) -> str:
    root = path.parent.parent
    (root / "__init__.py").write_text("", "utf-8")
    text = (
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1"\n'
    )
    (root.parent / "pyproject.toml").write_text(text, "utf-8")
    return generate_project_sbom(root.parent, creation_metadata=CREATED, offline=True)


@pytest.mark.parametrize("route", [_model, _project])
def test_the_values_of_a_repeated_key_are_recorded(route: Any, tmp_path: Path) -> None:
    model = _write(
        tmp_path / "demo" / "mod" / "m.onnx",
        ("model_license", "MIT"),
        ("task", "ner"),
        ("model_license", "Apache-2.0"),
        ("model_license", "MIT"),
        ("model_license", "ISC"),
    )
    sbom = route(model)
    graph = json.loads(sbom)["@graph"]
    assert license_targets(graph, ("hasDeclaredLicense",)) == ["ISC"]
    (record,) = _records(sbom).values()
    assert _candidates(record) == [
        ("ISC", "selected", "/metadata_props/4/value"),
        ("Apache-2.0", "passed-over", "/metadata_props/2/value"),
        ("MIT", "passed-over", "/metadata_props/0/value"),
    ]
    field = f"{_KEY}model_license"
    assert record["rule"] == {field: "source-order"}
    fields = [one["field"] for one in _statements(sbom) if one["kind"] == "fields"]
    (claims,) = [one for one in fields if field in one]
    assert claims[field]["rule"] == "source-order"
    assert "rule" not in claims[f"{_KEY}task"]
    written = tmp_path / "o.json"
    written.write_text(sbom, "utf-8")
    assert_spdx3_valid(written)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (["1", "1"], None),
        (["", "1"], None),  # an empty value states nothing
        (["1", ""], ["", "1"]),
        (["1", "2", "2"], ["2", "1"]),
    ],
    ids=str,
)
def test_when_the_values_differ(
    tmp_path: Path, values: Sequence[str], expected: list[str] | None
) -> None:
    path = _write(tmp_path / "m.onnx", *(("k", value) for value in values))
    records = _records(_model(path))
    got = [value for value, *_ in _candidates(records["k"])] if records else None
    assert got == expected


def test_a_credential_of_a_value_left_out_is_masked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    url = "https://bob:FAKEpw12345@example.com/x"
    sbom = _model(_write(tmp_path / "m.onnx", ("u", url), ("u", "y")))
    assert "https://***:***@example.com/x" in json.dumps(_records(sbom))
    assert "FAKEpw" not in sbom + capsys.readouterr().err


def test_the_values_past_the_cap_are_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The cap is on the other values of all keys together."""
    monkeypatch.setattr(_onnx_properties, "MAX_MODEL_ENTRIES", 3)
    keys = [("a", "123"), ("b", "1234"), ("c", "12")]
    props = [(key, value) for key, values in keys for value in values]
    sbom = _model(_write(tmp_path / "m.onnx", *props))
    records = _records(sbom)
    listed = {key: [v for v, *_ in _candidates(one)] for key, one in records.items()}
    assert listed == {"a": ["3", "1", "2"], "b": ["4", "1"]}
    notes = [one.get("note") for key in "ab" for one in records[key]["candidate"]]
    assert notes == [None] * 3 + ["2 more value(s) of the key not listed", None]
    assert "other values kept in conflict records" in capsys.readouterr().err


def test_a_key_past_the_property_cap_has_no_record(tmp_path: Path) -> None:
    props = [(f"k{number}", "1") for number in range(1001)]
    sbom = _model(_write(tmp_path / "m.onnx", *props, ("k0", "2"), ("k1000", "2")))
    assert list(_records(sbom)) == ["k0"]
