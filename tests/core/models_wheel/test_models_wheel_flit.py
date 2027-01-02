# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for Flit-core-backed wheel file discovery
(:mod:`pitloom.core._models_wheel_flit`).

See also: tests/core/models_wheel/test_models_wheel_dispatch.py for
the facade-level backend-dispatch/fallback-warning tests;
tests/core/models_wheel/test_models_wheel_poetry.py, which this file
mirrors in shape.
"""

import logging
from pathlib import Path

import pytest

from pitloom.core._models_wheel_flit import discover
from pitloom.extract.project._setup_cfg_directives import MAX_LISTED_FILE_BYTES

FIXTURES = Path(__file__).parent.parent.parent / "fixtures" / "projects"
SRC_LAYOUT_FIXTURE = (FIXTURES / "sampleproject-flit").resolve()


def test_discover_src_layout_regression() -> None:
    """flit-core's own ``src/<name>`` search path resolves the distribution
    path without the ``src/`` prefix: the ``physical_path``/
    ``distribution_path`` divergence setuptools' ``where=`` case also has."""
    result = discover(SRC_LAYOUT_FIXTURE)

    assert result is not None
    distribution_paths = {f.distribution_path for f in result}
    assert distribution_paths == {"sampleproject_flit/__init__.py"}
    assert not any(p.startswith("src/") for p in distribution_paths)


def test_discover_resolves_absolute_physical_paths() -> None:
    """``IncludedFile.path`` must be absolute, matching Hatchling's own
    ``IncludedFile.path`` contract."""
    result = discover(SRC_LAYOUT_FIXTURE)

    assert result is not None
    for included_file in result:
        assert Path(included_file.path).is_absolute()


def test_discover_includes_external_data_with_static_version(tmp_path: Path) -> None:
    """The common, happy-path case: ``[tool.flit.external-data]`` with a
    plain, non-dynamic version must still resolve the external-data
    files correctly -- proves the static-metadata fast path (reading
    ``loaded_cfg.metadata`` directly, no AST scan needed) produces the
    same ``<dist>.data/data/...`` result a real Flit build would,
    alongside the coverage for the dynamic/unresolvable case above."""
    pkg_dir = tmp_path / "mypkg"
    pkg_dir.mkdir()
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["flit_core>=3.9"]\n'
        'build-backend = "flit_core.buildapi"\n\n'
        '[project]\nname = "mypkg"\nversion = "1.0.0"\ndescription = "hi"\n\n'
        '[tool.flit.external-data]\ndirectory = "data"\n',
        encoding="utf-8",
    )
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (data_dir / "file.txt").write_text("hello", encoding="utf-8")

    result = discover(tmp_path)

    assert result is not None
    distribution_paths = {f.distribution_path for f in result}
    assert distribution_paths == {
        "mypkg/__init__.py",
        "mypkg-1.0.0.data/data/file.txt",
    }


def test_discover_accepts_pyproject_data_kwarg() -> None:
    """Matches :class:`~pitloom.core._models_wheel_types.BackendDiscoverer`'s
    shared call signature: flit-core's ``read_flit_config()`` reads
    ``pyproject.toml`` itself, so the argument is accepted and ignored."""
    result = discover(SRC_LAYOUT_FIXTURE, pyproject_data={"tool": {"flit": {}}})

    assert result is not None


def test_discover_external_data_never_executes_project_code(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``[tool.flit.external-data]`` with a ``dynamic = ["version"]`` whose
    ``__version__`` is a function call (not an AST-resolvable literal) never
    resolves by importing, i.e. executing, the target module. flit-core's
    ``make_metadata()``/``get_info_from_module()`` imports in this case;
    ``discover()`` stops at the AST-only scan and excludes the external-data
    files with a ``WARNING:``."""
    pkg_dir = tmp_path / "evilpkg"
    pkg_dir.mkdir()
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["flit_core>=3.9"]\n'
        'build-backend = "flit_core.buildapi"\n\n'
        '[project]\nname = "evilpkg"\n'
        'dynamic = ["version", "description"]\n\n'
        '[tool.flit.external-data]\ndirectory = "data"\n',
        encoding="utf-8",
    )
    marker = tmp_path / "imported.marker"
    (pkg_dir / "__init__.py").write_text(
        '"""docstring."""\n'
        "from pathlib import Path\n\n"
        "def _compute():\n"
        f'    Path(r"{marker}").write_text("imported")\n'
        '    return "9.9.9"\n\n'
        "__version__ = _compute()\n",
        encoding="utf-8",
    )
    (data_dir / "file.txt").write_text("hello", encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        result = discover(tmp_path)

    assert not marker.exists(), "discover() imported (executed) the project's module"
    assert result is not None
    assert {f.distribution_path for f in result} == {"evilpkg/__init__.py"}
    assert "no static version for [tool.flit.external-data]" in caplog.text


def test_discover_returns_none_and_warns_on_non_flit_project(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A project with no ``[project]`` table fails flit-core's own
    ``read_flit_config()`` -- ``discover()`` must catch that and return
    ``None`` with a warning, not propagate the exception, so the caller
    can fall back accordingly."""
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["flit_core>=3.9"]\n'
        'build-backend = "flit_core.buildapi"\n',
        encoding="utf-8",
    )

    with caplog.at_level(logging.WARNING):
        result = discover(tmp_path)

    assert result is None
    assert "Flit file discovery failed" in caplog.text


def test_discover_returns_none_when_module_not_found(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A ``[project] name`` with no matching module directory/file on
    disk fails ``Module.__init__`` -- caught the same way as any other
    resolution failure."""
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["flit_core>=3.9"]\n'
        'build-backend = "flit_core.buildapi"\n\n'
        '[project]\nname = "nonexistent_pkg"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    with caplog.at_level(logging.WARNING):
        result = discover(tmp_path)

    assert result is None
    assert "Flit file discovery failed" in caplog.text


@pytest.mark.parametrize("over", [0, 1], ids=["at-the-cap", "over"])
def test_a_module_over_its_cap_gives_no_version_for_the_external_data(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, over: int
) -> None:
    (tmp_path / "pkg").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "file.txt").write_bytes(b"hello")
    text = b"__version__ = '1.5'\n#"
    text += b"x" * (MAX_LISTED_FILE_BYTES - len(text) + over)
    (tmp_path / "pkg" / "__init__.py").write_bytes(text)
    (tmp_path / "pyproject.toml").write_bytes(
        b"[build-system]\nrequires = ['flit_core']\n"
        b"build-backend = 'flit_core.buildapi'\n"
        b"[project]\nname = 'pkg'\ndynamic = ['version']\ndescription = 'd'\n"
        b"[tool.flit.external-data]\ndirectory = 'data'\n"
    )
    files = discover(tmp_path)
    assert files is not None
    paths = [file.distribution_path for file in files]
    assert paths == ["pkg/__init__.py"] + ["pkg-1.5.data/data/file.txt"] * (not over)
    codes = [getattr(record, "pitloom_code", "") for record in caplog.records]
    assert codes == ["over-cap", "file-discovery-needs-build"][: 2 * over]
