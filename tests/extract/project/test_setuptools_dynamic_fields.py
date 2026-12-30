# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``dynamic`` field of ``[project]`` that setuptools takes from
``setup.cfg`` or ``setup.py``.

See also: test_setuptools_dynamic.py (the requirements).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from tests._code_records import coded

pytestmark = pytest.mark.platform

_CFG = """[metadata]
description = c
long_description = r
license = MIT
classifiers = License :: OSI Approved :: BSD License
author = C
author-email = c@x.org
keywords = k1, k2
url = http://c
[options]
python_requires = >=3.9
"""
_FIELDS = {
    "description": ("description", "c"),
    "readme": ("readme", "r"),
    "license": ("license_name", "MIT"),
    "classifiers": ("license_name", "BSD License"),
    "authors": ("authors", [{"name": "C", "email": "c@x.org"}]),
    "keywords": ("keywords", ["k1", "k2"]),
    "urls": ("urls", {"Homepage": "http://c"}),
    "requires-python": ("requires_python", ">=3.9"),
}


def _read(
    root: Path,
    dynamic: list[str],
    files: dict[str, str],
    *,
    project: str = "",
    backend: str = "setuptools.build_meta",
    tool: str = "",
) -> ProjectMetadata:
    toml = (
        f'[build-system]\nrequires = []\nbuild-backend = "{backend}"\n'
        f'[project]\nname = "d"\nversion = "1"\ndynamic = {dynamic}\n{project}\n{tool}'
    )
    for name, text in {"pyproject.toml": toml, **files}.items():
        (root / name).write_text(text, encoding="utf-8")
    return read_project(root)[0]


@pytest.mark.parametrize("name", _FIELDS)
def test_a_dynamic_field_is_read(name: str, tmp_path: Path) -> None:
    """That one alone: setup.cfg's other values are not the project's."""
    metadata = _read(tmp_path, [name], {"setup.cfg": _CFG})
    attribute, value = _FIELDS[name]
    assert getattr(metadata, attribute) == value
    key = "license" if attribute == "license_name" else attribute
    assert metadata.provenance[key].startswith("Source: setup.cfg | ")
    empty = ProjectMetadata("d")
    for other in {held for held, _ in _FIELDS.values()} - {attribute}:
        assert getattr(metadata, other) == getattr(empty, other)


@pytest.mark.parametrize(
    ("dynamic", "keywords"),
    [
        ({"backend": "hatchling.build"}, []),
        ({"tool": "[tool.setuptools.dynamic]\nkeywords = {file = 'k'}\n"}, []),
        ({}, ["k1", "k2"]),
    ],
    ids=["another-backend", "own-directive", "neither"],
)
def test_whose_dynamic_field_it_is(
    dynamic: dict[str, str], keywords: list[str], tmp_path: Path
) -> None:
    metadata = _read(tmp_path, ["keywords"], {"setup.cfg": _CFG}, **dynamic)
    assert metadata.keywords == keywords


@pytest.mark.parametrize(
    ("dynamic", "project", "cfg", "licence"),
    [
        ("license", "License :: OSI Approved :: Apache Software License", "MIT", "MIT"),
        ("license", "License :: OSI Approved :: MIT License", "UNKNOWN", "MIT License"),
        ("classifiers", "MIT", "License :: OSI Approved :: BSD License", "MIT"),
    ],
    ids=["field-first", "placeholder", "classifier-last"],
)
def test_the_licence_beside_a_stated_one(
    dynamic: str, project: str, cfg: str, licence: str, tmp_path: Path
) -> None:
    static = "license" if dynamic == "classifiers" else "classifiers"
    toml = f'license = {{text = "{project}"}}'
    if static == "classifiers":
        toml = f'classifiers = ["{project}"]'
    files = {"setup.cfg": f"[metadata]\n{dynamic} = {cfg}\n"}
    metadata = _read(tmp_path, [dynamic], files, project=toml)
    assert metadata.license_name == licence
    from_cfg = "Source: setup.cfg" in metadata.provenance["license"]
    assert from_cfg == (licence == cfg)
    # what each file says is kept, whichever is taken
    assert len(metadata.stated_licences) == 2


def test_setup_py_is_read_once_for_the_fields_listed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    files = {
        "setup.cfg": "[metadata]\ndescription = 5 % of c\nkeywords = 5 %\n",
        "setup.py": (
            "setup(install_requires=['six'], author=a, url=u, **more,"
            " description='mine')\n"
        ),
    }
    dynamic = ["dependencies", "authors", "keywords", "description"]
    metadata = _read(tmp_path, dynamic, files)
    # setuptools refuses the bad '%' for every field; the raw read does not
    assert metadata.description == "mine"
    assert (metadata.authors, metadata.keywords) == ([], [])
    said = [line for _, line in coded(caplog)]
    assert [sum(part in line for line in said) for part in (
        "keyword **more is not read", "keyword author is not a literal",
        "keyword url", "[metadata] keywords has a percent sign and is not read",
    )] == [1, 1, 0, 1]  # fmt: skip


def test_the_two_files_can_conflict(tmp_path: Path) -> None:
    files = {"setup.cfg": _CFG, "setup.py": "setup(description='p')\n"}
    metadata = _read(tmp_path, ["description"], files)
    assert metadata.description == "p"
    assert list(metadata.field_conflicts) == ["description"]


@pytest.mark.parametrize("keyword", ["license", "license_expression"])
def test_the_classifiers_stand_beside_a_computed_licence(
    keyword: str, tmp_path: Path
) -> None:
    """Not setup.cfg's ``license``, which a build does not use; the classifiers
    are the ``[project]`` table's."""
    project = 'classifiers = ["License :: OSI Approved :: MIT License"]'
    cfg = "" if keyword == "license_expression" else _CFG
    files = {"setup.cfg": cfg, "setup.py": f"setup({keyword}=v)\n"}
    metadata = _read(tmp_path, ["license"], files, project=project)
    assert metadata.license_name == "MIT License"
    assert "project.classifiers" in metadata.provenance["license"]
    assert len(metadata.stated_licences) == 1
    assert metadata.licence_unread
