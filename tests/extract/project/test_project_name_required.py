# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project with no name its build needs (a ``[project]`` table, a Poetry
project, a backend that reads no other) is ``project-name-missing`` on every
route that reads a project directory for its SBOM (CLI, library); an sdist
keeps its PKG-INFO name and the ``unknown`` placeholder. ``loom fragment
list`` says it as a ``WARNING`` and goes on; a read of ``[tool.pitloom]``
alone (``loom id generate``, ``embed-wheel``'s config and registry reads)
does not need the name and keeps the project's ``url-credentials`` policy.

See also: tests/extract/project/test_project.py.
"""

from __future__ import annotations

import io
import json
import shutil
import tarfile
import zipfile
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.embed import embed_wheel_sbom
from pitloom.extract.project import read_project
from pitloom.messages import code_of
from tests._loom_child import run_loom
from tests._wheel_fixtures import make_wheel, run_cli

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


def _backend(name: str, extra: str = "") -> str:
    return f'[build-system]\nrequires = ["x"]\nbuild-backend = "{name}"\n{extra}'


_POETRY_TABLE = '[tool.poetry]\nversion = "1.0"\n'
_NO_PACKAGE = "[tool.poetry]\npackage-mode = false\n"
_FLIT_TABLE = '[tool.flit.metadata]\nmodule = "x"\n'
_BACKEND_WHY = (
    "no project name, which the build backend %s needs: it has no [project] "
    "table and no [tool.poetry] settings"
)
_POETRY_WHY = "neither [tool.poetry] nor [project] has a project name"


_CASES: list[tuple[str, str | None]] = [
    *[
        (_backend(name), _BACKEND_WHY % name)
        for name in (
            "hatchling.build",
            "flit_core.buildapi",
            "flit.buildapi",
            "pdm.backend",
            "poetry.core.masonry.api",
            "poetry_dynamic_versioning.backend",
            "scikit_build_core.build",
            "uv_build",
        )
    ],
    (
        _backend("flit_core.buildapi", "[tool.flit.sdist]\n"),
        _BACKEND_WHY % "flit_core.buildapi",
    ),
    (
        _backend("hatchling.build", "[tool.poetry]\n"),
        _BACKEND_WHY % "hatchling.build",
    ),
    (_backend("hatchling.build", _POETRY_TABLE), _POETRY_WHY),
    (_POETRY_TABLE, _POETRY_WHY),
    ("[tool.poetry]\npackage-mode = true\n", _POETRY_WHY),
    # One that setuptools, or a backend with its own source, may name.
    (_backend("setuptools.build_meta"), None),
    (_backend("setuptools.build_meta", _POETRY_TABLE), None),
    ('[build-system]\nrequires = ["x"]\n' + _POETRY_TABLE, None),
    (_backend("scikit_build_core.setuptools.build_meta"), None),
    (_backend("mesonpy"), None),
    (_backend("mesonpy", _POETRY_TABLE), None),
    (_backend("flit_core.buildapi", _FLIT_TABLE), None),
    (_backend("hatchling.build", 'backend-path = ["."]\n'), None),
    ("build-system = 1\n", None),
    ("[tool]\npoetry = 1\n", None),
    ("[tool.ruff]\n", None),
    (_backend("poetry.core.masonry.api", _NO_PACKAGE), None),
    (_backend("hatchling.build", _NO_PACKAGE), None),
    (_NO_PACKAGE, None),
]


@pytest.mark.parametrize(
    ("text", "why"), _CASES, ids=[str(i) for i in range(len(_CASES))]
)
def test_a_project_is_refused_where_its_build_is(
    tmp_path: Path, text: str, why: str | None
) -> None:
    root = tmp_path / "p"
    root.mkdir()
    path = root / "pyproject.toml"
    path.write_text(text, encoding="utf-8")
    assert not read_project(root, require_name=False)[0].name
    if why is None:
        assert not read_project(root)[0].name
        return
    with pytest.raises(ValueError) as exc:
        read_project(root)
    assert code_of(exc.value) == "project-name-missing"
    assert str(exc.value) == f"FILE={path}: {why}"


def test_a_refused_poetry_project_is_said_once_with_its_lock(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / "p"
    root.mkdir()
    (root / "pyproject.toml").write_text(_POETRY_TABLE, encoding="utf-8")
    (root / "poetry.lock").write_text(
        '[[package]]\nname = "idna"\nversion = "3.7"\ngroups = ["main"]\n'
        '[metadata]\nlock-version = "2.1"\n',
        encoding="utf-8",
    )
    argv = ["project", root, "-o", tmp_path / "o.json", "--use-lockfile"]
    run = run_cli(monkeypatch, capsys, *argv)
    assert (run.status, run.codes) == (1, ["project-name-missing"])
    assert not (tmp_path / "o.json").exists()


def test_a_batch_embed_says_once_that_a_nameless_project_is_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "p"
    root.mkdir()
    (root / "pyproject.toml").write_text(_POETRY_TABLE, encoding="utf-8")
    wheels = [make_wheel(tmp_path / name) for name in ("a", "b")]
    argv = ["embed-wheel", *wheels, "--project-dir", root]
    run = run_cli(monkeypatch, capsys, *argv)
    assert run.status == 0
    assert run.codes.count("project-unreadable") == 1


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


# A [project] table that names nothing: no name key, or an empty one.
_NAMELESS_TABLES = {
    "absent": '[project]\nversion = "1.0"\n',
    "empty": '[project]\nname = ""\nversion = "1.0"\n',
}
_REFUSING = '[tool.pitloom]\nid-registry = "cfg-reg.json"\nurl-credentials = "refuse"\n'
_CREDENTIAL_URL = "https://user:pw@example.org/m"
_HANDCRAFTED = (
    Path(__file__).parents[2] / "fixtures/sentimentdemo-handcrafted.spdx3.json"
)


def _config_project(root: Path, table: str, tool: str) -> Path:
    root.mkdir()
    (root / "pyproject.toml").write_text(table + "\n" + tool, encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "a.py").write_bytes(b"x = 1\n")
    return root


@pytest.mark.parametrize("table", _NAMELESS_TABLES.values(), ids=_NAMELESS_TABLES)
def test_fragment_list_warns_on_a_nameless_project_table(
    tmp_path: Path,
    table: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tool = '[tool.pitloom.fragment]\nfiles = ["frags/a.spdx3.json"]\n'
    root = _config_project(tmp_path / "p", table, tool)
    (root / "frags").mkdir()
    shutil.copyfile(_HANDCRAFTED, root / "frags" / "a.spdx3.json")
    run = run_cli(monkeypatch, capsys, "fragment", "list", "--project-dir", root)
    assert run.status == 0
    assert run.codes == ["project-name-missing"]
    assert [ln.split(":", 1)[0] for ln in run.err] == ["WARNING"]
    assert len(run.out) == 1 and run.out[0].endswith(" SAME_DOCUMENT=-")


@pytest.mark.parametrize("table", _NAMELESS_TABLES.values(), ids=_NAMELESS_TABLES)
def test_id_generate_keeps_the_config_of_a_nameless_project_table(
    tmp_path: Path,
    table: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = _config_project(tmp_path / "p", table, _REFUSING)
    entry = f"{_CREDENTIAL_URL}:ai_AIPackage"
    refused = run_cli(
        monkeypatch, capsys, "id", "generate", "--project-dir", root,
        "-o", tmp_path / "reg.json", "-e", entry,
    )  # fmt: skip
    assert refused.status == 1
    assert refused.codes == ["credentials-unsafe/registry"]
    assert not (tmp_path / "reg.json").exists()
    # Without -o, the registry goes where the config says.
    written = run_cli(monkeypatch, capsys, "id", "generate", "--project-dir", root)
    assert written.status == 0
    assert (root / "cfg-reg.json").is_file()


def _write_credential_registry(path: Path) -> None:
    ids = {_CREDENTIAL_URL: {"spdxId": "https://spdx.org/spdxdocs/x#AIPackage-1"}}
    registry = {
        "version": 4,
        "namespace": "https://spdx.org/spdxdocs/x",
        "project_root": ".",
        "elements": {"ai_AIPackage": ids},
        "id_counters": {"AIPackage": 1},
    }
    path.write_text(json.dumps(registry), encoding="utf-8")


@pytest.mark.parametrize("table", _NAMELESS_TABLES.values(), ids=_NAMELESS_TABLES)
@pytest.mark.parametrize("surface", ["cli", "library"])
def test_embed_keeps_the_config_of_a_nameless_project_table(
    tmp_path: Path,
    table: str,
    surface: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = _config_project(tmp_path / "p", table, _REFUSING)
    _write_credential_registry(root / "cfg-reg.json")
    wheel = make_wheel(tmp_path / "dist")
    before = wheel.read_bytes()
    if surface == "cli":
        run = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--project-dir", root)
        assert run.status == 1
        assert run.codes == ["credentials-unsafe/registry"]
    else:
        with pytest.raises(ValueError) as exc:
            embed_wheel_sbom(wheel, project_dir=root)
        assert code_of(exc.value) == "credentials-unsafe/registry"
    assert wheel.read_bytes() == before


def test_library_embed_of_a_nameless_project_table_still_embeds(
    tmp_path: Path,
) -> None:
    tool = '[tool.pitloom]\nsbom-basename = "cfg-name"\n'
    root = _config_project(tmp_path / "p", _NAMELESS_TABLES["absent"], tool)
    wheel = make_wheel(tmp_path / "dist")
    embed_wheel_sbom(wheel, project_dir=root)
    with zipfile.ZipFile(wheel) as zf:
        assert "demo-1.0.dist-info/sboms/cfg-name.spdx3.json" in zf.namelist()
