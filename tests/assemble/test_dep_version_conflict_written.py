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


def test_a_list_read_from_two_files_keeps_its_conflict_as_conflict_1(
    tmp_path: Path,
) -> None:
    """Which of the two files holds the pin is not known, so no claim is
    made up: the record of today, so the lock's version is not lost."""
    (tmp_path / "setup.py").write_bytes(
        b"from setuptools import setup\n"
        b"setup(name='app', version='1.0', install_requires=['six==1.15.0'])\n"
    )
    (tmp_path / "setup.cfg").write_bytes(
        b"[options.extras_require]\nx = no-such-demo\n"
    )
    (tmp_path / "pylock.toml").write_bytes(
        b'lock-version = "1.0"\ncreated-by = "hand"\n'
        b'[[packages]]\nname = "six"\nversion = "1.16.0"\n'
    )
    graph = _graph(tmp_path)
    assert "version" not in json.loads(_statements(graph, "fields/2")["six"])["field"]
    assert not _statements(graph, "conflict/2")
    said = json.loads(_statements(graph, "conflict/1")["six"])
    assert said["field"] == "dependency_version"
    assert [c["value"] for c in said["candidates"]] == ["1.15.0", "1.16.0"]
    assert "setup.py" in said["candidates"][0]["source"]
    assert "setup.cfg" in said["candidates"][0]["source"]
