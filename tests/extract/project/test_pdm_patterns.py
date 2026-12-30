# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A regular expression a project writes in ``[tool.pdm.version]`` is run
only where its code may run (:mod:`pitloom.extract.project.pdm`).

See also: tests/extract/project/test_pdm.py, the rest of that module.
"""

import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest
from pdm.backend.hooks.version.scm import DEFAULT_TAG_REGEX

from pitloom.core.clone_mark import reading_remote_clone
from pitloom.extract.project.pdm import (
    _PDM_DEFAULT_PATTERN,
    resolve_pdm_dynamic_version,
)
from pitloom.extract.project.pyproject import read_pyproject

pytestmark = pytest.mark.platform

_PDM_PROJECT = (
    '[build-system]\nrequires = ["pdm-backend"]\nbuild-backend = "pdm.backend"\n'
    '[project]\nname = "pkg"\ndynamic = ["version"]\n'
)
_SLOW = "(?P<version>(a+)+)$"
_SLOW_TEXT = "a" * 48 + "!"


@pytest.mark.parametrize(
    "table, named",
    [
        (
            {"source": "file", "path": "v.py", "pattern": "V = '(.+)'"},
            "file with a pattern of the project's own",
        ),
        (
            {"path": "v.py", "pattern": 1},
            "file with a pattern of the project's own",
        ),
        (
            {"source": "scm", "tag_regex": "v(?P<version>.+)"},
            "scm with a tag_regex of the project's own",
        ),
        (
            {"source": "scm", "tag_filter": "v*"},
            "scm with a tag_filter in a Mercurial repository",
        ),
    ],
    ids=["file", "no-source-no-string", "scm", "hg-filter"],
)
@pytest.mark.parametrize("clone", [False, True], ids=["directory", "clone"])
def test_a_pattern_of_the_project_is_not_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    table: dict[str, object],
    named: str,
    clone: bool,
) -> None:
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    (tmp_path / ".hg").mkdir()
    (tmp_path / "v.py").write_text("V = '1.0'\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "pkg"\ndynamic = ["version"]\n', encoding="utf-8"
    )
    data = {"tool": {"pdm": {"version": table}}}
    with reading_remote_clone(str(tmp_path)) if clone else nullcontext():
        found = resolve_pdm_dynamic_version(
            tmp_path, data, ["version"], allow_build=False
        )
    assert found == (None, None)
    (line,) = [r.getMessage().partition(": ")[2] for r in caplog.records]
    # The cause is the time, not code of the project; a clone is offered none.
    offer = "" if clone else " without BuildOptions.allow"
    assert line == (
        f"PDM version source {named} is not resolved{offer}, as it can take "
        "time without end; version not recorded"
    )


@pytest.mark.parametrize(
    "table, allow",
    [
        ({"pattern": _PDM_DEFAULT_PATTERN}, None),
        ({"pattern": "V = '(.+)'\\n__version__"}, True),
    ],
    ids=["pdm's-own-written-out", "allowed"],
)
def test_a_pattern_that_may_run_is_read(
    tmp_path: Path, table: dict[str, str], allow: bool | None
) -> None:
    (tmp_path / "v.py").write_text("V = '1.0'\n__version__ = '1.0'\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "pkg"\ndynamic = ["version"]\n', encoding="utf-8"
    )
    data = {"tool": {"pdm": {"version": {"source": "file", "path": "v.py", **table}}}}
    version, _source = resolve_pdm_dynamic_version(
        tmp_path, data, ["version"], allow_build=allow
    )
    assert version == "1.0"


def test_a_version_that_is_not_used_reads_no_pdm_setting(tmp_path: Path) -> None:
    """``embed-wheel`` takes the authors only: a setting that pdm-backend's
    reader cannot take is nothing to it."""
    path = tmp_path / "pyproject.toml"
    path.write_text(_PDM_PROJECT + '[tool.pdm]\nversion = "file"\n', encoding="utf-8")
    metadata, _config = read_pyproject(path, quiet=True, version_used=False)
    assert metadata.name == "pkg"


def test_a_slow_pattern_does_not_hang_the_run(tmp_path: Path) -> None:
    """The whole of ``loom project``, the file list too, which asks
    pdm-backend about the project again."""
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text(_SLOW_TEXT, encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["pdm-backend"]\n'
        'build-backend = "pdm.backend"\n'
        '[project]\nname = "pkg"\ndynamic = ["version"]\n'
        '[tool.pdm.version]\nsource = "file"\npath = "pkg/__init__.py"\n'
        f'pattern = "{_SLOW}"\n',
        encoding="utf-8",
    )
    # A file the guess of a dynamic version would read.
    (tmp_path / "__about__.py").write_text('__version__ = "9.9"\n', encoding="utf-8")
    out = tmp_path / "o.json"
    command = [sys.executable, "-m", "pitloom", "project", str(tmp_path)]
    done = subprocess.run(
        [*command, "--offline", "-o", str(out)],
        capture_output=True,
        check=False,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    assert b"with a pattern of the project's own" in done.stderr
    assert b'"9.9"' not in out.read_bytes()


@pytest.mark.parametrize(
    "table, env",
    [
        ({"tag_filter": "v*"}, None),
        ({"tag_regex": DEFAULT_TAG_REGEX.pattern}, None),
        ({"tag_regex": "(?P<version>.+)", "tag_filter": "v*"}, "3.1"),
    ],
    ids=["filter-outside-mercurial", "pdm's-own-tag-regex", "version-in-env"],
)
# pdm-backend says that it took fallback_version.
@pytest.mark.filterwarnings("ignore::pdm.backend.exceptions.PDMWarning")
def test_an_scm_setting_that_may_be_used_is_not_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    table: dict[str, str],
    env: str | None,
) -> None:
    """``fallback_version`` answers: the directory is no repository."""
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    if env:
        monkeypatch.setenv("PDM_BUILD_SCM_VERSION", env)
        (tmp_path / ".hg").mkdir()
    (tmp_path / "pyproject.toml").write_text(_PDM_PROJECT, encoding="utf-8")
    data = {
        "tool": {
            "pdm": {"version": {"source": "scm", "fallback_version": "2.0", **table}}
        }
    }
    version, _source = resolve_pdm_dynamic_version(tmp_path, data, ["version"])
    assert version == (env or "2.0")
