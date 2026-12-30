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
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core import passed_over_room
from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from tests._author_routes import CREATED, hook_sbom
from tests._license_graph import license_targets
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel

pytestmark = pytest.mark.platform  # a model file written and read

_KEY = "property.metadata_props."


_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"

[tool.hatch.build.targets.wheel]
packages = ["demo"]
"""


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


def _root(path: Path) -> Path:
    """A project of the package ``demo`` that holds the model *path*."""
    root = path.parent.parent.parent
    (root / "demo" / "__init__.py").write_text("", "utf-8")
    (root / "pyproject.toml").write_text(_PYPROJECT, "utf-8")
    return root


def _project(path: Path) -> str:
    return generate_project_sbom(_root(path), creation_metadata=CREATED, offline=True)


def _hook(path: Path) -> str:
    return hook_sbom(_root(path))


def _loom(path: Path, *argv: str | Path) -> str:
    out = path.with_name("o.json")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sys, "argv", ["loom", *map(str, argv), "-o", str(out)])
        assert __main__.main() == 0
    return out.read_text("utf-8")


def _cli_model(path: Path) -> str:
    return _loom(path, "model", path)


def _wheel_of(path: Path) -> Path:
    members = {"demo/__init__.py": b"", "demo/mod/m.onnx": path.read_bytes()}
    return write_model_wheel(path.parent / "w", members, tags=("py3-none-any",))


def _wheel(path: Path) -> str:
    return _loom(path, "wheel", _wheel_of(path), "--trust-model-files", "--offline")


def _embed(path: Path) -> str:
    wheel, root = _wheel_of(path), _root(path)
    return _loom(path, "embed-wheel", wheel, "--project-dir", root, "--offline")


_ROUTES = [_model, _cli_model, _project, _hook, _wheel, _embed]


@pytest.mark.parametrize("route", _ROUTES)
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
    # the file is named as the property's own claim names it, on every route
    named = {(one["source"], one.get("container")) for one in record["candidate"]}
    assert named == {(claims[field]["source"], claims[field].get("container"))}
    assert claims[field]["source"].endswith("m.onnx")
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
    cap = replace(passed_over_room.PASSED_OVER_CAP, limit=3)
    monkeypatch.setattr(passed_over_room, "PASSED_OVER_CAP", cap)
    keys = [("a", "123"), ("b", "1234"), ("c", "12")]
    props = [(key, value) for key, values in keys for value in values]
    sbom = _model(_write(tmp_path / "m.onnx", *props))
    records = _records(sbom)
    listed = {key: [v for v, *_ in _candidates(one)] for key, one in records.items()}
    assert listed == {"a": ["3", "1", "2"], "b": ["4", "1"]}
    notes = [one.get("note") for key in "ab" for one in records[key]["candidate"]]
    assert notes == [None] * 3 + ["2 more value(s) of the key not listed", None]
    assert "other values kept in conflict records" in capsys.readouterr().err


def test_the_length_of_the_values_is_capped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Of all keys together, with each key, twice, and the value that stands;
    one with no room is passed by, and a key with none listed has no record."""
    once = 2 * len("property.metadata_props.a") + len("z")
    cap = replace(passed_over_room.PASSED_OVER_CHARS_CAP, limit=once + 10)
    monkeypatch.setattr(passed_over_room, "PASSED_OVER_CHARS_CAP", cap)
    long = "x" * 6
    values = (long * 2, long, "1234", "z")
    props = [*(("a", value) for value in values), ("b", "y"), ("b", "z")]
    sbom = _model(_write(tmp_path / "m.onnx", *props))
    kept, *rest = _records(sbom)["a"]["candidate"]
    assert [one["value"] for one in (kept, *rest)] == ["z", "1234", long]
    assert kept["note"] == "1 more value(s) of the key not listed"
    assert list(_records(sbom)) == ["a"]
    err = capsys.readouterr().err
    assert "character conflict-record cap; 2 other" in err


def test_the_length_counted_is_that_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A control character is nine in the SBOM."""
    once = 2 * len("property.metadata_props.a") + len("z")
    cap = replace(passed_over_room.PASSED_OVER_CHARS_CAP, limit=once + 18)
    monkeypatch.setattr(passed_over_room, "PASSED_OVER_CHARS_CAP", cap)
    props = [("a", value) for value in ("\x01" * 3, "\x01" * 2, "z")]
    (record,) = _records(_model(_write(tmp_path / "m.onnx", *props))).values()
    assert [one["value"] for one in record["candidate"]] == ["z", "\\u0001" * 2]


@pytest.mark.parametrize("accepted", [True, False])
def test_a_credential_in_the_value_that_stands_is_masked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], accepted: bool
) -> None:
    """In the metadata and the record alike; one accepted is not refused."""
    url = "https://bob:FAKEpw12345@x.org/a"
    policy = CredentialPolicy(
        refuse=True, accepted=frozenset([fingerprint(url)] if accepted else [])
    )
    model = _write(tmp_path / "m.onnx", ("u", "ok"), ("u", url))
    if not accepted:
        with pytest.raises(ValueError, match="credentials"):
            generate_model_sbom(model, creation_metadata=CREATED, credentials=policy)
        return
    sbom = generate_model_sbom(model, creation_metadata=CREATED, credentials=policy)
    err = capsys.readouterr().err
    (kept,) = (o["metadata"] for o in _statements(sbom) if "metadata" in o)
    masked = "https://***:***@x.org/a"
    assert kept["metadata_props.u"] == masked
    values = [one["value"] for one in _records(sbom)["u"]["candidate"]]
    assert values == [masked, "ok"]
    assert "FAKEpw12345" not in sbom + err
    assert "as written" not in err and "the SBOM states it masked" in err


def test_no_value_is_said(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A value can be a secret of any form; the record holds it as stated."""
    props = ("api_key", "FAKEpw12345"), ("api_key", "FAKEpw67890")
    sbom = _model(_write(tmp_path / "m.onnx", *props))
    err = capsys.readouterr().err
    assert "api_key" in err and "FAKEpw" not in err
    assert "FAKEpw12345" in json.dumps(_records(sbom))


def test_a_key_past_the_property_cap_has_no_record(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nor do its values take the room of the others'."""
    props = [(f"k{number}", "1") for number in range(1001)]
    many = [("k1000", str(number)) for number in range(1002)]
    sbom = _model(_write(tmp_path / "m.onnx", *props, *many, ("k0", "2")))
    assert list(_records(sbom)) == ["k0"]
    err = capsys.readouterr().err
    assert "2 key(s) appear more than once" in err and "conflict-record cap" not in err
