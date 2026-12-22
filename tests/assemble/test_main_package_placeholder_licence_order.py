# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every pair of metadata sources that can state a project's licence,
with the placeholder ``UNKNOWN`` in one, a real, ``NONE`` or placeholder
licence in the other, and a licence file that agrees, differs, states
only a placeholder or is absent: the two sources are settled first, then
the file is read once, so it never fills a placeholder the other source
states a licence over (value-strength.md, "Source pairs").

See also: tests/assemble/test_main_package_placeholder_matrix.py (two
sources, every field), tests/assemble/test_main_package_placeholder_licence.py
(one source against its file, every surface).
"""

from __future__ import annotations

import logging
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.embed import embed_wheel_sbom
from pitloom.extract.project import read_project
from tests.assemble._main_package_placeholders import (
    CREATED,
    graph,
    main_package,
    write_wheel,
)
from tests.assemble.conftest import _make_sdist

pytestmark = pytest.mark.platform

_U = "UNKNOWN"
_EGG = "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nLicense: {}\n"
_SETUPTOOLS = (
    '[build-system]\nrequires = ["setuptools"]\n'
    'build-backend = "setuptools.build_meta"\n'
    '[project]\nname = "demo"\nversion = "1.0"\nlicense = {{text = "{}"}}\n'
)
_POETRY_HEAD = (
    '[build-system]\nrequires = ["poetry-core"]\n'
    'build-backend = "poetry.core.masonry.api"\n'
    '[project]\nname = "demo"\nversion = "1.0"\n'
)
_POETRY = _POETRY_HEAD + 'license = {{text = "{}"}}\n[tool.poetry]\nlicense = "{}"\n'
_SETUP_PY = (
    "from setuptools import setup\nsetup(name='demo', version='1.0', license='{}')\n"
)


def _setup(py: str, cfg: str) -> dict[str, str]:
    return {
        "setup.py": _SETUP_PY.format(py),
        "setup.cfg": f"[metadata]\nlicense = {cfg}\n",
    }


def _egg(declared: str, installed: str) -> dict[str, str]:
    return {
        "pyproject.toml": _SETUPTOOLS.format(declared),
        "demo.egg-info/PKG-INFO": _EGG.format(installed),
    }


def _setup_egg(py: str, installed: str) -> dict[str, str]:
    return {
        "setup.py": _SETUP_PY.format(py),
        "demo.egg-info/PKG-INFO": _EGG.format(installed),
    }


def _poetry(project: str, poetry: str) -> dict[str, str]:
    return {"pyproject.toml": _POETRY.format(project, poetry)}


#: Each pair: the files with the first and the second source's licence,
#: and the claim text naming each source.
_PAIRS: dict[str, tuple[Callable[[str, str], dict[str, str]], str, str]] = {
    "setup": (_setup, "setup.py", "setup.cfg"),
    "egg": (_egg, "project.license", "PKG-INFO"),
    "setup-egg": (_setup_egg, "setup.py", "PKG-INFO"),
    "poetry": (_poetry, "project.license", "tool.poetry.license"),
}
_WRITTEN = {"NONE": "NoneLicense", _U: "NoAssertionLicense"}


def _case(key: str, held_first: bool, value: str, file: str | None) -> Any:
    """One cell: *key*'s pair, the placeholder first or second, the other
    source's *value*, a licence file stating *file* (none when ``None``)."""
    files_of, first, second = _PAIRS[key]
    files = files_of(*((_U, value) if held_first else (value, _U)))
    if file is not None:
        files["LICENSE"] = f"{file}\n"
    side = "first" if held_first else "second"
    return pytest.param(
        files,
        value,
        file,
        second if held_first else first,
        id=f"{key}-{side}-{value}-{file or 'nofile'}",
    )


#: Each other value with the licence files to test it against: one that
#: agrees (a real value only), differs, states a placeholder, or is absent.
_FILES = {"Apache-2.0": ["Apache-2.0", "MIT", _U, None], "NONE": ["MIT", _U, None]}
_FILES[_U] = _FILES["NONE"]

_CASES = [
    _case(key, held_first, value, file)
    for key in _PAIRS
    for held_first in (True, False)
    for value, files in _FILES.items()
    for file in files
]


def _licences(sbom: str) -> tuple[list[str], list[str]]:
    """The main package's declared and concluded licences."""
    package = main_package(sbom)["spdxId"]
    named = {e.get("spdxId"): e for e in graph(sbom)}
    found: dict[str, list[str]] = {"hasDeclaredLicense": [], "hasConcludedLicense": []}
    for e in graph(sbom):
        kind = e.get("relationshipType")
        if e["type"] == "Relationship" and e["from"] == package and kind in found:
            found[kind].extend(
                named.get(t, {}).get(
                    "simplelicensing_licenseExpression", t.rsplit("_")[-1]
                )
                for t in e["to"]
            )
    return found["hasDeclaredLicense"], found["hasConcludedLicense"]


def _write(root: Path, files: dict[str, str]) -> Path:
    for name, text in {"demo/__init__.py": "", **files}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text.encode())
    return root


@pytest.mark.parametrize(("files", "value", "file", "claim"), _CASES)
def test_the_licence_file_is_read_once_the_sources_are_settled(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    value: str,
    file: str | None,
    claim: str,
) -> None:
    root = _write(tmp_path / "p", files)
    created = CreationMetadata(creation_datetime=CREATED)
    declared, concluded = _licences(
        generate_project_sbom(root, creation_metadata=created, offline=True)
    )
    lines = [line for line in capsys.readouterr().err.splitlines() if line]
    real_file = file not in (None, _U)
    if value != _U:  # the other source's claim is the declared licence
        assert declared == [_WRITTEN.get(value, value)]
        assert concluded == ([file] if real_file else [])
        assert claim in read_project(root)[0].provenance["license"]
        assert not lines
    elif real_file:  # two placeholders: the file's licence, said once
        assert (declared, concluded) == ([file], [])
        assert len(lines) == 1
        assert "[metadata-no-effect/placeholder]" in lines[0]
    else:
        assert (declared, concluded) == (["NoAssertionLicense"], [])
        assert not lines


def test_a_licence_only_tool_poetry_states_is_the_declared_one(
    tmp_path: Path,
) -> None:
    """``[project]`` states no licence, ``[tool.poetry]`` does: Poetry's is
    declared and the licence file is the concluded second opinion, not the
    declared licence."""
    files = {
        "pyproject.toml": _POETRY_HEAD + '[tool.poetry]\nlicense = "Apache-2.0"\n',
        "LICENSE": "MIT\n",
    }
    root = _write(tmp_path / "p", files)
    created = CreationMetadata(creation_datetime=CREATED)
    sbom = generate_project_sbom(root, creation_metadata=created, offline=True)
    assert _licences(sbom) == (["Apache-2.0"], ["MIT"])


def test_embed_says_nothing_of_a_licence_it_does_not_use(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``embed-wheel --project-dir`` reads the project for its authors:
    the project's placeholder licence giving way to its file is no line,
    as the wheel's licence is the declared one."""
    wheel = write_wheel(tmp_path, "Name: demo\nVersion: 1.0\nLicense: Apache-2.0")
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": '[project]\nname = "demo"\nversion = "1.0"\n'
            'license = {text = "UNKNOWN"}\nauthors = [{name = "Ann"}]\n',
            "LICENSE": "MIT\n",
        },
    )
    created = CreationMetadata(creation_datetime=CREATED)
    embed_wheel_sbom(wheel, project_dir=root, creation_metadata=created)
    assert "metadata-no-effect" not in capsys.readouterr().err
    with zipfile.ZipFile(wheel) as archive:
        (name,) = [n for n in archive.namelist() if "/sboms/" in n]
        sbom = archive.read(name).decode("utf-8")
    assert _licences(sbom) == (["Apache-2.0"], ["MIT"])


@pytest.mark.parametrize("sdist", [False, True], ids=["directory", "sdist"])
def test_a_read_that_discards_the_licence_reads_no_licence_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, sdist: bool
) -> None:
    files = {
        "pyproject.toml": '[project]\nname = "demo"\nversion = "1.0"\n'
        'license = {text = "UNKNOWN"}\n',
        "LICENSE": "MIT\n",
    }
    target = _write(tmp_path / "p", files)
    if sdist:
        members: dict[str, bytes | None] = {
            "PKG-INFO": b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
            b"License: UNKNOWN\n",
            "LICENSE": b"MIT\n",
        }
        target = _make_sdist(tmp_path, members=members)
    caplog.set_level(logging.INFO, logger="pitloom")
    for include, licence in ((False, _U), (True, "MIT")):
        metadata = read_project(target, include_license_files=include)[0]
        assert (metadata.license_name or "").strip() == licence
    said = [r for r in caplog.records if "stated as the placeholder" in r.message]
    assert len(said) == 1
