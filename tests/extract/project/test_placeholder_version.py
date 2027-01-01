# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project's version stated as the placeholder ``UNKNOWN`` on each
surface and reader that can meet it: no candidate, so another source's
version is written and no conflict is recorded (ruled 2026-12-09, step 8
Q15 C); alone, in any format, no version and one ``INFO:``
(``project-version-missing``; ruled 2026-12-09, Q15 a and b, "A").

See also: ``tests/extract/project/test_conflict_records.py`` (the two
conflict sites, case by case), ``tests/core/test_placeholder_words.py``
(the table). The Hatchling hook cannot meet it: Hatchling refuses a
``[project].version`` that is no PEP 440 version, as the ``pyproject.toml``
reader does (:func:`test_pyproject_refuses_the_word`).
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import sys
import zipfile
from pathlib import Path

import pytest
from hatchling.metadata.core import ProjectMetadata as HatchlingMetadata
from hatchling.plugin.manager import PluginManager

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from pitloom.extract._core_metadata import folder_metadata_source
from pitloom.extract.project import read_project
from pitloom.extract.project.installed import read_installed_metadata
from pitloom.extract.project.pyproject import read_pyproject
from tests._assembling import build
from tests.assemble.conftest import _make_sdist
from tests.extract.project.test_setuptools_merge import write_project

pytestmark = pytest.mark.platform

_CREATED = "2026-01-01T00:00:00Z"


def _project(root: Path, py_version: str, egg_version: str | None = None) -> Path:
    """``setup.cfg`` stating ``1.0.0``, ``setup.py`` *py_version*, and an
    in-tree ``p.egg-info`` stating *egg_version* when given."""
    write_project(
        root, "[metadata]\nname = p\nversion = 1.0.0\n", f"version={py_version!r}"
    )
    if egg_version is not None:
        (root / "p.egg-info").mkdir()
        (root / "p.egg-info" / "PKG-INFO").write_bytes(
            f"Metadata-Version: 2.1\nName: p\nVersion: {egg_version}\n".encode()
        )
    return root


def _package_and_conflicts(sbom: str) -> tuple[list[object], dict[str, list[str]]]:
    """The version of each package ``p``, and the candidate values of each
    ``conflict`` statement by field."""
    graph = json.loads(sbom)["@graph"]
    versions = [
        element.get("software_packageVersion")
        for element in graph
        if element.get("type") == "software_Package" and element.get("name") == "p"
    ]
    conflicts = {}
    for element in graph:
        statement = json.loads(element.get("statement", "{}"))
        if statement.get("kind") == "conflict":
            values = [candidate["value"] for candidate in statement["candidate"]]
            conflicts[statement["field"]] = values
    return versions, conflicts


def test_the_cli_writes_the_real_version_and_no_conflict(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = _project(tmp_path, "UNKNOWN")
    (root / "p.py").write_bytes(b"")
    argv = ["loom", "project", str(root), "--offline", "-o", "-"]
    monkeypatch.setattr(sys, "argv", [*argv, "--creation-datetime", _CREATED])
    assert __main__.main() == 0
    captured = capsys.readouterr()
    assert _package_and_conflicts(captured.out) == (["1.0.0"], {})
    # A real version is written: no line (ruled, Q15 b "A").
    assert not captured.err


_INFO = "version stated as the placeholder UNKNOWN; the SBOM states no version"


def _info_lines(err: str) -> list[str]:
    return [line for line in err.splitlines() if "[project-version-missing]" in line]


def test_the_cli_says_once_that_no_version_is_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Both files state ``UNKNOWN``: no version, stdout data only, one
    ``INFO:`` naming the first file read (ruled, Q15 a and b, "A")."""
    write_project(
        tmp_path, "[metadata]\nname = p\nversion = UNKNOWN\n", "version='UNKNOWN'"
    )
    (tmp_path / "p.py").write_bytes(b"")
    argv = ["loom", "project", str(tmp_path), "--offline", "-o", "-"]
    monkeypatch.setattr(sys, "argv", [*argv, "--creation-datetime", _CREATED])
    assert __main__.main() == 0
    captured = capsys.readouterr()
    assert _package_and_conflicts(captured.out) == ([None], {})
    assert _info_lines(captured.err) == [
        f"INFO: FILE={tmp_path / 'setup.py'}: {_INFO} [project-version-missing]"
    ]
    assert captured.err.splitlines() == _info_lines(captured.err)


def test_the_line_names_a_file_on_one_line_once_per_process(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Two documents built in one process: one line (``log_once``), its
    file name on one line."""
    project = ProjectMetadata(name="p", version_placeholder_files=("a\nb/setup.py",))
    created = CreationMetadata(creation_datetime=_CREATED)
    with caplog.at_level(logging.INFO):
        for _ in range(2):
            build(DocumentModel(project=project, creation_metadata=created))
    infos = [r.getMessage() for r in caplog.records if r.levelno == logging.INFO]
    assert infos == [f"FILE='a\\nb/setup.py': {_INFO}"]


def _wheel(root: Path, version: str, folder: str | None = None) -> Path:
    """A hand-made wheel (never built) whose ``METADATA`` states
    *version*, its ``.dist-info`` and file named with *folder* (default:
    the same word)."""
    stem = f"p-{folder or version}"
    dist_info = f"{stem}.dist-info"
    members = {
        "p/__init__.py": b"x = 1\n",
        f"{dist_info}/METADATA": (
            f"Metadata-Version: 2.1\nName: p\nVersion: {version}\n".encode()
        ),
        f"{dist_info}/WHEEL": b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\n"
        b"Tag: py3-none-any\n",
    }
    record = []
    for name, data in members.items():
        digest = hashlib.sha256(data).digest()
        hashed = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        record.append(f"{name},sha256={hashed},{len(data)}")
    members[f"{dist_info}/RECORD"] = (
        "\n".join([*record, f"{dist_info}/RECORD,,"]) + "\n"
    ).encode()
    path = root / f"{stem}-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), data)
    return path


@pytest.mark.parametrize(
    ("version", "written", "lines"),
    [("UNKNOWN", None, 1), ("1.0", "1.0", 0)],
    ids=["placeholder", "real"],
)
def test_a_wheel_placeholder_version_is_dropped(
    version: str,
    written: str | None,
    lines: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``loom wheel``: ``METADATA``'s ``UNKNOWN`` gives no version and no
    PURL, with one ``INFO:`` naming the member (ruled, Q15 a "A")."""
    wheel = _wheel(tmp_path, version)
    argv = ["loom", "wheel", str(wheel), "--offline", "-o", "-"]
    monkeypatch.setattr(sys, "argv", [*argv, "--creation-datetime", _CREATED])
    assert __main__.main() == 0
    captured = capsys.readouterr()
    graph = json.loads(captured.out)["@graph"]
    (package,) = [e for e in graph if e.get("type") == "software_Package"]
    assert package.get("software_packageVersion") == written
    assert ("software_packageUrl" in package) == (written is not None)
    member = f"{wheel.name}:p-{version}.dist-info/METADATA"
    assert (
        _info_lines(captured.err)
        == [f"INFO: FILE={member}: {_INFO} [project-version-missing]"] * lines
    )


def test_embed_wheel_finds_the_dist_info_as_it_is_named(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The file name and the ``.dist-info`` folder keep the word (a name,
    no version claim): the SBOM goes under that folder, with no version."""
    wheel = _wheel(tmp_path, "UNKNOWN")
    argv = ["loom", "embed-wheel", str(wheel), "--offline"]
    monkeypatch.setattr(sys, "argv", [*argv, "--creation-datetime", _CREATED])
    assert __main__.main() == 0
    assert len(_info_lines(capsys.readouterr().err)) == 1
    arcname = "p-UNKNOWN.dist-info/sboms/p-UNKNOWN.spdx3.json"
    with zipfile.ZipFile(wheel) as zf:
        graph = json.loads(zf.read(arcname))["@graph"]
    (package,) = [e for e in graph if e.get("type") == "software_Package"]
    assert "software_packageVersion" not in package


def test_installed_dist_info_placeholder_is_quiet_beside_a_version(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_project(tmp_path, "[metadata]\nname = p\nversion = 1.0.0\n", "")
    (tmp_path / "p.py").write_bytes(b"")
    (tmp_path / "p-0.dist-info").mkdir()
    (tmp_path / "p-0.dist-info" / "METADATA").write_bytes(
        b"Metadata-Version: 2.1\nName: p\nVersion: UNKNOWN\n"
    )
    created = CreationMetadata(creation_datetime=_CREATED)
    with caplog.at_level(logging.INFO):
        sbom = generate_project_sbom(tmp_path, creation_metadata=created)
    assert _package_and_conflicts(sbom) == (["1.0.0"], {})
    assert not [r for r in caplog.records if r.levelno >= logging.INFO]


def test_the_library_lists_only_the_real_versions(tmp_path: Path) -> None:
    """Three sources: the conflict is between the two real versions."""
    root = _project(tmp_path, "UNKNOWN", "2.0.0")
    created = CreationMetadata(creation_datetime=_CREATED)
    sbom = generate_project_sbom(root, creation_metadata=created)
    assert _package_and_conflicts(sbom) == (
        ["1.0.0"],
        {"version": ["1.0.0", "2.0.0"]},
    )


@pytest.mark.parametrize(
    ("pkg_info", "manifest", "kept"),
    [
        ("UNKNOWN", "1.0.0", "1.0.0"),  # the manifest fills it in
        # alone: no version (ruled, Q15 a "A")
        ("UNKNOWN", "UNKNOWN", None),
        ("1.0.0", "UNKNOWN", "1.0.0"),
        (None, "UNKNOWN", None),  # no PKG-INFO: the manifest alone
    ],
    ids=["pkg-info", "both", "manifest", "manifest-alone"],
)
def test_an_sdist_placeholder_version_gives_way(
    pkg_info: str | None, manifest: str, kept: str | None, tmp_path: Path
) -> None:
    header = None
    if pkg_info is not None:
        header = f"Metadata-Version: 2.1\nName: demo\nVersion: {pkg_info}\n".encode()
    pyproject = f'[project]\nname = "demo"\nversion = "{manifest}"\n'.encode()
    sdist = _make_sdist(
        tmp_path, members={"PKG-INFO": header, "pyproject.toml": pyproject}
    )
    metadata = read_project(sdist, quiet=True)[0]
    assert metadata.version == kept
    assert ("version" in metadata.provenance) == (kept is not None)
    assert not metadata.field_conflicts
    if kept is None:  # the line names the first member that stated it
        first = "PKG-INFO" if pkg_info else "pyproject.toml"
        assert metadata.version_placeholder_files[0] == f"{sdist}:{first}"


@pytest.mark.parametrize(
    ("stated", "kept"),
    # None: no version (ruled, Q15 a "A")
    [("UNKNOWN", None), (" UNKNOWN ", None), ("unknown", "unknown")],
    ids=["word", "spaces", "lower-case"],
)
def test_a_poetry_placeholder_version_is_not_stated(
    stated: str, kept: str | None, tmp_path: Path
) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_bytes(f'[tool.poetry]\nname = "p"\nversion = "{stated}"\n'.encode())
    metadata, _ = read_pyproject(pyproject)
    assert metadata.version == kept
    assert ("version" in metadata.provenance) == (kept is not None)
    placeholder_files = () if kept else (str(pyproject),)
    assert metadata.version_placeholder_files == placeholder_files


def test_pyproject_refuses_the_word(tmp_path: Path) -> None:
    """A ``[project].version`` is a PEP 440 version: the word never reaches
    a conflict from it (nor from the Hatchling hook, which refuses it as
    well)."""
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_bytes(b'[project]\nname = "p"\nversion = "UNKNOWN"\n')
    with pytest.raises(ValueError, match="invalid PEP 440 version"):
        read_pyproject(pyproject)
    config = {"project": {"name": "p", "version": "UNKNOWN"}}
    hatch = HatchlingMetadata(str(tmp_path), PluginManager(), config)
    with pytest.raises(ValueError, match="Invalid version"):
        _ = hatch.version


def test_installed_dist_info_placeholder_alone_names_its_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``setup.cfg`` states no version, the ``.dist-info`` beside it
    ``UNKNOWN``: no version, one ``INFO:`` naming the ``METADATA`` file;
    :func:`read_installed_metadata` names it alike."""
    write_project(tmp_path, "[metadata]\nname = p\n", "")
    marker = tmp_path / "p-0.dist-info" / "METADATA"
    marker.parent.mkdir()
    marker.write_bytes(b"Metadata-Version: 2.1\nName: p\nVersion: UNKNOWN\n")
    argv = ["loom", "project", str(tmp_path), "--offline", "-o", "-"]
    monkeypatch.setattr(sys, "argv", [*argv, "--creation-datetime", _CREATED])
    assert __main__.main() == 0
    captured = capsys.readouterr()
    assert _package_and_conflicts(captured.out) == ([None], {})
    assert _info_lines(captured.err) == [
        f"INFO: FILE={marker}: {_INFO} [project-version-missing]"
    ]
    source = folder_metadata_source("METADATA", "p-0.dist-info")
    read = read_installed_metadata(marker, source)
    assert read is not None
    assert read.version_placeholder_files == (str(marker),)


def test_embed_wheel_names_the_sbom_from_the_folder(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """As built, owner to confirm (step 8 Q15, open): a ``p-1.0.0.dist-info``
    whose ``METADATA`` states ``UNKNOWN`` names the SBOM after the folder,
    ``p-1.0.0.spdx3.json`` (``main``: ``p-UNKNOWN.spdx3.json``)."""
    wheel = _wheel(tmp_path, "UNKNOWN", "1.0.0")
    argv = ["loom", "embed-wheel", str(wheel), "--offline"]
    monkeypatch.setattr(sys, "argv", [*argv, "--creation-datetime", _CREATED])
    assert __main__.main() == 0
    capsys.readouterr()
    with zipfile.ZipFile(wheel) as zf:
        sboms = [n for n in zf.namelist() if "/sboms/" in n]
    assert sboms == ["p-1.0.0.dist-info/sboms/p-1.0.0.spdx3.json"]
