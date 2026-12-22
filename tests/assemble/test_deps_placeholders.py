# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency's placeholders: a pin ``six===UNKNOWN`` against the lock's
real version is no claim, so the lock's version stands, with no conflict
and no line (value-strength.md, rule 2; ruled 2026-12-22, "UNKNOWN never
conflicts"), and a locked ``six===UNKNOWN`` is no locked version, so the
declared requirement stands; a URL ``UNKNOWN`` is no URL (the ``url``
row, rule 4).

See also: test_dep_version_conflict.py (the conflict held),
test_deps_resolution_pins.py (the other pins and their lines),
test_deps_enrichment_pypi_fallback.py (the URL's other cases),
tests/extract/lock/test_lock_placeholder_pins.py (the lock readers).
"""

# pylint: disable=protected-access

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import hatchling.metadata.core as hatchling_metadata_core
import pytest
from hatchling.plugin.manager import PluginManager
from packaging.specifiers import Specifier

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._dep_version_conflict import (
    resolve_dependency_with_conflict,
)
from pitloom.assemble.spdx3._deps_pin_checks import is_placeholder_pin, pin_gives_way
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_LOCK,
    VERSION_FROM_PIN,
    DeclaredPin,
    _declared_pin,
    _resolve_version,
)
from pitloom.assemble.spdx3.deps_originator import _resolve_metadata_url
from pitloom.core.creation import CreationMetadata
from pitloom.extract.project.hatchling import metadata_from_hatchling


@pytest.mark.parametrize(
    ("pinned", "locked", "way"),
    [
        ("UNKNOWN", "1.16.0", True),
        ("unknown", "1.16.0", True),  # === ignores letter case
        ("UN\u212aNOWN", "1.16.0", True),  # as packaging folds it
        ("1.15.0", "1.16.0", False),  # only the pin not a placeholder
        ("UNKNOWN", "UNKNOWN", False),  # only the lock not real
        ("UNKNOWN", None, False),  # no lock
        ("UNKNOWN", " ", False),
        (None, "1.16.0", False),
    ],
)
def test_pin_gives_way(pinned: str | None, locked: str | None, way: bool) -> None:
    assert pin_gives_way(pinned, locked) is way
    assert is_placeholder_pin(pinned) is (
        pinned in ("UNKNOWN", "unknown", "UN\u212aNOWN")
    )


def test_the_pin_row_folds_as_packaging_does() -> None:
    """Drift guard: ``packaging`` matches the Kelvin-sign spelling to
    ``===UNKNOWN``, and so does the ``pin`` row."""
    assert Specifier("===UNKNOWN").contains("UN\u212aNOWN", prereleases=True)
    assert is_placeholder_pin("UN\u212aNOWN")


@pytest.mark.parametrize(
    ("dep", "pinned", "specifier", "gave_way"),
    [
        ("six===UNKNOWN", None, "", True),
        ("six===UNKNOWN,>=1", None, ">=1", True),
        ("six===UNKNOWN,==1.15.0", "1.15.0", "==1.15.0", True),
        ("six==1.15.0", "1.15.0", "==1.15.0", False),  # no placeholder
    ],
)
def test_declared_pin_drops_the_placeholder_clause(
    dep: str, pinned: str | None, specifier: str, gave_way: bool
) -> None:
    declared = _declared_pin(dep, "1.16.0")
    assert declared.pinned == pinned
    assert declared.gave_way is gave_way
    assert declared.req is not None
    assert str(declared.req.specifier) == specifier


def test_declared_pin_of_an_unparseable_string() -> None:
    """A string that does not parse states no constraint that can be
    read once its placeholder pin gives way."""
    declared = _declared_pin("six===UNKNOWN; bad @ marker", "1.16.0")
    assert declared == DeclaredPin(None, None, gave_way=True)


_GAVE_WAY = (
    "PACKAGE=six: declared pin states no version; kept the locked '1.16.0', "
    "dropped the declared '===%s'"
)


@pytest.mark.parametrize("pin", ["UNKNOWN", "unknown"])
def test_the_lock_stands_over_a_placeholder_pin_with_one_info(
    pin: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The lock's version stands, with no conflict line: one ``INFO:``
    naming the pin as written, once per package in the memo (a second
    string, ``Six``, is the same package), none with ``warn`` off."""
    said: set[str] = set()
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        for name in ("six", "Six"):
            found = _resolve_version(
                name, f"{name}==={pin}", locked_version="1.16.0", said=said
            )
            assert found == ("1.16.0", VERSION_FROM_LOCK)
        _resolve_version("six", f"six==={pin}", locked_version="1.16.0", warn=False)
    assert [r.getMessage() for r in caplog.records] == [_GAVE_WAY % pin]
    (record,) = caplog.records
    assert record.levelno == logging.INFO
    assert (
        getattr(record, "pitloom_code", None) == "dependency-pin-conflict/placeholder"
    )


def test_with_no_memo_each_call_says_its_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A caller that keeps no memo gets a memo per call: the line each time."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for _ in range(2):
            _resolve_version("six", "six===UNKNOWN", locked_version="1.16.0")
    assert [r.getMessage() for r in caplog.records] == [_GAVE_WAY % "UNKNOWN"] * 2


@pytest.mark.parametrize(
    ("dep", "found", "code"),
    [
        ("six===UNKNOWN,==1.15.0", ("1.15.0", VERSION_FROM_PIN), "pin"),
        ("six===UNKNOWN,>=2", ("1.16.0", VERSION_FROM_LOCK), "pin"),
        ("six===UNKNOWN; bad @ marker", ("1.16.0", VERSION_FROM_LOCK), "invalid"),
    ],
    ids=["second-pin", "range", "unparseable"],
)
def test_the_rest_of_the_string_is_read_as_declared(
    dep: str,
    found: tuple[str, str],
    code: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """With the placeholder dropped, another clause is checked against the
    lock as it would be alone: one line each, and no ``INFO:`` beside it."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _resolve_version("six", dep, locked_version="1.16.0") == found
    codes = [getattr(record, "pitloom_code", "") for record in caplog.records]
    assert len(codes) == 1
    assert code in codes[0]


@pytest.mark.parametrize(
    ("dep", "said"),
    [
        (
            "six===UNKNOWN,>=2",
            "PACKAGE=six: locked version does not satisfy the declared "
            "constraint after its placeholder pin gave way; kept the locked "
            "'1.16.0', dropped the declared '>=2'",
        ),
        (
            "six>=2",
            "PACKAGE=six: locked version does not satisfy the declared "
            "constraint; kept the locked '1.16.0', dropped the declared 'six>=2'",
        ),
    ],
    ids=["placeholder-gave-way", "range"],
)
def test_the_line_quotes_what_was_compared(
    dep: str, said: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Over a placeholder pin, the line names the clauses left (``>=2``),
    as the conflict record's declared candidate does, and says the
    placeholder gave way; a plain range keeps the string."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        _resolve_version("six", dep, locked_version="1.16.0")
    assert [record.getMessage() for record in caplog.records] == [said]


def test_a_placeholder_pin_with_no_lock_is_held_as_today() -> None:
    """No lock: nothing better is read, so the pin is kept as stated."""
    assert _resolve_version("six", "six===UNKNOWN") == ("UNKNOWN", VERSION_FROM_PIN)


@pytest.mark.parametrize("core", ["UNKNOWN", " UNKNOWN ", "  "])
def test_a_placeholder_or_blank_url_is_no_url(core: str) -> None:
    """The ``url`` row of the one classifier: ``UNKNOWN`` after stripping,
    and blank text, state no URL; so does a label's ``UNKNOWN``."""
    urls = {"home": "https://a.example"}
    assert _resolve_metadata_url(core, urls, ("home",)) == "https://a.example"
    assert _resolve_metadata_url(core, {"home": " UNKNOWN"}, ("home",)) is None


def test_a_lower_case_unknown_url_is_kept() -> None:
    """Only the exact upper-case word is the placeholder."""
    assert _resolve_metadata_url("unknown", {}, ("home",)) == "unknown"


_PYPROJECT = (
    '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
    '[project]\nname = "demo"\nversion = "1.0"\ndependencies = ["%s"]\n'
)
_PYLOCK = (
    'lock-version = "1.0"\ncreated-by = "test"\n'
    '[[packages]]\nname = "six"\nversion = "1.16.0"\n'
)


def _six_and_statements(
    project: Path, declared: str, lock_name: str, lock_text: str
) -> tuple[dict[str, str], list[dict[str, str]]]:
    """Generate *project*'s SBOM through the library API with one lock
    file; return the ``six`` package and every annotation's statement."""
    (project / "pyproject.toml").write_bytes((_PYPROJECT % declared).encode())
    (project / lock_name).write_bytes(lock_text.encode())
    (project / "demo").mkdir()
    (project / "demo" / "__init__.py").write_bytes(b"")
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
    (project_dir / "demo").mkdir(parents=True)
    (project_dir / "demo" / "__init__.py").write_bytes(b"")
    (project_dir / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "demo"\nversion = "1.0"\n'
        b'dependencies = ["six===UNKNOWN", "Six===UNKNOWN"]\n'
    )
    (project_dir / "pylock.toml").write_bytes(
        b'lock-version = "1.0"\ncreated-by = "test"\n'
        b'[[packages]]\nname = "six"\nversion = "1.16.0"\n'
    )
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
