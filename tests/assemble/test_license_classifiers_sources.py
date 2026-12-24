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
_EXPRESSION_KEPT = Said(["GPL-3.0-only OR MIT"], [], None, [[_LISTED, _OTHER]])
_SOLE = "sole-statement"
_LGPL_2 = f"{_TROVE}GNU Lesser General Public License v2 or later (LGPLv2+)"
_AMBIGUOUS = "license-ambiguous"
_CONFLICT = "metadata-conflict"
_PASSED = "metadata-no-effect/no-license-named"


@pytest.mark.parametrize(
    ("read", "first", "second", "expected", "codes"),
    [
        # The list is the settled one: another source's licence that is of
        # it adds nothing, and is no conflict.
        (_sdist, _LIST_HEADERS, 'license = {text = "MIT"}\n', _EACH, [_AMBIGUOUS]),
        (_sdist, _LIST_HEADERS, f'classifiers = ["{_MIT}"]\n', _EACH, [_AMBIGUOUS]),
        (_installed, _LIST_TABLE, "License: MIT\n", _EACH, [_AMBIGUOUS]),
        (_installed, _LIST_TABLE, f"Classifier: {_MIT}\n", _EACH, [_AMBIGUOUS]),
        # An expression that joins them is a statement of its own.
        (
            _installed,
            _LIST_TABLE,
            "License-Expression: MIT OR ISC\n",
            Said(["ISC", "ISC OR MIT", "MIT"], [], None, []),
            [_AMBIGUOUS],
        ),
        # A value that names no licence is said, not dropped in silence.
        (
            _sdist,
            _LIST_HEADERS,
            'license = {text = "Dual"}\n',
            _EACH,
            [_AMBIGUOUS, _PASSED],
        ),
        (_installed, _LIST_TABLE, "License: Dual\n", _EACH, [_AMBIGUOUS, _PASSED]),
        # Another licence is a conflict: only the settled list is declared.
        (
            _sdist,
            _LIST_HEADERS,
            'license = {text = "Zlib"}\n',
            Said(["ISC", "MIT"], [], None, [[_LISTED, "Zlib"]]),
            [_AMBIGUOUS, _CONFLICT],
        ),
        # A field kept by the conflict stands, and the list is not declared.
        (
            _installed,
            f'license = {{text = "GPL"}}\n{_LIST_TABLE}',
            "",
            Said(["GPL"], [], None, [["GPL", _LISTED]]),
            [_CONFLICT],
        ),
        (
            _setuptools,
            _PY_LIST,
            "license = Dual\n",
            _EACH,
            [_AMBIGUOUS, _PASSED],
        ),
        # A conflict that kept another source's licence dropped the list.
        (
            _sdist,
            f"License: Dual License\n{_LIST_HEADERS}",
            'license = "Zlib"\n',
            Said(["Zlib"], [], None, [[_LISTED, "Zlib"]]),
            [_CONFLICT, _PASSED],
        ),
        # An expression with an operand that is no licence is not of the list.
        (
            _sdist,
            _LIST_HEADERS,
            'license = {text = "MIT OR Foo-1.0"}\n',
            Said(["ISC", "MIT"], [], None, [[_LISTED, "MIT OR Foo-1.0"]]),
            [_AMBIGUOUS, _CONFLICT],
        ),
        # A classifier that names no licence agrees with nothing.
        (
            _setuptools,
            "license='Zlib'",
            f"classifiers =\n    {_MIT}\n    {_NAMELESS}\n",
            Said(["Zlib"], [], None, [[f"MIT License, {_NAMELESS_NAME}", "Zlib"]]),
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
                [[f"MIT License, {_NAMELESS_NAME}", "Zlib"]],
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
                [[f"BSD License, {_NAMELESS_NAME}", "MIT OR Zlib"]],
            ),
            [_CONFLICT],
        ),
        # An expression that names one of the list, and one that is not.
        *(
            (read, first, second, _EXPRESSION_KEPT, [_CONFLICT])
            for read, first, second in (
                (_setuptools, f"license={_OTHER!r}", _CFG_LIST),
                (_setuptools, _PY_LIST, f"license = {_OTHER}\n"),
                (_installed, f'license = "{_OTHER}"\n', _LIST_HEADERS),
            )
        ),
        (
            _sdist,
            _LIST_HEADERS,
            f'license = "{_OTHER}"\n',
            Said(["ISC", "MIT"], [], None, [[_LISTED, _OTHER]]),
            [_AMBIGUOUS, _CONFLICT],
        ),
        # One that names all of the list, and more, is no conflict.
        (
            _setuptools,
            "license='ISC AND MIT AND Zlib'",
            _CFG_LIST,
            Said(["ISC AND MIT AND Zlib"], ["ISC AND MIT AND Zlib"], _SOLE, []),
            [],
        ),
        # The trove list has no LGPL 2.1: version 2 may mean it.
        (
            _setuptools,
            "license='LGPL-2.1'",
            f"classifiers =\n    {_MIT}\n    {_LGPL_2}\n",
            Said(["LGPL-2.1"], ["LGPL-2.1-only"], "variant-default", []),
            [],
        ),
        # A name of no one licence that is of the list, in the other file.
        (_setuptools, "license='MIT/X11'", _CFG_LIST, _EACH, [_AMBIGUOUS, _PASSED]),
        # Two spellings of one list.
        (
            _setuptools,
            f"classifiers={['License :: MIT', _ISC]!r}",
            _CFG_LIST,
            _EACH,
            [_AMBIGUOUS],
        ),
        # A field that is one of the list, in the other setuptools file.
        (
            _setuptools,
            "license='MIT'",
            _CFG_LIST,
            Said(["MIT"], ["MIT"], "sole-statement", []),
            [],
        ),
        (
            _setuptools,
            "license='Zlib'",
            _CFG_LIST,
            Said(["Zlib"], [], None, [[_LISTED, "Zlib"]]),
            [_CONFLICT],
        ),
    ],
    ids=[
        "sdist-field-of-it",
        "sdist-classifier-of-it",
        "installed-field-of-it",
        "installed-classifier-of-it",
        "installed-expression",
        "sdist-no-licence",
        "installed-no-licence",
        "sdist-another",
        "field-kept",
        "setuptools-field-kept",
        "sdist-list-dropped",
        "sdist-unknown-operand",
        "setuptools-nameless",
        "sdist-nameless",
        "setuptools-family",
        "setuptools-py-expression",
        "setuptools-cfg-expression",
        "installed-other-expression",
        "sdist-other-expression",
        "setuptools-wider-expression",
        "setuptools-lgpl",
        "setuptools-old-name",
        "setuptools-spelling",
        "setuptools-field-of-it",
        "setuptools-another",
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
    known = {_AMBIGUOUS, _CONFLICT, _PASSED, "license-expression-invalid"}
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
            'license = {text = "MIT, see https://example.org/apache/x"}\n'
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
