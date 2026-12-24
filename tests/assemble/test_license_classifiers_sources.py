# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Several ``License ::`` classifiers in one source of a project's metadata,
and a licence in another: an sdist's ``PKG-INFO`` and its ``pyproject.toml``,
a directory and an install in it, ``setup.py`` and ``setup.cfg``.

See also: :mod:`tests.assemble.test_license_classifiers_several` and
:mod:`tests.assemble.test_license_two_sources` (one answer on every surface).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

import pytest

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
_LISTED = "ISC License (ISCL), MIT License"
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
    ["GPL-3.0-only OR MIT"], [], None, [["GPL-3.0-only OR MIT", "ISC"]]
)
_SOLE = "sole-statement"
_EXPRESSION_WINS = _EXPRESSION_KEPT._replace(
    concluded=["GPL-3.0-only OR MIT"], rule=_SOLE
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
        # In a field for SPDX expressions it replaces them (PEP 639).
        *(
            (read, first, second, _EXPRESSION_WINS, [_REPLACED])
            for read, first, second in (
                (_installed, f'license = "{_OTHER}"\n', _LIST_HEADERS),
                (_sdist, _LIST_HEADERS, f'license = "{_OTHER}"\n'),
            )
        ),
        # One that names all of the list, and more, is no conflict.
        (
            _setuptools,
            "license='ISC AND MIT AND Zlib'",
            _CFG_LIST,
            Said(["ISC AND MIT AND Zlib"], ["ISC AND MIT AND Zlib"], _SOLE, []),
            [],
        ),
        # Two spellings of one list.
        (
            _setuptools,
            f"classifiers={['License :: MIT', _ISC]!r}",
            _CFG_LIST,
            _EACH,
            [_AMBIGUOUS],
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
        "setuptools-spelling",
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
    ("table", "declared", "codes", "value"),
    [
        # The field says how they combine, which the classifiers do not.
        (f'license = {{text = "{_CHOICE}"}}\n{_BOTH}', [_CHOICE], [], None),
        (
            f'license = {{text = "Dual BSD/Apache"}}\n{_BOTH}',
            ["Dual BSD/Apache"],
            [],
            None,
        ),
        # A value that is one of the classifiers is declared, not passed over.
        (
            'license = {text = "Public Domain"}\n'
            f'classifiers = ["License :: Public Domain", "{_MIT}"]\n',
            ["MIT", "Public Domain"],
            [_AMBIGUOUS],
            None,
        ),
        # It does not say how a classifier it does not name combines.
        (
            f'license = {{text = "{_CHOICE}"}}\n' + _BOTH.replace("]", f', "{_MIT}"]'),
            ["Apache Software License", "BSD License", "MIT"],
            [_AMBIGUOUS, _PASSED],
            _CHOICE,
        ),
        # The old name of one licence, and the slashes of an address.
        (
            f'license = {{text = "MIT/X11"}}\n{_LIST_TABLE}',
            ["ISC", "MIT"],
            [_AMBIGUOUS, _PASSED],
            None,
        ),
        (
            'license = {text = "MIT/X11"}\n'
            f'classifiers = ["{_MIT}", "{_TROVE}MIT No Attribution License (MIT-0)"]\n',
            ["MIT", "MIT-0"],
            [_AMBIGUOUS, _PASSED],
            None,
        ),
        (
            'license = {text = "MIT, see https://example.org/apache/x"}\n'
            f'classifiers = ["{_MIT}", "{_TROVE}Apache Software License"]\n',
            ["Apache Software License", "MIT"],
            [_AMBIGUOUS, _PASSED],
            "MIT, see https://example.org/apache/x",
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
    value: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(project_graph(_sdist(tmp_path, "", table)))
    # the value that gives way, unless it is the name of one of them
    recorded = [sorted([*declared, value])] if value else []
    assert found == Said(declared, [], None, recorded)
    known = {_AMBIGUOUS, _CONFLICT, _PASSED}
    assert sorted({str(c) for c, _ in coded(caplog)} & known) == codes
