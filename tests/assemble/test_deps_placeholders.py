# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency's placeholders: a pin ``six===UNKNOWN`` against the lock's
real version is no claim, so the lock's version stands, with no conflict
and one ``INFO:`` (value-strength.md, rule 2; ruled 2026-12-22, "UNKNOWN
never conflicts"), and a locked ``six===UNKNOWN`` is no locked version, so the
declared requirement stands; a URL ``UNKNOWN`` is no URL (the ``url``
row, rule 4).

See also: test_dep_version_conflict.py (the conflict held),
test_deps_resolution_pins.py (the other pins and their lines),
test_deps_enrichment_pypi_fallback.py (the URL's other cases),
tests/extract/lock/test_lock_placeholder_pins.py (the lock readers),
test_deps_placeholders_end_to_end.py (the library, the CLI and the hook).
"""

# pylint: disable=protected-access

from __future__ import annotations

import json
import logging

import pytest
from packaging.specifiers import Specifier

from pitloom.assemble.spdx3._dep_declared_pin import DeclaredPin, _declared_pin
from pitloom.assemble.spdx3._dep_groups import group_dependencies
from pitloom.assemble.spdx3._deps_pin_checks import (
    is_exact_pin_conflict,
    is_placeholder_pin,
    is_real_version,
)
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_LOCK,
    VERSION_FROM_PIN,
    _resolve_version,
)
from pitloom.assemble.spdx3.deps_originator import _resolve_metadata_url
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.pep508 import parse_requirement
from pitloom.core.project import ProjectMetadata
from tests._assembling import build
from tests._claim_entries import file_entry


@pytest.mark.parametrize(
    ("version", "placeholder", "real"),
    [
        ("UNKNOWN", True, False),
        ("unknown", True, False),  # === ignores letter case
        ("UN\u212aNOWN", True, False),  # as packaging folds it
        ("1.16.0", False, True),
        (" ", False, False),
        (None, False, False),
    ],
)
def test_placeholder_pin_and_real_version(
    version: str | None, placeholder: bool, real: bool
) -> None:
    """The ``pin`` row (a declared pin) and the lock's side: a lock version
    that is absent, blank or a placeholder in either row is not real."""
    assert is_placeholder_pin(version) is placeholder
    assert is_real_version(version) is real


def test_the_pin_row_folds_as_packaging_does() -> None:
    """Drift guard: ``packaging`` matches the Kelvin-sign spelling to
    ``===UNKNOWN``, and so does the ``pin`` row."""
    assert Specifier("===UNKNOWN").contains("UN\u212aNOWN", prereleases=True)
    assert is_placeholder_pin("UN\u212aNOWN")


@pytest.mark.parametrize(
    ("dep", "locked", "pinned", "specifier", "dropped"),
    [
        ("six===UNKNOWN", "1.16.0", None, "", "===UNKNOWN"),
        ("six===UNKNOWN", None, "UNKNOWN", "===UNKNOWN", None),  # held
        ("six===UNKNOWN", "UNKNOWN", "UNKNOWN", "===UNKNOWN", None),  # held
        ("six===UNKNOWN,>=1", None, None, ">=1", "===UNKNOWN"),
        ("six===UNKNOWN,==1.16.0", "1.16.0", "1.16.0", "==1.16.0", "===UNKNOWN"),
        ("six==1.16.0,===unknown", "1.16.0", "1.16.0", "==1.16.0", "===unknown"),
        ("six==1.16.0,===unknown", None, "1.16.0", "==1.16.0", "===unknown"),
        ("six===unknown,===UNKNOWN", "1.16.0", None, "", "===UNKNOWN"),
        ("six==1.15.0", "1.16.0", "1.15.0", "==1.15.0", None),  # no placeholder
    ],
    ids=[
        "lock",
        "alone-no-lock",
        "lock-placeholder",
        "range-no-lock",
        "pin-after",
        "pin-before",
        "pin-before-no-lock",
        "two-placeholders",
        "none",
    ],
)
def test_declared_pin_drops_every_placeholder_clause(
    dep: str,
    locked: str | None,
    pinned: str | None,
    specifier: str,
    dropped: str | None,
) -> None:
    """Every placeholder clause is dropped, wherever it stands, when the
    lock is real or another clause remains; the rest decides."""
    declared = _declared_pin(dep, locked)
    assert (declared.pinned, declared.dropped) == (pinned, dropped)
    assert declared.gave_way is (dropped is not None)
    assert declared.req is not None
    assert str(declared.req.specifier) == specifier


@pytest.mark.parametrize(
    ("locked", "expected"),
    [("1.16.0", DeclaredPin(None, None, "===UNKNOWN")), (None, None)],
)
def test_declared_pin_of_an_unparseable_string(
    locked: str | None, expected: DeclaredPin | None
) -> None:
    """A string that does not parse gives way only to a lock's real
    version, and then states no constraint that can be read; with no lock
    its pin is held as read."""
    declared = _declared_pin("six===UNKNOWN; bad @ marker", locked)
    assert declared == (expected or DeclaredPin(None, "UNKNOWN"))


_GAVE_WAY = (
    "PACKAGE=six: declared placeholder pin states no version; kept the locked "
    "'1.16.0', "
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


_PLACEHOLDER = "dependency-pin-conflict/placeholder"


@pytest.mark.parametrize(
    ("dep", "locked", "found", "codes"),
    [
        (
            "six===UNKNOWN,==1.15.0",
            "1.16.0",
            ("1.15.0", VERSION_FROM_PIN),
            ["dependency-pin-conflict", _PLACEHOLDER],
        ),
        (
            "six===UNKNOWN,==1.16.0",
            "1.16.0",
            ("1.16.0", VERSION_FROM_PIN),
            [_PLACEHOLDER],
        ),
        (
            "six==1.16.0,===unknown",
            "1.16.0",
            ("1.16.0", VERSION_FROM_PIN),
            [_PLACEHOLDER],
        ),
        ("six==1.16.0,===unknown", None, ("1.16.0", VERSION_FROM_PIN), [_PLACEHOLDER]),
        (
            "six===UNKNOWN,>=2",
            "1.16.0",
            ("1.16.0", VERSION_FROM_LOCK),
            ["dependency-pin-conflict"],
        ),
        (
            "six===UNKNOWN; bad @ marker",
            "1.16.0",
            ("1.16.0", VERSION_FROM_LOCK),
            ["requirement-invalid", _PLACEHOLDER],
        ),
    ],
    ids=[
        "second-pin",
        "same-pin",
        "pin-first",
        "pin-first-no-lock",
        "range",
        "unparseable",
    ],
)
def test_the_rest_of_the_string_is_read_as_declared(
    dep: str,
    locked: str | None,
    found: tuple[str, str],
    codes: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """With the placeholder dropped, the rest is checked against the lock
    as it would be alone, whatever the clause order; the ``INFO:`` says the
    drop unless the conflict line already says the placeholder gave way."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _resolve_version("six", dep, locked_version=locked) == found
    assert [getattr(r, "pitloom_code", "") for r in caplog.records] == codes


@pytest.mark.parametrize(
    ("dep", "locked", "line"),
    [
        (
            "six==1.16.0,===unknown",
            "1.16.0",
            "PACKAGE=six: declared placeholder pin states no version; kept the "
            "declared '1.16.0', dropped the declared '===unknown'",
        ),
        (
            "six===UNKNOWN,>=1",
            None,
            "PACKAGE=six: declared placeholder pin states no version; dropped "
            "the declared '===UNKNOWN'",
        ),
    ],
    ids=["declared-pin-stands", "rest-read-as-declared"],
)
def test_the_info_says_what_stands(
    dep: str, locked: str | None, line: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The line names what stood: the declared real pin, or nothing (the
    rest of the requirement is read as declared)."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _resolve_version("six", dep, locked_version=locked)
    assert [r.getMessage() for r in caplog.records] == [line]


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


@pytest.mark.parametrize(
    ("locked", "conflict"),
    [("UNKNOWN", False), ("unknown", False), ("2.0", True), ("1.0", False)],
)
def test_a_placeholder_locked_value_is_no_exact_pin_conflict(
    locked: str, conflict: bool
) -> None:
    assert is_exact_pin_conflict(parse_requirement("six==1.0"), "1.0", locked) is (
        conflict
    )


def test_a_hand_built_placeholder_lock_is_no_locked_version(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A hand-built ``locked_dependencies`` (no reader drops its
    placeholder): the declared pin stands with no conflict, and a range
    is not given the version ``UNKNOWN``."""
    project = ProjectMetadata(
        name="demo",
        version="1.0",
        dependencies=["six==1.0", "idna>=1"],
        locked_dependencies=["six===UNKNOWN", "idna===unknown"],
        provenance={"locked_dependencies": file_entry("test.lock")},
    )
    doc = DocumentModel(
        project=project,
        creation_metadata=CreationMetadata(creation_datetime="2026-01-01T00:00:00Z"),
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = json.loads(build(doc, offline=True).to_json())["@graph"]
    packages = {e["name"]: e for e in graph if e.get("type") == "software_Package"}
    assert packages["six"]["software_packageVersion"] == "1.0"
    assert packages["idna"].get("software_packageVersion", "").lower() != "unknown"
    statements = [json.loads(e["statement"]) for e in graph if "statement" in e]
    assert statements  # the annotations were read
    assert all(statement["kind"] != "conflict" for statement in statements)
    assert "dependency-pin-conflict" not in caplog.text


@pytest.mark.parametrize(
    "dependencies",
    [
        ["six===UNKNOWN", "six==1"],
        ["six==1", "Six===unknown"],
        ["six===UNKNOWN", "six===unknown", "six==1"],
    ],
    ids=["placeholder-first", "pin-first", "two-placeholders"],
)
def test_a_held_placeholder_joins_a_siblings_real_pin(
    dependencies: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    """With no lock, a string pinned only to the placeholder gives way to
    a sibling string of the package that pins a real version: one package,
    at ``1``, its version the real pin's, and one ``INFO:``."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        groups = group_dependencies(dependencies, "demo")
    (group,) = groups.groups
    assert (group.canonical_name, group.version) == ("six", "1")
    assert len(group.declared) == len(dependencies)
    assert group.standing is not None and group.standing.dep.endswith("==1")
    (line,) = [r.getMessage() for r in caplog.records]
    assert line.lower().startswith(  # the string's own spelling of the name
        "package=six: declared placeholder pin states no version; kept the "
        "declared '1', dropped the declared '==="
    )


@pytest.mark.parametrize(
    "dependencies", [["six===UNKNOWN"], ["six===UNKNOWN", "six>=1", "idna==3"]]
)
def test_a_held_placeholder_with_no_real_sibling_pin_stands(
    dependencies: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    """No sibling pins a real version (a range does not): the placeholder
    is held in a package of its own, its own standing string, silently."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        groups = group_dependencies(dependencies, "demo")
    (held,) = [g for g in groups.groups if g.version == "UNKNOWN"]
    assert held.standing is not None and held.standing.dep == "six===UNKNOWN"
    assert "dependency-pin-conflict" not in caplog.text


@pytest.mark.parametrize(
    "dep", ["six===UNKNOWN,===unknown", "six===unknown,===UNKNOWN"]
)
def test_two_placeholder_spellings_hold_one_stable_pin(dep: str) -> None:
    """The held pin does not hang on the clause order (or an older
    ``packaging``'s hash order): the text order picks it."""
    declared = _declared_pin(dep, None)
    assert (declared.pinned, declared.dropped) == ("UNKNOWN", None)
    assert _declared_pin(dep, "1.16.0").dropped == "===UNKNOWN"
