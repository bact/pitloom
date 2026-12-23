# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An sdist whose name was not read (no ``PKG-INFO`` ``Name``, no
``[project].name``) is called ``unknown``; that placeholder is neither
looked up in nor recorded into an ID registry, and the archive's file name
seeds the document UUID, on ``loom project``, ``loom generate`` and
``generate_project_sbom()``.

See also: tests/test_wheel_unknown_identity_registry.py (the wheel
counterpart, and the seed itself).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import json
import logging
import sys
import tarfile
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.core.config import PitloomConfig
from pitloom.core.document import name_known, project_document_fields
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from pitloom.id_registry import PACKAGE_TYPE
from tests.registry_helpers import make_registry

pytestmark = pytest.mark.platform

_PINNED = "https://example.org/pinned#Package-1"
_PINS = {
    (PACKAGE_TYPE, "unknown"): (_PINNED, None),
    (PACKAGE_TYPE, "unknown@1.0"): (_PINNED + "-versioned", None),
}
#: Root members of an sdist that states no name, by case id.
_NAMELESS: dict[str, dict[str, str]] = {
    "no-name": {"PKG-INFO": "Metadata-Version: 2.1\nVersion: 1.0\n"},
    "blank-name": {"PKG-INFO": "Metadata-Version: 2.1\nName:\nVersion: 1.0\n"},
    "no-metadata": {},
    "pyproject-no-name": {"pyproject.toml": '[project]\nversion = "1.0"\n'},
    "pyproject-name-not-text": {"pyproject.toml": "[project]\nname = 1\n"},
    "pyproject-blank": {"pyproject.toml": '[project]\nname = "  "\n'},
    # Legacy setuptools' placeholder for a missing name: not a name.
    "legacy": {"PKG-INFO": "Metadata-Version: 2.1\nName: UNKNOWN\nVersion: 1.0\n"},
    "pyproject-legacy": {"pyproject.toml": '[project]\nname = "UNKNOWN"\n'},
}
_NAMED = {"PKG-INFO": "Metadata-Version: 2.1\nName: unknown\nVersion: 1.0\n"}


def _sdist(tmp_path: Path, stem: str, root: dict[str, str]) -> Path:
    path = tmp_path / f"{stem}-1.0.tar.gz"
    with tarfile.open(path, "w:gz") as tf:
        for member, text in {**root, f"{stem}/__init__.py": ""}.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(f"{stem}-1.0/{member}")
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return path


def _main(sbom_json: str) -> dict[str, str]:
    graph = json.loads(sbom_json)["@graph"]
    (pkg,) = [e for e in graph if e["type"] == "software_Package"]
    assert isinstance(pkg, dict)
    return pkg


def _main_id(sbom_json: str) -> str:
    return str(_main(sbom_json)["spdxId"])


def _doc_id(sbom_json: str) -> str:
    graph = json.loads(sbom_json)["@graph"]
    (doc,) = [e for e in graph if e["type"] == "SpdxDocument"]
    return str(doc["spdxId"])


def _elements(reg: Path) -> dict[str, dict[str, dict[str, str]]]:
    elements = json.loads(reg.read_text(encoding="utf-8"))["elements"]
    assert isinstance(elements, dict)
    return elements


def _packages(reg: Path) -> dict[str, str]:
    """The registry's software_Package entries, name -> id."""
    return {n: e["spdxId"] for n, e in _elements(reg).get(PACKAGE_TYPE, {}).items()}


def _cli(command: str, sdist: Path, registry: Path | None) -> str:
    out = sdist.with_suffix(".json")
    argv = ["loom", command, str(sdist), "-o", str(out)]
    if registry is not None:
        argv += ["--id-registry", str(registry)]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(sys, "argv", argv)
        assert __main__.main() == 0
    return out.read_text(encoding="utf-8")


def _project(sdist: Path, registry: Path | None) -> str:
    return _cli("project", sdist, registry)


def _generate(sdist: Path, registry: Path | None) -> str:
    return _cli("generate", sdist, registry)


def _library(sdist: Path, registry: Path | None) -> str:
    return generate_project_sbom(sdist, id_registry=registry)


def _library_with_metadata(sdist: Path, registry: Path | None) -> str:
    """As the CLI and the PyPI route call it: the metadata read first."""
    metadata, config, _ = read_project(sdist)
    return generate_project_sbom(
        sdist, id_registry=registry, project_metadata=metadata, pitloom_config=config
    )


_SURFACES = [_project, _generate, _library, _library_with_metadata]
_SURFACE_IDS = ["project", "generate", "library", "library-metadata"]


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")


@pytest.mark.parametrize("surface", _SURFACES, ids=_SURFACE_IDS)
@pytest.mark.parametrize(
    "case", ["no-name", "no-metadata", "pyproject-no-name", "legacy"]
)
@pytest.mark.parametrize("declared", [True, False], ids=["declared", "undeclared"])
def test_placeholder_name_skips_registry(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    surface: object,
    case: str,
    declared: bool,
) -> None:
    reg = tmp_path / "reg.json"
    if declared:
        make_registry(_PINS, path=reg)
    caplog.set_level(logging.INFO, logger="pitloom")
    sboms = [
        surface(  # type: ignore[operator]
            _sdist(tmp_path, stem, _NAMELESS[case]), reg if declared else None
        )
        for stem in ("a", "b")
    ]
    ids = [_main_id(sbom) for sbom in sboms]
    assert [_main(sbom)["name"] for sbom in sboms] == ["unknown", "unknown"]
    # A placeholder is no PyPI project: no PURL claims one.
    assert not [s for s in sboms if "software_packageUrl" in _main(s)]
    assert not {entry[0] for entry in _PINS.values()} & set(ids)
    assert ids[0] != ids[1]
    assert _doc_id(sboms[0]) != _doc_id(sboms[1])
    if declared:
        assert sorted(_packages(reg).values()) == sorted(p[0] for p in _PINS.values())
        assert caplog.text.count("package identity unknown") == 2
        assert "updated stale" not in caplog.text
        files = set(_elements(reg)["software_File"])  # still recorded
        assert all(
            any(f.endswith(f"{stem}/__init__.py") for f in files) for stem in "ab"
        )
    else:
        assert not reg.exists()
        assert "package identity unknown" not in caplog.text


@pytest.mark.parametrize("surface", _SURFACES, ids=_SURFACE_IDS)
def test_real_name_still_uses_registry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, surface: object
) -> None:
    """A project that names itself ``unknown`` is no placeholder: looked up,
    recorded, and its ids do not follow the file name."""
    reg = tmp_path / "reg.json"
    make_registry({(PACKAGE_TYPE, "unknown@1.0"): (_PINNED, None)}, path=reg)
    caplog.set_level(logging.INFO, logger="pitloom")
    sbom = surface(_sdist(tmp_path, "a", _NAMED), reg)  # type: ignore[operator]
    assert _main_id(sbom) == _PINNED
    assert _main(sbom)["software_packageUrl"] == "pkg:pypi/unknown@1.0"
    assert "package identity unknown" not in caplog.text

    fresh = tmp_path / "fresh.json"
    make_registry(path=fresh)
    surface(_sdist(tmp_path, "a", _NAMED), fresh)  # type: ignore[operator]
    (key,) = _packages(fresh)
    assert key.startswith("unknown@1")


def test_named_sdist_unaffected_by_file_name(tmp_path: Path) -> None:
    first = generate_project_sbom(_sdist(tmp_path, "a", _NAMED))
    renamed = _sdist(tmp_path, "a", _NAMED).rename(tmp_path / "renamed.tar.gz")
    assert renamed.name != "a-1.0.tar.gz"
    assert generate_project_sbom(renamed) == first


def test_unknown_sdist_ids_follow_file_name(tmp_path: Path) -> None:
    def sbom(directory: str, name: str) -> str:
        folder = tmp_path / directory
        folder.mkdir(exist_ok=True)
        path = _sdist(folder, "a", _NAMELESS["no-name"])
        return generate_project_sbom(path.rename(folder / name))

    assert sbom("x", "a-1.0.tar.gz") == sbom("y", "a-1.0.tar.gz")
    assert _doc_id(sbom("x", "a-1.0.tar.gz")) != _doc_id(sbom("x", "b-1.0.tar.gz"))


@pytest.mark.parametrize("case", sorted(_NAMELESS))
def test_reader_claims_no_name_it_did_not_read(tmp_path: Path, case: str) -> None:
    metadata, _, _ = read_project(_sdist(tmp_path, "a", _NAMELESS[case]))
    assert metadata.name == "unknown"
    assert "name" not in metadata.provenance
    assert not name_known(metadata)


@pytest.mark.parametrize(
    ("root", "source"),
    [
        (_NAMED, "Source: PKG-INFO | Kind: core-metadata | Location: Name"),
        (
            {"pyproject.toml": '[project]\nname = " unknown "\n'},
            "Source: pyproject.toml | Kind: manifest | Location: project.name",
        ),
        (  # PKG-INFO states none: the next source names it
            {**_NAMELESS["legacy"], "pyproject.toml": '[project]\nname = "unknown"\n'},
            "Source: pyproject.toml | Kind: manifest | Location: project.name",
        ),
    ],
    ids=["pkg-info", "pyproject", "pkg-info-then-pyproject"],
)
def test_reader_records_where_a_name_came_from(
    tmp_path: Path, root: dict[str, str], source: str
) -> None:
    metadata, _, _ = read_project(_sdist(tmp_path, "a", root))
    assert metadata.name == "unknown"
    assert metadata.provenance["name"].startswith(source)
    assert name_known(metadata)


def test_metadata_a_caller_built_names_the_project() -> None:
    assert name_known(ProjectMetadata(name="demo"))
    assert not name_known(ProjectMetadata(name="unknown"))
    assert not name_known(ProjectMetadata(name="UNKNOWN", provenance={"name": "x"}))


def test_directory_metadata_named_unknown_is_a_name(tmp_path: Path) -> None:
    """Only an archive has a placeholder name: a directory's metadata that a
    caller built is looked up as it is named."""
    reg = tmp_path / "reg.json"
    make_registry({(PACKAGE_TYPE, "unknown@1.0"): (_PINNED, None)}, path=reg)
    project = tmp_path / "proj"
    (project / "pkg").mkdir(parents=True)
    (project / "pkg" / "__init__.py").write_bytes(b"")
    sbom = generate_project_sbom(
        project,
        id_registry=reg,
        project_metadata=ProjectMetadata(name="unknown", version="1.0"),
        pitloom_config=PitloomConfig(),
    )
    assert _main_id(sbom) == _PINNED


@pytest.mark.parametrize(
    ("name", "known"),
    [(" UNKNOWN ", False), ("demo", True), ("unknown", True)],
)
def test_a_directory_identity_follows_the_name_read(
    tmp_path: Path, name: str, known: bool
) -> None:
    """A directory's placeholder name is the stand-in, as an archive's; a
    directory's id is never seeded with its own name, known or not; the
    metadata read is never changed."""
    read = ProjectMetadata(name=name, provenance={"name": "setup.py"})
    fields = project_document_fields(read, tmp_path)
    metadata = fields["project"]
    assert (metadata.name, "name" in metadata.provenance) == (
        (name, True) if known else ("unknown", False)
    )
    assert (read.name, read.provenance) == (name, {"name": "setup.py"})
    assert (fields["identity_known"], fields["identity_seed"]) == (known, None)


def test_a_library_caller_placeholder_name_is_the_stand_in(tmp_path: Path) -> None:
    """A caller's own ``ProjectMetadata`` named ``UNKNOWN`` is read as a
    directory's ``pyproject.toml`` is: the stand-in, no PURL, no registry
    lookup; the caller's object is left as given."""
    reg = tmp_path / "reg.json"
    make_registry(_PINS, path=reg)
    project = tmp_path / "proj"
    (project / "pkg").mkdir(parents=True)
    (project / "pkg" / "__init__.py").write_bytes(b"")
    given = ProjectMetadata(name="UNKNOWN", version="1.0")
    sbom = generate_project_sbom(
        project, id_registry=reg, project_metadata=given, pitloom_config=PitloomConfig()
    )
    main = _main(sbom)
    assert (main["name"], main.get("software_packageUrl")) == ("unknown", None)
    assert not main["spdxId"].startswith(_PINNED)
    assert given.name == "UNKNOWN"
