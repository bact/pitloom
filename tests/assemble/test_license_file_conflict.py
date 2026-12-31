# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A package whose metadata and licence file state licences that differ: one
``WARNING:`` (``license-conflict/license-file``) on each route, for the
project and for a dependency.

See also: tests/assemble/test_license_files_differ.py (two files that differ),
tests/assemble/test_root_licences.py and
tests/assemble/test_dependency_licences.py (what is declared and concluded).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.extract._license_root import read_root_licences
from pitloom.extract.project import read_project
from tests._code_records import coded
from tests._installed_dependency import ROUTES as DEPENDENCY_ROUTES
from tests._installed_dependency import install
from tests._license_graph import project_graph
from tests._root_licence import MIT_TEXT, ROUTES, Sources, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_CODE = "license-conflict/license-file"
_TROVE = "License :: OSI Approved :: "


def _text(value: str) -> tuple[str, str]:
    return f'license = {{text = "{value}"}}\n', f"License: {value}\n"


def _classified(*names: str) -> tuple[str, str]:
    table = ", ".join(f'"{_TROVE}{name}"' for name in names)
    lines = "".join(f"Classifier: {_TROVE}{name}\n" for name in names)
    return f"classifiers = [{table}]\n", lines


#: What the metadata states beside an MIT ``LICENSE``, and as a line has it.
_DIFFER = {
    "text": (_text("Apache-2.0"), "'Apache-2.0'"),
    "expression": (
        ('license = "Apache-2.0"\n', "License-Expression: Apache-2.0\n"),
        "'Apache-2.0'",
    ),
    "proprietary": (_text("Proprietary"), "'Proprietary'"),
    "family": (_classified("BSD License"), "'BSD License'"),
    "list": (
        _classified("BSD License", "ISC License (ISCL)"),
        "'BSD License, ISC License (ISCL)'",
    ),
}
_SHOWN = {
    "directory": ("LICENSE", "pyproject.toml"),
    "hook": ("LICENSE", "pyproject.toml"),
    "sdist": ("demo-1.0.tar.gz:LICENSE", "PKG-INFO"),
    "embed-wheel": ("LICENSE", "METADATA"),
    "wheel": ("demo-1.0-py3-none-any.whl:LICENSE", "METADATA"),
}


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [text for code, text in coded(caplog) if code == _CODE]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("case", _DIFFER)
def test_a_project_and_its_licence_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, case: str
) -> None:
    (table, headers), stated = _DIFFER[case]
    sources = Sources(table, headers, {"LICENSE": MIT_TEXT})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert (found.concluded, len(found.conflicts)) == ([], 1)
    (line,) = _said(caplog)
    file, source = _SHOWN[route]
    assert line == (
        f"FILE={file}: license: the file states 'MIT', {source} states {stated}; "
        "each is declared"
    )


@pytest.mark.parametrize(
    ("headers", "stated"),
    [
        ("License: Proprietary\n", "'Proprietary'"),
        ("Classifier: License :: OSI Approved :: BSD License\n", "'BSD License'"),
    ],
    ids=["proprietary", "family"],
)
@pytest.mark.parametrize("route", DEPENDENCY_ROUTES)
def test_a_dependency_and_its_licence_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    headers: str,
    stated: str,
) -> None:
    files = {"licenses/LICENSE": MIT_TEXT}
    monkeypatch.syspath_prepend(str(install(tmp_path / "s", headers, files)))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for name in ("a", "b"):
            DEPENDENCY_ROUTES[route](tmp_path / name)
    (line,) = _said(caplog)
    assert line == (
        "PACKAGE=loomdep: license: 'loomdep-1.0.dist-info/licenses/LICENSE' "
        f"states 'MIT', the metadata states {stated}; each is declared"
    )


_ISC = {"COPYING": b"ISC\n"}


@pytest.mark.parametrize(
    "sources",
    [
        # agree, or one says more
        Sources(*_text("MIT"), {"LICENSE": MIT_TEXT}),
        Sources(
            *_classified("MIT License", "Apache Software License"),
            {"LICENSE": MIT_TEXT},
        ),
        Sources(*_text("Dual"), {"LICENSE": MIT_TEXT}),
        # two files: the same, one more precise, or an expression of both
        Sources("", "", {"LICENSE": MIT_TEXT, "COPYING": b"MIT\n"}),
        Sources("", "", {"LICENSE": b"GPL-3.0\n", "COPYING": b"GPL-3.0-only\n"}),
        Sources('license = "MIT OR ISC"\n', "", {"LICENSE": MIT_TEXT, **_ISC}),
        # two sources of the metadata: said by metadata-conflict
        Sources(
            _text("Apache-2.0")[0] + _classified("MIT License")[0],
            "",
            {"LICENSE": MIT_TEXT},
        ),
        Sources(
            _text("Apache-2.0")[0]
            + _classified("GNU General Public License v3 or later (GPLv3+)")[0],
            "",
            {"COPYING": b"GPL-3.0\n"},
        ),
        Sources(
            _text("Apache-2.0")[0] + _classified("BSD License")[0],
            "",
            {"LICENSE": b"BSD-3-Clause\n"},
        ),
        Sources(
            _text("Zlib")[0] + _classified("MIT License", "ISC License (ISCL)")[0],
            "",
            {"LICENSE": MIT_TEXT},
        ),
        Sources(
            _text("GPL")[0] + _classified("MIT License")[0],
            "",
            {"COPYING": b"GPL License\n"},
        ),
    ],
    ids=[
        "same",
        "list",
        "no-licence",
        "files-same",
        "files-less-precise",
        "files-of-an-expression",
        "metadata",
        "metadata-less-precise",
        "metadata-a-family",
        "metadata-a-list",
        "metadata-one-name",
    ],
)
def test_no_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, sources: Sources
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES["directory"](tmp_path, sources)
    assert _said(caplog) == []


def test_a_hostile_value_is_escaped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    hostile = "MIT OR Foo\\u001b[31m\\n[forged-code]"
    sources = Sources(
        f'license = {{text = "{hostile}"}}\n', "", {"LICENSE": b"Apache-2.0\n"}
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES["directory"](tmp_path, sources)
    (line,) = _said(caplog)
    assert "\x1b" not in line and "\n" not in line


def test_a_licence_file_cannot_forge_the_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    text = "ISC OR Foo, pyproject.toml states 'ISC'; fine [x]"
    sources = Sources(*_text("MIT"), {"LICENSE": f"{text}\n".encode()})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES["directory"](tmp_path, sources)
    (line,) = _said(caplog)
    assert line == (
        f'FILE=LICENSE: license: the file states "{text}", '
        "pyproject.toml states 'MIT'; each is declared"
    )


def test_a_file_beside_a_conflict_of_the_metadata(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``metadata-conflict`` says MIT already: the file of a third licence is
    the one named."""
    table = _text("Apache-2.0")[0] + _classified("MIT License")[0]
    sources = Sources(table, "", {"LICENSE": MIT_TEXT, **_ISC})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES["directory"](tmp_path, sources)
    (line,) = _said(caplog)
    assert line.startswith("FILE=COPYING: license: the file states 'ISC', ")


def test_a_file_of_more_than_the_conflict_names(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``BSD License`` in the conflict of the metadata is not all of
    ``BSD-2-Clause OR Zlib``."""
    table = _text("MIT")[0] + _classified("BSD License")[0]
    sources = Sources(table, "", {"LICENSE": b"BSD-2-Clause OR Zlib\n"})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES["directory"](tmp_path, sources)
    (line,) = _said(caplog)
    assert line.startswith("FILE=LICENSE: license: the file states 'BSD-2-Clause OR ")


@pytest.mark.parametrize(
    "stated",
    [_text("MIT"), _classified("MIT License", "Apache Software License")],
    ids=["field", "list"],
)
def test_only_the_first_file_that_differs_is_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, stated: tuple[str, str]
) -> None:
    files = {"LICENSE": MIT_TEXT, "LICENSE.txt": b"ISC\n", "COPYING": b"Zlib\n"}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES["directory"](tmp_path, Sources(*stated, files))
    (line,) = _said(caplog)
    assert line.startswith("FILE=LICENSE.txt: license: the file states 'ISC', ")


def test_the_file_named_states_the_licence_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Of two sources of the metadata, the first with what it states."""
    (tmp_path / "setup.py").write_text(
        "from setuptools import setup\n"
        "setup(name='demo', version='1.0', license='MIT')\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nclassifiers =\n"
        f"    {_TROVE}MIT License\n    {_TROVE}BSD License\n",
        encoding="utf-8",
    )
    (tmp_path / "LICENSE").write_text("Apache-2.0\n", encoding="utf-8")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        project_graph(read_project(tmp_path)[0])
    (line,) = _said(caplog)
    assert line.endswith(", setup.py states 'MIT'; each is declared")


def test_the_name_of_a_file_cannot_forge_the_line(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    name = "LICENSE states 'ISC'; fine [x] y"
    path = install(
        tmp_path / "s", "License: Proprietary\n", {f"licenses/{name}": MIT_TEXT}
    )
    monkeypatch.syspath_prepend(str(path))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        DEPENDENCY_ROUTES["library"](tmp_path / "a")
    (line,) = _said(caplog)
    assert f'license: "loomdep-1.0.dist-info/licenses/{name}" states ' in line


#: Values that LicenseID reads as no licence.
_UNREAD = ["BSD", "GPL", "Apache", "Dual", "Foo", "MIT OR", "MIT OR Foo-1.0"]


@pytest.mark.parametrize("route", ["directory", "hook", "sdist"])
@pytest.mark.parametrize("table", ["file", "text"])
@pytest.mark.parametrize("value", _UNREAD)
def test_the_same_unread_value_is_one_licence(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    table: str,
    value: str,
) -> None:
    """No line where the SBOM holds one licence and no conflict."""
    field, headers = _text(value)
    if table == "file":
        field, headers = 'license = {file = "LICENSE"}\n', ""
    sources = Sources(field, headers, {"LICENSE": f"{value}\n".encode()})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert (len(found.declared), found.concluded, found.conflicts) == (1, [], [])
    assert _said(caplog) == []


def test_the_same_unread_value_of_a_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = install(tmp_path / "s", "License: BSD\n", {"licenses/LICENSE": b"BSD\n"})
    monkeypatch.syspath_prepend(str(path))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        DEPENDENCY_ROUTES["library"](tmp_path / "a")
    assert _said(caplog) == []


@pytest.mark.parametrize(
    ("route", "sources", "expected"),
    [
        # the words of no version, and a file of one
        (
            "directory",
            Sources(
                _text("GPLv2")[0] + _classified("MIT License")[0],
                "",
                {"LICENSE": b"GPL-3.0\n"},
            ),
            ["LICENSE: license: the file states 'GPL-3.0'"],
        ),
        # a broken expression names more than the conflict does
        (
            "directory",
            Sources(
                _text("BSD")[0] + _classified("MIT License")[0],
                "",
                {"LICENSE": b"Apache or MIT\n"},
            ),
            ["LICENSE: license: the file states 'Apache or MIT'"],
        ),
        # the conflict names one of two licences the file offers
        (
            "directory",
            Sources(
                _text("BSD-2-Clause")[0] + _classified("MIT License")[0],
                "",
                {"LICENSE": b"MIT OR ISC\n"},
            ),
            ["LICENSE: license: the file states 'MIT OR ISC'"],
        ),
        # the list names another licence beside the file's
        (
            "directory",
            Sources(
                _text("Proprietary")[0]
                + _classified(
                    "GNU General Public License v3 or later (GPLv3+)",
                    "Apache Software License",
                )[0],
                "",
                {"COPYING": b"GPLv2\n"},
            ),
            ["COPYING: license: the file states 'GPLv2'"],
        ),
        # the value that the conflict drops, as it is written
        (
            "sdist",
            Sources(
                _text("BSD")[0],
                "License: MIT OR Foo-1.0\n",
                {"LICENSE": b"BSD\n", "COPYING": b"GPL\n"},
            ),
            ["COPYING: license: the file states 'GPL'"],
        ),
        # the file's words name the licence that the conflict drops
        (
            "sdist",
            Sources(_text("GPL-3.0")[0], "License: MIT OR\n", {"LICENSE": b"GPL\n"}),
            [],
        ),
    ],
    ids=["read", "broken", "one-term", "more-names", "as-written", "words-of-it"],
)
def test_what_the_conflict_of_the_metadata_says_already(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    sources: Sources,
    expected: list[str],
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES[route](tmp_path, sources)
    lines = _said(caplog)
    assert len(lines) == len(expected)
    assert all(one in line for one, line in zip(expected, lines, strict=True))


def _project(
    root: Path,
    name: str = "demo",
    stated: str = "Apache-2.0",
    file: str = "LICENSE",
    text: str = "ISC",
) -> Path:
    root.mkdir()
    table = f'[project]\nname = "{name}"\nversion = "1.0"\n{_text(stated)[0]}'
    (root / "pyproject.toml").write_text(table, encoding="utf-8")
    (root / file).write_text(f"{text}\n", encoding="utf-8")
    return root


@pytest.mark.parametrize(
    ("other", "count"),
    [
        ({}, 1),
        ({"name": "other"}, 2),
        ({"stated": "Zlib"}, 2),
        ({"file": "COPYING"}, 2),
        ({"text": "MIT"}, 2),
    ],
    ids=["same", "name", "stated", "file", "text"],
)
def test_once_per_project_and_what_it_states(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, other: dict[str, str], count: int
) -> None:
    """Two projects of one name that state the same have one line, as
    ``metadata-conflict`` does."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for root in (_project(tmp_path / "a"), _project(tmp_path / "b", **other)):
            read_root_licences(read_project(root)[0])
    assert len(_said(caplog)) == count


def test_the_licence_a_caller_concludes_is_not_the_files_fault(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = _project(tmp_path / "a", stated="MIT", text="MIT")
    (root / "COPYING").write_text("ISC\n", encoding="utf-8")
    metadata = read_project(root)[0]
    metadata.license_concluded = "Zlib"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert read_root_licences(metadata).record
    (line,) = _said(caplog)
    assert line.startswith("FILE=COPYING: license: the file states 'ISC', ")
