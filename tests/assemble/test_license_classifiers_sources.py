# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Several ``License ::`` classifiers in one source of a project's metadata,
and a licence in another: an sdist's ``PKG-INFO`` and its ``pyproject.toml``,
a directory and an install in it, ``setup.py`` and ``setup.cfg``.

See also: :mod:`tests.assemble.test_license_classifiers_several`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from pitloom.extract.project.sdist import read_sdist
from tests._code_records import coded
from tests._license_graph import project_graph
from tests._root_licence import Said, said
from tests.assemble.conftest import _make_sdist

_TROVE = "License :: OSI Approved :: "
_MIT, _ISC = f"{_TROVE}MIT License", f"{_TROVE}ISC License (ISCL)"
_NAMELESS_NAME = "Other/Proprietary License"
_NAMELESS = f"License :: {_NAMELESS_NAME}"
_HEAD = "Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n"
_LIST_HEADERS = f"Classifier: {_MIT}\nClassifier: {_ISC}\n"
_LIST_TABLE = f'classifiers = ["{_MIT}", "{_ISC}"]\n'
_TABLE = '[project]\nname = "demo"\nversion = "1.0"\n'
_ONLY_SETUPTOOLS = "from setuptools import setup\nsetup(name='demo', version='1.0', "


def _sdist(tmp: Path, headers: str, table: str) -> ProjectMetadata:
    members: dict[str, bytes | None] = {
        "PKG-INFO": f"{_HEAD}{headers}".encode(),
        "pyproject.toml": f"{_TABLE}{table}".encode(),
    }
    return read_sdist(_make_sdist(tmp, members=members), read_config=False).metadata


def _installed(tmp: Path, table: str, headers: str) -> ProjectMetadata:
    (tmp / "pyproject.toml").write_text(f"{_TABLE}{table}", encoding="utf-8")
    (tmp / "demo.egg-info").mkdir()
    (tmp / "demo.egg-info" / "PKG-INFO").write_text(
        f"{_HEAD}{headers}", encoding="utf-8"
    )
    return read_project(tmp)[0]


def _setuptools(tmp: Path, py: str, cfg: str) -> ProjectMetadata:
    (tmp / "setup.py").write_text(f"{_ONLY_SETUPTOOLS}{py})\n", encoding="utf-8")
    (tmp / "setup.cfg").write_text(f"[metadata]\n{cfg}", encoding="utf-8")
    return read_project(tmp, include_installed_metadata=False)[0]


_CFG_LIST = f"classifiers =\n    {_MIT}\n    {_ISC}\n"
_PY_LIST = f"classifiers={[_MIT, _ISC]!r}"
_EACH = Said(["ISC", "MIT"], [], None, [])
_OTHER = "MIT OR GPL-3.0-only"
_EXPRESSION_KEPT = Said(
    ["GPL-3.0-only OR MIT"], [], None, [["GPL-3.0-only OR MIT", "ISC", "MIT"]]
)
_AMBIGUOUS = "license-ambiguous"
_CONFLICT = "metadata-conflict"
_PASSED = "metadata-no-effect/no-license-named"
_REPLACED = "license-conflict"


@pytest.mark.parametrize(
    ("read", "first", "second", "expected", "codes"),
    [
        # Another licence is a conflict: only the settled list is declared.
        (
            _sdist,
            _LIST_HEADERS,
            'license = {text = "Zlib"}\n',
            Said(["ISC", "MIT"], [], None, [["ISC", "MIT", "Zlib"]]),
            [_AMBIGUOUS, _CONFLICT],
        ),
        # A field kept by the conflict stands, and the list is not declared.
        (
            _installed,
            f'license = {{text = "GPL"}}\n{_LIST_TABLE}',
            "",
            Said(["GPL"], [], None, [["GPL", "ISC", "MIT"]]),
            [_CONFLICT],
        ),
        # An expression with an operand that is no licence is not of the list.
        (
            _sdist,
            _LIST_HEADERS,
            'license = {text = "MIT OR Foo-1.0"}\n',
            Said(["ISC", "MIT"], [], None, [["ISC", "MIT", "MIT OR Foo-1.0"]]),
            [_AMBIGUOUS, _CONFLICT],
        ),
        # A classifier that names no licence agrees with nothing.
        (
            _setuptools,
            "license='Zlib'",
            f"classifiers =\n    {_MIT}\n    {_NAMELESS}\n",
            Said(["Zlib"], [], None, [["MIT", _NAMELESS_NAME, "Zlib"]]),
            [_CONFLICT],
        ),
        (
            _sdist,
            f"Classifier: {_MIT}\nClassifier: {_NAMELESS}\n",
            'license = {text = "Zlib"}\n',
            Said(
                ["MIT", _NAMELESS_NAME],
                [],
                None,
                [["MIT", _NAMELESS_NAME, "Zlib"]],
            ),
            [_AMBIGUOUS, _CONFLICT],
        ),
        # Nor does a family the licence is not told to be of.
        (
            _setuptools,
            "license='MIT OR Zlib'",
            f"classifiers =\n    {_TROVE}BSD License\n    {_NAMELESS}\n",
            Said(
                ["MIT OR Zlib"],
                [],
                None,
                [["BSD License", "MIT OR Zlib", _NAMELESS_NAME]],
            ),
            [_CONFLICT],
        ),
        # An expression that names one of the list, and one that is not.
        *(
            (read, first, second, _EXPRESSION_KEPT, [_CONFLICT])
            for read, first, second in (
                (_setuptools, f"license={_OTHER!r}", _CFG_LIST),
                (_setuptools, _PY_LIST, f"license = {_OTHER}\n"),
            )
        ),
        # An SPDX expression replaces the classifiers of its own source only.
        (
            _installed,
            f'license = "{_OTHER}"\n',
            _LIST_HEADERS,
            _EXPRESSION_KEPT,
            [_CONFLICT],
        ),
        (
            _sdist,
            _LIST_HEADERS,
            f'license = "{_OTHER}"\n',
            Said(["ISC", "MIT"], [], None, [["GPL-3.0-only OR MIT", "ISC", "MIT"]]),
            [_AMBIGUOUS, _CONFLICT],
        ),
        # A list does not say how its licences combine, so no expression of
        # another source is that list.
        (
            _setuptools,
            "license='ISC AND MIT AND Zlib'",
            _CFG_LIST,
            Said(
                ["ISC AND MIT AND Zlib"],
                [],
                None,
                [["ISC", "ISC AND MIT AND Zlib", "MIT"]],
            ),
            [_CONFLICT],
        ),
    ],
    ids=[
        "sdist-another",
        "field-kept",
        "sdist-unknown-operand",
        "setuptools-nameless",
        "sdist-nameless",
        "setuptools-family",
        "setuptools-py-expression",
        "setuptools-cfg-expression",
        "installed-other-expression",
        "sdist-other-expression",
        "setuptools-wider-expression",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_list_beside_another_source(
    read: Callable[[Path, str, str], ProjectMetadata],
    first: str,
    second: str,
    expected: Said,
    codes: list[str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(project_graph(read(tmp_path, first, second)))
    assert found == expected
    known = {_AMBIGUOUS, _CONFLICT, _PASSED, _REPLACED, "license-expression-invalid"}
    assert sorted({str(c) for c, _ in coded(caplog)} & known) == codes


_BOTH = f'classifiers = ["{_TROVE}BSD License", "{_TROVE}Apache Software License"]\n'
_CHOICE = "BSD or Apache License, Version 2.0"


@pytest.mark.parametrize(
    ("table", "declared", "codes"),
    [
        # The field says how they combine, which the classifiers do not.
        (f'license = {{text = "{_CHOICE}"}}\n{_BOTH}', [_CHOICE], []),
        (
            f'license = {{text = "Dual BSD/Apache"}}\n{_BOTH}',
            ["Dual BSD/Apache"],
            [],
        ),
        # A value that is one of the classifiers is declared, not passed over.
        (
            'license = {text = "Public Domain"}\n'
            f'classifiers = ["License :: Public Domain", "{_MIT}"]\n',
            ["MIT", "Public Domain"],
            [_AMBIGUOUS],
        ),
        # It does not say how a classifier it does not name combines.
        (
            f'license = {{text = "{_CHOICE}"}}\n' + _BOTH.replace("]", f', "{_MIT}"]'),
            ["Apache Software License", "BSD License", "MIT"],
            [_AMBIGUOUS, _PASSED],
        ),
        # The old name of one licence, and the slashes of an address.
        (
            f'license = {{text = "MIT/X11"}}\n{_LIST_TABLE}',
            ["ISC", "MIT"],
            [_AMBIGUOUS, _PASSED],
        ),
        (
            'license = {text = "MIT/X11"}\n'
            f'classifiers = ["{_MIT}", "{_TROVE}MIT No Attribution License (MIT-0)"]\n',
            ["MIT", "MIT-0"],
            [_AMBIGUOUS, _PASSED],
        ),
        (
            'license = {text = "Terms: https://example.org/apache/LICENSE"}\n'
            f'classifiers = ["{_MIT}", "{_TROVE}Apache Software License"]\n',
            ["Apache Software License", "MIT"],
            [_AMBIGUOUS, _PASSED],
        ),
    ],
    ids=[
        "choice",
        "slash",
        "one-of-them",
        "one-more",
        "old-name",
        "one-name",
        "address",
    ],
)
def test_a_value_beside_its_classifiers(
    table: str,
    declared: list[str],
    codes: list[str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(project_graph(_sdist(tmp_path, "", table)))
    assert found == Said(declared, [], None, [])
    known = {_AMBIGUOUS, _CONFLICT, _PASSED}
    assert sorted({str(c) for c, _ in coded(caplog)} & known) == codes


@pytest.mark.platform
@pytest.mark.parametrize("trove", [_MIT, _ISC], ids=["same", "other"])
def test_every_line_names_the_file_from_the_project_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    trove: str,
) -> None:
    """Classifiers that say what the expression says, and ones that do not,
    are two rules with one subject, however the project was given."""
    monkeypatch.chdir(tmp_path)
    Path("demo").mkdir()
    Path("demo/pyproject.toml").write_text(
        f'{_TABLE}license = "MIT"\nclassifiers = ["{trove}"]\n', encoding="utf-8"
    )
    generate_project_sbom(Path("demo"), offline=True)
    (line,) = [text for code, text in coded(caplog) if code == _REPLACED]
    assert line.startswith("FILE=pyproject.toml: ")
