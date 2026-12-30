# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model card that lists several licences: the SBOM declares each, concludes
none, and says the card does not tell how they combine; for a card on the Hub
and one beside a local model, on each surface that reads a model.

See also: tests/extract/test_card_licence.py (the reading).
"""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any, cast

import pytest

from pitloom import __main__
from pitloom.assemble import generate_model_sbom
from tests._author_routes import CREATED
from tests._root_licence import graph_of_sbom, said
from tests.conformance.g7ai_surfaces import MODEL_SURFACES
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)

pytestmark = pytest.mark.usefixtures("licenseid_db_path")

_COMMENT = (
    "The model card lists several licences; it does not say whether they "
    "combine as AND or OR."
)


def _model(graph: list[dict[str, Any]]) -> dict[str, Any]:
    (package,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    return package


def _assert_each_is_declared(graph: list[dict[str, Any]]) -> None:
    package = _model(graph)
    found = said(graph, package["spdxId"])
    assert (found.declared, found.concluded) == (["Apache-2.0", "MIT"], [])
    assert _COMMENT in package["comment"].splitlines()


def _local(folder: Path, licence: str) -> Path:
    """A model file that states no licence, beside a card that does."""
    folder.mkdir()
    header = b'{"__metadata__":{"format":"pt"}}'
    model = folder / "m.safetensors"
    model.write_bytes(struct.pack("<Q", len(header)) + header)
    (folder / "README.md").write_bytes(f"---\nlicense: {licence}\n---\n".encode())
    return model


@pytest.mark.parametrize("surface", list(MODEL_SURFACES))
def test_a_hub_card(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)  # "acme/model" must not name a local path
    card = _make_card_data(license=["mit", "apache-2.0"])
    with _patch_hf_calls(card_data=card):
        # A Hub id, not a path: a Path would turn the slash round on Windows.
        sbom = MODEL_SURFACES[surface](cast(Path, "acme/model"), tmp_path, monkeypatch)
    _assert_each_is_declared(graph_of_sbom(sbom))


def _claims(graph: list[dict[str, Any]]) -> list[tuple[str, object]]:
    """The value and location of each claim of the licence of the model."""
    subject = _model(graph)["spdxId"]
    (held,) = [
        fields["field"]["license"]
        for e in graph
        if e["type"] == "Annotation" and e["subject"] == subject
        for fields in [json.loads(e["statement"])]
        if fields["kind"] == "fields" and "license" in fields["field"]
    ]
    return [(claim["value"], claim["location"]) for claim in held]


_NAMED = "[mit, other]\nlicense_name: Acme\nlicense_link: LICENSE.md"
_NAMED_CLAIMS = [
    ("MIT", "#/license"),
    ("Acme (LICENSE.md)", ["#/license", "#/license_name", "#/license_link"]),
]


@pytest.mark.parametrize("route", ["hub", "local"])
def test_an_other_is_declared_by_its_name(route: str, tmp_path: Path) -> None:
    if route == "hub":
        card = _make_card_data(license=["mit", "other"], license_name="Acme")
        card["license_link"] = "LICENSE.md"
        with _patch_hf_calls(card_data=card):
            sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    else:
        model = _local(tmp_path / "m", _NAMED)
        sbom = generate_model_sbom(model, creation_metadata=CREATED, enrich=True)
    graph = graph_of_sbom(sbom)
    found = said(graph, _model(graph)["spdxId"])
    assert (sorted(found.declared), found.concluded) == (
        ["Acme (LICENSE.md)", "MIT"],
        [],
    )
    assert _claims(graph) == _NAMED_CLAIMS
    assert _COMMENT in _model(graph)["comment"].splitlines()


def test_a_hub_card_with_a_list_of_one() -> None:
    with _patch_hf_calls(card_data=_make_card_data(license=["mit"])):
        graph = graph_of_sbom(
            generate_model_sbom("acme/model", creation_metadata=CREATED)
        )
    assert said(graph, _model(graph)["spdxId"]).declared == ["MIT"]
    assert _COMMENT not in _model(graph).get("comment", "")


def test_a_card_beside_a_local_model(tmp_path: Path) -> None:
    model = _local(tmp_path / "m", "[mit, apache-2.0]")
    graph = graph_of_sbom(
        generate_model_sbom(model, creation_metadata=CREATED, enrich=True)
    )
    _assert_each_is_declared(graph)
    # the run's own record says each value it added
    added = [
        e["statement"]
        for e in graph
        if e["type"] == "Annotation" and "apache-2.0" in e["statement"]
    ]
    assert any("mit" in statement for statement in added)


def test_the_command_reads_a_card_beside_a_local_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = _local(tmp_path / "m", "[mit, apache-2.0]")
    out = tmp_path / "out.json"
    argv = ["loom", "model", str(model), "--enrich", "-o", str(out)]
    monkeypatch.setattr("sys.argv", argv)
    assert __main__.main() == 0
    _assert_each_is_declared(json.loads(out.read_bytes())["@graph"])


@pytest.mark.parametrize("stated", ["3", "{a: mit}"])
def test_a_local_card_licence_that_is_no_text_is_said(
    stated: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    model = _local(tmp_path / "m", stated)
    graph = graph_of_sbom(
        generate_model_sbom(model, creation_metadata=CREATED, enrich=True)
    )
    assert said(graph, _model(graph)["spdxId"]).declared == []
    assert "model card license is not a text" in caplog.text
