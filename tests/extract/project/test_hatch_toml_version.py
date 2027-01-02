# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hatchling project's dynamic version is the one Hatchling gives, or none:
the table of ``hatch.toml`` counts, and where it leads to no version, none is
guessed from another file.

See also: tests/extract/project/test_hatch_version.py (the version file) and
tests/extract/project/test_hatch_version_pattern.py (a pattern of the project).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from hatchling.metadata.core import ProjectMetadata as BuiltMetadata
from hatchling.plugin.manager import PluginManager

from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from pitloom.extract.project._listed_file import MAX_LISTED_FILE_BYTES
from tests._code_records import coded

pytestmark = pytest.mark.platform

_OWN = 'path = "own.py"\npattern = "V = \'(?P<version>[^\']+)\'"\n'
_PYPROJECT = '[tool.hatch.version]\npath = "one.py"\n'
_TABLE = "[tool.hatch.version]"
_BACKEND = "build-backend hatchling.build"
_NO_TEXT = "Hatchling dynamic version not resolved; option `pattern` must be a string"


def _read(
    root: Path, tool: str, hatch_toml: bytes | None, allow: bool | None = None
) -> tuple[ProjectMetadata, str | None]:
    """What is read of a project, and the version Hatchling gives it."""
    (root / "d").mkdir()
    (root / "d" / "__about__.py").write_bytes(b'__version__ = "9.9"\n')
    for name, text in (
        ("one.py", b'__version__ = "1.0"\n'),
        ("two.py", b'__version__ = "2.0"\n'),
        ("own.py", b"V = '3.0'\n"),
    ):
        (root / name).write_bytes(text)
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        f'[project]\nname = "d"\ndynamic = ["version"]\n{tool}',
        encoding="utf-8",
    )
    if hatch_toml is not None:
        (root / "hatch.toml").write_bytes(hatch_toml)
    built: str | None
    try:
        built = BuiltMetadata(str(root), PluginManager()).version
    except Exception:  # pylint: disable=broad-exception-caught
        built = None
    return read_project(root, allow_build=allow)[0], built


@pytest.mark.parametrize(
    ("tool", "hatch_toml", "version"),
    [
        ("", b'[version]\npath = "two.py"\n', "2.0"),
        (_PYPROJECT, b'[version]\npath = "two.py"\n', "2.0"),
        (_PYPROJECT, b'[version]\nsource = "code"\npath = "two.py"\n', "2.0"),
        (_PYPROJECT, b"[envs.default]\n", "1.0"),
        ("[tool.hatch.version]\npath = 5\n", b'[version]\npath = "two.py"\n', "2.0"),
        (_PYPROJECT + _OWN.partition("\n")[2], b'[version]\npath = "two.py"\n', "2.0"),
        (_PYPROJECT, b"[version]\n" + _OWN.encode(), "3.0"),
    ],
    ids=[
        "alone", "in-place-of-the-other", "code", "another-table",
        "in-place-of-a-wrong-one", "without-the-pattern-of-the-other", "own-pattern",
    ],
)  # fmt: skip
def test_the_version_of_hatch_toml_counts(
    tool: str,
    hatch_toml: bytes,
    version: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    metadata, built = _read(tmp_path, tool, hatch_toml, allow=True)
    assert metadata.version == version == built
    assert metadata.unresolved_version is None
    assert not coded(caplog)


@pytest.mark.parametrize(
    ("tool", "hatch_toml", "file", "setting"),
    [
        (_PYPROJECT, b"[version]\n", "hatch.toml", "[version]"),
        (_PYPROJECT, b"[version\n", "hatch.toml", "[version]"),
        ("", b'[version]\nsource = "env"\n', "hatch.toml", "[version] source env"),
        ("", None, "pyproject.toml", _BACKEND),
        (f"{_TABLE}\n", None, "pyproject.toml", _BACKEND),
        (f'{_TABLE}\npath = ""\n', None, "pyproject.toml", _TABLE),
        (f'{_PYPROJECT}source = "e"\n', None, "pyproject.toml", f"{_TABLE} source e"),
        (f'{_PYPROJECT}source = "x"\n', None, "pyproject.toml", f"{_TABLE} source x"),
        (f'{_PYPROJECT}source = ""\n', None, "pyproject.toml", _TABLE),
    ],
    ids=[
        "empty-hatch-toml", "malformed-hatch-toml", "hatch-toml-env", "no-table",
        "empty-table", "empty-path", "env", "unknown-source", "empty-source",
    ],
)  # fmt: skip
def test_no_version_is_guessed(  # pylint: disable=too-many-arguments
    tool: str, hatch_toml: bytes | None, file: str, setting: str, *, tmp_path: Path
) -> None:
    """Where Hatchling finds none, or only its plugin or environment tells."""
    metadata, built = _read(tmp_path, tool, hatch_toml)
    assert metadata.version is None
    assert built is None
    assert metadata.unresolved_version == (str(tmp_path / file), setting)


@pytest.mark.parametrize("value", ["true", "false", "[]", "{}", "5"])
@pytest.mark.parametrize("allow", [None, True], ids=["left-out", "allowed"])
def test_a_pattern_that_is_no_text_is_refused(
    value: str, allow: bool | None, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """As by Hatchling, whether its build may run or not."""
    metadata, built = _read(tmp_path, f"{_PYPROJECT}pattern = {value}\n", None, allow)
    assert metadata.version is None
    assert built is None
    ((code, line),) = coded(caplog)
    assert code == "dynamic-field-unusable"
    assert line == f"FILE={tmp_path / 'pyproject.toml'}: {_NO_TEXT}"


@pytest.mark.parametrize(
    ("hatch_toml", "said"),
    [
        (b'version = "x"\n', "[version] is a string 'x', expected a table"),
        (b"[version]\npath = 5\n", "[version] 'path' is an integer 5, expected a"),
        (b'[version]\nsource = 5\npath = "two.py"\n', "[version] 'source' is an"),
        (b"\xff", None),
        (b"[version]\npattern = 5\n" + b'path = "two.py"\n', "option `pattern` must"),
    ],
    ids=["no-table", "path", "source", "not-utf-8", "pattern"],
)
def test_a_line_names_hatch_toml(
    hatch_toml: bytes,
    said: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    metadata, built = _read(tmp_path, _PYPROJECT, hatch_toml)
    assert metadata.version is None
    assert built is None
    if said is None:  # not UTF-8 TOML: the version's own line says it
        assert metadata.unresolved_version == (
            str(tmp_path / "hatch.toml"),
            "[version]",
        )
        return
    ((_, line),) = coded(caplog)
    assert line.startswith(f"FILE={tmp_path / 'hatch.toml'}: ")
    assert said in line


def test_a_hatch_toml_over_the_cap_gives_no_version(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """It may state the table: that of ``pyproject.toml`` is not taken."""
    large = b"#" * MAX_LISTED_FILE_BYTES + b"\n"
    metadata, _ = _read(tmp_path, _PYPROJECT, large)
    assert metadata.version is None
    assert metadata.unresolved_version == (str(tmp_path / "hatch.toml"), "[version]")
    ((code, line),) = coded(caplog)
    assert code == "over-cap"
    assert line.startswith("FILE=hatch.toml: ")


@pytest.mark.parametrize("own", ["", "pattern = 'V'\n"], ids=["default", "own-pattern"])
def test_a_version_file_outside_is_said_of_hatch_toml(
    own: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "v.py").write_bytes(b'__version__ = "5.0"\n')
    root = tmp_path / "project"
    root.mkdir()
    table = f'[version]\npath = "../v.py"\n{own}'.encode()
    metadata, _ = _read(root, _PYPROJECT, table, allow=True)
    assert metadata.version is None
    ((_, line),) = coded(caplog)
    assert "hatch.toml version.path" in line


def test_another_backend_does_not_read_hatch_toml(tmp_path: Path) -> None:
    _read(tmp_path, "", b'[version]\npath = "two.py"\n')
    path = tmp_path / "pyproject.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("hatchling", "setuptools"), encoding="utf-8")
    assert read_project(tmp_path)[0].version == "9.9"
