# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for PEP 621 ``dynamic`` field resolution
(:mod:`pitloom.extract.project.pyproject_dynamic`).

See also: test_pyproject.py for ``read_pyproject()``'s own [project]-focused
parsing paths this module's ``prepare_dynamic_version()`` feeds into.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.extract.project import read_project
from pitloom.extract.project._hatch_toml import HatchVersionPlace
from pitloom.extract.project.pyproject_dynamic import (
    _extract_dynamic_version,
    _extract_setuptools_dynamic_version,
    prepare_dynamic_version,
)
from pitloom.extract.project.setuptools import read_pyproject_toml
from tests._symlink import CAN_SYMLINK


def _extract(
    project_dir: Path, data: dict[str, Any], backend: str | None = None
) -> tuple[str | None, str | None]:
    place = HatchVersionPlace(project_dir / "pyproject.toml")
    return _extract_dynamic_version(project_dir, data, backend, place)


# ---------------------------------------------------------------------------
# _extract_dynamic_version -- [tool.setuptools.dynamic], Hatchling
# version-path, and fallback candidates
# ---------------------------------------------------------------------------


def test_extract_dynamic_version_setuptools_dynamic_attr(tmp_path: Path) -> None:
    """``[tool.setuptools.dynamic] version = {attr = "pkg.__version__"}`` (the
    setuptools dynamic-version directive) resolves even when a ``[project]``
    table is present (real-world fixture netcal 1.4.0); `StandardMetadata`'s
    backend-agnostic parsing does not know this setuptools-specific table."""
    pyproject_data = {
        "project": {"name": "pkg", "dynamic": ["version"]},
        "tool": {"setuptools": {"dynamic": {"version": {"attr": "pkg.__version__"}}}},
    }
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text(
        '__version__ = "1.4.0"\n', encoding="utf-8"
    )

    version, source = _extract(tmp_path, pyproject_data)

    assert version == "1.4.0"
    assert source == (
        "Source: pkg/__init__.py | Kind: package-file | Location: __version__ | "
        "Asserter: originator | Method: parsed | Technique: module-attribute | "
        "Basis: declared"
    )


def test_extract_dynamic_version_setuptools_dynamic_file(tmp_path: Path) -> None:
    """``[tool.setuptools.dynamic] version = {file = "VERSION"}`` -- the
    file-directive variant of the same setuptools-specific table."""
    pyproject_data = {
        "project": {"name": "pkg", "dynamic": ["version"]},
        "tool": {"setuptools": {"dynamic": {"version": {"file": "VERSION"}}}},
    }
    (tmp_path / "VERSION").write_text("2.0.0", encoding="utf-8")

    version, source = _extract(tmp_path, pyproject_data)

    assert version == "2.0.0"
    assert source == (
        "Source: VERSION | Kind: package-file | Asserter: originator | "
        "Technique: file-directive | Basis: declared"
    )


_ATTR_TABLE = '[tool.setuptools.dynamic]\nversion = {attr = "pkg.v"}\n'
_TABLE = "tool.setuptools.dynamic.version"
_COMPUTED = {"pkg/__init__.py": "v = str(1)\n"}


@pytest.mark.parametrize(
    ("backend", "table", "files", "version", "setting"),
    [
        ("setuptools", _ATTR_TABLE, _COMPUTED, None, _TABLE),
        # No build accepts it: no version, and no failed read.
        ("setuptools", _ATTR_TABLE, {"pkg/__init__.py": "v = -1\n"}, None, _TABLE),
        ("setuptools", _ATTR_TABLE.replace("attr", "file"), {}, None, _TABLE),
        (
            "setuptools",
            "",
            {"setup.cfg": "[metadata]\nversion = attr: pkg.v\n", **_COMPUTED},
            None,
            "build-backend setuptools",
        ),
        (
            "setuptools",
            "",
            {"setup.cfg": "[metadata]\nversion = file: V\n", "V": "no version"},
            None,
            "build-backend setuptools",
        ),
        # A build made this file: not a guess.
        (
            "setuptools",
            _ATTR_TABLE,
            {"PKG-INFO": "Metadata-Version: 2.4\nName: pkg\nVersion: 2.5\n"},
            "2.5",
            None,
        ),
        # No directive that applies: the conventional files, as before.
        ("setuptools", "", {}, "9.9.9", None),
        ("setuptools", _ATTR_TABLE.replace("attr", "x"), {}, "9.9.9", None),
        ("setuptools", _ATTR_TABLE.replace('"pkg.v"', "3"), {}, None, _TABLE),
        (
            "setuptools",
            "",
            {"setup.cfg": "[metadata]\nversion = no version\n"},
            "9.9.9",
            None,
        ),
        (
            "setuptools",
            "",
            {"setup.cfg": "[metadata]\nversion = UNKNOWN\n"},
            "9.9.9",
            None,
        ),
        ("pdm.backend", _ATTR_TABLE, {}, "9.9.9", None),
    ],
    ids="attr no-version file cfg-attr cfg-file-invalid pkg-info none no-key "
    "attr-number literal unknown other-backend".split(),
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_directive_that_cannot_be_read_is_not_replaced_by_a_guess(
    tmp_path: Path,
    backend: str,
    table: str,
    files: dict[str, str],
    version: str | None,
    setting: str | None,
) -> None:
    """``pkg/__about__.py`` holds a version; setuptools, told where its own
    is, never reads that file."""
    toml = (
        f'[build-system]\nbuild-backend = "{backend}"\n'
        f'[project]\nname = "pkg"\ndynamic = ["version"]\n{table}'
    )
    about = {"pkg/__about__.py": '__version__ = "9.9.9"\n', "pyproject.toml": toml}
    for name, text in {**about, **files}.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    metadata = read_project(tmp_path)[0]
    assert metadata.version == version
    unread = metadata.unresolved_version
    assert (unread and unread[1]) == setting


def test_extract_dynamic_version_hatch_path_missing_file() -> None:
    """``[tool.hatch.version].path`` is declared but the file does not
    exist: falls through to the candidate-file scan (line 336->345)."""
    pyproject_data = {
        "project": {"name": "pkg"},
        "tool": {"hatch": {"version": {"path": "src/pkg/__about__.py"}}},
    }
    with tempfile.TemporaryDirectory() as d:
        version, source = _extract(Path(d), pyproject_data)
    assert version is None
    assert source is None


@pytest.mark.parametrize(
    "content", ["# no version here\n", '__version__ = ""\n'], ids=["none", "empty"]
)
def test_extract_dynamic_version_hatch_path_exists_no_version_line(
    content: str,
) -> None:
    """The Hatchling version file exists but has no, or an empty,
    ``__version__``: falls through to the candidate-file scan."""
    pyproject_data = {
        "project": {"name": "pkg"},
        "tool": {"hatch": {"version": {"path": "VERSION.py"}}},
    }
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "VERSION.py").write_text(content, encoding="utf-8")
        version, source = _extract(tmp_path, pyproject_data)
    assert version is None
    assert source is None


def test_extract_dynamic_version_candidate_exists_without_version() -> None:
    """A candidate file (``__about__.py``) exists but has no ``__version__``
    line: the loop continues past it (line 359->356) and ultimately
    reports nothing found (line 366)."""
    pyproject_data = {"project": {"name": "pkg"}}
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "__about__.py").write_text("# empty\n", encoding="utf-8")
        version, source = _extract(tmp_path, pyproject_data)
    assert version is None
    assert source is None


def test_extract_dynamic_version_no_hatch_no_candidates() -> None:
    """Nothing declared and nothing found on disk: plain ``(None, None)``
    (line 366)."""
    with tempfile.TemporaryDirectory() as d:
        version, source = _extract(Path(d), {"project": {}})
    assert version is None
    assert source is None


def test_extract_dynamic_version_finds_about_file() -> None:
    """The successful candidate-scan path resolves the version from
    ``__about__``."""
    pyproject_data = {"project": {"name": "pkg"}}
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "pkg").mkdir()
        (tmp_path / "pkg" / "__about__.py").write_text(
            '__version__ = "4.5.6"\n', encoding="utf-8"
        )
        version, source = _extract(tmp_path, pyproject_data)
    assert version == "4.5.6"
    assert source == (
        "Source: pkg/__about__.py | Kind: package-file | Location: __version__ | "
        "Asserter: originator | Method: parsed | Technique: module-attribute | "
        "Basis: declared"
    )


# ---------------------------------------------------------------------------
# Dynamic-version files: read inside the project only
# ---------------------------------------------------------------------------

_HATCH = "[tool.hatch.version]\npath = '{path}'\n"
_OUTSIDE = "outside the project directory"
_SYMLINK = pytest.mark.skipif(not CAN_SYMLINK, reason="cannot create a symlink")


def _link(proj: Path, name: str, out: Path) -> str:
    (proj / name).parent.mkdir(parents=True, exist_ok=True)
    (proj / name).symlink_to(out)
    return name


# Each case: pyproject.toml text ({out} is a version file outside the
# project; the backend reads the project file "v"), what the warning
# names, why the file was not read, files to set up.
_CASES: dict[str, tuple[str, str, str, Any]] = {
    "hatch-dotdot": (_HATCH, "tool.hatch.version.path", _OUTSIDE, "../out/v.py"),
    "hatch-absolute": (_HATCH, "tool.hatch.version.path", _OUTSIDE, None),
    "hatch-symlink": (_HATCH, "tool.hatch.version.path", _OUTSIDE, "link"),
    "hatch-directory": (_HATCH, "tool.hatch.version.path", "not a regular", "dir"),
    "attr-symlink": (
        "[tool.setuptools.dynamic]\nversion = {{attr = 'v.__version__'}}\n",
        "pyproject.toml tool.setuptools.dynamic.version",
        _OUTSIDE,
        "link",
    ),
    "flit-symlink": (
        "[build-system]\nbuild-backend = 'flit_core.buildapi'\n",
        "tool.flit.module",
        _OUTSIDE,
        "link",
    ),
    "pdm-absolute": (
        "[build-system]\nbuild-backend = 'pdm.backend'\n"
        "[tool.pdm.version]\nsource = 'file'\npath = '{path}'\n",
        "tool.pdm.version.path",
        _OUTSIDE,
        None,
    ),
}


@pytest.mark.parametrize(
    "case",
    [pytest.param(k, marks=_SYMLINK) if "symlink" in k else k for k in _CASES],
)
def test_dynamic_version_file_outside_project_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    """A dynamic-version file outside the project (``..``, absolute, a
    symlink out) or not a regular file is not read: one ``WARNING:``, no
    version, no exception (an absolute ``path`` raised ``ValueError``),
    naming the file by a relative path unless written absolute (flit's
    module was named absolute)."""
    toml, what, reason, path = _CASES[case]
    proj, out = tmp_path / "proj", tmp_path / "out" / "v.py"
    out.parent.mkdir()
    proj.mkdir()
    out.write_text('"""Outside."""\n__version__ = "6.6.6"\n', encoding="utf-8")
    if path == "link":
        path = _link(proj, "v/__init__.py" if "attr" in case else "v.py", out)
    elif path == "dir":
        (proj / "v.py").mkdir()
        path = "v.py"
    head = "[project]\nname = 'v'\ndynamic = ['version', 'description']\n"
    (proj / "pyproject.toml").write_text(
        head + toml.format(path=path or out), encoding="utf-8"
    )
    data = read_pyproject_toml(proj)
    assert data is not None and isinstance(data["project"], dict)
    with caplog.at_level(logging.WARNING):
        _, dynamic, version_source, _ = prepare_dynamic_version(
            data, data["project"], proj / "pyproject.toml"
        )
    assert "version" in dynamic
    assert version_source is None
    [message] = [r.getMessage() for r in caplog.records]
    assert f": could not read for {what}; {reason}" in message
    assert (str(tmp_path) in message) is case.endswith("-absolute")


@pytest.mark.parametrize(
    ("path", "source"),
    [("./src/v.py", "src/v.py"), (None, "v.py")],
    ids=["relative", "absolute-inside"],
)
def test_dynamic_version_hatch_path_inside_project(
    tmp_path: Path, path: str | None, source: str
) -> None:
    """A ``[tool.hatch.version] path`` inside the project is read; its
    ``Source:`` is project-relative, an absolute one's its base name."""
    file = tmp_path / (path or "v.py")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text('__version__ = "1.2.3"\n', encoding="utf-8")
    data = {"tool": {"hatch": {"version": {"path": path or str(file)}}}}
    assert _extract(tmp_path, data) == (
        "1.2.3",
        f"Source: {source} | Kind: package-file | Location: __version__ | "
        "Asserter: originator | Method: parsed | Technique: module-attribute | "
        "Basis: declared",
    )


# ---------------------------------------------------------------------------
# prepare_dynamic_version -- flit falsy/unexpected fields, PDM fallthrough
# ---------------------------------------------------------------------------


def test_prepare_dynamic_version_pdm_unresolved_falls_back_to_generic(
    tmp_path: Path,
) -> None:
    """PDM's own resolver coming up empty (e.g. ``source = "call"``) falls
    through to the generic ``__about__.py``/``__version__.py`` heuristic
    (line 102's ``if version:`` false branch), which also finds nothing
    here."""
    project_data = {"name": "pkg", "dynamic": ["version"]}
    data = {"project": project_data}
    with (
        patch(
            "pitloom.extract.project.pyproject_dynamic.detect_build_backend",
            return_value="pdm",
        ),
        patch(
            "pitloom.extract.project.pyproject_dynamic.resolve_pdm_dynamic_version",
            return_value=(None, None),
        ),
    ):
        _data, dynamic_fields, version_source, _description_source = (
            prepare_dynamic_version(data, project_data, tmp_path / "pyproject.toml")
        )

    assert version_source is None
    assert dynamic_fields == ["version"]


# ---------------------------------------------------------------------------
# _extract_setuptools_dynamic_version -- directive present but empty
# ---------------------------------------------------------------------------


def test_extract_setuptools_dynamic_version_directive_without_attr_or_file(
    tmp_path: Path,
) -> None:
    """``[tool.setuptools.dynamic] version = {}`` -- a dict directive with
    neither ``attr`` nor ``file`` -- resolves to nothing."""
    pyproject_data: dict[str, Any] = {
        "tool": {"setuptools": {"dynamic": {"version": {}}}}
    }
    version, source = _extract_setuptools_dynamic_version(tmp_path, pyproject_data)
    assert version is None
    assert source is None
