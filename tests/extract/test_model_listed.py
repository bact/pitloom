# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file on disk whose name is stored decomposed: every claim of
it names it in NFC (``Source``), with the name as its directory lists it
beside (``Listed``), in the comment line and in the JSON record; a file
with a composed or an ASCII name has no ``Listed`` at all. The file's
element name and the model's PURL are NFC too.

See also: tests/core/claim/test_listed.py (the key and its rules),
tests/core/test_source_path.py (the two names of a path).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import shutil
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest

from pitloom import generate, generate_merged_sbom, loom
from pitloom.core import claim as cm
from pitloom.core.purl import build_generic_purl
from pitloom.extract._format_only import candidate_outcome, own_source
from pitloom.extract.scanner_project import local_model_candidate

pytestmark = pytest.mark.platform

_MODEL = (
    Path(__file__).parent.parent / "fixtures" / "aimodels" / "gguf" / "stories260K.gguf"
)
_NFC = "caf\u00e9.gguf"
_NFD = unicodedata.normalize("NFD", _NFC)


def _stored(directory: Path, name: str) -> Path:
    """A copy of the model named *name* in *directory*; skips when the
    file system does not list it under that very name."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    shutil.copy(_MODEL, path)
    if name not in os.listdir(directory):
        pytest.skip("the file system does not keep this form of the name")
    return path


def _project(root: Path, name: str) -> Path:
    (root / "src" / "pk").mkdir(parents=True)
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "pk"\nversion = "1.0"\n'
    )
    (root / "src" / "pk" / "__init__.py").write_bytes(b"")
    _stored(root / "src" / "pk", name)
    return root


def _model_parts(sbom: str) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
    """The model's element, the claim records of its ``fields`` statement
    and its claim comment line."""
    graph = json.loads(sbom)["@graph"]
    model = next(e for e in graph if e["type"] == "ai_AIPackage")
    records: list[dict[str, Any]] = []
    for element in graph:
        if element.get("subject") == model["spdxId"] and "statement" in element:
            statement = json.loads(element["statement"])
            records += list(statement.get("field", {}).values())
    line = next(
        text
        for text in model["comment"].split("\n")
        if text.startswith("Metadata provenance/2: ")
    )
    return model, records, line


def _sbom(tmp_path: Path, route: str, name: str) -> str:
    if route == "project":
        return generate(_project(tmp_path / "proj", name), offline=True)
    return generate(_stored(tmp_path / "models", name))


@pytest.mark.parametrize("route", ["file", "project"])
def test_a_decomposed_name_is_written_composed_with_its_listed_form(
    tmp_path: Path, route: str
) -> None:
    sbom = _sbom(tmp_path, route, _NFD)
    model, records, line = _model_parts(sbom)
    graph = json.loads(sbom)["@graph"]
    assert _NFD != _NFC and records
    sources = [r for r in records if "source" in r]
    assert sources
    for record in sources:
        assert (record["source"], record["listed"]) == (_NFC, _NFD)
        # The drift guard: Listed is the listed form of Source, never Source.
        assert unicodedata.normalize("NFC", record["listed"]) == record["source"]
    assert f"Source: {_NFC} | " in line and f" | Listed: {_NFD} | " in line
    assert f"Source: {_NFD}" not in line
    # The PURL names the file in NFC too, encoded as the PURL builder does.
    digest = hashlib.sha256(_MODEL.read_bytes()).hexdigest()
    purl = model["software_packageUrl"]
    assert purl == build_generic_purl(_NFC, checksum=f"sha256:{digest}")
    assert unquote(purl.split("/", 1)[1].split("?")[0]) == _NFC
    files = [e["name"] for e in graph if e["type"] == "software_File"]
    if route == "project":  # the file's own element: NFC as well
        assert f"pk/{_NFC}" in files and f"pk/{_NFD}" not in files


@pytest.mark.parametrize("route", ["file", "project"])
@pytest.mark.parametrize("name", [_NFC, "plain.gguf"], ids=["composed", "ascii"])
def test_a_name_in_nfc_has_no_listed_form_at_all(
    tmp_path: Path, route: str, name: str
) -> None:
    sbom = _sbom(tmp_path, route, name)
    _, records, line = _model_parts(sbom)
    assert {r["source"] for r in records if "source" in r} == {name}
    assert not any("listed" in record for record in records)
    assert "Listed" not in line and '\\"listed\\"' not in sbom
    model = _model_parts(sbom)[0]
    assert unquote(model["software_packageUrl"]).startswith(f"pkg:generic/{name}?")


def test_a_source_outcome_names_the_file_the_same_way(tmp_path: Path) -> None:
    path = _stored(tmp_path, _NFD)
    candidate = local_model_candidate(path)
    assert candidate.disk
    assert own_source(candidate) == cm.SourceRef(label=_NFC, listed=_NFD)
    outcome = candidate_outcome(candidate, "refused", "over-model-extract-size")
    assert (outcome.source.label, outcome.source.listed) == (_NFC, _NFD)
    assert not cm.outcome_problems(outcome)
    text = cm.outcome_string(outcome)
    assert f"Source: {_NFC} | " in text and f" | Listed: {_NFD} | " in text


def test_a_copy_pitloom_made_or_another_name_has_no_listed_form(
    tmp_path: Path,
) -> None:
    """Only the user's own file, read under its own name: a candidate not
    of the disk keeps its name as given; one read under another name (a
    link, a typed letter case) has no listed form of this one."""
    path = _stored(tmp_path, _NFD)
    candidate = local_model_candidate(path)
    copied = dataclasses.replace(candidate, disk=False)
    assert own_source(copied) == cm.SourceRef(label=_NFD)
    other = tmp_path / "other.gguf"
    shutil.copy(_MODEL, other)
    renamed = dataclasses.replace(candidate, read_path=other)
    assert own_source(renamed) == cm.SourceRef(label=_NFC)
    unread = dataclasses.replace(candidate, read_path=None)
    assert own_source(unread) == cm.SourceRef(label=_NFD)


def test_two_fragments_naming_one_file_in_both_forms_merge_to_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ``loom`` run names the file as typed (its labels are not on the
    shared helper): one run types the name decomposed, one composed. The
    merge is by the file's content and its registry key, never by the
    form of a label: one model, one file, no conflict record."""
    _stored(tmp_path, _NFD)
    if not (tmp_path / _NFC).is_file():
        pytest.skip("the file system does not open the name in both forms")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "frags").mkdir()
    for index, typed in enumerate((_NFD, _NFC)):
        with loom.Run(f"frags/run{index}.spdx3.json"):
            loom.set_model("m", path=typed)
    graph = json.loads(generate_merged_sbom(tmp_path / "frags"))["@graph"]
    kinds = [element["type"] for element in graph]
    assert (kinds.count("ai_AIPackage"), kinds.count("software_File")) == (1, 1)
    statements = [
        json.loads(element["statement"])
        for element in graph
        if element.get("contentType") == "application/json"
    ]
    assert statements
    assert not [found for found in statements if found.get("kind") == cm.CONFLICT_KIND]
