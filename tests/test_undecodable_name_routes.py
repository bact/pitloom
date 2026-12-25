# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file or folder whose name is not UTF-8 gives, on the ``project``,
``embed-wheel`` and ``model`` routes, the SBOM its ASCII-named twin gives:
the same elements and relationships, only the names spelt as text
(``\\udcff``). An sdist describes no model, so only its file list is compared;
a wheel cannot carry such a name.

See also: tests/test_lone_surrogate_name_surfaces.py (a source file named
so, on every surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import json
import os
import struct
import subprocess  # nosec B404
import sys
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from tests._model_fixtures import directory_fixture
from tests._spdx3_validate import assert_spdx3_valid

#: Windows names are UTF-16: no file name there reads as a lone surrogate.
_POSIX = sys.platform != "win32"
pytestmark = pytest.mark.platform
#: For a test that writes such a name to disk.
_ON_POSIX = pytest.mark.skipif(not _POSIX, reason="non-UTF-8 POSIX file name")

_SRC = str(Path(__file__).resolve().parents[1] / "src")
_HEADER = b'{"__metadata__":{"format":"pt"}}'
_SAFETENSORS = struct.pack("<Q", len(_HEADER)) + _HEADER
#: The byte in the name, and the ASCII letter of the twin.
_BAD, _PLAIN = b"\xff", b"Q"
_PYPROJECT = (
    b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
    b'[project]\nname = "demo"\nversion = "1.0"\n'
)
_METADATA = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"


def _files(mark: bytes) -> dict[bytes, bytes]:
    """A read model, two that cannot be read, one with no reader and a model
    directory, each named with *mark*."""
    model = b"demo/m" + mark
    return {
        b"demo/__init__.py": b"",
        model + b".safetensors": _SAFETENSORS,
        model + b".pt": b"PK\x03\x04junk",
        model + b".h5": b"\x89HDF\r\n\x1a\njunk",
        model + b".xml": b'<net name="x" version="11"><layers/></net>',
        model + b".bin": b"x" * 40,
        b"demo/d" + mark + b"/config.json": b'{"model_type": "bert"}',
        b"demo/d" + mark + b"/model.safetensors": _SAFETENSORS,
        # A variant of the one above, matched to it by its paths.
        b"demo/d" + mark + b"/model.onnx": b"\x08\x07",
    }


def _write(path: Path, data: bytes) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    except OSError:
        pytest.skip("the file system refuses a non-UTF-8 file name")


def _project(root: Path, mark: bytes) -> Path:
    for name, data in _files(mark).items():
        _write(root / os.fsdecode(name), data)
    (root / "pyproject.toml").write_bytes(_PYPROJECT)
    return root


def _loom(cwd: Path, *args: str) -> str:
    """``loom <args>`` in a child process; its stderr, bytes decoded."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [_SRC, env.get("PYTHONPATH")]))
    env["SOURCE_DATE_EPOCH"] = "1767225600"
    done = subprocess.run(  # nosec B603
        [sys.executable, "-m", "pitloom", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        check=False,
        timeout=300,
    )
    assert done.returncode == 0, done.stderr
    return done.stderr.decode("utf-8")


def _project_route(root: Path, mark: bytes) -> str:
    _project(root, mark)
    return _loom(root, "project", ".", "-o", "out.json", "--offline")


def _sdist_route(root: Path, mark: bytes) -> str:
    members = {b"PKG-INFO": _METADATA, b"pyproject.toml": _PYPROJECT, **_files(mark)}
    root.mkdir()
    with tarfile.open(
        root / "demo-1.0.tar.gz", "w:gz", encoding="utf-8", errors="surrogateescape"
    ) as tar:
        for name, data in members.items():
            member = name.decode("utf-8", "surrogateescape")
            info = tarfile.TarInfo(f"demo-1.0/{member}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return _loom(root, "project", "demo-1.0.tar.gz", "-o", "out.json", "--offline")


def _wheel(root: Path) -> Path:
    path = root / "demo-1.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as wheel:
        for name, data in (
            ("demo/__init__.py", b""),
            ("demo-1.0.dist-info/METADATA", _METADATA),
            ("demo-1.0.dist-info/WHEEL", b"Wheel-Version: 1.0\n"),
            ("demo-1.0.dist-info/RECORD", b""),
        ):
            wheel.writestr(zipfile.ZipInfo(name), data)
    return path


def _embed_wheel_route(root: Path, mark: bytes) -> str:
    _project(root, mark)
    wheel = _wheel(root)
    said = _loom(root, "embed-wheel", wheel.name, "--project-dir", ".", "--offline")
    with zipfile.ZipFile(wheel) as built:
        (sbom,) = [n for n in built.namelist() if n.endswith(".spdx3.json")]
        (root / "out.json").write_bytes(built.read(sbom))
    return said


def _model_route(name: str) -> Any:
    def run(root: Path, mark: bytes) -> str:
        _project(root, mark)
        target = os.fsdecode(b"demo/" + name.encode().replace(_PLAIN, mark))
        return _loom(root, "model", target, "-o", "out.json", "--offline")

    return run


_ROUTES = {
    "project": _project_route,
    "embed-wheel": _embed_wheel_route,
    "model-read": _model_route("mQ.safetensors"),
    "model-unread-pt": _model_route("mQ.pt"),
    "model-unread-hdf5": _model_route("mQ.h5"),
    "model-no-reader": _model_route("mQ.xml"),
}


def _shape(sbom: Path, mark: str) -> list[str]:
    """Each element and relationship of *sbom*, ids replaced by what they
    name and *mark* by the twin's letter."""
    graph = json.loads(sbom.read_bytes())["@graph"]
    named = {e.get("spdxId"): f"{e['type']} {e.get('name', '')}" for e in graph}
    shape = []
    for element in graph:
        if "relationshipType" in element:
            ends = sorted(named.get(to, to) for to in element["to"])
            start = named.get(element["from"], element["from"])
            shape.append(f"{element['relationshipType']} {start} -> {' | '.join(ends)}")
        else:
            shape.append(
                f"{element['type']} {element.get('name', '')} "
                f"{len(element.get('verifiedUsing', []))} "
                f"{'software_packageUrl' in element}"
            )
    for spelt in (f"m{mark}", f"d{mark}"):
        shape = [line.replace(spelt, f"{spelt[0]}Q") for line in shape]
    return sorted(shape)


@_ON_POSIX
@pytest.mark.parametrize("route", sorted(_ROUTES))
def test_the_sbom_is_that_of_the_ascii_named_twin(route: str, tmp_path: Path) -> None:
    run = _ROUTES[route]
    run(tmp_path / "plain", _PLAIN)
    said = run(tmp_path / "bad", _BAD)
    run(tmp_path / "again", _BAD)

    out = tmp_path / "bad" / "out.json"
    assert "\\udcff" in out.read_text(encoding="utf-8").replace("\\\\", "\\")
    assert "[text-malformed]" in said
    assert _shape(out, "\\udcff") == _shape(tmp_path / "plain" / "out.json", "Q")
    assert_spdx3_valid(out)
    if route != "embed-wheel":  # its wheel is rewritten
        assert out.read_bytes() == (tmp_path / "again" / "out.json").read_bytes()


def test_an_sdist_lists_the_files_of_its_ascii_named_twin(tmp_path: Path) -> None:
    """Its member names are read the same on every OS, none written to disk."""
    _sdist_route(tmp_path / "plain", _PLAIN)
    said = _sdist_route(tmp_path / "bad", _BAD)

    out = tmp_path / "bad" / "out.json"
    assert "[text-malformed]" in said
    assert _shape(out, "\\udcff") == _shape(tmp_path / "plain" / "out.json", "Q")
    assert_spdx3_valid(out)


def _graph(sbom: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(sbom.read_bytes())["@graph"]
    return graph


def _model_ids(sbom: Path) -> list[str]:
    return [e["spdxId"] for e in _graph(sbom) if e["type"] == "ai_AIPackage"]


@_ON_POSIX
def test_a_broken_model_directory_is_settled(tmp_path: Path) -> None:
    """A directory with a reader that cannot read it, and nothing beside it
    to fill its entry from: named as a read model is."""
    fixture = directory_fixture(AiModelFormat.COREML_PACKAGE)
    spec = next(fixture.rglob("*.mlmodel")).relative_to(fixture)
    for source in sorted(p for p in fixture.rglob("*") if p.is_file()):
        part = source.relative_to(fixture)
        data = b"\xff\xff\xff\xff junk" if part == spec else source.read_bytes()
        _write(tmp_path / os.fsdecode(b"m\xff.mlpackage") / part, data)
    (tmp_path / "pyproject.toml").write_bytes(
        _PYPROJECT + b'[tool.hatch.build.targets.wheel]\ninclude = ["*"]\n'
    )

    said = _loom(tmp_path, "project", ".", "-o", "out.json", "--offline")

    assert "FORMAT=coreml_package FILE='m\\udcff.mlpackage': lone surrogates" in said
    (model_id,) = _model_ids(tmp_path / "out.json")
    assert "#AIPackage-m%5Cudcff" in model_id


@_ON_POSIX
def test_a_model_directory_at_the_root_is_no_second_spelling(tmp_path: Path) -> None:
    """The model and its own directory's file element are named alike."""
    folder = tmp_path / os.fsdecode(b"sm\xff")
    _write(folder / "saved_model.pb", b"\x08\x01\x12\x00")
    _write(folder / "variables" / "variables.index", b"x")
    (tmp_path / "pyproject.toml").write_bytes(
        _PYPROJECT + b'[tool.hatch.build.targets.wheel]\ninclude = ["*"]\n'
    )

    said = _loom(tmp_path, "project", ".", "-o", "out.json", "--offline")

    names = [(e["type"], e.get("name")) for e in _graph(tmp_path / "out.json")]
    assert ("ai_AIPackage", "sm\\udcff") in names
    assert ("software_File", "sm\\udcff") in names
    assert "another element's name" not in said


@_ON_POSIX
def test_enrich_of_a_model_that_cannot_be_read(tmp_path: Path) -> None:
    """``enrich`` lists no file of the model, and settles its entry too."""
    _write(tmp_path / os.fsdecode(b"m\xff.pt"), b"PK\x03\x04junk")

    _loom(tmp_path, "enrich", os.fsdecode(b"m\xff.pt"), "-o", "out.json")

    assert "m%5Cudcff" in (tmp_path / "out.json").read_text(encoding="utf-8")
    assert_spdx3_valid(tmp_path / "out.json")


def test_a_wheel_member_named_outside_utf8_is_read(tmp_path: Path) -> None:
    """A ZIP member name with no UTF-8 flag is read as cp437, so a wheel
    gives no lone surrogate."""
    wheel = _wheel(tmp_path)
    with zipfile.ZipFile(wheel, "a") as built:
        built.writestr(zipfile.ZipInfo("demo/mQQ.safetensors"), _SAFETENSORS)
    wheel.write_bytes(wheel.read_bytes().replace(b"mQQ.", b"m\xff\xfe."))

    _loom(tmp_path, "wheel", wheel.name, "-o", "out.json", "--offline")

    assert_spdx3_valid(tmp_path / "out.json")


@_ON_POSIX
def test_merge_of_fragments_named_outside_utf8(tmp_path: Path) -> None:
    """The merged document's id tells an undecodable fragment name from the
    file literally named as it is written."""
    _project(tmp_path / "p", _PLAIN)
    _loom(tmp_path / "p", "model", "demo/mQ.safetensors", "-o", "f.json")
    fragment = (tmp_path / "p" / "f.json").read_bytes()
    ids = []
    for folder, name in (("raw", b"f\xff.json"), ("literal", rb"f\udcff.json")):
        (tmp_path / folder).mkdir()
        try:
            (tmp_path / folder / os.fsdecode(name)).write_bytes(fragment)
        except OSError:
            pytest.skip("the file system refuses a non-UTF-8 file name")
        _loom(tmp_path, "merge", folder, "-o", f"{folder}.json")
        graph = json.loads((tmp_path / f"{folder}.json").read_bytes())["@graph"]
        ids += [e["spdxId"] for e in graph if e["type"] == "SpdxDocument"]
        assert_spdx3_valid(tmp_path / f"{folder}.json")

    assert len(set(ids)) == 2
