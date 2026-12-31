# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``pattern`` a project writes in ``[tool.hatch.version]`` is applied, as
Hatchling applies it, only where a build is allowed.

See also: test_hatch_version.py (the rest of that table),
test_pdm_patterns.py (PDM's pattern), tests/test_project_code_surfaces.py
(each command and function).
"""

from __future__ import annotations

import json
import logging
import warnings
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import pytest
from hatchling.metadata.core import ProjectMetadata as BuiltMetadata
from hatchling.plugin.manager import PluginManager

from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from pitloom.extract.project._hatch_version import own_pattern_version
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import Twins
from tests.extract.conftest import make_hook

pytestmark = pytest.mark.platform

_OWN = "pattern = \"V = '(?P<version>[^']+)'\""


def _project(root: Path, tool: str, module: bytes = b"V = '1.2'\n") -> Path:
    """A project ``d`` whose version is in ``d/v.py``; another is in a file
    that would be read for a guess."""
    (root / "d").mkdir()
    (root / "d" / "__init__.py").write_bytes(b"")
    (root / "d" / "v.py").write_bytes(module)
    (root / "d" / "__about__.py").write_bytes(b'__version__ = "9.9"\n')
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "d"\ndynamic = ["version"]\n'
        f'[tool.hatch.version]\npath = "d/v.py"\n{tool}\n',
        encoding="utf-8",
    )
    return root


def _read(
    root: Path, allow: bool | None = True, quiet: bool = False
) -> ProjectMetadata:
    return read_project(root, allow_build=allow, quiet=quiet)[0]


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    """The code and the text after the file of each line on a dynamic field."""
    return [
        (code, one.getMessage().partition("pyproject.toml: ")[2])
        for one in caplog.records
        if (code := getattr(one, CODE_ATTR, "")).startswith("dynamic-field")
    ]


@pytest.mark.parametrize(
    ("pattern", "module", "version", "why"),
    [
        (r"V = '(?P<version>[^']+)'", b"V = '1.2'\n", "1.2", None),
        (r"^V=(?P<version>.+)$", b"x\r\nV=1.2\r\ny\r\n", "1.2", None),
        (r"V=(?P<version>.+)", b"V=v1.2-RC1\n", "1.2rc1", None),
        (r"(?i)v=(?P<version>.+)", b"V=1\nV=2\n", "1", None),
        (r"V=(?P<a>.)(?P<version>.+)", b"V=x1.2\n", "1.2", None),
        (r"[[a]V=(?P<version>.+)", b"aV=1.2\n", "1.2", None),
        (r"W=(?P<version>.+)", b"V=1.2\n", None, "matches nothing in d/v.py"),
        (r"V=(.+)", b"V=1.2\n", None, "no group named `version`"),
        (r"V=(?P<version>9)?", b"V=1.2\n", None, "finds no version, but None"),
        (r"V=(?P<version>.+)", b"V=1.2 beta x", None, "no version, but '1.2 beta x'"),
        (r"V=(?P<version>.+", b"V=1.2\n", None, "missing ), unterminated"),
        (r"V{99999999999}", b"V=1.2\n", None, "repetition number is too large"),
    ],
    ids=[
        "quoted", "line-ends", "normalised", "first-match", "other-group",
        "python-warns-of-it", "no-match", "no-group", "group-not-taken",
        "no-version", "malformed", "too-many-times",
    ],
)  # fmt: skip
def test_the_pattern_finds_what_hatchling_finds(
    pattern: str,
    module: bytes,
    version: str | None,
    why: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Where it finds none, one line says why and no other file is asked."""
    root = _project(tmp_path, f"pattern = {json.dumps(pattern)}", module)
    metadata = _read(root)
    assert metadata.version == version
    if why is None:
        assert not _said(caplog)
        assert "d/v.py" in metadata.provenance["version"]
    else:
        ((code, line),) = _said(caplog)
        assert code == "dynamic-field-unusable"
        assert line.startswith("Hatchling dynamic version not resolved; ")
        assert why in line
    assert metadata.unresolved_version is None

    built: str | None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            built = BuiltMetadata(str(root), PluginManager()).version
    except Exception:  # pylint: disable=broad-exception-caught
        built = None
    assert built == version


def test_a_caller_that_keeps_no_notes(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The line is said with no ``said``, and dropped with no ``later``."""
    hatch = {"path": "d/v.py", "pattern": "W"}
    data = {"tool": {"hatch": {"version": hatch}}}
    root = _project(tmp_path, _OWN)
    assert own_pattern_version(root, data, allow_build=False) == (None, None)
    assert not _said(caplog)
    unused = own_pattern_version(root, data, allow_build=True, version_used=False)
    assert unused == (None, None)
    assert not _said(caplog)
    assert own_pattern_version(root, data, allow_build=True) == (None, None)
    assert len(_said(caplog)) == 1


@pytest.mark.parametrize(
    ("text", "version"),
    [
        (b'[version]\npath = "d/__about__.py"\n', None),
        (b"[envs.default]\n", "1.2"),
        (b"[version\n", None),
        (b"\xff", None),
    ],
    ids=["version", "another-table", "malformed", "not-utf-8"],
)
def test_a_hatch_toml_that_states_the_version_is_not_contradicted(
    text: bytes, version: str | None, tmp_path: Path
) -> None:
    """Hatchling takes its table in place of the one read here."""
    root = _project(tmp_path, _OWN)
    (root / "hatch.toml").write_bytes(text)
    metadata = _read(root)
    assert metadata.version == version
    assert (metadata.unresolved_version is None) is (version is not None)
    assert metadata.unresolved_version_line is None


def test_a_path_is_normalised_first(tmp_path: Path) -> None:
    """Through a folder that does not exist, as Hatchling does."""
    root = _project(tmp_path, _OWN)
    path = root / "pyproject.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("d/v.py", "x/../d/v.py"), encoding="utf-8")
    assert "x/.." in path.read_text(encoding="utf-8")
    assert _read(root).version == "1.2"
    assert BuiltMetadata(str(root), PluginManager()).version == "1.2"


@pytest.mark.parametrize(
    ("allow", "clone", "line"),
    [
        (
            False,
            False,
            "Hatchling version source regex with a pattern of the project's own "
            "is not resolved without BuildOptions.allow; version not recorded",
        ),
        (None, False, None),
        (False, True, None),
        (True, True, None),
    ],
    ids=["not-allowed", "no-option", "clone", "clone-allowed"],
)
def test_the_pattern_is_not_applied_where_no_code_runs(
    allow: bool | None, clone: bool, line: str | None, tmp_path: Path
) -> None:
    """Its line names the option only where there is one; the general one is
    said else."""
    root = _project(tmp_path, _OWN)
    with reading_remote_clone(str(root)) if clone else nullcontext():
        metadata = _read(root, allow)
    assert metadata.version is None
    assert metadata.unresolved_version is not None
    own = metadata.unresolved_version_line
    if line is None:
        assert own is None
        assert metadata.unresolved_version[1] == "[tool.hatch.version] pattern"
    else:
        assert isinstance(own, Twins)
        values = {"file": "F", "value": metadata.unresolved_version[1]}
        assert own.library.template % values == f"FILE=F: {line}"


@pytest.mark.parametrize(
    ("tool", "module", "said"),
    [
        ("pattern = 1", b"V = '1.2'\n", "option `pattern` must be a string"),
        (_OWN, None, "no such file: d/v.py"),
        (_OWN, b"\xff", None),
    ],
    ids=["no-text", "no-file", "not-utf-8"],
)
def test_what_cannot_be_applied_is_said_once(
    tool: str,
    module: bytes | None,
    said: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    root = _project(tmp_path, tool, module or b"")
    if module is None:
        (root / "d" / "v.py").unlink()
    metadata = _read(root)
    assert (metadata.version, metadata.unresolved_version) == (None, None)
    lines = [one.getMessage() for one in caplog.records]
    assert len(lines) == 1
    assert (said or "tool.hatch.version.path") in lines[0]


def test_a_quiet_read_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    metadata = _read(_project(tmp_path, 'pattern = "W"'), quiet=True)
    assert (metadata.version, metadata.unresolved_version) == (None, None)
    assert not caplog.records


def test_a_pkg_info_beside_is_asked_first(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An unpacked sdist, whose build found the version."""
    root = _project(tmp_path, 'pattern = "W"')
    (root / "PKG-INFO").write_bytes(b"Metadata-Version: 2.1\nName: d\nVersion: 3\n")
    assert _read(root).version == "3"
    assert not _said(caplog)


@pytest.mark.parametrize(
    ("old", "new"),
    [('path = "d/v.py"\n', ""), ("hatchling", "flit_core")],
    ids=["no-path", "another-backend"],
)
def test_a_pattern_that_no_build_applies_is_not_applied(
    old: str, new: str, tmp_path: Path
) -> None:
    root = _project(tmp_path, _OWN)
    path = root / "pyproject.toml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")
    assert _read(root).version != "1.2"


def test_the_build_hook_states_the_version_hatchling_finds(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = _project(tmp_path, _OWN)
    hook = make_hook(str(root), {})
    data: dict[str, Any] = {}
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        hook.initialize("standard", data)
    files = [Path(p) for p in data.get("sbom_files", [])]
    texts = [json.loads(p.read_bytes())["@graph"] for p in files]
    hook.finalize("standard", data, "")
    assert [
        one["software_packageVersion"]
        for graph in texts
        for one in graph
        if one["type"] == "software_Package" and one["name"] == "d"
    ] == ["1.2"]
    assert not _said(caplog)
