# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A build's own elements and a fragment's go through one display escape:
an author and a licence text read from ``pyproject.toml`` with a control in
them, restated by a fragment, raw or escaped, under the base's ids or its
own, stay one element each, with no conflict and no control left raw. A
licence text keeps its form feed, and a relationship description quoting a
name left raw is escaped.

See also: test_display_escape_merge_surfaces.py (a model's text),
tests/assemble/test_fragments_display_text.py (the merge rules).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.untrusted_text import unescape_display_controls
from tests._author_routes import CREATED, hook_sbom, isolate
from tests.warning_helpers import logged_warnings

pytestmark = pytest.mark.platform

_ZWSP = "\u200b"
_RLO = "\u202e"
_FF = "\x0c"
_CONTROLS = (_ZWSP, _RLO)
_PROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
"""
_LICENSED = (
    _PROJECT
    + """\
authors = [{name = "Al\\u200Bice"}]
license = {text = "My own licence\\u202E terms.\\f\\nSecond line."}
"""
)
_FRAGMENT = '\n[tool.pitloom.fragment]\nfiles = ["frag.json"]\n'
_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_TEXT = "simplelicensing_SimpleLicensingText"
_SAID = "invisible or bidi control characters written as "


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


def _project(base: Path, toml: str = _LICENSED) -> Path:
    project = base / "proj"
    (project / "src" / "demo").mkdir(parents=True)
    (project / "pyproject.toml").write_text(toml, encoding="utf-8")
    (project / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")
    return project


def _graph(sbom: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return graph


def _text_of(value: Any) -> str:
    """Every string in *value*, as held (JSON would write the form feed as
    an escape of its own)."""
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return "".join(_text_of(item) for item in value)
    return value if isinstance(value, str) else ""


def _raw(graph: list[dict[str, Any]]) -> list[str]:
    """The type of each element still holding one of the controls."""
    return sorted(e["type"] for e in graph if any(c in _text_of(e) for c in _CONTROLS))


def _counts(graph: list[dict[str, Any]]) -> dict[str, int]:
    types = [e["type"] for e in graph]
    return {kind: types.count(kind) for kind in ("Person", _TEXT)}


def _unescaped(element: dict[str, Any]) -> dict[str, Any]:
    """*element* as a fragment states it raw."""
    return {
        key: unescape_display_controls(value) if isinstance(value, str) else value
        for key, value in element.items()
    }


def _write_fragment(
    path: Path, base: list[dict[str, Any]], restated: list[dict[str, Any]]
) -> None:
    """A fragment of *restated*, created as *base* was, by the first of them."""
    (ci,) = (e for e in base if e["type"] == "CreationInfo")
    ci = {k: v for k, v in ci.items() if k != "createdUsing"}
    ci["createdBy"] = [restated[0]["spdxId"]]
    document = {"@context": _CONTEXT, "@graph": [ci, *restated]}
    path.write_text(json.dumps(document), encoding="utf-8")


@pytest.mark.parametrize("route", sorted(_ROUTES))
@pytest.mark.parametrize("ids", ["base", "own"])
@pytest.mark.parametrize("stated", ["raw", "escaped"])
def test_a_fragment_restating_a_base_author_and_licence_agrees_with_the_base(
    stated: str,
    ids: str,
    route: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    isolate(tmp_path, monkeypatch)
    project = _project(tmp_path)
    base = _graph(_ROUTES[route](project, monkeypatch))
    assert _raw(base) == []
    # each of the build's own elements is said once, by its id
    built = [m for m in logged_warnings(caplog) if _SAID in m]
    assert len(built) == 2 and all(m.startswith("ELEMENT=") for m in built)
    assert sorted(m.rsplit(" in ", 1)[1] for m in built) == [
        "name",
        "name, simplelicensing_licenseText",
    ]
    (person,) = (e for e in base if e["type"] == "Person" and "ice" in e["name"])
    (text,) = (e for e in base if e["type"] == _TEXT)
    assert person["name"] == "Al\\u200bice"
    # the text's bidi control is escaped, its form feed kept
    assert f"licence\\u202e terms.{_FF}" in text["simplelicensing_licenseText"]
    restated = [person, text]
    if stated == "raw":
        restated = [_unescaped(e) for e in restated]
        assert _raw(restated) == ["Person", _TEXT]  # not vacuous
    if ids == "own":
        restated = [
            {**e, "spdxId": f"https://frag.example/1#e{i}"}
            for i, e in enumerate(restated)
        ]
    _write_fragment(project / "frag.json", base, restated)
    (project / "pyproject.toml").write_text(_LICENSED + _FRAGMENT, encoding="utf-8")
    caplog.clear()
    merged = _graph(_ROUTES[route](project, monkeypatch))
    assert _counts(merged) == _counts(base)
    assert _raw(merged) == []
    (kept,) = (e["spdxId"] for e in merged if e["type"] == _TEXT)
    assert kept == text["spdxId"]
    assert kept in json.dumps([e for e in merged if e["type"] != _TEXT])  # no orphan
    warnings = logged_warnings(caplog)
    assert not [m for m in warnings if "differs" in m or "fragment-conflict" in m]
    # the fragment is said to be escaped only where it was
    by_merge = [m for m in warnings if _SAID in m and m.startswith("Merge: ")]
    assert len(by_merge) == (2 if stated == "raw" else 0)
    assert all(" FILE=frag.json: " in m for m in by_merge)


def _licence_fragment(path: Path, name: str, text: str) -> None:
    """A fragment of one licence text, under ids of its own."""
    ns = f"https://frag.example/{name}"
    graph = [
        {
            "type": "CreationInfo",
            "@id": "_:ci",
            "specVersion": "3.0.1",
            "created": "2026-01-01T00:00:00Z",
            "createdBy": [f"{ns}#A"],
            "comment": f"made{_ZWSP} by hand",
        },
        {"type": "Person", "spdxId": f"{ns}#A", "name": "A", "creationInfo": "_:ci"},
        {
            "type": _TEXT,
            "spdxId": f"{ns}#L",
            "creationInfo": "_:ci",
            "simplelicensing_licenseText": text,
        },
    ]
    document = {"@context": _CONTEXT, "@graph": graph}
    path.write_text(json.dumps(document), encoding="utf-8")


@pytest.mark.parametrize("first", ["with", "without"])
def test_loom_merge_of_a_text_with_and_without_a_final_form_feed_is_one_licence(
    first: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    isolate(tmp_path, monkeypatch)
    fragments = tmp_path / "frag ments"
    fragments.mkdir()
    with_ff = "a" if first == "with" else "b"
    for name in "ab":
        text = "Terms.\n" + _FF * (name == with_ff)
        _licence_fragment(fragments / f"{name}.spdx3.json", name, text)
    sbom = _cli(["merge", str(fragments)], monkeypatch, tmp_path / "merged.json")
    assert _counts(_graph(sbom))[_TEXT] == 1
    assert _raw(_graph(sbom)) == []
    (kept,) = (e for e in _graph(sbom) if e["type"] == _TEXT)
    assert kept["simplelicensing_licenseText"] == "Terms.\n" + _FF * (first == "with")
    # the SBOM names each fragment as configured, not as a line spells it
    assert "b.spdx3.json" in sbom and fragments.name not in sbom
    # a fragment's creation information is escaped too, and said, the file
    # last and spelled as the directory given joined with its name; the
    # form feed is not
    said = [m for m in logged_warnings(caplog) if _SAID in m]
    expected = [("a", "A", "creationInfo"), ("b", "A", "creationInfo")]
    for line, (name, element, properties) in zip(said, sorted(expected), strict=True):
        head, _, rest = line.partition(" FILE=")
        assert head == f"Merge: ELEMENT=https://frag.example/{name}#{element}"
        assert rest.endswith(f"{name}.spdx3.json: {_SAID}\\uXXXX in {properties}")
        assert fragments.name in rest


def test_a_creation_comment_with_a_control_is_escaped_and_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    isolate(tmp_path, monkeypatch)
    project = _project(tmp_path, _PROJECT)
    created = CreationMetadata(
        creation_datetime=CREATED.creation_datetime,
        creation_comment=f"built{_ZWSP} here",
    )
    sbom = generate_project_sbom(project, creation_metadata=created, offline=True)
    comments = [e["comment"] for e in _graph(sbom) if e["type"] == "CreationInfo"]
    assert comments and set(comments) == {"built\\u200b here"}
    said = [m for m in logged_warnings(caplog) if _SAID in m]
    assert len(said) == len(comments)
    assert all(m.startswith("ELEMENT=") and " in creationInfo" in m for m in said)


_DESCRIBED = ["project", "--offline", "--describe-relationship"]
_FF_TEXT = "Terms.\x0c\nSecond page."


@pytest.mark.parametrize("route", [*sorted(_ROUTES), "described"])
def test_a_form_feed_in_a_licence_text_is_kept_and_not_said(
    route: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """As on main: the text as read, its name and a description quoting it."""
    isolate(tmp_path, monkeypatch)
    licence = 'license = {text = "Terms.\\f\\nSecond page."}\n'
    project = _project(tmp_path, _PROJECT + licence)
    if route == "described":
        sbom = _cli([*_DESCRIBED, str(project)], monkeypatch, tmp_path / "o")
    else:
        sbom = _ROUTES[route](project, monkeypatch)
    (text,) = (e for e in _graph(sbom) if e["type"] == _TEXT)
    assert text["simplelicensing_licenseText"] == _FF_TEXT
    assert text["name"] == f"Terms.{_FF}"
    assert "u000c" not in sbom
    quoting = [e for e in _graph(sbom) if _FF in e.get("description", "")]
    assert len(quoting) == (route == "described")
    assert not logged_warnings(caplog)


def test_a_description_quoting_a_file_name_left_raw_is_escaped_and_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    isolate(tmp_path, monkeypatch)
    project = _project(tmp_path, _PROJECT)
    path = project / "src" / "demo" / f"da{_RLO}ta.py"
    path.write_text("x = 1\n", encoding="utf-8")
    graph = _graph(_cli([*_DESCRIBED, str(project)], monkeypatch, tmp_path / "o"))
    assert [e["type"] for e in graph if _RLO in e.get("name", "")] == ["software_File"]
    assert not [e for e in graph if _RLO in e.get("description", "")]
    quoting = [e for e in graph if "da\\u202eta.py" in e.get("description", "")]
    assert quoting and {e["type"] for e in quoting} == {"Relationship"}
    said = sorted(m for m in logged_warnings(caplog) if _SAID in m)
    assert said == sorted(
        f"ELEMENT={e['spdxId']}: {_SAID}\\uXXXX in description" for e in quoting
    )
