# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency's placeholders: a pin ``six===UNKNOWN`` against the lock's
real version is no claim, so the lock's version stands, with no conflict
and no line (value-strength.md, rule 2; ruled 2026-12-22, "UNKNOWN never
conflicts"); a URL ``UNKNOWN`` is no URL (the ``url`` row, rule 4).

See also: test_dep_version_conflict.py (the conflict held),
test_deps_resolution_pins.py (the other pins and their lines),
test_deps_enrichment_pypi_fallback.py (the URL's other cases).
"""

# pylint: disable=protected-access

from __future__ import annotations

import logging

import pytest

from pitloom.assemble.spdx3._deps_pin_checks import is_placeholder_pin, pin_gives_way
from pitloom.assemble.spdx3.deps_installed import (
    VERSION_FROM_LOCK,
    VERSION_FROM_PIN,
    _declared_pin,
    _resolve_version,
)
from pitloom.assemble.spdx3.deps_originator import _resolve_metadata_url


@pytest.mark.parametrize(
    ("pinned", "locked", "way"),
    [
        ("UNKNOWN", "1.16.0", True),
        ("unknown", "1.16.0", True),  # === ignores letter case
        ("1.15.0", "1.16.0", False),  # only the pin not a placeholder
        ("UNKNOWN", "UNKNOWN", False),  # only the lock not real
        ("UNKNOWN", None, False),  # no lock
        ("UNKNOWN", " ", False),
        (None, "1.16.0", False),
    ],
)
def test_pin_gives_way(pinned: str | None, locked: str | None, way: bool) -> None:
    assert pin_gives_way(pinned, locked) is way
    assert is_placeholder_pin(pinned) is (pinned in ("UNKNOWN", "unknown"))


@pytest.mark.parametrize(
    ("dep", "pinned", "specifier"),
    [
        ("six===UNKNOWN", None, ""),
        ("six===UNKNOWN,>=1", None, ">=1"),
        ("six===UNKNOWN,==1.15.0", "1.15.0", "==1.15.0"),
        ("six==1.15.0", "1.15.0", "==1.15.0"),  # no placeholder: unchanged
    ],
)
def test_declared_pin_drops_the_placeholder_clause(
    dep: str, pinned: str | None, specifier: str
) -> None:
    req, found = _declared_pin(dep, "1.16.0")
    assert found == pinned
    assert req is not None
    assert str(req.specifier) == specifier


def test_declared_pin_of_an_unparseable_string() -> None:
    """A string that does not parse states no constraint that can be
    read once its placeholder pin gives way."""
    assert _declared_pin("six===UNKNOWN; bad @ marker", "1.16.0") == (None, None)


@pytest.mark.parametrize("dep", ["six===UNKNOWN", "six===unknown"])
def test_the_lock_stands_over_a_placeholder_pin_silently(
    dep: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = _resolve_version("six", dep, locked_version="1.16.0")
    assert found == ("1.16.0", VERSION_FROM_LOCK)
    assert not caplog.records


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
    lock as it would be alone: one line each."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert _resolve_version("six", dep, locked_version="1.16.0") == found
    codes = [getattr(record, "pitloom_code", "") for record in caplog.records]
    assert len(codes) == 1
    assert code in codes[0]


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
