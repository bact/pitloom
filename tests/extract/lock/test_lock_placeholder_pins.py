# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A placeholder version in a lock file (``six===UNKNOWN``) names no
release: the pin readers drop it, silently, so it is never a candidate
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


@pytest.mark.parametrize(
    ("pins", "expected"),
    [
        ([("six", "===", "UNKNOWN"), ("six", "==", "1.16.0")], ["six==1.16.0"]),
        ([("six", "==", "1.16.0"), ("six", "===", "unknown")], ["six==1.16.0"]),
        ([("six", "===", "UNKNOWN"), ("idna", "==", "3.7")], ["idna==3.7"]),
        ([("six", "===", "UN\u212aNOWN")], []),
        ([("six", "===", "UNKNOWN-1")], ["six===UNKNOWN-1"]),
    ],
    ids=["first", "last", "alone-beside-other", "kelvin", "not-the-word"],
)
def test_resolve_pinned_dependencies_drops_a_placeholder_pin(
    pins: list[tuple[str, str, str]],
    expected: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A placeholder version names no release: never a candidate, so it
    neither conflicts with a real pin nor stands alone, and nothing is
    said (value-strength.md, rule 2: "UNKNOWN never conflicts")."""
    with caplog.at_level(logging.DEBUG):
        assert resolve_pinned_dependencies(pins, "test.lock") == expected
    assert not caplog.records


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
    it pins nothing; the file is still read, silently."""
    (tmp_path / "requirements.txt").write_bytes(content.encode())
    with caplog.at_level(logging.DEBUG):
        assert extract_pinned_requirements_dependencies(tmp_path) == expected
    assert not caplog.records
