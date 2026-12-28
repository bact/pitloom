# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A packaged file that is a link out of the project is not read as a model
or as a file beside one, whichever build backend lists it.

See also: tests/extract/model_directory/test_model_link_confinement.py.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from pitloom import __main__, generate_project_sbom
from pitloom.core._models_wheel_setuptools import discover
from pitloom.logging_config import CODE_ATTR
from tests._symlink import CAN_SYMLINK
from tests._wheel_models import safetensors_bytes

pytestmark = [
    pytest.mark.platform,
    pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege"),
]

_BACKENDS = {
    "setuptools": """
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"
[tool.setuptools.package-data]
"*" = ["*"]
""",
    "hatchling": """
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
""",
    "flit": """
[build-system]
requires = ["flit_core"]
build-backend = "flit_core.buildapi"
""",
    "pdm": """
[build-system]
requires = ["pdm-backend"]
build-backend = "pdm.backend"
""",
}


@pytest.mark.parametrize("linked", ["config.json", "b.safetensors"])
@pytest.mark.parametrize("backend", _BACKENDS)
def test_a_packaged_link_out_is_not_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backend: str,
    linked: str,
) -> None:
    package = tmp_path / "project" / "src" / "demo"
    package.mkdir(parents=True)
    (package / "__init__.py").write_bytes(b'"""Demo."""\n')
    (package / "a.safetensors").write_bytes(safetensors_bytes())
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    if linked == "config.json":
        (outside / linked).write_bytes(b'{"model_type": "OUTSIDE"}')
    else:
        (outside / linked).write_bytes(
            safetensors_bytes(metadata={"license": "OUTSIDE"})
        )
    (package / linked).symlink_to(outside / linked)
    pyproject = tmp_path / "project" / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "demo"\nversion = "1"\ndescription = "x"\n'
        + _BACKENDS[backend],
        encoding="utf-8",
    )
    output = tmp_path / "o.json"
    monkeypatch.setattr(
        "sys.argv",
        ["loom", "project", str(pyproject.parent), "-o", str(output)],
    )
    assert __main__.main() == 0
    text = output.read_text(encoding="utf-8")
    assert "OUTSIDE" not in text
    names = {e.get("name") for e in json.loads(text)["@graph"]}
    assert "a" in names or "demo/a.safetensors" in names  # the model beside it is read
    err = capsys.readouterr().err
    assert err.count("[file-unreadable/outside-model]") == 1


@pytest.mark.parametrize("linked", ["b.safetensors", "config.json"])
def test_the_same_link_in_two_projects_is_said_for_each(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, linked: str
) -> None:
    """In one process, which is in neither: the line names it by its path in
    the project, which is one for both."""
    (tmp_path / "out").write_bytes(b"x")
    for number, name in enumerate(["one", "two"], start=1):
        file = tmp_path / name / "demo" / linked
        file.parent.mkdir(parents=True)
        (tmp_path / name / "demo" / "__init__.py").write_bytes(b"")
        (file.parent / "a.safetensors").write_bytes(safetensors_bytes())
        file.symlink_to(tmp_path / "out")
        (tmp_path / name / "pyproject.toml").write_text(
            '[project]\nname = "demo"\nversion = "1"\n' + _BACKENDS["hatchling"],
            encoding="utf-8",
        )
        generate_project_sbom(tmp_path / name, offline=True)
        said = [
            r
            for r in caplog.records
            if getattr(r, CODE_ATTR, "") == "file-unreadable/outside-model"
        ]
        assert len(said) == number


@pytest.mark.skipif(os.name == "nt", reason="Windows collapses link/.. by its text")
def test_a_parent_step_after_a_link_is_of_the_links_target(tmp_path: Path) -> None:
    """``hop/../pkg`` is beside the target of ``hop``, not beside ``hop``;
    a link after it stays a link."""
    project = tmp_path.resolve() / "project"
    (project / "a" / "sub").mkdir(parents=True)
    (project / "hop").symlink_to(project / "a" / "sub", target_is_directory=True)
    for folder, text in ((project / "a" / "pkg", "REAL"), (project / "pkg", "OTHER")):
        folder.mkdir()
        (folder / "__init__.py").write_text(f"X = {text!r}\n", encoding="utf-8")
    (project / "a" / "pkg" / "linked.py").symlink_to(project / "pkg" / "__init__.py")
    data: dict[str, object] = {
        "project": {"name": "demo", "version": "1"},
        "tool": {
            "setuptools": {
                "packages": ["pkg"],
                "package-dir": {"pkg": "hop/../pkg"},
            }
        },
    }
    lines = ["[project]", 'name = "demo"', 'version = "1"', "[tool.setuptools]"]
    lines += ['packages = ["pkg"]', 'package-dir = { pkg = "hop/../pkg" }']
    (project / "pyproject.toml").write_text("\n".join(lines), encoding="utf-8")
    found = discover(project, pyproject_data=data)
    assert found is not None
    assert {f.distribution_path: Path(f.path) for f in found} == {
        "pkg/__init__.py": project / "a" / "pkg" / "__init__.py",
        "pkg/linked.py": project / "a" / "pkg" / "linked.py",
    }
