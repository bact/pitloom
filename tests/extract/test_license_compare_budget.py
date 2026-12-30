# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How much of the licence files of a package is compared: a count of compares and
of characters, never a time.

See also: test_license_checked_among.py (what is compared with what) and
tests/assemble/test_license_changed_beside_another.py (real texts, on each route).
"""

from __future__ import annotations

import logging
from typing import Any

import pytest

from pitloom.extract import _license_root_changed as changed
from pitloom.extract import _license_text_match
from pitloom.extract._license_root_read import RootLicence, RootRead
from pitloom.extract._license_statement import (
    MATCHED,
    NEAR_MISS,
    NO_MATCH,
    SEVERAL_TEXTS,
    LicenseStatement,
)
from pitloom.extract._license_texts_held import (
    COPIES_CUT,
    FILE_CAP,
    PACKAGE_CAP,
    TOO_MUCH_TEXT,
    CompareBudget,
    checked_among,
    checked_apart,
)
from pitloom.messages.files import Cap
from tests._code_records import coded
from tests.extract.license_statement_rows import comparison, detector_of, row

_FILE = Cap(10, "character", "per-file-license-comparison")
_PACKAGE = Cap(15, "character", "per-package-license-comparison")
_CHANGE = {
    "kind": "missing",
    "place": "inside",
    "start": None,
    "end": None,
    "file_text": None,
    "file_words": None,
    "license_text": "not",
    "copyright": False,
    "accepted": None,
    "open": None,
}


def test_a_file_takes_from_its_package_too() -> None:
    package = CompareBudget(_PACKAGE)
    first, second = (CompareBudget(_FILE, part_of=package) for _ in range(2))
    assert first.take(10) and not first.take(1)
    assert second.take(5) and not second.take(1)
    assert (first.reached, second.reached) == (_FILE, _PACKAGE)
    assert CompareBudget(_FILE).reached is None


@pytest.mark.parametrize("compare", [checked_among, checked_apart])
def test_no_compare_past_the_budget(compare: Any) -> None:
    """A text of 10 characters, three licences: the first round costs 40."""
    detector: Any = detector_of([row("MIT")])
    detector.compare.return_value = {**comparison([_CHANGE]), "start": 0, "end": 1}
    for limit in range(0, 45, 5):
        detector.compare.reset_mock()
        budget = CompareBudget(Cap(limit, "character", "x"))
        found = compare(detector, "aaaaaaaaaa", "ISC", ["MIT", "Zlib"], budget)
        # each other text has one character cut, an empty line put for it
        assert detector.compare.call_count <= limit // 10
        assert budget.reached is not None
        assert found.is_changed or found.problem == TOO_MUCH_TEXT


def _several(text: str, name: str, package: str | None = None) -> RootRead:
    statement = LicenseStatement(
        name, MATCHED, SEVERAL_TEXTS, path=name, candidates=("MIT", "Zlib")
    )
    licence = RootLicence(text, "")
    return RootRead(statement, licence, name, text, None, package=package)


@pytest.fixture(name="detector")
def _detector(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Every licence stands changed at the start of any text."""
    detector: Any = detector_of([row("MIT")], ["MIT", "Zlib"])
    detector.compare.return_value = {**comparison([_CHANGE]), "start": 0, "end": 9}
    monkeypatch.setattr(_license_text_match, "_detector", lambda **_: detector)
    return detector


@pytest.mark.parametrize("package", [None, "demo"])
def test_the_compares_of_a_package_are_bounded(
    detector: Any, package: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    """32 files at the size cap, each with a stated text that looks changed."""
    size = 250_000
    files = [
        _several(f"{n:02} " + "x" * size, f"LICENSE.{n}", package) for n in range(32)
    ]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = changed.with_changed_texts(files, ["MIT AND ISC"])
    assert detector.compare.call_count <= PACKAGE_CAP.limit // size
    per_file = 2 * (COPIES_CUT + 1) * 3 * size
    assert FILE_CAP.limit < per_file
    past = [read for read in found if read.over_cap is not None]
    assert past and past[-1].over_cap is PACKAGE_CAP
    assert {read.statement.outcome for read in found} <= {NEAR_MISS, SEVERAL_TEXTS}
    said = [message for code, message in coded(caplog) if code == "over-cap"]
    assert len(said) == len(past)
    subject = "FILE=" if package is None else "PACKAGE=demo FILE="
    assert all(line.startswith(f"{subject}LICENSE.") for line in said)


@pytest.mark.parametrize(
    ("outcome", "named"),
    [(NO_MATCH, []), (NO_MATCH, ["LicenseRef-Acme"]), (NEAR_MISS, ["MIT"])],
    ids=["none-stated", "not-listed", "near-already"],
)
def test_nothing_is_compared_when_no_text_is_looked_for(
    detector: Any, outcome: Any, named: list[str]
) -> None:
    statement = LicenseStatement("L", MATCHED, outcome, path="L", candidates=("MIT",))
    read = RootRead(statement, RootLicence("text", ""), "L", "text", None)
    assert changed.with_changed_texts([read], named) == [read]
    detector.compare.assert_not_called()
