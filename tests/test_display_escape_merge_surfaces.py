# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A bidi control a model's file name, a merged licence text or a
fragment's own text holds is escaped in the SBOM and said once, on every
route: ``loom model``, a project directory (``loom project``, the library
API, the Hatchling build hook's real ``initialize()``) with a fragment
written by ``loom model`` or by ``loom.run``, and ``loom merge``.

- A control in the model's file name is in every provenance statement and
  comment of the model: its ``text-unsafe`` line names them.
- A licence text escaped in place still unifies with the fragment's.
- A fragment naming the model with the control raw is no rename, and puts
  no raw control back; text only the fragment holds is escaped, with one
  ``Merge:`` line.

See also: tests/test_statement_escape_surfaces.py (a control in a metadata
key), tests/assemble/test_fragments_display_text.py (the merge rules).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import struct
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__, loom
from pitloom.assemble import generate_project_sbom
from tests._author_routes import CREATED, hook_sbom, isolate
from tests.warning_helpers import logged_warnings

pytestmark = pytest.mark.platform

_RLO = "\u202e"
_SHOWN = "\\u202e"
_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
"""
_FRAGMENT = '\n[tool.pitloom.fragment]\nfiles = ["frag.json"]\n'
_MODEL = "src/demo/models/a/m.safetensors"


def _safetensors(path: Path, metadata: dict[str, str]) -> None:
    header = {
        "__metadata__": metadata,
        "t": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]},
    }
    blob = json.dumps(header).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<Q", len(blob)) + blob + bytes(4))


def _project(
    base: Path, metadata: dict[str, str], model: str = _MODEL, toml: str = _FRAGMENT
) -> Path:
    project = base / "proj"
    (project / "src" / "demo").mkdir(parents=True)
    (project / "pyproject.toml").write_text(_PYPROJECT + toml, encoding="utf-8")
    (project / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")
    _safetensors(project / model, metadata)
    return project


def _cli(argv: list[str], monkeypatch: pytest.MonkeyPatch, out: Path) -> str:
    monkeypatch.setattr(sys, "argv", ["loom", *argv, "-o", str(out)])
    assert __main__.main() == 0
    return out.read_text(encoding="utf-8")


_Route = Callable[[Path, pytest.MonkeyPatch], str]
_ROUTES: dict[str, _Route] = {
    "cli": lambda p, mp: _cli(["project", str(p), "--offline"], mp, p.parent / "o"),
    "library": lambda p, _: generate_project_sbom(
        p, creation_metadata=CREATED, offline=True
    ),
    "hook": lambda p, _: hook_sbom(p),
}


def _graph(sbom: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return graph


def _raw(sbom: str) -> list[str]:
    """The type of each element still holding U+202E, but the
    artifact-metadata Annotation, which keeps the metadata as read."""
    return sorted(
        e["type"]
        for e in _graph(sbom)
        if _RLO in json.dumps(e, ensure_ascii=False)
        and "artifact-metadata" not in e.get("statement", "")
    )


def _escapes(caplog: pytest.LogCaptureFixture) -> list[str]:
    """What each ``text-unsafe`` warning names: ``Merge`` or ``model``,
    then its properties."""
    return [
        ("Merge" if m.startswith("Merge: ") else "model")
        + ": "
        + m.rsplit(" in ", 1)[1]
        for m in logged_warnings(caplog)
        if "bidi control" in m
    ]


def _sdk_fragment(project: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    """``frag.json``: the model as ``loom.run`` declares it, named *name*,
    with a hyperparameter key only the fragment holds, both raw."""
    monkeypatch.chdir(project)
    with loom.run("frag.json"):
        loom.set_model(name=name, path=_MODEL, hyperparameters={f"k{_RLO}x": "1"})


# -- a control in the model's file name ----------------------------------------

_FILE_NAME_PROPERTIES = "comment, license comment, license statement, statement"


@pytest.mark.parametrize("route", [*_ROUTES, "model"])
def test_a_control_in_the_file_name_is_named(
    route: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    model = f"src/demo/models/a/ev{_RLO}il.safetensors"
    metadata = {"name": "plain", "license": "MIT", "k": "v"}
    project = _project(tmp_path, metadata, model, toml="")
    if route == "model":
        sbom = _cli(["model", str(project / model)], monkeypatch, tmp_path / "o")
    else:
        sbom = _ROUTES[route](project, monkeypatch)
    shown = f"Source: ev{_SHOWN}il.safetensors"
    as_source = f'"source":"ev\\{_SHOWN}il.safetensors"'
    sources = [
        e["type"]
        for e in _graph(sbom)
        if shown in e.get("comment", "") or as_source in e.get("statement", "")
    ]
    # not vacuous: two statements and two comments hold the escaped name
    assert sorted(sources) == [
        "Annotation",
        "Annotation",
        "ai_AIPackage",
        "simplelicensing_LicenseExpression",
    ]
    assert _escapes(caplog) == [f"model: {_FILE_NAME_PROPERTIES}"]
    # the file's own name is its path, as it is on disk
    assert _raw(sbom) == ([] if route == "model" else ["software_File"])


# -- a licence text escaped in place, then merged -------------------------------


@pytest.mark.parametrize("route", list(_ROUTES))
@pytest.mark.parametrize("text", [f"My{_RLO}Lic", "My Lic"], ids=["control", "plain"])
def test_a_licence_text_with_a_control_unifies_with_the_fragment_s(
    route: str,
    text: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    project = _project(tmp_path, {"license": text})
    _cli(["model", str(project / _MODEL)], monkeypatch, project / "frag.json")
    caplog.clear()
    sbom = _ROUTES[route](project, monkeypatch)
    texts = [
        e["simplelicensing_licenseText"]
        for e in _graph(sbom)
        if e["type"] == "simplelicensing_SimpleLicensingText"
    ]
    assert texts == [text.replace(_RLO, _SHOWN)]
    assert _raw(sbom) == []
    expected = ["model: license name, license simplelicensing_licenseText"]
    assert _escapes(caplog) == (expected if _RLO in text else [])


# -- a fragment stating the model's text raw ------------------------------------


@pytest.mark.parametrize("route", list(_ROUTES))
@pytest.mark.parametrize(
    ("declared", "merged", "renamed"),
    [
        pytest.param(f"n{_RLO}m", "", False, id="same-name"),
        pytest.param(f"o{_RLO}", ", name", True, id="another-name"),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_loom_run_fragment_puts_no_raw_control_back(
    route: str,
    declared: str,
    merged: str,
    renamed: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    project = _project(tmp_path, {"name": f"n{_RLO}m"})
    _sdk_fragment(project, monkeypatch, declared)
    fragment = (project / "frag.json").read_text(encoding="utf-8")
    assert _raw(fragment) == ["ai_AIPackage"]  # not vacuous: the fragment is raw
    caplog.clear()
    sbom = _ROUTES[route](project, monkeypatch)
    (model,) = (e for e in _graph(sbom) if e["type"] == "ai_AIPackage")
    assert model["name"] == declared.replace(_RLO, _SHOWN)
    assert f"k{_SHOWN}x" in [e["key"] for e in model["ai_hyperparameter"]]
    assert _raw(sbom) == []
    # each escape said once: the base's name by its model, the fragment's
    # own text (its key, in the entry and in its provenance comment) by
    # the merge
    assert _escapes(caplog) == [
        "model: name",
        f"Merge: ai_hyperparameter, comment{merged}",
    ]
    replaced = [r for r in caplog.messages if "name replaced" in r]
    assert len(replaced) == renamed
    assert not [m for m in logged_warnings(caplog) if "differs" in m]


def test_loom_merge_of_a_raw_and_an_escaped_fragment_is_escaped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """``loom merge`` has no base: the model as ``loom.run`` wrote it (raw)
    and as ``loom model`` wrote it (escaped) fold into one, escaped."""
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    project = _project(tmp_path, {"name": f"n{_RLO}m"})
    _sdk_fragment(project, monkeypatch, f"n{_RLO}m")
    fragments = tmp_path / "fragments"
    fragments.mkdir()
    (project / "frag.json").replace(fragments / "a.spdx3.json")
    _cli(["model", str(project / _MODEL)], monkeypatch, fragments / "b.spdx3.json")
    caplog.clear()
    sbom = _cli(["merge", str(fragments)], monkeypatch, tmp_path / "merged.json")
    (model,) = (e for e in _graph(sbom) if e["type"] == "ai_AIPackage")
    assert model["name"] == f"n{_SHOWN}m"
    assert _raw(sbom) == []
    (line,) = _escapes(caplog)
    assert line.startswith("Merge: ai_hyperparameter")
    assert not [m for m in logged_warnings(caplog) if "differs" in m]
