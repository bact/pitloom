# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict statements of a project's dependencies as written, byte for
byte: the fixture ``dependency-pin-conflict`` (a pin the lock breaks, two
ranges the lock does not meet, a package locked at two versions).

See also: test_dep_version_record.py (the records of a version),
tests/core/test_locked_conflict.py (the several-versions record),
tests/fixtures/projects/README.md (the fixture).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.provenance import ProvenanceConfig

pytestmark = pytest.mark.platform  # files

_FIXTURE = (
    Path(__file__).parents[1] / "fixtures" / "projects" / "dependency-pin-conflict"
)
_STATED = '"asserter":"originator","basis":"declared",'
_DECLARED = (
    f'{_STATED}"kind":"manifest","location":"project.dependencies","method":"parsed",'
)
_LOCK = f'{_STATED}"kind":"lock-file",'
_SELECTED = '"slot":"version","source":"{}","status":"selected","value":"{}"'
_OVER = '"source":"{}","status":"passed-over","value":"{}"'
_SPECIFIER = ',"value_type":"specifier"'


def _statement(field: str, rule: str, *candidates: str) -> str:
    return (
        '{"candidate":[{'
        + "},{".join(candidates)
        + f'}}],"field":"{field}","kind":"conflict","rule":{{"{field}":"{rule}"}},'
        '"schema":"https://bact.github.io/pitloom/provenance/conflict/2"}'
    )


_EXPECTED = {
    "dependency-pin-conflict": _statement(
        "locked_dependency",
        "no-rule",
        *(
            f'{_LOCK}"package":"cfgv",{_OVER.format("pylock.toml", version)},'
            '"value_type":"version"'
            for version in ("3.4.0", "3.5.0")
        ),
    ),
    "six": _statement(
        "version",
        "explicit-pin",
        f'{_DECLARED}"rule":"explicit-pin",'
        + _SELECTED.format("pyproject.toml", "1.15.0"),
        f'{_LOCK}"location":"version","package":"six",'
        + _OVER.format("pylock.toml", "1.16.0"),
    ),
    "idna": _statement(
        "version",
        "explicit-pin",
        f'{_LOCK}"location":"version","package":"idna","rule":"explicit-pin",'
        + _SELECTED.format("pylock.toml", "3.6"),
        _DECLARED + _OVER.format("pyproject.toml", ">=4") + _SPECIFIER,
        _DECLARED + _OVER.format("pyproject.toml", ">=5") + _SPECIFIER,
    ),
}


def _graph(root: Path, provenance: ProvenanceConfig | None = None) -> list[Any]:
    sbom = generate_project_sbom(
        root,
        creation_metadata=CreationMetadata(creation_datetime="2026-01-01T00:00:00Z"),
        offline=True,
        provenance=provenance,
    )
    return list(json.loads(sbom)["@graph"])


def _statements(graph: list[Any], schema: str) -> dict[str, str]:
    """The one statement of *schema* on each element, by its name."""
    names = {element.get("spdxId"): element.get("name") for element in graph}
    found = [
        (names[element["subject"]], element["statement"])
        for element in graph
        if f"provenance/{schema}" in element.get("statement", "")
    ]
    assert len(dict(found)) == len(found)
    return dict(found)


@pytest.mark.parametrize(
    "provenance",
    [
        None,
        ProvenanceConfig(format="both", detail="full"),
        ProvenanceConfig(format="comment", detail="minimal"),
    ],
    ids=["default", "full-both", "minimal-comment"],
)
def test_the_written_statements_byte_for_byte(
    provenance: ProvenanceConfig | None,
) -> None:
    graph = _graph(_FIXTURE, provenance)
    assert _statements(graph, "conflict/2") == _EXPECTED
    assert not _statements(graph, "conflict/1")
    ids = [
        element["spdxId"].partition("#")[2]
        for element in graph
        if "provenance/conflict/2" in element.get("statement", "")
    ]
    assert ids == [f"Annotation-conflict-{number}" for number in (1, 2, 3)]


@pytest.mark.parametrize("detail", ["minimal", "full"])
def test_the_entry_of_the_package_is_the_selected_candidate(
    detail: str, tmp_path: Path
) -> None:
    """The pin, the range and the pin the lock agrees with (step 8 Q18)."""
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\nname = "app"\nversion = "1.0"\ndependencies = '
        b'["six==1.15.0", "idna>=4", "attrs==23.0", "attrs[x]>=24"]\n'
    )
    locked = {"six": "1.16.0", "idna": "3.6", "attrs": "23.0"}
    (tmp_path / "pylock.toml").write_text(
        'lock-version = "1.0"\ncreated-by = "hand"\n'
        + "".join(
            f'[[packages]]\nname = "{name}"\nversion = "{version}"\n'
            for name, version in locked.items()
        ),
        "utf-8",
    )
    graph = _graph(tmp_path, ProvenanceConfig(detail=detail))
    conflicts = _statements(graph, "conflict/2")
    entries = _statements(graph, "fields/2")
    assert set(conflicts) == set(locked)
    for name, statement in conflicts.items():
        stands = json.loads(statement)["candidate"][0]
        of_record = {stands.pop(key) for key in ("status", "slot", "value")}
        assert of_record >= {"selected", "version"}
        assert stands == json.loads(entries[name])["field"]["version"]
        assert ("agrees" in stands) is (name == "attrs")


#: ``setup.py`` gives the base list and ``setup.cfg`` the extras, or the
#: reverse, where an extra's key with a marker only adds to the base list.
_PY_BASE = (
    "install_requires=['Six==1.15.0']",
    "[options.extras_require]\nx = idna>=4\n",
)
_PY_EXTRAS = (
    "extras_require={\":python_version>'3'\": ['certifi==2020.1.1'], 'x': ['idna>=4']}",
    "[options]\ninstall_requires = Six==1.15.0\n",
)
_DYNAMIC = (
    '[build-system]\nrequires = ["setuptools"]\n'
    'build-backend = "setuptools.build_meta"\n[project]\nname = "app"\n'
    'version = "1.0"\ndynamic = ["dependencies", "optional-dependencies"]\n'
)


#: Every entry, a manifest's plain statement too.
_ALL = ProvenanceConfig(detail="full")


def _two_files(root: Path, files: tuple[str, str], pyproject: str) -> None:
    """A project of ``setup.py`` and ``setup.cfg`` (*files*), and
    *pyproject*, that a lock holds other versions of."""
    call = f"setup(name='app', version='1.0', {files[0]})\n"
    (root / "setup.py").write_bytes(b"from setuptools import setup\n" + call.encode())
    (root / "setup.cfg").write_bytes(files[1].encode())
    if pyproject:
        (root / "pyproject.toml").write_bytes(pyproject.encode())
    locked = {"six": "1.16.0", "idna": "3.7", "certifi": "2021.1.1"}
    (root / "pylock.toml").write_bytes(
        b'lock-version = "1.0"\ncreated-by = "hand"\n'
        + "".join(
            f'[[packages]]\nname = "{name}"\nversion = "{version}"\n'
            for name, version in locked.items()
        ).encode()
    )


@pytest.mark.parametrize("pyproject", ["", _DYNAMIC], ids=["setup-files", "dynamic"])
@pytest.mark.parametrize(
    ("files", "stated"),
    [
        (_PY_BASE, {"six": "setup.py", "idna": "setup.cfg"}),
        (
            _PY_EXTRAS,
            {"six": "setup.cfg", "idna": "setup.py", "certifi": "setup.py"},
        ),
    ],
    ids=["py-base", "cfg-base"],
)
def test_a_version_names_the_one_of_two_files_that_states_it(
    tmp_path: Path, files: tuple[str, str], stated: dict[str, str], pyproject: str
) -> None:
    _two_files(tmp_path, files, pyproject)
    graph = _graph(tmp_path, _ALL)
    assert not _statements(graph, "conflict/1")
    conflicts = _statements(graph, "conflict/2")
    assert set(conflicts) == set(stated)
    entries = _statements(graph, "fields/2")
    for name, file in stated.items():
        stands, over = json.loads(conflicts[name])["candidate"]
        assert {stands["source"], over["source"]} == {file, "pylock.toml"}
        entry = json.loads(entries[name])["field"]["version"]
        assert entry["source"] == stands["source"]
        assert (entry["source"] == file) is (name != "idna")  # a range gives way
        assert json.loads(entries[name])["field"]["dependency"]["source"] == file


_STATIC_BASE = _DYNAMIC.replace(
    'dynamic = ["dependencies", ', 'dependencies = ["six==1.15.0"]\ndynamic = ['
)


@pytest.mark.parametrize(
    ("files", "pyproject", "stated"),
    [
        (
            (_PY_EXTRAS[0], ""),
            _STATIC_BASE,
            {"six": "pyproject.toml", "idna": "setup.py", "certifi": "setup.py"},
        ),
        (
            (_PY_EXTRAS[0], "[DEFAULT]\ninstall_requires = Six==1.15.0\n[options]\n"),
            "",
            {"six": "setup.cfg", "idna": "setup.py", "certifi": "setup.py"},
        ),
        (
            ("", "[DEFAULT]\ninstall_requires = Six==1.15.0\n[options]\n"),
            "",
            {"six": "setup.cfg"},
        ),
    ],
    ids=["static-base", "inherited-base", "inherited-only"],
)
def test_a_base_list_that_its_extras_are_not_beside_keeps_its_file(
    tmp_path: Path, files: tuple[str, str], pyproject: str, stated: dict[str, str]
) -> None:
    """``[project]`` states the list and ``setup.py`` adds to it, or
    ``setup.cfg`` has it by its ``[DEFAULT]`` section."""
    _two_files(tmp_path, files, pyproject)
    graph = _graph(tmp_path, _ALL)
    listed = {
        name: json.loads(text)["field"]["dependency"]["source"]
        for name, text in _statements(graph, "fields/2").items()
        if name in stated
    }
    assert listed == stated
    conflicts = _statements(graph, "conflict/2")
    found = {
        name: {side["source"] for side in json.loads(text)["candidate"]}
        for name, text in conflicts.items()
    }
    assert found == {name: {file, "pylock.toml"} for name, file in stated.items()}


@pytest.mark.parametrize(
    ("base", "extra", "expected"),
    [
        # The later string stands: its file, not the first string's.
        ("idna>=4", "idna==3.7", [("setup.cfg", "3.7"), ("setup.py", ">=4")]),
        # Each range that gives way names its own file.
        (
            "idna>=4",
            "idna>=5",
            [("pylock.toml", "3.7"), ("setup.py", ">=4"), ("setup.cfg", ">=5")],
        ),
    ],
    ids=["later-stands", "each-gives-way"],
)
def test_the_strings_of_one_package_each_name_their_file(
    tmp_path: Path, base: str, extra: str, expected: list[tuple[str, str]]
) -> None:
    files = (
        f"install_requires=['{base}']",
        f"[options.extras_require]\nx = {extra}\n",
    )
    _two_files(tmp_path, files, "")
    graph = _graph(tmp_path)
    listed = json.loads(_statements(graph, "fields/2")["idna"])["field"]["dependency"]
    assert [claim["source"] for claim in listed] == ["setup.py", "setup.cfg"]
    record = json.loads(_statements(graph, "conflict/2")["idna"])
    sides = [(side["source"], side["value"]) for side in record["candidate"]]
    assert sides[0] == expected[0]
    assert set(expected) <= set(sides)


def test_a_requirement_both_files_state_names_the_second_in_agrees(
    tmp_path: Path,
) -> None:
    files = (
        "extras_require={\":python_version>'3'\": ['six==1.15.0']}",
        "[options]\ninstall_requires =\n  Six==1.15.0; python_version > '3'\n",
    )
    _two_files(tmp_path, files, "")
    entry = json.loads(_statements(_graph(tmp_path), "fields/2")["six"])["field"]
    assert entry["version"]["source"] == "setup.cfg"
    assert [other["source"] for other in entry["version"]["agrees"]] == ["setup.py"]
