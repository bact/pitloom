# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The main package's project provenance is written alike on every route:
the CLI on a project, an sdist and a wheel, the library API, the
environment, and the Hatchling hook route (``build_document_model``);
the claim records literal, the fields no element holds left out, the
version ``unknown`` gone, ``minimal`` keeping no plain manifest claim.

See also: tests/assemble/test_main_package_provenance.py (the writer),
tests/extract/project/test_project_metadata_claims.py (the readers).
"""

from __future__ import annotations

import io
import json
import subprocess
import tarfile
from importlib.metadata import version
from pathlib import Path
from typing import Any
from unittest.mock import patch

import hatchling.metadata.core as hatchling_core
import pytest
from hatchling.plugin.manager import PluginManager

from pitloom.assemble import generate_env_sbom, generate_project_sbom
from pitloom.core.config import PitloomConfig
from pitloom.core.provenance import ProvenanceConfig
from pitloom.plugins._hatch_document import build_document_model
from tests._assembling import build
from tests._wheel_fixtures import run_cli, write_wheel

pytestmark = pytest.mark.platform

_FULL = '[tool.pitloom.provenance]\nformat = "both"\ndetail = "full"\n'
_PROJECT = (
    '[project]\nname = "routes"\nversion = "1.0"\ndescription = "d"\n'
    'keywords = ["k"]\nrequires-python = ">=3.10"\n'
    'authors = [{name = "Ann"}]\n'
    '[project.urls]\nHomepage = "https://h.example"\nDocs = "https://d.example"\n'
)
_M = {"asserter": "originator", "basis": "declared", "kind": "manifest"}
_EXPECTED = {
    "author": {**_M, "location": "project.authors", "source": "pyproject.toml"},
    "description": {
        **_M,
        "location": "project.description",
        "source": "pyproject.toml",
    },
    "name": {**_M, "location": "project.name", "source": "pyproject.toml"},
    "project_url.Homepage": {
        **_M,
        "location": "project.urls.Homepage",
        "source": "pyproject.toml",
    },
    "version": {**_M, "location": "project.version", "source": "pyproject.toml"},
}


def _root(document: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    graph = document["@graph"]
    (sbom,) = [e for e in graph if e["type"] == "software_Sbom"]
    root = sbom["rootElement"][0]
    (package,) = [e for e in graph if e.get("spdxId") == root]
    statements = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation" and e["subject"] == root
    ]
    return package, [s for s in statements if s.get("kind") == "fields"]


def _project(tmp_path: Path) -> Path:
    project = tmp_path / "routes"
    project.mkdir()
    (project / "pyproject.toml").write_text(_PROJECT, encoding="utf-8")
    return project


def test_cli_and_library_write_the_same_claims(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = _project(tmp_path)
    config = tmp_path / "full.toml"
    config.write_text(_FULL, encoding="utf-8")
    out = tmp_path / "cli.json"
    run = run_cli(
        monkeypatch,
        capsys,
        "project",
        project,
        "--offline",
        "--config",
        config,
        "-o",
        out,
    )
    assert run.status == 0
    package, (statement,) = _root(json.loads(out.read_text(encoding="utf-8")))
    assert statement["field"] == _EXPECTED
    assert "legacy" not in statement
    assert "Metadata provenance" not in package.get("comment", "")
    library = json.loads(
        generate_project_sbom(
            project,
            offline=True,
            provenance=ProvenanceConfig(format="both", detail="full"),
        )
    )
    assert _root(library)[1] == [statement]


def test_minimal_keeps_no_plain_manifest_claim(tmp_path: Path) -> None:
    document = json.loads(generate_project_sbom(_project(tmp_path), offline=True))
    package, statements = _root(document)
    assert statements == []
    assert "comment" not in package


def _sdist(path: Path) -> Path:
    files = {
        "PKG-INFO": "Metadata-Version: 2.1\nName: routes\nVersion: 1.0\n"
        "Summary: d\nProject-URL: Source, https://s.example\n",
        "pyproject.toml": _PROJECT,
    }
    with tarfile.open(path, "w:gz") as archive:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"routes-1.0/{name}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return path


#: The claim of the package's own hash, a root over its files.
_MERKLE_ROOT = {
    "asserter": "sbom-tool",
    "basis": "measured",
    "method": "derived",
    "technique": "merkle-root",
}


def _core(location: str, container: str, label: str = "PKG-INFO") -> dict[str, str]:
    return {
        "asserter": "originator",
        "basis": "declared",
        "container": container,
        "kind": "core-metadata",
        "location": location,
        "source": label,
    }


@pytest.mark.parametrize("detail", ["full", "minimal"])
def test_an_sdist_names_its_archive(tmp_path: Path, detail: str) -> None:
    sdist = _sdist(tmp_path / "routes-1.0.tar.gz")
    provenance = ProvenanceConfig(format="annotation", detail=detail)
    document = json.loads(
        generate_project_sbom(sdist, offline=True, provenance=provenance)
    )
    _, (statement, own) = _root(document)
    assert own["field"].keys() == {"verified_using"}  # the archive's hash
    archive = "routes-1.0.tar.gz"
    expected = {
        "description": _core("Summary", archive),
        "name": _core("Name", archive),
        "project_url.Source": _core("Project-URL", archive),
        "version": _core("Version", archive),
    }
    if detail == "full":
        expected["author"] = {
            **_M,
            "container": archive,
            "location": "project.authors",
            "source": "pyproject.toml",
        }
    assert statement["field"] == expected


def test_a_wheel_and_one_with_no_metadata(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    meta = (
        b"Metadata-Version: 2.1\nName: routes\nVersion: 1.0\nSummary: d\n"
        b"Home-page: https://h.example\n"
    )
    good = write_wheel(
        tmp_path / "routes-1.0-py3-none-any.whl",
        {
            "routes/__init__.py": b"",
            "routes-1.0.dist-info/METADATA": meta,
            "routes-1.0.dist-info/WHEEL": b"Tag: py3-none-any\n",
        },
    )
    bare = write_wheel(
        tmp_path / "bare-1.0-py3-none-any.whl",
        {"bare/__init__.py": b"", "bare-1.0.dist-info/WHEEL": b"Wheel-Version: 1.0\n"},
    )
    config = tmp_path / "full.toml"
    config.write_text(_FULL, encoding="utf-8")
    for wheel in (good, bare):
        out = tmp_path / f"{wheel.stem}.json"
        run = run_cli(
            monkeypatch,
            capsys,
            "wheel",
            wheel,
            "--offline",
            "--config",
            config,
            "-o",
            out,
        )
        assert run.status == 0
    package, (statement, _own) = _root(
        json.loads((tmp_path / f"{good.stem}.json").read_text())
    )
    name = good.name
    assert statement["field"] == {
        "description": _core("Summary", name, "METADATA"),
        "name": _core("Name", name, "METADATA"),
        "project_url.Homepage": _core("Home-page", name, "METADATA"),
        "version": _core("Version", name, "METADATA"),
        "verified_using": _MERKLE_ROOT,
    }
    package, (statement, _own) = _root(
        json.loads((tmp_path / f"{bare.stem}.json").read_text())
    )
    assert statement == {
        "field": {"verified_using": _MERKLE_ROOT},
        "kind": "fields",
        "schema": "https://bact.github.io/pitloom/provenance/fields/1",
        "stand_in": {"name": "stand-in-name"},
    }
    assert "software_packageVersion" not in package
    comment, _, own_line = package["comment"].partition("\n")
    assert own_line.startswith("Metadata provenance/1: verified_using: Source: wheel")
    assert comment == (
        "Metadata provenance/1: name: Technique: stand-in-name; verified_using: "
        "Asserter: sbom-tool | Method: derived | Technique: merkle-root"
        " | Basis: measured"
    )


def test_a_project_with_no_version_has_none(tmp_path: Path) -> None:
    project = tmp_path / "nover"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "nover"\ndynamic = ["version"]\n', encoding="utf-8"
    )
    package, _ = _root(json.loads(generate_project_sbom(project, offline=True)))
    assert "software_packageVersion" not in package
    assert "software_packageUrl" not in package


def test_the_environment_root_is_marked() -> None:
    result = subprocess.CompletedProcess(
        args=[], returncode=0, stdout=b"[]", stderr=b""
    )
    with patch("pitloom.extract.env.run_timed", return_value=result):
        document = json.loads(
            generate_env_sbom(
                offline=True,
                provenance=ProvenanceConfig(format="both", detail="minimal"),
            )
        )
    package, (statement,) = _root(document)
    assert statement["stand_in"] == dict.fromkeys(
        ("description", "name", "version"), "stand-in-root"
    )
    assert package["software_packageVersion"] == "0.0.0"
    assert "Metadata provenance/1: name: Technique: stand-in-root" in package["comment"]


def test_the_hook_route_writes_the_backend_claims(tmp_path: Path) -> None:
    project = _project(tmp_path)
    hatch = hatchling_core.ProjectMetadata(str(project), PluginManager())
    doc, merkle, _ = build_document_model(project, hatch, PitloomConfig(), None)
    exporter = build(
        doc,
        merkle,
        offline=True,
        provenance=ProvenanceConfig(format="annotation", detail="full"),
    )
    _, (statement,) = _root(json.loads(exporter.to_json()))
    assert set(statement["field"]) == set(_EXPECTED)
    for record in statement["field"].values():
        assert record["kind"] == "build-backend"
        assert record["source"] == "Hatchling build backend"
        assert record["tool"] == f"hatchling {version('hatchling')}"
