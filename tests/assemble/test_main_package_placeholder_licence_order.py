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
    hatch_sbom,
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
#: The file a pair's held placeholder is in when both state one: the
#: first source's, which the order keeps.
_FIRST_FILE = {
    "setup": "setup.py",
    "egg": "pyproject.toml",
    "setup-egg": "setup.py",
    "poetry": "pyproject.toml",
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
        (second if held_first else first, _FIRST_FILE[key]),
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


def _placeholder_line(root: Path, stated_in: str, file: str) -> str:
    return (
        f"INFO: DIR={root}: license: stated as the placeholder 'UNKNOWN' in "
        f"{stated_in}, which states nothing; used {file}, read from LICENSE "
        "[metadata-no-effect/placeholder]"
    )


def _less_files(lines: list[str]) -> list[str]:
    """*lines* less the empty ones and what each licence file gave
    (test_license_files_said.py)."""
    return [
        line for line in lines if line and not line.startswith("INFO: FILE=LICENSE: ")
    ]


def _check_settled(
    sbom: str,
    lines: list[str],
    root: Path,
    case: tuple[str, str | None, tuple[str, str]],
) -> None:
    """The declared and concluded licences of *sbom* and the *lines* said,
    for *case*: the other source's value, the licence file's, and the
    claim text and placeholder's file."""
    value, file, (claim, stated_in) = case
    lines = _less_files(lines)
    declared, concluded = _licences(sbom)
    real_file = file not in (None, _U)
    if value != _U:  # the other source's claim, and a file that differs
        stated = _WRITTEN.get(value, value)
        differs = real_file and file != value
        assert declared == [stated] + ([file] if differs else [])
        assert concluded == ([] if differs else [stated])
        assert claim in read_project(root)[0].provenance["license"]
        # with a file that differs, the conflict is said, and nothing else
        assert [
            line.startswith("WARNING: FILE=LICENSE: license: the file states ")
            and line.endswith("; each is declared [license-conflict/license-file]")
            for line in lines
        ] == [True] * differs
    elif file is not None and real_file:  # two placeholders: the file's
        assert (declared, concluded) == ([file], [file])
        assert lines == [_placeholder_line(root, stated_in, file)]
    else:
        assert (declared, concluded) == (["NoAssertionLicense"], [])
        assert not lines


@pytest.mark.parametrize(("files", "value", "file", "names"), _CASES)
def test_the_licence_file_is_read_once_the_sources_are_settled(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    value: str,
    file: str | None,
    names: tuple[str, str],
) -> None:
    root = _write(tmp_path / "p", files)
    created = CreationMetadata(creation_datetime=CREATED)
    sbom = generate_project_sbom(root, creation_metadata=created, offline=True)
    lines = [line for line in capsys.readouterr().err.splitlines() if line]
    _check_settled(sbom, lines, root, (value, file, names))


@pytest.mark.parametrize(
    ("files", "case"),
    [
        pytest.param(cell.values[0], cell.values[1:], id=cell.id)
        for cell in _CASES
        if cell.id is not None and cell.id.startswith("poetry-")
    ],
)
def test_the_hook_reads_the_licence_file_after_tool_poetry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    case: tuple[str, str | None, tuple[str, str]],
) -> None:
    """The Hatchling hook's ``[project]``/``[tool.poetry]`` cells: the
    hook fills a gap from ``[tool.poetry]`` before it reads the file. It
    reads ``[tool.poetry]`` only with no other build backend declared, so
    the cells declare none."""
    pyproject = files["pyproject.toml"].split("[project]", 1)[1]
    files = {**files, "pyproject.toml": f"[project]{pyproject}"}
    root = _write(tmp_path / "p", files)
    sbom = hatch_sbom(root, monkeypatch, capsys)
    err = capsys.readouterr().err.splitlines()
    lines = [line for line in err if line and "Pitloom build hook:" not in line]
    _check_settled(sbom, lines, root, case)


def test_a_licence_only_tool_poetry_states_is_the_declared_one(
    tmp_path: Path,
) -> None:
    """``[project]`` states no licence, ``[tool.poetry]`` does: Poetry's and
    the licence file's differ, so both are declared and none concluded."""
    files = {
        "pyproject.toml": _POETRY_HEAD + '[tool.poetry]\nlicense = "Apache-2.0"\n',
        "LICENSE": "MIT\n",
    }
    root = _write(tmp_path / "p", files)
    created = CreationMetadata(creation_datetime=CREATED)
    sbom = generate_project_sbom(root, creation_metadata=created, offline=True)
    assert _licences(sbom) == (["Apache-2.0", "MIT"], [])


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
    assert _licences(sbom) == (["Apache-2.0", "MIT"], [])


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


_APACHE_TEXT = (Path(__file__).parents[2] / "LICENSE").read_bytes().decode()
_CLASSIFIER = "License :: OSI Approved :: Apache Software License"


@pytest.mark.parametrize(
    ("files", "declared", "concluded", "lines"),
    [
        pytest.param(
            {
                "pyproject.toml": '[project]\nname = "demo"\nversion = "1.0"\n',
                "demo.egg-info/PKG-INFO": _EGG.format("Apache-2.0"),
                "LICENSE": "MIT\n",
            },
            ["Apache-2.0", "MIT"],
            [],
            [
                "WARNING: FILE=LICENSE: license: the file states 'MIT', "
                "demo.egg-info/PKG-INFO states 'Apache-2.0'; each is declared "
                "[license-conflict/license-file]"
            ],
            id="pyproject-egg-licence",
        ),
        pytest.param(
            {
                "setup.py": "from setuptools import setup\n"
                f"C = ['{_CLASSIFIER}']\n"
                "setup(name='demo', version='1.0', classifiers=C + [])\n",
                "demo.egg-info/PKG-INFO": "Metadata-Version: 2.1\nName: demo\n"
                f"Version: 1.0\nClassifier: {_CLASSIFIER}\n",
                "LICENSE": _APACHE_TEXT,
            },
            ["LicenseRef-loom-text-", "Apache-2.0"],
            ["Apache-2.0"],
            [
                "WARNING: FILE={setup_py}: setup() keyword classifiers is "
                "not a literal; value not read, nor is setup.cfg's used "
                "[metadata-invalid]"
            ],
            id="setup-py-egg-classifier",
        ),
    ],
)
def test_an_installed_licence_is_declared_beside_the_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    declared: list[str],
    concluded: list[str],
    lines: list[str],
) -> None:
    """The project states no licence, an in-tree ``.egg-info`` does: the
    installed licence is declared first, the licence file's after it. They
    are concluded only when they agree: a classifier naming no version (its
    text, as a stated one is) is narrowed by the file."""
    root = _write(tmp_path / "p", files)
    created = CreationMetadata(creation_datetime=CREATED)
    sbom = generate_project_sbom(root, creation_metadata=created, offline=True)
    found, conclusion = _licences(sbom)
    # the text's reference is a digest of it: compare its prefix
    assert [
        "LicenseRef-loom-text-" if x.startswith("LicenseRef-loom-text-") else x
        for x in found
    ] == declared
    assert conclusion == concluded
    said = _less_files(capsys.readouterr().err.splitlines())
    assert said == [line.format(setup_py=root / "setup.py") for line in lines]


@pytest.mark.parametrize("surface", ["library", "hook"])
def test_an_empty_licence_takes_the_one_tool_poetry_states(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: str,
) -> None:
    """``[project] license = {text = ""}`` states nothing (step 8 Q16), so
    ``[tool.poetry]``'s licence is used, declared beside the file's, which
    differs."""
    files = {
        "pyproject.toml": '[project]\nname = "demo"\nversion = "1.0"\n'
        'license = {text = ""}\n[tool.poetry]\nlicense = "Apache-2.0"\n',
        "LICENSE": "MIT\n",
    }
    root = _write(tmp_path / "p", files)
    if surface == "hook":
        sbom = hatch_sbom(root, monkeypatch, capsys)
    else:
        created = CreationMetadata(creation_datetime=CREATED)
        sbom = generate_project_sbom(root, creation_metadata=created, offline=True)
    assert _licences(sbom) == (["Apache-2.0", "MIT"], [])
