# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An exact pin whose environment marker is false here leaves the version
cascade: the lock's version is used, with no conflict and one ``INFO:``
(ruled 2026-12-23). A range whose marker is false here is not compared, with
no line.

See also: tests/core/test_marker_here.py (when a marker is false here),
test_deps_resolution_pins.py (the other pins), test_deps_placeholders.py
(a placeholder pin, which gives way too).
"""

# pylint: disable=protected-access

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest
from packaging.markers import default_environment

from pitloom.assemble.spdx3._dep_declared_pin import DeclaredPin, _declared_pin
from pitloom.assemble.spdx3._dep_groups import group_dependencies
from pitloom.assemble.spdx3._dep_version_conflict import (
    build_dependency_version_conflict,
)
from pitloom.assemble.spdx3.deps_installed import VERSION_FROM_LOCK, VERSION_FROM_PIN
from pitloom.core import marker_here
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.extract.project import read_project
from tests._assembling import build

_HERE = 'python_version >= "3"'
_NOT_HERE = 'python_version < "3"'
_INFO = "dependency-pin-conflict/marker"
_WARNING = "dependency-pin-conflict"


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The codes of the lines about a pin, in order."""
    codes = [str(getattr(r, "pitloom_code", "")) for r in caplog.records]
    return [code for code in codes if code.startswith(_WARNING)]


@pytest.mark.parametrize(
    ("dep", "locked", "found", "codes"),
    [
        (f"six==1.10; {_NOT_HERE}", "1.16", ("1.16", VERSION_FROM_LOCK), [_INFO]),
        (f"six===1.10; {_NOT_HERE}", "1.16", ("1.16", VERSION_FROM_LOCK), [_INFO]),
        (f"six==1.10; {_HERE}", "1.16", ("1.10", VERSION_FROM_PIN), [_WARNING]),
        # The two agree: nothing to say.
        (f"six==1.16.0; {_NOT_HERE}", "1.16", ("1.16", VERSION_FROM_LOCK), []),
        # No lock, or one that states no version: held as declared.
        (f"six==1.10; {_NOT_HERE}", None, ("1.10", VERSION_FROM_PIN), []),
        # An extra decides nothing; a certain clause beside it does.
        ('six==1.10; extra == "x"', "1.16", ("1.10", VERSION_FROM_PIN), [_WARNING]),
        (
            f'six==1.10; {_NOT_HERE} and extra == "x"',
            "1.16",
            ("1.16", VERSION_FROM_LOCK),
            [_INFO],
        ),
        # The requirement leaves whole; so does a range alone, silently.
        (f"six==1.10,<2; {_NOT_HERE}", "2.1", ("2.1", VERSION_FROM_LOCK), [_INFO]),
        (f"six<2; {_NOT_HERE}", "2.1", ("2.1", VERSION_FROM_LOCK), []),
        (f"six==1.*; {_NOT_HERE}", "2.1", ("2.1", VERSION_FROM_LOCK), []),
        (f"six<2; {_HERE}", "2.1", ("2.1", VERSION_FROM_LOCK), [_WARNING]),
        ('six<2; extra == "x"', "2.1", ("2.1", VERSION_FROM_LOCK), [_WARNING]),
        (
            f"six===UNKNOWN,<2; {_NOT_HERE}",
            "2.1",
            ("2.1", VERSION_FROM_LOCK),
            [f"{_WARNING}/placeholder"],
        ),
        # A placeholder pin gives way whatever its marker.
        (
            f"six===UNKNOWN; {_NOT_HERE}",
            "1.16",
            ("1.16", VERSION_FROM_LOCK),
            [f"{_WARNING}/placeholder"],
        ),
        (
            f"six===UNKNOWN,==1.10; {_NOT_HERE}",
            "1.16",
            ("1.16", VERSION_FROM_LOCK),
            [_INFO],
        ),
        (
            f"six===UNKNOWN,==1.16; {_NOT_HERE}",
            "1.16",
            ("1.16", VERSION_FROM_LOCK),
            [f"{_WARNING}/placeholder"],
        ),
        # A marker that does not parse decides nothing.
        ("six==1.10; bad @ marker", "1.16", ("1.10", VERSION_FROM_PIN), [_WARNING]),
    ],
)
def test_the_version_that_stands(
    dep: str,
    locked: str | None,
    found: tuple[str, str],
    codes: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        locks = None if locked is None else {"six": locked}
        (one,) = group_dependencies([dep], "demo", locked_versions=locks).resolved
    assert (one.version, one.version_from) == found
    assert _codes(caplog) == codes


def test_the_line(caplog: pytest.LogCaptureFixture) -> None:
    dep = f"six==1.10,<2; {_NOT_HERE}"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        group_dependencies([dep], "demo", locked_versions={"six": "2.1"})
    assert [r.getMessage() for r in caplog.records] == [
        "PACKAGE=six: the environment marker of its declared exact pin is false "
        "here; kept the locked '2.1', dropped the declared '1.10'",
    ]


def test_each_line_is_said_once_of_its_own(caplog: pytest.LogCaptureFixture) -> None:
    """A placeholder's line does not silence the marker's, in one memo."""
    deps = [f"six===UNKNOWN; {_HERE}", f"six==1.10; {_NOT_HERE}"] * 2
    with caplog.at_level(logging.INFO, logger="pitloom"):
        group_dependencies(deps, "demo", locked_versions={"six": "1.16"})
    assert _codes(caplog) == [f"{_WARNING}/placeholder", _INFO]


@pytest.mark.parametrize(
    ("deps", "versions", "codes"),
    [
        # The pin that applies here beats the lock, in either order.
        ([f"six==1.10; {_NOT_HERE}", f"six==1.15; {_HERE}"], ["1.15"], [_WARNING]),
        ([f"six==1.15; {_HERE}", f"Six==1.10; {_NOT_HERE}"], ["1.15"], [_WARNING]),
        ([f"six==1.10,<1.12; {_NOT_HERE}", "six==1.15"], ["1.15"], [_WARNING]),
        # An extra's pin is not certainly the one that applies.
        (
            [f"six==1.10; {_NOT_HERE}", 'six==1.15; extra == "x"'],
            ["1.16", "1.15"],
            [_WARNING, _INFO],
        ),
        # Nor is a requirement that does not parse.
        (
            [f"six==1.10; {_NOT_HERE}", "six==1.15; bad @ marker"],
            ["1.16", "1.15"],
            [_WARNING, _INFO],
        ),
        # A range takes the lock's version: a package of its own.
        (
            [f"six==1.10; {_NOT_HERE}", f"six==1.15; {_HERE}", "six>=1"],
            ["1.15", "1.16"],
            [_WARNING],
        ),
    ],
)
def test_a_lock_the_pin_here_stands_over(
    deps: list[str],
    versions: list[str],
    codes: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The string for another environment joins the pin that applies here:
    the lock's version, which that pin's line drops, is not listed for it."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = group_dependencies(deps, "demo", locked_versions={"six": "1.16"})
    assert [group.version for group in found.groups] == versions
    assert sorted(_codes(caplog)) == sorted(codes)
    here = next(g for g in found.groups if g.version == "1.15")
    assert here.standing is not None and "1.15" in here.standing.dep


def test_the_requirement_leaves_whole() -> None:
    declared = _declared_pin(f"six==1.10,==1.*,!=1.5; {_NOT_HERE}", "1.16")
    assert (declared.pinned, declared.excluded, declared.dropped) == (
        None,
        "1.10",
        None,
    )
    assert declared.req is not None
    assert not list(declared.req.specifier)
    # A dropped pin with no requirement left to quote names the string.
    assert DeclaredPin(None, None, "===UNKNOWN").compared("six ???") == "six ???"


@pytest.mark.parametrize(
    ("dep", "conflicts"),
    [
        (f"six==1.10; {_NOT_HERE}", False),
        (f"six==1.10; {_HERE}", True),
        (f"six==1.10,<1.12; {_NOT_HERE}", False),
        (f"six<1.12; {_NOT_HERE}", False),
        (f"six<1.12; {_HERE}", True),
    ],
)
def test_a_pin_not_here_is_no_conflict_candidate(dep: str, conflicts: bool) -> None:
    held = build_dependency_version_conflict(dep, "1.16")
    assert (held is not None) is conflicts


def test_said_once_and_the_strings_of_one_release_are_one_package(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One string per Python: with a lock, both are the locked release;
    with none, each pin is held in a package of its own, as declared."""
    deps = [f"six==1.10; {_NOT_HERE}", f"Six==1.11; {_NOT_HERE}", f"six==1.16; {_HERE}"]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        groups = group_dependencies(deps, "demo", locked_versions={"six": "1.16"})
    (group,) = groups.groups
    assert (group.version, len(group.declared)) == ("1.16", 3)
    assert group.standing is not None and group.standing.dep == deps[2]
    assert _codes(caplog) == [_INFO]
    assert [g.version for g in group_dependencies(deps, "demo").groups] == [
        "1.10",
        "1.11",
        "1.16",
    ]


_LOCK = """\
version = 1
requires-python = ">=3.10"

[[package]]
name = "demo"
version = "1.0"
source = { editable = "." }
dependencies = [{ name = "six" }]

[[package]]
name = "six"
version = "1.16.0"
source = { registry = "https://pypi.org/simple" }
wheels = [
    { url = "https://f.example/six-1.16.0-py3-none-any.whl", hash = "sha256:%s" },
]
"""


def _six(project: Path, *, windows: bool, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The package ``six`` and the statements on it, read on Windows or not."""
    real = default_environment()
    monkeypatch.setattr(
        marker_here,
        "default_environment",
        lambda: {**real, "sys_platform": "win32" if windows else "linux"},
    )
    doc = DocumentModel(
        project=read_project(project)[0],
        creation_metadata=CreationMetadata(creation_datetime="2026-01-01T00:00:00Z"),
    )
    graph = json.loads(build(doc, offline=True).to_json())["@graph"]
    (six,) = [e for e in graph if e.get("name") == "six"]
    statements = [
        json.loads(e["statement"])
        for e in graph
        if e.get("subject") == six["spdxId"] and "statement" in e
    ]
    return six, statements


@pytest.mark.platform
def test_the_document_takes_the_locks_version_hash_and_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Windows-only pin: on Linux the package is the locked release, with
    its hash and no conflict record; on Windows the pin stands and the
    disagreement is recorded."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        "dependencies = [\"six==1.10; sys_platform == 'win32'\"]\n",
        encoding="utf-8",
    )
    (tmp_path / "uv.lock").write_text(_LOCK % ("a" * 64), encoding="utf-8")

    six, statements = _six(tmp_path, windows=False, monkeypatch=monkeypatch)
    assert six["software_packageVersion"] == "1.16.0"
    assert six["software_packageUrl"] == "pkg:pypi/six@1.16.0"
    assert [h["hashValue"] for h in six["verifiedUsing"]] == ["a" * 64]
    text = json.dumps(statements)
    assert "uv.lock" in text
    assert "explicit-pin" not in text
    assert all(s["kind"] != "conflict" for s in statements)

    six, statements = _six(tmp_path, windows=True, monkeypatch=monkeypatch)
    assert six["software_packageVersion"] == "1.10"
    assert "verifiedUsing" not in six
    assert "explicit-pin" in json.dumps(statements)
