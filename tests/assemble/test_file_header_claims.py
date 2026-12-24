# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of a file's own element: what its header states and how its
content type was told, on each surface that scans a project's files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom._embed_build_sbom import EmbedFileCache
from pitloom._toml_io import load_toml_bytes
from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import _file_content_type
from pitloom.assemble.spdx3._file_content_type import file_content_type
from pitloom.assemble.spdx3._file_header_claims import file_header_entries
from pitloom.assemble.spdx3._provenance_encoders import (
    fields_statement,
)
from pitloom.assemble.spdx3._provenance_minimal import (
    filter_high_signal,
)
from pitloom.core import claim as cm
from pitloom.core.build_options import BuildOptions
from pitloom.core.config import ContentTypeOverride, PitloomConfig, parse_pitloom_config
from pitloom.core.config_cascade import load_config_file
from pitloom.core.internal_error import InternalError
from pitloom.core.project import ProjectFile
from pitloom.embed import embed_wheel_sbom
from tests._loom_child import run_loom
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_NFC = "caf\u00e9.py"
_NFD = "cafe\u0301.py"
_HEADER = (
    b"# SPDX-FileCopyrightText: 2026 A\n# SPDX-FileType: SOURCE\n"
    b"# SPDX-FileContributor: Al\n# SPDX-FileContributor: Bo\n"
)
_OVERRIDE = "application/x-demo"
_TOML_TABLE = "tool.pitloom.content-type.override"
_CFG_TABLE = "tool:pitloom:content-type:override"


def _stated(location: str, source: str = "a.py", **more: str) -> dict[str, str]:
    return {
        "source": source,
        "kind": "artifact-content",
        "location": location,
        "asserter": "originator",
        "basis": "declared",
        **more,
    }


_BARE = {
    "source": "a.py",
    "kind": "artifact-content",
    "asserter": "originator",
    "method": "parsed",
    "technique": "copyright-lines",
    "basis": "declared",
}
_BY_EXTENSION = {
    "source": "src/demo/__init__.py",
    "kind": "artifact-name",
    "asserter": "sbom-tool",
    "method": "synthesized",
    "technique": "file-extension",
    "basis": "inferred",
}


def _records(entries: dict[str, str]) -> dict[str, Any]:
    """The claim records of *entries*; each one is a claim."""
    statement = fields_statement("s", entries)
    assert "legacy" not in statement
    found: dict[str, Any] = statement.get("field", {})
    return found


@pytest.mark.parametrize(
    ("stated", "expected"),
    [
        (
            {"copyright_text": "2026 A", "copyright_source": "spdx_tag"},
            {"copyright_text": _stated("SPDX-FileCopyrightText")},
        ),
        (
            {
                "copyright_text": "Copyright 2026 A",
                "copyright_source": "bare_copyright_line",
            },
            {"copyright_text": _BARE},
        ),
        ({"file_type": "IMAGE"}, {"file_type": _stated("SPDX-FileType")}),
        (
            {"file_contributors": ["A", "B"]},
            {"file_contributor": _stated("SPDX-FileContributor")},
        ),
        ({}, {}),
    ],
    ids=["tag", "bare", "type", "contributors", "nothing"],
)
def test_each_header_field_is_one_claim_of_its_tag(
    stated: dict[str, Any], expected: dict[str, Any]
) -> None:
    entries = file_header_entries(ProjectFile("a.py", "a.py", **stated), "a.py")
    assert _records(entries) == expected
    # No header claim is one the short form leaves out.
    assert filter_high_signal(entries) == entries


@pytest.mark.parametrize("on_disk", [True, False])
def test_a_name_on_disk_is_nfc_and_an_archives_is_as_it_states_it(
    on_disk: bool,
) -> None:
    file = ProjectFile(
        _NFD,
        _NFD,
        on_disk=on_disk,
        file_type="SOURCE",
        content_type="text/x-python",
        content_type_method="extension_guess",
    )
    told = file_content_type(file, _NFD, None)
    assert told is not None
    named = {"source": _NFC, "listed": _NFD} if on_disk else {"source": _NFD}
    entries = {**file_header_entries(file, _NFD), "content_type": told[1]}
    assert _records(entries) == {
        "file_type": {**_stated("SPDX-FileType"), **named},
        "content_type": {**_BY_EXTENSION, **named},
    }


@pytest.mark.parametrize(
    ("version", "tool"), [("1.2.3", "magika 1.2.3"), (None, "magika")]
)
def test_a_type_magika_told_names_it_with_no_made_up_version(
    monkeypatch: pytest.MonkeyPatch, version: str | None, tool: str
) -> None:
    monkeypatch.setattr(_file_content_type, "installed_version", lambda _name: version)
    file = ProjectFile(
        "a.py", "a.py", content_type="text/x-python", content_type_method="magika"
    )
    told = file_content_type(file, "a.py", None)
    assert told is not None
    assert _records({"content_type": told[1]}) == {
        "content_type": {
            "source": "a.py",
            "kind": "artifact-content",
            "asserter": "sbom-tool",
            "method": "matched",
            "technique": "content-type",
            "tool": tool,
            "basis": "detected",
        }
    }


def _overriding(content_type: str) -> str:
    return (
        '[tool.pitloom.content-type]\nenabled = true\ndetector = "extension"\n'
        '[[tool.pitloom.content-type.override]]\npattern = "*.bin"\n'
        f'content-type = "{content_type}"\n'
    )


def _project(folder: Path, settings: str = "") -> Path:
    package = folder / "src" / "demo"
    package.mkdir(parents=True)
    (package / "__init__.py").write_bytes(_HEADER)
    (package / "a.bin").write_bytes(b"x")
    (folder / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1.0"\n'
        f'[tool.hatch.build.targets.wheel]\npackages = ["src/demo"]\n{settings}',
        encoding="utf-8",
    )
    return folder


def _told(sbom: str | bytes) -> dict[str, dict[str, Any]]:
    """The claims of each file of *sbom*, by the file's base name; none has
    an entry of the older form."""
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    names = {
        e["spdxId"]: e["name"].rsplit("/", 1)[-1]
        for e in graph
        if e["type"] == "software_File"
    }
    told: dict[str, dict[str, Any]] = {}
    for element in graph:
        if element["type"] == "Annotation" and element["subject"] in names:
            statement = json.loads(element["statement"])
            assert "legacy" not in statement
            told[names[element["subject"]]] = statement["field"]
        if element.get("spdxId") in names:
            assert "Metadata provenance: " not in element.get("comment", "")
    return told


def _by_config(source: str, location: str = _TOML_TABLE) -> dict[str, Any]:
    claim = {
        "source": source,
        "kind": "config",
        "location": location,
        "asserter": "sbom-author",
        "basis": "declared",
    }
    return {"content_type": claim}


@pytest.mark.parametrize(
    ("config", "source"),
    [
        (None, "pyproject.toml"),
        ("p/conf/loom.toml", "conf/loom.toml"),
        ("elsewhere/loom.toml", "loom.toml"),
    ],
    ids=["own", "inside", "outside"],
)
@pytest.mark.parametrize("absolute", [False, True])
def test_an_override_names_the_config_file_it_was_read_from(
    tmp_path: Path, config: str | None, source: str, absolute: bool
) -> None:
    """The command line: below the project by its path, else by name alone,
    however the project and the file are spelt."""
    settings = "" if config else _overriding(_OVERRIDE)
    project = _project(tmp_path / "p", settings)
    args = ["project", str(project) if absolute else "p", "-o", "o.json"]
    if config is not None:
        path = tmp_path / config
        path.parent.mkdir()
        path.write_text(_overriding(_OVERRIDE), encoding="utf-8")
        args += ["--config", str(path) if absolute else config]
    done = run_loom(args, tmp_path)
    assert done.returncode == 0, done.stderr
    out = tmp_path / "o.json"
    assert _told(out.read_bytes()) == {
        "a.bin": _by_config(source),
        "__init__.py": {
            "copyright_text": _stated("SPDX-FileCopyrightText", "src/demo/__init__.py"),
            "file_type": _stated("SPDX-FileType", "src/demo/__init__.py"),
            "file_contributor": _stated("SPDX-FileContributor", "src/demo/__init__.py"),
            "content_type": _BY_EXTENSION,
        },
    }
    assert_spdx3_valid(out)


@pytest.mark.parametrize(
    ("config", "source"),
    [("p/conf/loom.toml", "conf/loom.toml"), ("conf/loom.toml", "loom.toml")],
    ids=["inside", "outside"],
)
def test_a_config_read_from_another_directory_is_still_the_file_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: str, source: str
) -> None:
    """Its relative path is taken from the directory it was read in, not
    from the one the SBOM is made in (where ``conf/loom.toml`` exists too)."""
    project = _project(tmp_path / "p")
    for name in ("p/conf/loom.toml", "conf/loom.toml"):
        (tmp_path / name).parent.mkdir()
        (tmp_path / name).write_text(_overriding(_OVERRIDE), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    read = load_config_file(Path(config))
    monkeypatch.chdir(project)
    told = _told(generate_project_sbom(project, pitloom_config=read))
    assert told["a.bin"] == _by_config(source)


def test_an_override_in_setup_cfg_names_its_section(tmp_path: Path) -> None:
    package = tmp_path / "demo"
    package.mkdir()
    (package / "__init__.py").write_bytes(b"")
    (package / "a.bin").write_bytes(b"x")
    (tmp_path / "setup.py").write_bytes(b"from setuptools import setup\nsetup()\n")
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = demo\nversion = 1.0\n[options]\npackages = demo\n"
        "[options.package_data]\n* = *.bin\n"
        "[tool:pitloom:content-type]\nenabled = true\ndetector = extension\n"
        f"[tool:pitloom:content-type:override]\n*.bin = {_OVERRIDE}\n",
        encoding="utf-8",
    )
    told = _told(generate_project_sbom(tmp_path))
    assert told["a.bin"] == _by_config("setup.cfg", _CFG_TABLE)


_IN_CODE = PitloomConfig(
    content_type_enabled=True,
    content_type_overrides=(ContentTypeOverride("*.bin", _OVERRIDE),),
)
#: A table whose *source* only names it in messages: no file on disk.
_PARSED = parse_pitloom_config(
    load_toml_bytes(_overriding(_OVERRIDE).encode()), source="d.tar.gz:pyproject.toml"
)


@pytest.mark.parametrize("built", [_IN_CODE, _PARSED], ids=["built", "parsed"])
def test_an_override_from_no_file_names_the_calling_script(
    tmp_path: Path, built: PitloomConfig
) -> None:
    told = _told(generate_project_sbom(_project(tmp_path), pitloom_config=built))
    claim = told["a.bin"]["content_type"]
    assert claim.pop("source").endswith(Path(__file__).name)
    assert claim == {"kind": "caller", "asserter": "sbom-author", "basis": "declared"}


@pytest.mark.parametrize("cwd", [".", "p/src"])
def test_the_hook_and_an_embed_name_the_projects_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cwd: str
) -> None:
    """Run from another directory than the project's: the hook calls its
    file ``pyproject.toml`` in messages, which is no path from there."""
    project = _project(tmp_path / "p", _overriding(_OVERRIDE))
    monkeypatch.chdir(tmp_path / cwd)
    hook = make_hook(str(project), {})
    build_data: dict[str, Any] = {}
    hook.initialize("standard", build_data)
    staged = staged_sbom(build_data)
    assert staged is not None
    assert _told(staged.read_bytes())["a.bin"] == _by_config("pyproject.toml")
    hook.finalize("standard", build_data, "")

    wheel = write_model_wheel(
        tmp_path / "dist",
        {"demo/__init__.py": _HEADER, "demo/a.bin": b"x"},
        tags=("py3-none-any",),
    )
    _, _, sbom, _, _ = embed_wheel_sbom(wheel, project_dir=project)
    assert _told(sbom)["a.bin"] == _by_config("pyproject.toml")


def test_a_shared_embed_scan_is_not_reused_for_another_config_file(
    tmp_path: Path,
) -> None:
    """Two files with one override each, equal but for where they are."""
    project = _project(tmp_path / "p")
    configs = []
    for name in ("one.toml", "two.toml"):
        path = tmp_path / name
        path.write_text(_overriding(_OVERRIDE), encoding="utf-8")
        configs.append(load_config_file(path))
    assert configs[0].content_type == configs[1].content_type
    with EmbedFileCache() as cache:
        first = cache.resolve(project, configs[0], BuildOptions())
        assert cache.resolve(project, configs[0], BuildOptions()) is first
        with pytest.raises(InternalError):
            cache.resolve(project, configs[1], BuildOptions())
    sources = {f.content_type_source for f in first} - {None}
    assert sources == {
        cm.SourceRef(label="one.toml", kind=cm.KIND_CONFIG, location=_TOML_TABLE)
    }
