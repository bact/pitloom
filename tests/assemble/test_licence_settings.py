# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The two licence settings: ``license-variant`` (which variant is concluded
when nothing states one) and ``read-dependency-license-files`` (an installed
dependency's licence files beside a licence it states), for the project and
its dependency, on each surface and in their order of precedence.

See also: tests/assemble/test_licence_settings_line.py (the line on a text
that states no variant), tests/extract/test_license_conclude.py (the rule of a
variant),
tests/assemble/test_dependency_licences.py (a dependency by default) and
tests/assemble/test_run_record_settings.py (the run record).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_env_sbom, generate_project_sbom
from pitloom.assemble.spdx3 import deps_pypi
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import load_config_file
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.licence_settings import LicenceSettings
from pitloom.core.project import ProjectMetadata
from pitloom.embed import ConfigOverrides, embed_wheel_sbom
from pitloom.extract.env import Environment
from pitloom.messages import CodedValueError, code_of
from tests._assembling import build
from tests._claim_entries import file_entry
from tests._installed_dependency import DEP, INFO, install, package_id
from tests._license_graph import graph_of
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    Said,
    graph_of_sbom,
    said,
    write_wheel,
)
from tests.assemble._run_record_targets import embedded_sbom, output_settings
from tests.assemble.embed_surfaces_shared import run_cli
from tests.extract.conftest import make_hook

# An installed tree is files, and its reader is the operating system's.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_TEXTS = Path(__file__).resolve().parents[1] / "fixtures" / "license-texts"
_GPL2_TEXT = (_TEXTS / "pylint-4.1.1-LICENSE").read_bytes()
_GPL = "License-Expression: GPL-2.0\n"
_MIT = "License-Expression: MIT\n"

#: ``license-variant`` -> the licence concluded for ``GPL-2.0``, its rule.
_VARIANTS = {
    "only": ("GPL-2.0-only", "variant-default"),
    "or-later": ("GPL-2.0-or-later", "variant-default"),
    "none": ("GPL-2.0", "sole-statement"),
}


def _project(
    tmp: Path, keys: str = "", *, stated: str = 'license = "GPL-2.0"\n'
) -> Path:
    """A project that depends on ``loomdep``, with *keys* in its
    ``[tool.pitloom]``."""
    root = tmp / "p"
    (root / "demo").mkdir(parents=True)
    (root / "demo" / "__init__.py").write_bytes(b"")
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        f'[project]\nname = "demo"\nversion = "1.0"\n{stated}'
        f'dependencies = ["{DEP}==1.0"]\n[tool.pitloom]\noffline = true\n{keys}',
        encoding="utf-8",
    )
    return root


def _installed(
    tmp: Path, monkeypatch: pytest.MonkeyPatch, headers: str, **files: bytes
) -> None:
    tree = install(
        tmp / "site", headers, {f"licenses/{n}": d for n, d in files.items()}
    )
    monkeypatch.syspath_prepend(str(tree))


def _both(sbom: str) -> tuple[Said, Said]:
    """What *sbom* says of its project's licence, and of the dependency's."""
    graph = graph_of_sbom(sbom)
    return said(graph), said(graph, package_id(graph))


# -- The variant ------------------------------------------------------------


@pytest.mark.parametrize("variant", _VARIANTS)
def test_the_variant_concluded_for_a_project_and_its_dependency(
    variant: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The declared licence stays as stated."""
    _installed(tmp_path, monkeypatch, _GPL)
    sbom = generate_project_sbom(_project(tmp_path), license_variant=variant)
    concluded, rule = _VARIANTS[variant]
    expected = Said(["GPL-2.0"], [concluded], rule, [])
    assert _both(sbom) == (expected, expected)
    assert output_settings(sbom)["license_variant"] == variant


#: What both settings give a dependency that states ``GPL-2.0`` and holds its
#: text: the bare id by ``license-variant = "none"``, the rule by the file.
_BOTH_SETTINGS = LicenceSettings("none", read_dependency_files=True)
_BOTH_REACHED = Said(["GPL-2.0"], ["GPL-2.0"], "statements-agree", [])


def test_the_settings_reach_an_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _installed(tmp_path, monkeypatch, _GPL, LICENSE=_GPL2_TEXT)
    tree = [{"package": {"key": DEP, "package_name": DEP, "installed_version": "1.0"}}]
    monkeypatch.setattr(
        "pitloom.assemble._generators_env.read_environment",
        lambda: Environment(
            ProjectMetadata(name="env", version="0"), tree, sys.executable
        ),
    )
    graph = graph_of_sbom(
        generate_env_sbom(
            offline=True, license_variant="none", read_dependency_license_files=True
        )
    )
    assert said(graph, package_id(graph)) == _BOTH_REACHED


def test_the_settings_reach_a_locked_transitive_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _installed(tmp_path, monkeypatch, _GPL, LICENSE=_GPL2_TEXT)
    project = ProjectMetadata(
        name="demo",
        version="1.0",
        dependencies=["other==1.0"],
        locked_dependencies=["other==1.0", f"{DEP}==1.0"],
        provenance={"locked_dependencies": file_entry("poetry.lock")},
    )
    doc = DocumentModel(project=project, creation_metadata=CreationMetadata())
    graph = graph_of(build(doc, offline=True, licence_settings=_BOTH_SETTINGS))
    assert said(graph, package_id(graph)) == _BOTH_REACHED


@pytest.mark.parametrize("variant", _VARIANTS)
def test_the_variant_reaches_a_dependency_read_from_pypi(
    variant: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Not installed, so its PyPI record states the licence."""
    release = {"info": {"license_expression": "GPL-2.0"}}
    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", lambda *_a: release)
    sbom = generate_project_sbom(
        _project(tmp_path), offline=False, license_variant=variant
    )
    concluded, rule = _VARIANTS[variant]
    assert _both(sbom)[1] == Said(["GPL-2.0"], [concluded], rule, [])


@pytest.mark.parametrize("variant", _VARIANTS)
def test_a_stated_variant_stands(
    variant: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _installed(tmp_path, monkeypatch, "License-Expression: GPL-3.0-or-later\n")
    project = _project(tmp_path, stated='license = "GPL-2.0-only"\n')
    sbom = generate_project_sbom(project, license_variant=variant)
    assert [one.concluded for one in _both(sbom)] == [
        ["GPL-2.0-only"],
        ["GPL-3.0-or-later"],
    ]


# -- A dependency's files ---------------------------------------------------

_AGREES = Said(["MIT"], ["MIT"], "statements-agree", [])
_DIFFERS = Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]])
_UNREAD = Said(["MIT"], ["MIT"], "sole-statement", [])


@pytest.mark.parametrize(
    "headers", [_MIT, "License: MIT\n"], ids=["expression", "text"]
)
@pytest.mark.parametrize(
    ("text", "read"),
    [(MIT_TEXT, _AGREES), (APACHE_TEXT, _DIFFERS)],
    ids=["agrees", "differs"],
)
def test_a_dependencys_file_beside_its_stated_licence(
    headers: str,
    text: bytes,
    read: Said,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _installed(tmp_path, monkeypatch, headers, LICENSE=text)
    project = _project(tmp_path)
    given = {
        on: _both(generate_project_sbom(project, read_dependency_license_files=on))[1]
        for on in (None, False, True)
    }
    assert given == {None: read, False: _UNREAD, True: read}


def test_a_stated_none_is_final_only_with_the_files_unread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _installed(tmp_path, monkeypatch, "License: NONE\n", LICENSE=MIT_TEXT)
    project = _project(tmp_path)
    off, on = (
        _both(generate_project_sbom(project, read_dependency_license_files=given))[1]
        for given in (False, None)
    )
    none = "expandedlicensing_NoneLicense"
    assert off == Said([none], [none], "sole-statement", [])
    assert (on.declared, on.concluded) == (["MIT", none], [])


def test_several_classifiers_that_each_name_a_licence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    osi = "Classifier: License :: OSI Approved :: "
    headers = f"{osi}MIT License\n{osi}ISC License (ISCL)\n"
    _installed(tmp_path, monkeypatch, headers, LICENSE=APACHE_TEXT)
    project = _project(tmp_path)
    off, on = (
        _both(generate_project_sbom(project, read_dependency_license_files=given))[1]
        for given in (False, True)
    )
    assert "Apache-2.0" not in off.declared
    assert set(on.declared) - set(off.declared) == {"Apache-2.0"}


def test_only_files_of_the_dist_info_are_read_and_nothing_is_fetched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ``LICENSE`` of the import package is listed in ``RECORD`` and is
    left alone; the setting asks PyPI for nothing it was not asked before."""
    _installed(tmp_path, monkeypatch, _MIT, LICENSE=MIT_TEXT)
    outside = tmp_path / "site" / DEP / "LICENSE"
    outside.parent.mkdir()
    outside.write_bytes(APACHE_TEXT)
    record = tmp_path / "site" / INFO / "RECORD"
    record.write_bytes(record.read_bytes() + f"{DEP}/LICENSE,,\n".encode())
    opened: list[Path] = []
    read_bytes = Path.read_bytes

    def spy(path: Path) -> bytes:
        opened.append(path)
        return read_bytes(path)

    asked: list[tuple[Any, ...]] = []

    def no_release(*args: Any, **_options: Any) -> None:
        asked.append(args)

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", no_release)
    monkeypatch.setattr(Path, "read_bytes", spy)
    project = _project(tmp_path)
    requests = []
    for given in (False, True):
        asked.clear()
        sbom = generate_project_sbom(
            project, offline=False, read_dependency_license_files=given
        )
        requests.append(list(asked))
    assert _both(sbom)[1] == _AGREES
    assert outside not in opened
    assert requests[0] == requests[1] != []


# -- Precedence, on each surface --------------------------------------------

_KEYS = 'license-variant = "or-later"\nread-dependency-license-files = true\n'
_CONTRARY = 'license-variant = "none"\nread-dependency-license-files = false\n'


def _seen(sbom: str) -> tuple[str, bool]:
    """The variant concluded, and whether the dependency's file was read;
    the run record says the same."""
    root, dependency = _both(sbom)
    variants = {concluded: name for name, (concluded, _) in _VARIANTS.items()}
    seen = (variants[root.concluded[0]], len(dependency.declared) == 2)
    written = output_settings(sbom)
    assert written["license_variant"] == seen[0]
    assert (written["dependency_license_file_read"] == "on") == seen[1]
    return seen


def _override(values: tuple[str, bool] | None) -> tuple[dict[str, Any], list[str]]:
    """The keywords of the library, and the flags, that give *values*."""
    if values is None:
        return {}, []
    variant, read = values
    sign = "" if read else "no-"
    return (
        {"license_variant": variant, "read_dependency_license_files": read},
        ["--license-variant", variant, f"--{sign}read-dependency-license-files"],
    )


_ORDER = {
    # id -> (the project's keys, the named config's, the override), the outcome
    "default": (("", None, None), ("only", True)),
    "project": ((_KEYS, None, None), ("or-later", True)),
    "named-config": ((_KEYS, _CONTRARY, None), ("none", False)),
    "override-project": ((_KEYS, None, ("only", False)), ("only", False)),
    "override-named": (("", _CONTRARY, ("or-later", True)), ("or-later", True)),
}


@pytest.mark.parametrize("surface", ["cli", "library", "embed-cli", "embed-library"])
@pytest.mark.parametrize("case", _ORDER)
def test_the_order_of_precedence(
    surface: str, case: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (keys, named, override), expected = _ORDER[case]
    _installed(tmp_path, monkeypatch, _MIT, LICENSE=APACHE_TEXT)
    project = _project(tmp_path, keys)
    config = tmp_path / "named.toml"
    if named is not None:
        config.write_text(f"[tool.pitloom]\noffline = true\n{named}", encoding="utf-8")
    source = None if named is None else load_config_file(config)
    given, flags = _override(override)
    if named is not None:
        flags += ["--config", str(config)]
    if surface == "library":
        sbom = generate_project_sbom(project, pitloom_config=source, **given)
    elif surface == "cli":
        out = tmp_path / "out.json"
        run_cli(["project", str(project), "-o", str(out), *flags], monkeypatch)
        sbom = out.read_text(encoding="utf-8")
    else:
        wheel = write_wheel(tmp_path, f"{_GPL}Requires-Dist: {DEP}==1.0\n")
        if surface == "embed-cli":
            argv = ["embed-wheel", str(wheel), "--project-dir", str(project), *flags]
            run_cli(argv, monkeypatch)
        else:
            embed_wheel_sbom(
                wheel,
                project_dir=project,
                pitloom_config=source,
                overrides=ConfigOverrides(**given),
            )
        sbom = embedded_sbom(wheel)
    assert _seen(sbom) == expected


@pytest.mark.parametrize(
    ("keys", "expected"),
    [("", ("only", True)), (_KEYS, ("or-later", True)), (_CONTRARY, ("none", False))],
)
def test_the_build_hook_reads_both_keys(
    keys: str,
    expected: tuple[str, bool],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _installed(tmp_path, monkeypatch, _MIT, LICENSE=APACHE_TEXT)
    hook = make_hook(str(_project(tmp_path, keys)), {})
    data: dict[str, Any] = {}
    hook.initialize("standard", data)
    sbom = Path(data["sbom_files"][0]).read_text(encoding="utf-8")
    hook.finalize("standard", data, "")
    assert _seen(sbom) == expected


# -- What is refused, and what has no effect --------------------------------


@pytest.mark.parametrize("command", ["project", "generate", "wheel", "env", "model"])
def test_an_unknown_variant_is_a_usage_error(
    command: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    target = [] if command == "env" else ["x"]
    argv = ["loom", command, *target, "--license-variant", "later"]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as stopped:
        __main__.main()
    assert stopped.value.code == 2
    assert "--license-variant" in capsys.readouterr().err


def test_an_unknown_variant_is_refused_by_the_library_and_the_config(
    tmp_path: Path,
) -> None:
    stands = _project(tmp_path / "a")
    with pytest.raises(CodedValueError, match="^license_variant: must be") as refused:
        generate_project_sbom(stands, license_variant="later")
    assert code_of(refused.value) == "option-invalid"
    bad = _project(tmp_path / "b", 'license-variant = "later"\n')
    with pytest.raises(CodedValueError, match="license-variant: must be") as refused:
        generate_project_sbom(bad)
    assert code_of(refused.value) == "config-invalid"
    with pytest.raises(CodedValueError, match="^license_variant: must be"):
        # a configuration built in code is never parsed
        assert PitloomConfig(license_variant="later").licence_settings


@pytest.mark.parametrize("command", ["model", "enrich"])
def test_the_flags_with_no_effect_on_a_model(
    command: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    model = tmp_path / "m.safetensors"
    model.write_bytes(b"\x02\0\0\0\0\0\0\0{}")
    out = tmp_path / "out.json"
    flags = ["--license-variant", "none", "--read-dependency-license-files"]
    run_cli([command, str(model), "-o", str(out), *flags], monkeypatch)
    said_lines = capsys.readouterr().err.splitlines()
    warned = [line for line in said_lines if "no effect" in line]
    assert all(line.startswith("WARNING: ") for line in warned)
    assert "it has no dependencies" in warned.pop()
    if command == "enrich":
        assert re.search(
            r"--license-variant has no effect .*concludes none", warned.pop()
        )
    assert not warned
