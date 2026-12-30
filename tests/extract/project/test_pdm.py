# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for PDM-backend-backed dynamic-version resolution
(:mod:`pitloom.extract.project.pdm`).

See also: tests/extract/project/test_pyproject.py for the ``read_pyproject()``
integration path this feeds into; tests/core/models_wheel/
test_models_wheel_pdm.py for the sibling wheel-discovery module.
"""

import logging
import subprocess
import sys
from contextlib import nullcontext
from importlib.metadata import version as dist_version
from pathlib import Path

import pytest

from pitloom.core.clone_mark import reading_remote_clone
from pitloom.extract.project import resolve_project_with_lockfile
from pitloom.extract.project.pdm import (
    _PDM_DEFAULT_PATTERN,
    resolve_pdm_dynamic_version,
)
from pitloom.extract.project.pyproject import read_pyproject
from tests._git_http_server import git

FIXTURES = Path(__file__).parent.parent.parent / "fixtures" / "projects"
PDM_FIXTURE = FIXTURES / "sampleproject-pdm"
_TOOL = f"Tool: pdm-backend {dist_version('pdm-backend')}"
_FILE_ENTRY = (
    "Source: src/sampleproject_pdm/__init__.py | Kind: package-file | "
    "Location: __version__ | Asserter: originator | Method: parsed | "
    f"Technique: module-attribute | {_TOOL} | Basis: declared"
)
_SCM_ENTRY = (
    "Source: scm | Kind: repository | Asserter: sbom-tool | Method: synthesized | "
    f"Technique: vcs-tag | {_TOOL} | Basis: inferred"
)


def test_resolve_pdm_dynamic_version_from_file() -> None:
    data = {
        "tool": {
            "pdm": {
                "version": {
                    "source": "file",
                    "path": "src/sampleproject_pdm/__init__.py",
                }
            }
        }
    }
    version, source = resolve_pdm_dynamic_version(PDM_FIXTURE, data, ["version"])

    assert version == "0.1.0"
    assert source == _FILE_ENTRY


def test_resolve_pdm_dynamic_version_source_inferred_from_path() -> None:
    """No explicit ``source`` key: inferred as ``"file"`` when ``path``
    names a file that exists on disk (pdm-backend's own documented
    default when ``source`` is omitted)."""
    data = {"tool": {"pdm": {"version": {"path": "src/sampleproject_pdm/__init__.py"}}}}
    version, source = resolve_pdm_dynamic_version(PDM_FIXTURE, data, ["version"])

    assert version == "0.1.0"
    assert source == _FILE_ENTRY


def test_resolve_pdm_dynamic_version_source_unresolvable_without_path() -> None:
    """No explicit ``source`` and no (or a nonexistent) ``path``: source
    can't be inferred, left unresolved rather than guessed."""
    data = {"tool": {"pdm": {"version": {"path": "does/not/exist.py"}}}}
    version, source = resolve_pdm_dynamic_version(PDM_FIXTURE, data, ["version"])

    assert version is None
    assert source is None


def test_resolve_pdm_dynamic_version_write_to_stripping_scoped_to_scm(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The ``write_to``/``write_template`` stripping for ``source = "scm"`` does
    not apply to ``source = "file"``: ``resolve_version_from_file()`` does not
    accept those keywords, so a misconfigured ``write_to`` surfaces as a
    normal resolution failure (a ``WARNING:``, not a crash), as a real PDM
    build rejects it, not silently stripped."""
    data = {
        "tool": {
            "pdm": {
                "version": {
                    "source": "file",
                    "path": "src/sampleproject_pdm/__init__.py",
                    "write_to": "should_not_be_used.py",
                }
            }
        }
    }

    with caplog.at_level(logging.WARNING):
        version, source = resolve_pdm_dynamic_version(PDM_FIXTURE, data, ["version"])

    assert version is None
    assert source is None
    assert "unexpected keyword argument 'write_to'" in caplog.text


def test_resolve_pdm_dynamic_version_not_requested() -> None:
    """``"version"`` absent from *dynamic_fields* short-circuits before
    any ``[tool.pdm.version]`` lookup."""
    version, source = resolve_pdm_dynamic_version(PDM_FIXTURE, {}, [])
    assert version is None
    assert source is None


def test_resolve_pdm_dynamic_version_no_config() -> None:
    version, source = resolve_pdm_dynamic_version(PDM_FIXTURE, {}, ["version"])
    assert version is None
    assert source is None


def test_resolve_pdm_dynamic_version_scm_with_write_to(tmp_path: Path) -> None:
    """``source = "scm"`` combined with ``write_to`` (a documented PDM idiom for
    embedding a ``_version.py``) still resolves the version: the plain
    ``Builder`` base class sets no ``target``, which
    ``resolve_version_from_scm()``'s write path reads. No file is written to
    disk: this is a metadata *read*."""
    project_dir = tmp_path / "proj"
    project_dir.mkdir()
    (project_dir / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["pdm-backend"]\n'
        'build-backend = "pdm.backend"\n\n'
        '[project]\nname = "pkg"\ndynamic = ["version"]\n',
        encoding="utf-8",
    )
    (project_dir / "pkg").mkdir()
    (project_dir / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    for cmd in (
        ["git", "init", "-q"],
        ["git", "config", "user.email", "test@example.com"],
        ["git", "config", "user.name", "test"],
        ["git", "add", "-A"],
        ["git", "commit", "-q", "-m", "init"],
        ["git", "tag", "v1.0.0"],
    ):
        subprocess.run(cmd, cwd=project_dir, check=True)

    data = {
        "tool": {
            "pdm": {
                "version": {"source": "scm", "write_to": "pkg/_version.py"},
            }
        }
    }
    version, source = resolve_pdm_dynamic_version(project_dir, data, ["version"])

    assert version == "1.0.0"
    assert source == _SCM_ENTRY
    assert not (project_dir / ".pdm-build").exists()
    assert not (project_dir / "pkg" / "_version.py").exists()


def test_resolve_pdm_dynamic_version_call_source_unresolved(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``source = "call"`` would execute project code merely to read a
    version -- deliberately left unresolved, with a ``WARNING:``, not
    silently skipped."""
    data = {
        "tool": {"pdm": {"version": {"source": "call", "getter": "pkg:get_version"}}}
    }

    with caplog.at_level(logging.WARNING):
        version, source = resolve_pdm_dynamic_version(PDM_FIXTURE, data, ["version"])

    assert version is None
    assert source is None
    assert "is not resolvable without running project code" in caplog.text


def test_read_pyproject_resolves_pdm_dynamic_version() -> None:
    """End-to-end: ``read_pyproject()`` on a real PDM fixture resolves
    the dynamic version via ``[tool.pdm.version]``."""
    metadata, _config = read_pyproject(PDM_FIXTURE / "pyproject.toml")

    assert metadata.version == "0.1.0"
    assert metadata.provenance["version"] == _FILE_ENTRY


def test_resolve_pdm_dynamic_version_quiet_unresolvable_source(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """When quiet=True, an unresolvable source does not emit a warning."""
    data = {
        "tool": {"pdm": {"version": {"source": "call", "getter": "pkg:get_version"}}}
    }
    with caplog.at_level(logging.WARNING):
        version, source = resolve_pdm_dynamic_version(
            PDM_FIXTURE, data, ["version"], quiet=True
        )
    assert version is None
    assert source is None
    assert "not resolvable" not in caplog.text


def test_resolve_pdm_dynamic_version_quiet_resolution_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """When quiet=True, resolution exceptions do not emit a warning."""
    data = {
        "tool": {
            "pdm": {
                "version": {
                    "source": "file",
                    "path": "src/sampleproject_pdm/__init__.py",
                    "write_to": "should_not_be_used.py",
                }
            }
        }
    }
    with caplog.at_level(logging.WARNING):
        version, source = resolve_pdm_dynamic_version(
            PDM_FIXTURE, data, ["version"], quiet=True
        )
    assert version is None
    assert source is None
    assert "failed for" not in caplog.text


def test_resolve_pdm_dynamic_version_file_source_without_path(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``source = "file"`` with no string ``path``: nothing to confine, left
    to pdm-backend, whose failure is warned."""
    data = {"tool": {"pdm": {"version": {"source": "file"}}}}
    with caplog.at_level(logging.WARNING):
        version, source = resolve_pdm_dynamic_version(PDM_FIXTURE, data, ["version"])
    assert (version, source) == (None, None)
    assert "PDM dynamic version not resolved" in caplog.text


@pytest.mark.parametrize(
    ("table", "said"),
    [
        ({"path": "not_there.py"}, []),
        (
            {"source": "call", "getter": "a:b", "version_format": "a:b"},
            [
                "PDM version source call is not resolvable without running project "
                "code; version not recorded"
            ],
        ),
    ],
    ids=["path-missing", "call"],
)
def test_a_source_is_named_as_declared(
    caplog: pytest.LogCaptureFixture, table: dict[str, str], said: list[str]
) -> None:
    data = {"tool": {"pdm": {"version": table}}}
    answer = resolve_pdm_dynamic_version(PDM_FIXTURE, data, ["version"])
    assert answer == (None, None)
    assert [r.getMessage().partition(": ")[2] for r in caplog.records] == said


@pytest.mark.parametrize("clone", [False, True], ids=["local", "clone"])
@pytest.mark.parametrize("stated", [False, True], ids=["scm", "stated"])
@pytest.mark.parametrize("allow", [None, False], ids=["no-option", "not-allowed"])
# pylint: disable-next=too-many-arguments,too-many-positional-arguments,too-many-locals
def test_a_version_format_is_not_run_unless_allowed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    clone: bool,
    stated: bool,
    allow: bool | None,
) -> None:
    """The function of the project that writes an SCM version: the version of
    the environment variable, which it does not write, is still read."""
    root = tmp_path / "proj"
    root.mkdir()
    marker = tmp_path / "RAN"
    (root / "fmt_mod.py").write_text(
        f"open({str(marker)!r}, 'w').close()\ndef fmt(version):\n    return '9'\n",
        encoding="utf-8",
    )
    (root / "pyproject.toml").write_text(
        '[project]\nname = "pkg"\ndynamic = ["version"]\n', encoding="utf-8"
    )
    if stated:
        monkeypatch.setenv("PDM_BUILD_SCM_VERSION", "3.1")
    else:
        monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    table = {"source": "scm", "version_format": "fmt_mod:fmt", "fallback_version": "2"}
    data = {"tool": {"pdm": {"version": table}}}
    with reading_remote_clone(str(root)) if clone else nullcontext():
        version, _source = resolve_pdm_dynamic_version(
            root, data, ["version"], allow_build=allow
        )
    assert version == ("3.1" if stated else None)
    assert not marker.exists()
    said = [r.getMessage().partition(": ")[2] for r in caplog.records]
    named = "PDM version source scm with version_format is not "
    no_option = "resolvable without running project code; version not recorded"
    option = (
        "resolved without BuildOptions.allow, as it runs code of the project; "
        "version not recorded"
    )
    told = option if allow is False and not clone else no_option
    assert said == ([] if stated else [named + told])


@pytest.mark.parametrize("clone", [False, True], ids=["local", "clone"])
@pytest.mark.parametrize("exits", [False, True], ids=["returns", "exits"])
def test_a_version_format_is_run_when_allowed_but_a_clones(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    clone: bool,
    exits: bool,
) -> None:
    """One that ends the program fails the version, not the run."""
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    monkeypatch.delitem(sys.modules, "fmt_run", raising=False)
    (tmp_path / "fmt_run.py").write_text(
        "def fmt(version):\n    "
        + ("raise SystemExit(3)" if exits else "return f'{version.version}+a'"),
        encoding="utf-8",
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "pkg"\ndynamic = ["version"]\n', encoding="utf-8"
    )
    table = {"source": "scm", "version_format": "fmt_run:fmt"}
    data = {"tool": {"pdm": {"version": table}}}
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "x")
    git(tmp_path, "tag", "v3.1")
    with reading_remote_clone(str(tmp_path)) if clone else nullcontext():
        version, _source = resolve_pdm_dynamic_version(
            tmp_path, data, ["version"], allow_build=True
        )
    sys.modules.pop("fmt_run", None)
    assert version == (None if clone or exits else "3.1+a")
    said = [r.getMessage() for r in caplog.records]
    assert len(said) == (clone or exits)
    if clone:
        assert "is not resolvable without running project code" in said[0]
    elif exits:
        assert "PDM dynamic version not resolved; sys.exit(3)" in said[0]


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
    ],
    ids=["file", "no-source-no-string", "scm"],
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
    (tmp_path / "v.py").write_text("V = '1.0'\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "pkg"\ndynamic = ["version"]\n', encoding="utf-8"
    )
    data = {"tool": {"pdm": {"version": table}}}
    with reading_remote_clone(str(tmp_path)) if clone else nullcontext():
        found = resolve_pdm_dynamic_version(tmp_path, data, ["version"])
    assert found == (None, None)
    assert [named in r.getMessage() for r in caplog.records] == [True]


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


_HOOK_SETS_VERSION = "import os\nos.environ['PDM_BUILD_SCM_VERSION'] = '7.7'\n"


@pytest.mark.parametrize("use_lockfile", [None, True, False])
@pytest.mark.parametrize("allow", [False, True], ids=["default", "allowed"])
@pytest.mark.parametrize("hook", [_HOOK_SETS_VERSION, "raise SystemExit(3)\n"])
def test_the_projects_hook_is_loaded_for_the_version_only_if_allowed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    hook: str,
    allow: bool,
    use_lockfile: bool | None,
) -> None:
    """As a real build does, on each route to the reader."""
    # Set first, so that what the hook sets is undone.
    monkeypatch.setenv("PDM_BUILD_SCM_VERSION", "3.1")
    (tmp_path / "pdm_build.py").write_text(hook, encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["pdm-backend"]\nbuild-backend = "pdm.backend"\n'
        '[project]\nname = "pkg"\ndynamic = ["version"]\n'
        '[tool.pdm.version]\nsource = "scm"\n',
        encoding="utf-8",
    )
    metadata, _config, _path = resolve_project_with_lockfile(
        tmp_path, use_lockfile, allow_build=allow
    )
    with_hook = "7.7" if hook is _HOOK_SETS_VERSION else None
    assert metadata.version == (with_hook if allow else "3.1")


def test_a_call_source_names_no_option(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No option resolves it."""
    data = {"tool": {"pdm": {"version": {"source": "call", "getter": "a:b"}}}}
    for allow in (False, True):
        assert resolve_pdm_dynamic_version(
            tmp_path, data, ["version"], allow_build=allow
        ) == (None, None)
    said = [r.getMessage() for r in caplog.records]
    assert len(said) == 2
    assert all("not resolvable without running project code" in s for s in said)
