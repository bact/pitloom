# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom id import`` says a name it cannot record once for all the elements
of that name, and again for the next SBOM.

See also: :mod:`tests.id_registry.test_registry_import_bom`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from pitloom.id_registry import IdRegistry
from tests._code_records import coded

pytestmark = pytest.mark.platform

_PERSON = "https://example.org/p"


def _sbom(path: Path, names: list[str]) -> Path:
    info = {
        "type": "CreationInfo",
        "@id": "_:c",
        "specVersion": "3.0.1",
        "created": "2024-01-01T00:00:00Z",
        "createdBy": [_PERSON],
    }
    graph = [info, {"type": "Person", "spdxId": _PERSON, "creationInfo": "_:c"}]
    graph += [
        {
            "type": "software_File",
            "spdxId": f"https://example.org/{number}",
            "creationInfo": "_:c",
            "name": name,
        }
        for number, name in enumerate(names)
    ]
    context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
    path.write_text(json.dumps({"@context": context, "@graph": graph}), "utf-8")
    return path


def test_an_unrecordable_name_is_said_once_an_import(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sbom = _sbom(tmp_path / "s.spdx3.json", ["a\ud800"] * 3 + ["b\ud800", "c"])
    code = "text-malformed/registry"
    registry = IdRegistry.new("proj")
    for _ in range(2):
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            registry.import_sbom(sbom)
        said = [text for found, text in coded(caplog) if found == code]
        assert len(said) == 2
        assert "a\\ud800" in said[0] and "b\\ud800" in said[1]
    assert [name for _, name in registry.elements] == ["c"]
