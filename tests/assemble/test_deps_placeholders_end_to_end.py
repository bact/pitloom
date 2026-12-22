# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency's placeholder pin, end to end through the library API,
``loom project`` and the Hatchling hook: a declared ``===UNKNOWN`` is
dropped wherever it stands in its requirement, a locked one is no locked
version, and one ``INFO:`` per package says so.

See also: test_deps_placeholders.py (the rules, unit by unit).
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import hatchling.metadata.core as hatchling_metadata_core
import pytest
from hatchling.plugin.manager import PluginManager

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._dep_version_conflict import (
    resolve_dependency_with_conflict,
)
from pitloom.assemble.spdx3.deps_installed import VERSION_FROM_LOCK
from pitloom.core.creation import CreationMetadata
from pitloom.extract.project.hatchling import metadata_from_hatchling

_GAVE_WAY = (
    "PACKAGE=six: declared placeholder pin states no version; kept the locked "
    "'1.16.0', "
    "dropped the declared '===%s'"
)


_PYPROJECT = (
    '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
    '[project]\nname = "demo"\nversion = "1.0"\ndependencies = ["%s"]\n'
)
_PYLOCK = (
    'lock-version = "1.0"\ncreated-by = "test"\n'
    '[[packages]]\nname = "six"\nversion = "1.16.0"\n'
)


def _write_project(
    project: Path, declared: str, lock_name: str | None, lock_text: str = ""
) -> None:
    """A Hatchling project *demo* declaring *declared*, with one lock file
    *lock_name* (none when ``None``)."""
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"")
    (project / "pyproject.toml").write_bytes((_PYPROJECT % declared).encode())
    if lock_name is not None:
        (project / lock_name).write_bytes(lock_text.encode())


def _six_and_statements(
    project: Path, declared: str, lock_name: str | None, lock_text: str = ""
) -> tuple[dict[str, str], list[dict[str, str]]]:
    """Generate *project*'s SBOM through the library API with one lock
    file (none when *lock_name* is ``None``); return the ``six`` package
    and every annotation's statement."""
    _write_project(project, declared, lock_name, lock_text)
    created = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
    graph = json.loads(
        generate_project_sbom(
            project, creation_metadata=created, offline=True, use_lockfile=True
        )
    )["@graph"]
    (six,) = [e for e in graph if e.get("name") == "six"]
    statements = [json.loads(e["statement"]) for e in graph if "statement" in e]
    assert statements  # the annotations were read
    return six, statements


#: A declared ``dependencies`` list naming ``six===UNKNOWN`` twice, in two
#: spellings of one package (put between the template's quotes).
_TWICE = 'six===UNKNOWN", "Six===UNKNOWN'
_PLACEHOLDER_CODE = "[dependency-pin-conflict/placeholder]"


@pytest.mark.platform
def test_the_sbom_takes_the_locks_version_over_a_placeholder_pin(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """End to end (the library API): the pin is no candidate, so the
    package is ``1.16.0`` from the lock, no ``conflict`` annotation is
    written, and one ``INFO:`` says so for the two strings."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        six, statements = _six_and_statements(tmp_path, _TWICE, "pylock.toml", _PYLOCK)
    assert six["software_packageVersion"] == "1.16.0"
    assert all(statement["kind"] != "conflict" for statement in statements)
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "").startswith("dependency-pin-conflict")
    ]
    assert lines == [_GAVE_WAY % "unknown"]  # as Hatchling normalises it


@pytest.mark.platform
@pytest.mark.parametrize("declared", ["six>=1", "six==1.15.0"])
def test_a_placeholder_locked_version_gives_way_to_the_declared(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, declared: str
) -> None:
    """The mirror: ``six===UNKNOWN`` in ``requirements.txt`` is no locked
    version, so the declared requirement stands, with no conflict, no
    ``dependency-pin-conflict`` WARNING and never the version ``UNKNOWN``:
    one ``INFO:`` that the lock's pin was dropped."""
    with caplog.at_level(logging.INFO):
        six, statements = _six_and_statements(
            tmp_path, declared, "requirements.txt", "six===UNKNOWN\n"
        )
    assert six.get("software_packageVersion", "").lower() != "unknown"
    if declared == "six==1.15.0":
        assert six["software_packageVersion"] == "1.15.0"
    assert all(statement["kind"] != "conflict" for statement in statements)
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "").startswith("dependency-pin-conflict")
    ]
    assert lines == [
        "FILE=requirements.txt PACKAGE=six: locked pin states no version; "
        "dropped the locked '===UNKNOWN'"
    ]


@pytest.mark.platform
def test_the_hook_path_spells_the_placeholder_pin_in_lower_case(
    tmp_path: Path,
) -> None:
    """The Hatchling hook reads ``===UNKNOWN`` as ``===unknown`` (Hatchling's
    normalisation); that spelling is the placeholder too, and gives way to
    a lock's version with no conflict."""
    (tmp_path / "pyproject.toml").write_bytes((_PYPROJECT % "six===UNKNOWN").encode())
    hatch = hatchling_metadata_core.ProjectMetadata(str(tmp_path), PluginManager())
    metadata = metadata_from_hatchling(hatch, tmp_path)
    assert metadata.dependencies == ["six===unknown"]
    (dep,) = metadata.dependencies
    _, _, version, version_from, conflict = resolve_dependency_with_conflict(
        dep, {"six": "1.16.0"}, "declared", None
    )
    assert (version, version_from, conflict) == ("1.16.0", VERSION_FROM_LOCK, None)


@pytest.mark.platform
def test_project_command_lock_version_stands_over_a_placeholder_pin(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``loom project --offline --use-lockfile``: a declared ``six===UNKNOWN``
    (twice) gives way to the lock's ``1.16.0``, with no conflict and one
    ``INFO:`` line."""
    project_dir = tmp_path / "proj"
    _write_project(project_dir, _TWICE, "pylock.toml", _PYLOCK)
    out = tmp_path / "out.spdx3.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["loom", "project", str(project_dir), "-o", str(out)]
        + [
            "--offline",
            "--use-lockfile",
            "--creation-datetime",
            "2026-01-01T00:00:00Z",
        ],
    )

    assert __main__.main() == 0

    graph = json.loads(out.read_bytes())["@graph"]
    (six,) = [n for n in graph if n.get("name") == "six"]
    assert six["software_packageVersion"] == "1.16.0"
    statements = [json.loads(n["statement"]) for n in graph if "statement" in n]
    assert statements  # the annotations were read
    assert all(statement["kind"] != "conflict" for statement in statements)
    err = capsys.readouterr().err
    assert [ln for ln in err.splitlines() if "dependency-pin-conflict" in ln] == [
        f"INFO: {_GAVE_WAY % 'unknown'} {_PLACEHOLDER_CODE}"  # as Hatchling reads it
    ]


#: A real pin with a placeholder beside it, in both orders (Hatchling puts
#: ``==1.16.0`` first either way, so the library also gets the raw order).
_PAIRED = ["six===UNKNOWN,==1.16.0", "six==1.16.0,===UNKNOWN"]
_DECLARED_STANDS = (
    "PACKAGE=six: declared placeholder pin states no version; kept the "
    "declared '1.16.0', dropped the declared '===unknown'"
)


def _pin_lines(records: list[logging.LogRecord]) -> list[str]:
    """The ``dependency-pin-conflict*`` lines among *records*, with codes."""
    return [
        f"{r.levelname}: {r.getMessage()} [{getattr(r, 'pitloom_code', '')}]"
        for r in records
        if getattr(r, "pitloom_code", "").startswith("dependency-pin-conflict")
    ]


@pytest.mark.platform
@pytest.mark.parametrize("lock", [True, False], ids=["lock", "no-lock"])
@pytest.mark.parametrize("declared", _PAIRED, ids=["placeholder-first", "pin-first"])
def test_a_real_pin_beside_a_placeholder_stands_with_no_conflict(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, declared: str, lock: bool
) -> None:
    """The library API: the placeholder is dropped whatever its place, so
    the real pin ``==1.16.0`` stands, agrees with the lock, and no
    conflict is written; one ``INFO:`` names the declared pin kept."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        six, statements = _six_and_statements(
            tmp_path, declared, "pylock.toml" if lock else None, _PYLOCK
        )
    assert six["software_packageVersion"] == "1.16.0"
    assert all(statement["kind"] != "conflict" for statement in statements)
    assert _pin_lines(caplog.records) == [
        f"INFO: {_DECLARED_STANDS} {_PLACEHOLDER_CODE}"
    ]


@pytest.mark.platform
@pytest.mark.parametrize("lock", [True, False], ids=["lock", "no-lock"])
@pytest.mark.parametrize("declared", _PAIRED, ids=["placeholder-first", "pin-first"])
def test_project_command_a_real_pin_beside_a_placeholder_stands(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    declared: str,
    lock: bool,
) -> None:
    """``loom project --offline --use-lockfile``: as through the library,
    the real pin stands with no conflict line and one ``INFO:``."""
    project_dir = tmp_path / "proj"
    _write_project(project_dir, declared, "pylock.toml" if lock else None, _PYLOCK)
    out = tmp_path / "out.spdx3.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["loom", "project", str(project_dir), "-o", str(out), "--offline"]
        + ["--use-lockfile", "--creation-datetime", "2026-01-01T00:00:00Z"],
    )

    assert __main__.main() == 0

    graph = json.loads(out.read_bytes())["@graph"]
    (six,) = [n for n in graph if n.get("name") == "six"]
    assert six["software_packageVersion"] == "1.16.0"
    statements = [json.loads(n["statement"]) for n in graph if "statement" in n]
    assert all(statement["kind"] != "conflict" for statement in statements)
    err = capsys.readouterr().err
    assert [ln for ln in err.splitlines() if "dependency-pin-conflict" in ln] == [
        f"INFO: {_DECLARED_STANDS} {_PLACEHOLDER_CODE}"
    ]


@pytest.mark.platform
@pytest.mark.parametrize(
    "declared", ['six===UNKNOWN", "six==1', 'six==1", "six===UNKNOWN']
)
def test_a_held_placeholder_writes_no_package_of_its_own(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, declared: str
) -> None:
    """The library API, no lock: ``six===UNKNOWN`` beside ``six==1`` is one
    package at ``1``, with one ``INFO:``, not a second ``six`` with no
    version."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        six, _ = _six_and_statements(tmp_path, declared, None)
    assert six["software_packageVersion"] == "1"
    assert _pin_lines(caplog.records) == [
        "INFO: PACKAGE=six: declared placeholder pin states no version; kept "
        "the declared '1', dropped the declared '===unknown' "
        f"{_PLACEHOLDER_CODE}"
    ]
