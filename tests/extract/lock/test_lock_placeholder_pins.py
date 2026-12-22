# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A placeholder version in a lock file (``six===UNKNOWN``) names no
release: the pin readers drop it, with one ``INFO:`` per package
(``dependency-pin-conflict/placeholder``), so it is never a candidate
beside a real pin and no locked version alone (value-strength.md, rule
2; ruled 2026-12-22, "UNKNOWN never conflicts").

See also: test_common.py and test_requirements.py (the other pins),
tests/assemble/test_deps_placeholders.py (the declared side, end to end).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.extract.lock.common import resolve_pinned_dependencies
from pitloom.extract.lock.requirements import (
    extract_pinned_requirements_dependencies,
)


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Every captured line, with its code."""
    return [
        f"{r.levelname}: {r.getMessage()} [{getattr(r, 'pitloom_code', '')}]"
        for r in caplog.records
    ]


def _dropped(file: str, pin: str, package: str = "six") -> str:
    """The ``INFO:`` line that *file*'s placeholder *pin* was dropped."""
    return (
        f"INFO: FILE={file} PACKAGE={package}: locked pin states no version; "
        f"dropped the locked '{pin}' [dependency-pin-conflict/placeholder]"
    )


_UNKNOWN = ("six", "===", "UNKNOWN")


@pytest.mark.parametrize(
    ("pins", "expected", "pin"),
    [
        ([_UNKNOWN, ("six", "==", "1.16.0")], ["six==1.16.0"], "===UNKNOWN"),
        (
            [("six", "==", "1.16.0"), ("six", "===", "unknown")],
            ["six==1.16.0"],
            "===unknown",
        ),
        ([_UNKNOWN, ("idna", "==", "3.7")], ["idna==3.7"], "===UNKNOWN"),
        ([("six", "===", "UN\u212aNOWN")], [], "===UN\u212aNOWN"),
        ([_UNKNOWN, ("Six", "===", "unknown")], [], "===UNKNOWN"),
        ([("six", "UNKNOWN")], [], "==UNKNOWN"),
        ([("six", "===", "UNKNOWN-1")], ["six===UNKNOWN-1"], None),
    ],
    ids=["first", "last", "beside-other", "kelvin", "twice", "pair", "not-the-word"],
)
def test_resolve_pinned_dependencies_drops_a_placeholder_pin(
    pins: list[tuple[str, str] | tuple[str, str, str]],
    expected: list[str],
    pin: str | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A placeholder version names no release: never a candidate, so it
    neither conflicts with a real pin nor stands alone (value-strength.md,
    rule 2: "UNKNOWN never conflicts"); one ``INFO:`` per package says so,
    the pin as written."""
    with caplog.at_level(logging.DEBUG):
        assert resolve_pinned_dependencies(pins, "test.lock") == expected
    assert _lines(caplog) == ([] if pin is None else [_dropped("test.lock", pin)])


@pytest.mark.platform
@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("six===UNKNOWN\nsix==1.16.0\n", ["six==1.16.0"]),
        ("six===UNKNOWN\nidna==3.7\n", ["idna==3.7"]),
        ("six===unknown\n", []),
    ],
    ids=["beside-a-real-pin", "beside-another-package", "alone"],
)
def test_a_placeholder_pin_is_no_locked_version(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    content: str,
    expected: list[str],
) -> None:
    """``six===UNKNOWN`` names no release: it is no candidate, so a real
    ``1.16.0`` beside it stands with no ``lock-entry-conflict``, and alone
    it pins nothing; the file is still read, with one ``INFO:``."""
    (tmp_path / "requirements.txt").write_bytes(content.encode())
    with caplog.at_level(logging.DEBUG):
        assert extract_pinned_requirements_dependencies(tmp_path) == expected
    pin = content.split("\n", 1)[0].removeprefix("six")
    assert _lines(caplog) == [_dropped("requirements.txt", pin)]
