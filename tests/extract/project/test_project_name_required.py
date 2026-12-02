# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``[project]`` table without ``name`` is ``project-name-missing`` on every
route that reads a project directory (CLI, library); an sdist keeps its
PKG-INFO name and the ``unknown`` placeholder.

See also: tests/extract/project/test_project.py.
"""

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.extract.project import read_project
from pitloom.messages import code_of
from tests._loom_child import run_loom

pytestmark = pytest.mark.platform  # FILE= paths in the lines

_NAMELESS = '[project]\nversion = "1.0"\ndependencies = ["requests"]\n'


def _nameless_dir(root: Path, *, setup_cfg: str | None = None) -> Path:
    root.mkdir()
    (root / "pyproject.toml").write_text(_NAMELESS, encoding="utf-8")
    if setup_cfg is not None:
        (root / "setup.cfg").write_text(setup_cfg, encoding="utf-8")
    return root


def test_read_project_refuses_a_project_table_without_name(tmp_path: Path) -> None:
    root = _nameless_dir(tmp_path / "p")
    with pytest.raises(ValueError, match="PEP 621") as exc:
        read_project(root)
    assert code_of(exc.value) == "project-name-missing"
    assert str(exc.value).startswith(f"FILE={root / 'pyproject.toml'}: ")


def test_library_refuses_a_project_table_without_name(tmp_path: Path) -> None:
    root = _nameless_dir(tmp_path / "p")
    with pytest.raises(ValueError) as exc:
        generate_project_sbom(root, output_path=tmp_path / "o.json")
    assert code_of(exc.value) == "project-name-missing"
    assert not (tmp_path / "o.json").exists()


def test_cli_refuses_a_project_table_without_name(tmp_path: Path) -> None:
    root = _nameless_dir(tmp_path / "p")
    done = run_loom(["project", str(root), "-o", str(tmp_path / "o.json")], tmp_path)
    err = done.stderr.decode("utf-8")
    assert done.returncode != 0
    assert "ERROR: " in err
    assert err.rstrip().endswith("[project-name-missing]")
    assert not (tmp_path / "o.json").exists()


def test_a_setup_cfg_still_names_a_nameless_project_table(tmp_path: Path) -> None:
    root = _nameless_dir(
        tmp_path / "p", setup_cfg="[metadata]\nname = cfg-pkg\nversion = 2\n"
    )
    metadata, _, _ = read_project(root)
    assert metadata.name == "cfg-pkg"


def test_a_build_system_only_pyproject_is_no_name_error(tmp_path: Path) -> None:
    root = tmp_path / "p"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["x"]\n', encoding="utf-8"
    )
    assert not read_project(root)[0].name


def test_a_poetry_name_names_a_nameless_project_table(tmp_path: Path) -> None:
    root = tmp_path / "p"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        _NAMELESS + '[tool.poetry]\nname = "poet"\n', encoding="utf-8"
    )
    assert read_project(root)[0].name == "poet"


def test_an_sdist_of_a_nameless_pyproject_still_reads(tmp_path: Path) -> None:
    sdist = tmp_path / "noname-1.0.tar.gz"
    body = _NAMELESS.encode("utf-8")
    with tarfile.open(sdist, "w:gz") as tar:
        info = tarfile.TarInfo("noname-1.0/pyproject.toml")
        info.size = len(body)
        tar.addfile(info, io.BytesIO(body))
    metadata, _, _ = read_project(sdist)
    assert metadata.version == "1.0"
    assert metadata.dependencies
