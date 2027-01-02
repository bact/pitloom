# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``[tool.hatch.version]`` read without running code or the project's own
regular expression.

See also: test_hatch_version_pattern.py (that expression where a build is
allowed), test_pyproject_dynamic.py (the other sources of a dynamic version),
test_pdm_patterns.py (PDM's pattern).
"""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest
from hatchling.version import core
from hatchling.version.source.code import CodeSource
from hatchling.version.source.regex import RegexSource

from pitloom.core.pep440 import parse_version
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from pitloom.extract.project._static_module import MAX_ATTR_VERSION_CHARS
from pitloom.extract.project._unresolved_version import HATCH_DEFAULT_PATTERN

pytestmark = pytest.mark.platform


def _read(root: Path, module: str, tool: str = "") -> ProjectMetadata:
    (root / "d").mkdir()
    (root / "d" / "v.py").write_bytes(module.encode("utf-8"))
    (root / "d" / "__about__.py").write_bytes(b'__version__ = "9.9"\n')
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "d"\ndynamic = ["version"]\n'
        f'[tool.hatch.version]\npath = "d/v.py"\n{tool}\n',
        encoding="utf-8",
    )
    return read_project(root)[0]


def test_the_pattern_is_hatchlings() -> None:
    assert core.DEFAULT_PATTERN == HATCH_DEFAULT_PATTERN


@pytest.mark.parametrize(
    ("module", "version"),
    [
        ('__version__ = "1.2"  # rel\n', "1.2"),
        ("VERSION = 'v1.2'\n", "1.2"),
        ('if 1:\n    __version__ = "1"\n', None),
        ('# __version__ = "0.1"\n__version__ = "1.2"\n', "1.2"),
        ('"""__version__ = x"""\n__version__ = "1.2"\n', "1.2"),
        ("__version__ = get()\n", None),
        ('__version__ = "1.2" + ".3"\n', "1.2"),
        ('__version__: str = "1.2"\n', None),
    ],
    ids=[
        "comment", "version-name", "indented", "commented-out", "docstring",
        "computed", "start-of-an-expression", "annotated",
    ],
)  # fmt: skip
def test_the_regex_source_finds_what_hatchling_finds(
    module: str, version: str | None, tmp_path: Path
) -> None:
    """Where it finds none, none is guessed from ``__about__.py``."""
    metadata = _read(tmp_path, module)
    assert metadata.version == version
    assert (metadata.unresolved_version is None) == (version is not None)
    try:
        source = RegexSource(str(tmp_path), {"path": "d/v.py"})
        built = source.get_version_data()["version"]
    except ValueError:
        built = None
    assert built == version


@pytest.mark.parametrize(
    ("tool", "version", "setting"),
    [
        ('pattern = "V = (?P<version>.+)"', None, "[tool.hatch.version] pattern"),
        (f"pattern = '''{HATCH_DEFAULT_PATTERN}'''", "1.2", None),
        ('source = "code"', "1.2", None),
        ('source = "code"\nexpression = "V"', "3.4", None),
        ('source = "code"\nexpression = "get()"', None, "source code"),
        ('source = "vcs"', None, "source vcs"),
    ],
    ids=["own-pattern", "default-pattern", "code", "code-name", "code-call", "vcs"],
)
def test_a_source_or_a_pattern_of_the_project(
    tool: str, version: str | None, setting: str | None, tmp_path: Path
) -> None:
    module = '__version__ = "1.2"\nV = "3.4"\n'
    metadata = _read(tmp_path, module, tool)
    assert metadata.version == version
    if setting is not None:
        assert metadata.unresolved_version is not None
        assert setting in metadata.unresolved_version[1]


def test_the_pattern_of_the_project_is_not_compiled(tmp_path: Path) -> None:
    with mock.patch(
        "pitloom.extract.project._hatch_version.read_listed_file",
        autospec=True,
        return_value=(False, None),
    ) as read:
        _read(tmp_path, "V = 1\n", 'pattern = "(?P<version>"')
    assert "d/v.py" not in [one.args[1] for one in read.call_args_list]


@pytest.mark.parametrize(
    ("module", "version"),
    [
        ('"""D."""\nfrom os import *\n__version__: str = "1.2"\n', "1.2"),
        ('__version__ = VERSION = "1.2.0-rc1"\n', "1.2.0rc1"),
        ('__version__ = "1"\n__version__ += ".2"\n', None),
        ('__version__ = "1"\nif 1:\n    __version__ = "2"\n', None),
        ('__version__ = "1"\ndef __version__(): pass\n', None),
        ('__version__ = "1"\nfrom os import name as __version__\n', None),
        ('__version__ = "1"\nfrom os import *\n', None),
        ('__version__ = "1"\ndel __version__\n', None),
        ('if 1:\n    __version__ = "1"\n', None),
        ("__version__ = 1.2\n", None),
        ('__version__ = ("1", "2")\n', None),
        ('__version__ = "1.2 beta"\n', None),
        ('__version__ = " 1.2"\n', None),
        ('__version__ = "1." + "2"\n', None),
    ],
    ids=[
        "annotated", "chained", "augmented", "again", "function", "import", "star",
        "deleted", "block", "number", "tuple", "rewritten", "space", "expression",
    ],
)  # fmt: skip
def test_the_code_source_takes_a_name_bound_once(
    module: str, version: str | None, tmp_path: Path
) -> None:
    """What is taken is what Hatchling's own run of the file gives."""
    metadata = _read(tmp_path, module, 'source = "code"')
    assert metadata.version == version
    assert (metadata.unresolved_version is None) == (version is not None)
    if version is not None:
        source = CodeSource(str(tmp_path), {"path": "d/v.py"})
        built = source.get_version_data()["version"]
        assert parse_version(built) == parse_version(version)


@pytest.mark.parametrize("over", [0, 1], ids=["at-the-cap", "over-it"])
def test_a_version_over_the_cap_is_not_taken_from_code(
    over: int, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Said in one line; none is guessed from ``__about__.py``."""
    stated = "1." + "9" * (MAX_ATTR_VERSION_CHARS - 2 + over)
    metadata = _read(tmp_path, f'__version__ = "{stated}"\n', 'source = "code"')
    said = [one for one in caplog.messages if "skipped" in one]
    if over:
        assert (metadata.version, len(said)) == (None, 1)
        assert "__version__ skipped for tool.hatch.version.path" in said[0]
    else:
        assert (metadata.version, said) == (stated, [])
