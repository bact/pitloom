# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of values a backend computes or a reader picks: Flit's
version file and docstring, PDM's file and repository, an sdist's archived
``pyproject.toml`` (its container, and what it fills in ``PKG-INFO``
lacks), the setuptools options read per file, the environment's
stand-ins, and no conflict on the Python requirement.

See also: tests/extract/project/test_project_metadata_claims.py (each
reader's plain entries).
"""

from __future__ import annotations

import io
import json
import tarfile
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest

from pitloom._toml_io import load_toml_bytes
from pitloom.assemble import generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.claim import entry as ce
from pitloom.core.internal_error import InternalError
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.extract._core_metadata import archive_metadata_source
from pitloom.extract.env import root_stand_ins
from pitloom.extract.project._field_agreement import CONFLICT_CHECKED_FIELDS
from pitloom.extract.project._installed_reconcile import reconcile_installed_metadata
from pitloom.extract.project._setuptools_options import (
    SetupOption,
    option_claim_entry,
    option_located,
)
from pitloom.extract.project.flit import resolve_flit_dynamic_metadata
from pitloom.extract.project.pdm import _pdm_entry, resolve_pdm_dynamic_version
from pitloom.extract.project.pyproject_dynamic import prepare_dynamic_version
from pitloom.extract.project.sdist import _parse_pkg_info, read_sdist
from pitloom.extract.project.setuptools import read_setuptools

pytestmark = pytest.mark.platform

_FLIT = (
    '[build-system]\nrequires = ["flit_core"]\nbuild-backend = "flit_core.buildapi"\n'
    '[project]\nname = "fpkg"\ndynamic = ["version", "description"]\n'
)


def test_flit_names_the_file_of_each_value(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(_FLIT, encoding="utf-8")
    package = tmp_path / "fpkg"
    package.mkdir()
    (package / "__init__.py").write_bytes(b'"""Doc line.\n\nMore."""\n')
    (package / "_version.py").write_bytes(b'__version__ = "1.2"\n')
    found = resolve_flit_dynamic_metadata(
        tmp_path / "pyproject.toml", ["version", "description"]
    )
    tool = f"Tool: flit-core {version('flit-core')}"
    assert found == {
        "version": (
            "1.2",
            "Source: fpkg/_version.py | Kind: package-file | Location: __version__"
            " | Asserter: originator | Method: parsed | Technique: module-attribute"
            f" | {tool} | Basis: declared",
        ),
        "description": (
            "Doc line.",
            "Source: fpkg/__init__.py | Kind: package-file | Asserter: originator"
            f" | Method: parsed | Technique: module-docstring | {tool}"
            " | Basis: declared",
        ),
    }


def test_flit_gives_no_entry_for_a_blank_value(tmp_path: Path) -> None:
    """A blank docstring and no version: nothing returned, so the caller
    folds in no value and sets no source (the falsy-field guard that the
    caller had is now the resolver's contract)."""
    (tmp_path / "pyproject.toml").write_text(_FLIT, encoding="utf-8")
    package = tmp_path / "fpkg"
    package.mkdir()
    (package / "__init__.py").write_bytes(b'"""  """\n')
    data = load_toml_bytes(_FLIT.encode())
    project = data["project"]
    assert isinstance(project, dict)
    assert not resolve_flit_dynamic_metadata(
        tmp_path / "pyproject.toml", ["version", "description"]
    )
    _, dynamic, version_source, description_source = prepare_dynamic_version(
        data, project, tmp_path / "pyproject.toml", quiet=True
    )
    assert (version_source, description_source) == (None, None)
    assert dynamic == ["version", "description"]


_PDM = (
    '[build-system]\nrequires = ["pdm-backend"]\nbuild-backend = "pdm.backend"\n'
    '[project]\nname = "ppkg"\ndynamic = ["version"]\n'
)


@pytest.mark.parametrize(
    ("table", "text", "location"),
    [
        ('{source = "file", path = "v.py"}', 'VERSION = "3.0"\n', "VERSION"),
        ('{source = "file", path = "v.py"}', '__version__ = "3.0"\n', "__version__"),
        (
            '{source = "file", path = "v.py", pattern = "v=(.+)"}',
            "v=3.0\n",
            None,
        ),
    ],
    ids=["VERSION", "dunder", "own-pattern"],
)
def test_pdm_file_names_the_attribute_matched(
    table: str, text: str, location: str | None, tmp_path: Path
) -> None:

    pyproject = _PDM + f"[tool.pdm]\nversion = {table}\n"
    (tmp_path / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    (tmp_path / "v.py").write_text(text, encoding="utf-8")
    data = load_toml_bytes(pyproject.encode())
    value, entry = resolve_pdm_dynamic_version(tmp_path, data, ["version"])
    assert value == "3.0"
    assert isinstance(entry, ce.ClaimEntry)
    (claim,) = entry.claims
    assert claim.source == cm.SourceRef(
        label="v.py", kind=cm.KIND_PACKAGE_FILE, location=location
    )
    assert claim.tool == f"pdm-backend {version('pdm-backend')}"


def test_pdm_names_no_attribute_its_pattern_does_not_find(tmp_path: Path) -> None:
    (tmp_path / "v.py").write_text("version = 1\n", encoding="utf-8")
    entry = _pdm_entry(tmp_path, "file", {"path": "v.py"}, "pdm-backend 9")
    assert "Location" not in entry


def test_pdm_scm_is_a_synthesized_version(tmp_path: Path) -> None:
    entry = _pdm_entry(tmp_path, "scm", {}, "pdm-backend 9")
    assert entry == (
        "Source: scm | Kind: repository | Asserter: sbom-tool | Method: synthesized"
        " | Technique: vcs-tag | Tool: pdm-backend 9 | Basis: inferred"
    )


def _sdist(path: Path, files: dict[str, str]) -> Path:
    with tarfile.open(path, "w:gz") as archive:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"demo-1.0/{name}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return path


_PYPROJECT = (
    '[project]\nname = "demo"\nversion = "1.0"\ndescription = "from toml"\n'
    'authors = [{name = "Ann"}]\n[project.urls]\nSource = "https://s.example"\n'
)


def _entries(metadata: ProjectMetadata) -> dict[str, str]:
    return {field: str(entry) for field, entry in metadata.provenance.items()}


def _toml(key: str) -> str:
    return (
        f"Source: pyproject.toml | Kind: manifest | Location: {key}"
        " | Container: demo-1.0.tar.gz | Asserter: originator | Basis: declared"
    )


def test_an_sdist_fills_what_pkg_info_lacks(tmp_path: Path) -> None:
    pkg_info = "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
    sdist = _sdist(
        tmp_path / "demo-1.0.tar.gz",
        {"PKG-INFO": pkg_info, "pyproject.toml": _PYPROJECT},
    )
    metadata = read_sdist(sdist, read_config=False).metadata
    assert (metadata.description, metadata.urls) == (
        "from toml",
        {"Source": "https://s.example"},
    )
    entries = _entries(metadata)
    assert entries["description"] == _toml("project.description")
    assert entries["urls"] == _toml("project.urls.Source")
    assert entries["authors"] == _toml("project.authors")
    assert "Location: Version | Container: demo-1.0.tar.gz" in entries["version"]


def test_an_sdist_fills_nothing_pkg_info_states(tmp_path: Path) -> None:
    pkg_info = (
        "Metadata-Version: 2.1\nVersion: 1.0\nSummary: from pkg-info\n"
        "Project-URL: Homepage, https://h.example\n"
    )
    toml = _PYPROJECT.replace('version = "1.0"\n', "").replace(
        "[project.urls]", 'dynamic = ["version"]\n[project.urls]'
    )
    sdist = _sdist(
        tmp_path / "demo-1.0.tar.gz", {"PKG-INFO": pkg_info, "pyproject.toml": toml}
    )
    metadata = read_sdist(sdist, read_config=False).metadata
    assert (metadata.name, metadata.description) == ("demo", "from pkg-info")
    assert metadata.urls == {"Homepage": "https://h.example"}
    assert _entries(metadata)["name"] == _toml("project.name")


@pytest.mark.parametrize(
    "toml",
    ['[project]\nurls = "x"\n', "[project]\nurls = {A = 1}\n", 'project = "x"\n'],
    ids=["urls-not-table", "url-not-text", "project-not-table"],
)
def test_an_sdist_ignores_a_manifest_it_cannot_use(toml: str, tmp_path: Path) -> None:
    pkg_info = "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
    sdist = _sdist(
        tmp_path / "demo-1.0.tar.gz", {"PKG-INFO": pkg_info, "pyproject.toml": toml}
    )
    metadata = read_sdist(sdist, read_config=False).metadata
    assert metadata.urls == {}
    assert "urls" not in metadata.provenance


def test_a_version_the_manifest_fills_changes_the_ids(tmp_path: Path) -> None:
    """Q6: ``PKG-INFO`` names only, the archived manifest states the
    version, which the package then has; the version is an input of the
    document id, so the PURL, the document id and every ``spdxId`` differ
    from an earlier release's (``unknown``, no PURL,
    ``q6demo-5a864241-c866-5428-b1a4-de3bfb014c7d``)."""
    path = tmp_path / "q6demo-2.0.tar.gz"
    files = {
        "PKG-INFO": "Metadata-Version: 2.1\nName: q6demo\n",
        "pyproject.toml": '[project]\nname = "q6demo"\nversion = "2.0"\n',
    }
    with tarfile.open(path, "w:gz") as archive:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"q6demo-2.0/{name}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    graph = json.loads(generate_project_sbom(path, offline=True))["@graph"]
    namespace = "https://spdx.org/spdxdocs/q6demo-942702d3-7377-588d-b083-0b250352dc99"
    (document,) = [e for e in graph if e["type"] == "SpdxDocument"]
    (package,) = [e for e in graph if e.get("spdxId") == f"{namespace}#Package-1"]
    assert document["spdxId"] == namespace
    assert package["software_packageVersion"] == "2.0"
    assert package["software_packageUrl"] == "pkg:pypi/q6demo@2.0"


def test_a_stated_version_unknown_is_kept(tmp_path: Path) -> None:
    """Q4 leaves absent a version no source gives; one a source states,
    the word ``unknown`` too, is written with its claim."""
    project = tmp_path / "said"
    project.mkdir()
    (project / "setup.cfg").write_text(
        "[metadata]\nname = said\nversion = unknown\n", encoding="utf-8"
    )
    provenance = ProvenanceConfig(format="annotation", detail="full")
    graph = json.loads(
        generate_project_sbom(project, offline=True, provenance=provenance)
    )["@graph"]
    (package,) = [e for e in graph if e["type"] == "software_Package"]
    assert package["software_packageVersion"] == "unknown"
    assert "software_packageUrl" not in package
    statements = [
        json.loads(e["statement"]) for e in graph if e["type"] == "Annotation"
    ]
    (fields,) = [s for s in statements if s.get("kind") == "fields"]
    assert fields["field"]["version"]["location"] == "metadata.version"


def test_an_sdist_with_no_pkg_info_names_its_container(tmp_path: Path) -> None:
    sdist = _sdist(tmp_path / "demo-1.0.tar.gz", {"pyproject.toml": _PYPROJECT})
    metadata = read_sdist(sdist, read_config=False).metadata
    assert _entries(metadata)["name"] == _toml("project.name")


def test_an_option_without_a_claim_is_an_internal_error() -> None:
    with pytest.raises(InternalError, match="missing"):
        option_located(None)
    with pytest.raises(InternalError, match="without a claim"):
        option_located(SetupOption("1", "Source: x"))
    unlocated = cm.Claim(field="name", source=cm.SourceRef(label="setup.cfg"))
    with pytest.raises(InternalError, match="without a location"):
        option_located(SetupOption("1", "Source: x", claim=unlocated))
    entry = ce.ClaimEntry.of(
        (
            cm.Claim(
                field="version",
                source=cm.SourceRef(label="VERSION", kind=cm.KIND_PACKAGE_FILE),
                asserter=cm.ORIGINATOR,
                technique="file-directive",
                basis=cm.DECLARED,
            ),
        )
    )
    assert option_claim_entry(SetupOption("1", entry), "version") is entry


def test_setup_cfg_version_directives_keep_their_claim(tmp_path: Path) -> None:
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = demo\nversion = file: VERSION\n", encoding="utf-8"
    )
    (tmp_path / "VERSION").write_text("2.0\n", encoding="utf-8")
    entry = read_setuptools(tmp_path, quiet=True)[0].provenance["version"]
    assert entry.startswith("Source: VERSION | Kind: package-file")


def test_no_conflict_is_recorded_for_the_python_requirement(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = demo\n[options]\npython_requires = >=3.9\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.py").write_text(
        "from setuptools import setup\nsetup(python_requires='>=3.10')\n",
        encoding="utf-8",
    )
    metadata = read_setuptools(tmp_path)[0]
    assert metadata.requires_python == ">=3.10"
    assert not metadata.field_conflicts
    assert "metadata-conflict" not in caplog.text
    assert "requires_python" not in CONFLICT_CHECKED_FIELDS
    static = ProjectMetadata(name="d", provenance={"name": "x"})
    installed = ProjectMetadata(
        name="d", requires_python=">=3.9", provenance={"requires_python": "y"}
    )
    merged = reconcile_installed_metadata(static, installed, tmp_path)
    assert (merged.requires_python, merged.field_conflicts) == (">=3.9", {})


def test_the_environment_root_is_three_stand_ins() -> None:
    found: dict[str, Any] = {s.field: s.technique for s in root_stand_ins()}
    assert found == dict.fromkeys(("name", "version", "description"), "stand-in-root")


_SRC = archive_metadata_source("PKG-INFO", "a.tar.gz", "sdist PKG-INFO")


def _claim(header: str) -> str:
    return (
        f"Source: PKG-INFO | Kind: core-metadata | Location: {header}"
        " | Container: a.tar.gz | Asserter: originator | Basis: declared"
    )


def test_parse_pkg_info_requires_python_provenance() -> None:
    """A present ``Requires-Python`` field is recorded with its own
    provenance entry."""
    metadata = _parse_pkg_info(
        "Metadata-Version: 2.1\nName: pkg\nRequires-Python: >=3.10\n", _SRC
    )
    assert metadata.requires_python == ">=3.10"
    assert metadata.provenance["requires_python"] == _claim("Requires-Python")


def test_parse_pkg_info_project_urls_mixed_valid_invalid() -> None:
    """``Project-URL`` entries without a comma are skipped; valid
    ``label, url`` entries are kept."""
    pkg_info = (
        "Metadata-Version: 2.1\n"
        "Name: url-pkg\n"
        "Project-URL: Homepage, https://example.com\n"
        "Project-URL: no-comma-here\n"
        "Project-URL: Repository, https://example.com/repo\n"
    )
    metadata = _parse_pkg_info(pkg_info, _SRC)
    assert metadata.urls == {
        "Homepage": "https://example.com",
        "Repository": "https://example.com/repo",
    }
    assert metadata.provenance["urls"] == "\n".join([_claim("Project-URL")] * 2)


_SETUP_PY, _SETUP_CFG = "Source: setup.py", "Source: setup.cfg"
_HOW = {_SETUP_PY: " | Method: parsed | Technique: call-keyword"}
_NAMED = "[metadata]\nname = demo\n"


def _option(file: str, at: str) -> str:
    how = _HOW.get(file, "")
    return (
        f"{file} | Kind: manifest | Location: {at} | Asserter: originator{how}"
        " | Basis: declared"
    )


@pytest.mark.parametrize(
    ("cfg", "py", "key", "claims"),
    [
        (
            "author = C\n",
            "author_email='p@x.org'",
            "authors",
            [
                _option(_SETUP_PY, "author_email"),
                _option(_SETUP_CFG, "metadata.author"),
            ],
        ),
        (
            "url = https://c\n",
            "project_urls={'S': 'https://s'}",
            "urls",
            [_option(_SETUP_CFG, "metadata.url"), _option(_SETUP_PY, "project_urls.S")],
        ),
    ],
    ids=["cfg-author-py-email", "cfg-url-py-urls"],
)
def test_a_field_built_from_both_files_names_both(
    cfg: str, py: str, key: str, claims: list[str], tmp_path: Path
) -> None:
    """One claim per file that states a part, each at its own keyword."""
    (tmp_path / "setup.cfg").write_bytes((_NAMED + cfg).encode())
    (tmp_path / "setup.py").write_bytes(
        f"from setuptools import setup\nsetup({py})\n".encode()
    )
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    assert metadata.provenance[key].splitlines() == claims
