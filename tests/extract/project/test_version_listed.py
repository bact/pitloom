# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim of a version read from a project file whose name is stored
decomposed: ``Source`` in NFC, ``Listed`` as its directory lists it, in
the comment line and in the JSON record; a composed or an ASCII name has
no ``Listed``; the file's own element is named in NFC too.

See also: tests/extract/test_model_listed.py (a model file),
tests/core/test_source_path.py (``label_names``).
"""

from __future__ import annotations

import dataclasses
import json
import os
import unicodedata
from pathlib import Path

import pytest

from pitloom import generate
from pitloom.core import claim as cm
from pitloom.extract.project._setup_cfg_directives import (
    project_file_source,
    version_file_claim,
)

pytestmark = pytest.mark.platform

_NFC = "caf\u00e9.py"
_NFD = unicodedata.normalize("NFD", _NFC)


def _project(root: Path, name: str) -> Path:
    (root / "src" / "pk").mkdir(parents=True)
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "pk"\ndynamic = ["version"]\n'
        b'[tool.hatch.version]\npath = "src/pk/' + name.encode() + b'"\n'
    )
    (root / "src" / "pk" / "__init__.py").write_bytes(b"")
    (root / "src" / "pk" / name).write_bytes(b'__version__ = "1.2"\n')
    if name not in os.listdir(root / "src" / "pk"):
        pytest.skip("the file system does not keep this form of the name")
    return root


def _version_parts(sbom: str) -> tuple[dict[str, object], str, list[str]]:
    """The version's claim record, its comment line, the files' names."""
    graph = json.loads(sbom)["@graph"]
    package = next(e for e in graph if e["type"] == "software_Package")
    assert package["software_packageVersion"] == "1.2"
    record = next(
        json.loads(e["statement"])["field"]["version"]
        for e in graph
        if e.get("subject") == package["spdxId"]
        and "version" in json.loads(e.get("statement", "{}")).get("field", {})
    )
    line = next(
        text
        for text in package["comment"].split("\n")
        if text.startswith("Metadata provenance/2: ")
    )
    names = [e["name"] for e in graph if e["type"] == "software_File"]
    return record, line, names


def test_a_decomposed_name_is_written_composed_with_its_listed_form(
    tmp_path: Path,
) -> None:
    sbom = generate(_project(tmp_path / "proj", _NFD), offline=True)
    record, line, names = _version_parts(sbom)
    assert _NFD != _NFC
    assert record["source"] == f"src/pk/{_NFC}"
    assert record["listed"] == f"src/pk/{_NFD}"
    assert f"Source: src/pk/{_NFC} | " in line
    assert f" | Listed: src/pk/{_NFD} | " in line
    # The file's own element is named in NFC, as its registry key is.
    assert f"pk/{_NFC}" in names and f"pk/{_NFD}" not in names


@pytest.mark.parametrize("name", [_NFC, "plain.py"], ids=["composed", "ascii"])
def test_a_name_in_nfc_has_no_listed_form(tmp_path: Path, name: str) -> None:
    sbom = generate(_project(tmp_path / "proj", name), offline=True)
    record, line, _ = _version_parts(sbom)
    assert record["source"] == f"src/pk/{name}" and "listed" not in record
    assert "Listed" not in line and '\\"listed\\"' not in sbom


def test_the_source_of_a_project_file(tmp_path: Path) -> None:
    root = _project(tmp_path / "proj", _NFD)
    label = f"src/pk/{_NFD}"
    found = project_file_source(label, root, "__version__")
    assert found == cm.SourceRef(
        label=f"src/pk/{_NFC}",
        kind=cm.KIND_PACKAGE_FILE,
        location="__version__",
        listed=label,
    )
    # No project directory known: the label as given, nothing asked.
    assert project_file_source(label, None).label == label
    assert project_file_source(label, None).listed is None
    claim = version_file_claim(label, "file_directive", None, root)
    assert claim.source == dataclasses.replace(found, location=None)
    assert not cm.claim_problems(claim)
