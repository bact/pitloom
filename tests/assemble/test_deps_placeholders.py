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

import logging

import pytest
from packaging.specifiers import Specifier

from pitloom.assemble.spdx3._deps_pin_checks import is_placeholder_pin, is_real_version
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_LOCK,
    VERSION_FROM_PIN,
    DeclaredPin,
    _declared_pin,
    _resolve_version,
)
from pitloom.assemble.spdx3.deps_originator import _resolve_metadata_url


@pytest.mark.parametrize(
    ("version", "placeholder", "real"),
    [
        ("UNKNOWN", True, False),
        # === ignores letter case, as packaging folds it; a lock's version
        # reads the version row (exact case): the readers drop these first.
        ("unknown", True, True),
        ("UN\u212aNOWN", True, True),
        ("1.16.0", False, True),
        (" ", False, False),
        (None, False, False),
    ],
)
def test_placeholder_pin_and_real_version(
    version: str | None, placeholder: bool, real: bool
) -> None:
    """The ``pin`` row (a declared pin) and the lock's side: a lock version
    that is absent, blank or the placeholder ``UNKNOWN`` is not real."""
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
