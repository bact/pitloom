# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each reader carries of the licence
(:attr:`pitloom.core.project.ProjectMetadata.stated_licences`): every
source's words, whichever licence is kept, and none read as a statement.

See also: tests/core/test_stated_licence.py (the merge) and
tests/extract/test_license_reading.py (the reading, when asked).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pitloom._embed_overlay import add_concluded_license
from pitloom.core.project import ProjectMetadata
from pitloom.extract import _license_reading, _license_statement
from pitloom.extract._license_detect import license_candidates_from_members
from pitloom.extract.project import read_project
from tests._licence_route_readers import (
    HATCH,
    META,
    MIT,
    POETRY,
    PROJECT,
    read_archive,
    read_built_wheel,
    read_hook,
    read_pyproject,
)
from tests._wheel_models import safetensors_bytes
from tests.assemble.embed_surfaces_shared import run_cli

pytestmark = pytest.mark.platform

_APACHE = "License :: OSI Approved :: Apache Software License"
_BODY = PROJECT + f'license = {{text = "MIT"}}\nclassifiers = ["{_APACHE}"]\n'
_INFO = META + f"License: MIT\nClassifier: {_APACHE}\n\n".encode()
_CFF = b"license: ISC\n"
_CODEMETA = b'{"license": "https://spdx.org/licenses/Zlib"}'
_FILES = {
    "LICENSE": MIT,
    "COPYING": b"Terms",
    "CITATION.cff": _CFF,
    "codemeta.json": _CODEMETA,
}
_CLASSIFIERS = (_APACHE,)
_TEXTS: list[Any] = ["MIT", _CLASSIFIERS]
_FILE_TEXTS = ["ISC", "Zlib", MIT.decode(), "Terms"]


def _said(metadata: ProjectMetadata) -> list[tuple[str, str, Any]]:
    """Each stated licence: its first line (the last part of its one
    classifier), its label and its place."""
    found = []
    for text, source, _ in metadata.stated_licences:
        if not isinstance(text, str):
            (classifier,) = text
            text = classifier.rsplit(" :: ", 1)[-1]
        found.append((text.split("\n", 1)[0], source.label, source.location))
    return found


def _texts(metadata: ProjectMetadata) -> list[Any]:
    return [s.text for s in metadata.stated_licences]


def test_every_project_route_carries_the_same_licences(tmp_path: Path) -> None:
    for name in ("dir", "hook", "sdist", "manifest", "wheel"):
        (tmp_path / name).mkdir()
    routes = {
        "directory": read_pyproject(tmp_path / "dir", _BODY, _FILES),
        "hook": read_hook(tmp_path / "hook", _BODY, _FILES),
        "sdist": read_archive(tmp_path / "sdist", _INFO, _FILES),
        "manifest": read_archive(tmp_path / "manifest", None, _FILES, _BODY),
    }
    for route, metadata in routes.items():
        assert _texts(metadata) == _TEXTS + _FILE_TEXTS, route
        files = [s.source.label for s in metadata.stated_licences if s.is_file]
        assert files == ["LICENSE", "COPYING"], route
    # A wheel's own metadata; its licence files are not read.
    wheel = read_built_wheel(tmp_path / "wheel", _INFO, _FILES)
    assert _texts(wheel) == _TEXTS
    assert _said(routes["directory"])[:3] == [
        ("MIT", "pyproject.toml", "project.license.text"),
        ("Apache Software License", "pyproject.toml", "project.classifiers"),
        ("ISC", "CITATION.cff", "license"),
    ]
    assert _said(wheel) == [
        ("MIT", "METADATA", "License"),
        ("Apache Software License", "METADATA", "Classifier"),
    ]


def test_a_core_metadata_expression_does_not_hide_the_license(tmp_path: Path) -> None:
    info = META + b"License-Expression: MIT\nLicense: Terms\n\n"
    assert _said(read_archive(tmp_path, info, {})) == [
        ("MIT", "PKG-INFO", "License-Expression"),
        ("Terms", "PKG-INFO", "License"),
    ]


@pytest.mark.parametrize(
    ("licence", "place"),
    [('"MIT"', "project.license"), ('{file = "TERMS"}', "project.license.file")],
    ids=["string", "file"],
)
def test_the_place_a_project_table_states_a_licence_at(
    tmp_path: Path, licence: str, place: str
) -> None:
    body = PROJECT + f"license = {licence}\n"
    for name in ("dir", "hook", "sdist"):
        (tmp_path / name).mkdir()
    files = {"TERMS": MIT}
    read = [
        read_pyproject(tmp_path / "dir", body, files),
        read_hook(tmp_path / "hook", body, files),
    ]
    if "file" not in licence:  # an archive's TERMS is no licence-named member
        read.append(read_archive(tmp_path / "sdist", None, files, body))
    for metadata in read:
        assert [s.source.location for s in metadata.stated_licences] == [place]
        assert [s.is_file for s in metadata.stated_licences] == [False]


def test_the_order_of_the_files_is_fixed() -> None:
    names = [c.file for c in license_candidates_from_members(_FILES)]
    turned = dict(reversed(_FILES.items()))
    assert [c.file for c in license_candidates_from_members(turned)] == names
    assert names == ["CITATION.cff", "codemeta.json", "LICENSE", "COPYING"]


def test_poetry_fills_in_and_both_are_carried(tmp_path: Path) -> None:
    body = _BODY.replace('"MIT"', '"UNKNOWN"') + POETRY + 'license = "ISC"\n'
    found = read_pyproject(tmp_path, body, {})
    assert _said(found) == [
        ("UNKNOWN", "pyproject.toml", "project.license.text"),
        ("Apache Software License", "pyproject.toml", "project.classifiers"),
        ("ISC", "pyproject.toml", "tool.poetry.license"),
    ]


def test_an_installed_copy_is_carried_beside_the_manifest(tmp_path: Path) -> None:
    folder = tmp_path / "demo.egg-info"
    folder.mkdir()
    (folder / "PKG-INFO").write_bytes(META + b"License: BSD-3-Clause\n\n")
    body = PROJECT + f'classifiers = ["{_APACHE.replace("Apache Software", "BSD")}"]\n'
    found = read_pyproject(tmp_path, body, {"LICENSE": MIT})
    # The family gave way to its member, and is still carried.
    assert found.license_name == "BSD-3-Clause"
    assert _said(found)[:2] == [
        ("BSD License", "pyproject.toml", "project.classifiers"),
        ("BSD-3-Clause", "PKG-INFO", "License"),
    ]
    assert [s.source.label for s in found.stated_licences][2:] == ["LICENSE"]


@pytest.mark.parametrize("licence", ["ISC", "Apache-2.0"], ids=["conflict", "family"])
def test_setup_files_are_both_carried(tmp_path: Path, licence: str) -> None:
    (tmp_path / "setup.py").write_text(
        "from setuptools import setup\n"
        f'setup(name="demo", version="1.0", classifiers=["{_APACHE}"])\n',
        encoding="utf-8",
    )
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\nname = demo\nlicense = {licence}\n", encoding="utf-8"
    )
    found = read_project(tmp_path, read_config=False)[0]
    assert [(text, label) for text, label, _ in _said(found)] == [
        ("Apache Software License", "setup.py"),
        (licence, "setup.cfg"),
    ]


_SEVERAL = [
    ["License :: OSI Approved :: " + name for name in names]
    for names in (
        ("MIT License", "ISC License (ISCL)"),
        (
            "GNU General Public License v2 (GPLv2)",
            "Boost Software License 1.0 (BSL-1.0)",
        ),
    )
]


def _setup_files(directory: Path, py_name: str, cfg_name: str) -> None:
    """Two setup files, each of two licence classifiers of its own."""
    py, cfg = _SEVERAL
    (directory / "setup.py").write_text(
        "from setuptools import setup\n"
        f'setup({py_name}version="1.0", classifiers={py!r})\n',
        encoding="utf-8",
    )
    lines = "".join(f"  {c}\n" for c in cfg)
    (directory / "setup.cfg").write_text(
        f"[metadata]\n{cfg_name}version = 2.0\nclassifiers =\n{lines}",
        encoding="utf-8",
    )


def test_carrying_several_classifiers_moves_no_message(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Regression: joining the classifiers of each file to carry them said
    what LicenseID reads each as before the conflicts of the name and the
    version."""
    _setup_files(tmp_path, 'name="demo", ', "name = other\n")
    with caplog.at_level("INFO", logger="pitloom"):
        found = read_project(tmp_path, read_config=False)[0]
    assert _texts(found) == [tuple(sorted(names)) for names in _SEVERAL]
    said = [r.getMessage() for r in caplog.records]
    version = next(
        n for n, line in enumerate(said) if ": version: setup.py and" in line
    )
    boost = next(n for n, line in enumerate(said) if "Boost" in line)
    assert boost > version, said


def test_a_read_that_fails_says_nothing_of_the_classifiers(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No file names the project, so the losing file's are never read."""
    _setup_files(tmp_path, "", "")
    with (
        caplog.at_level("INFO", logger="pitloom"),
        pytest.raises(FileNotFoundError, match="no project name"),
    ):
        read_project(tmp_path, read_config=False)
    assert not [r for r in caplog.records if "Boost" in r.getMessage()]


def test_a_project_directory_is_carried_with_its_wheel(tmp_path: Path) -> None:
    for name, data in _FILES.items():
        (tmp_path / name).write_bytes(data)
    found = ProjectMetadata(name="demo", license_name="ISC")
    add_concluded_license(found, tmp_path)
    assert _texts(found) == _FILE_TEXTS
    assert found.license_concluded == "ISC"


@pytest.mark.parametrize("case", ["silent", "concluded", "no-directory"])
def test_a_project_directory_is_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """With no licence to hold it against, or one concluded already."""
    (tmp_path / "LICENSE").write_bytes(MIT)
    found = ProjectMetadata(name="demo", license_name=None if case == "silent" else "x")
    found.license_concluded = "ISC" if case == "concluded" else None
    directory = tmp_path / "none" if case == "no-directory" else tmp_path
    if case != "no-directory":
        monkeypatch.setattr(
            "pitloom._embed_overlay.collect_license_candidates",
            lambda _dir: pytest.fail("the directory is read"),
        )
    add_concluded_license(found, directory)
    assert found.stated_licences == ()


def test_a_directory_with_no_licence_file_concludes_nothing(tmp_path: Path) -> None:
    found = ProjectMetadata(name="demo", license_name="MIT")
    add_concluded_license(found, tmp_path)
    assert (found.license_concluded, found.stated_licences) == (None, ())
    assert not found.provenance


@pytest.mark.parametrize(
    "route", ["project", "sdist", "wheel", "embed-wheel", "env", "model"]
)
def test_no_route_reads_a_statement_yet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, route: str
) -> None:
    """The SBOM is written from today's reading alone, so a carried licence
    is read by nothing and says nothing."""

    def spy(*_args: object, **_kwargs: object) -> None:
        pytest.fail("a licence statement is read")

    monkeypatch.setattr(_license_statement, "read_statement", spy)
    monkeypatch.setattr(_license_reading, "read_statement", spy)
    source = tmp_path / "source"
    source.mkdir()
    read_pyproject(source, HATCH + _BODY, _FILES)
    read_archive(tmp_path, _INFO, _FILES)
    read_built_wheel(tmp_path, _INFO, _FILES)
    model = tmp_path / "m.safetensors"
    model.write_bytes(safetensors_bytes())
    output = ["-o", str(tmp_path / "out.json")]
    wheel = str(tmp_path / "demo-1.0-py3-none-any.whl")
    argv = {
        "project": ["project", str(source), "--offline", *output],
        "sdist": ["project", str(tmp_path / "demo-1.0.tar.gz"), "--offline", *output],
        "wheel": ["wheel", wheel, "--offline", *output],
        "embed-wheel": ["embed-wheel", wheel, "--project-dir", str(source)],
        "env": ["env", "--offline", *output],
        "model": ["model", str(model), "--offline", *output],
    }[route]
    before = Path(wheel).read_bytes()
    run_cli(argv, monkeypatch)
    written = Path(wheel).read_bytes() != before
    assert written if route == "embed-wheel" else (tmp_path / "out.json").is_file()
