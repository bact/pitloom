# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a model card's ``license`` states, whatever its shape.

See also: tests/assemble/test_card_licence_list.py (the SBOM).
"""

from __future__ import annotations

import logging

import pytest

from pitloom.core.dataset_metadata import FurtherLicences
from pitloom.extract.card_licence import CardLicences, card_licences

_SHAPE = "model card license is not a text; no license read from it"


def _passed(value: str, instead: str) -> str:
    return f"license: {value!r} names no SPDX licence; passed over for {instead}"


def _left_out(number: int) -> str:
    return f"model card license lists {number} item(s) that are no text; left out"


@pytest.mark.parametrize(
    ("value", "expected", "said"),
    [
        (None, CardLicences(), None),
        ([], CardLicences(), None),
        (["", None], CardLicences(), None),
        (" mit ", CardLicences(("mit",)), None),
        (["mit"], CardLicences(("mit",)), None),
        (["mit", "apache-2.0"], CardLicences(("mit", "apache-2.0")), None),
        (["mit", "MIT", "mit"], CardLicences(("mit",)), None),
        (["mit", "MIT License"], CardLicences(("mit",)), None),
        ("other", CardLicences((), "other"), None),
        (["Other", "custom"], CardLicences((), "Other"), None),
        (["other", "unknown"], CardLicences((), "unknown"), None),
        (["unknown", "other"], CardLicences((), "unknown"), None),
        (["other", "mit"], CardLicences(("mit",), "other"), _passed("other", "mit")),
        (
            ["mit", "unknown", "isc"],
            CardLicences(("mit", "isc"), "unknown"),
            _passed("unknown", "mit, isc"),
        ),
        (
            # the last is another object, as a card's reader makes it
            ["other", "mit", "unknown", "".join(("oth", "er"))],
            CardLicences(("mit",), "other, unknown"),
            _passed("other, unknown", "mit"),
        ),
        ("NOASSERTION", CardLicences(("NOASSERTION",)), None),
        (
            ["noassertion", "mit"],
            CardLicences(("mit",), "noassertion"),
            _passed("noassertion", "mit"),
        ),
        ("Proprietary", CardLicences(("Proprietary",)), None),
        (["mit", "proprietary"], CardLicences(("mit", "proprietary")), None),
        (["NOASSERTION", "other"], CardLicences(("NOASSERTION",), "other"), None),
        (3, CardLicences(), _SHAPE),
        ([True], CardLicences(), _SHAPE),
        ({"a": "mit"}, CardLicences(), _SHAPE),
        (["mit", 3, ["isc"], "isc"], CardLicences(("mit", "isc")), _left_out(2)),
    ],
    ids=str,
)
def test_what_a_card_states(
    value: object,
    expected: CardLicences,
    said: str | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for _ in range(2):  # said once per card
            assert card_licences(value, "c.md") == expected
    assert caplog.messages == ([f"FILE=c.md: {said}"] if said else [])


def test_the_licences_after_the_first() -> None:
    assert CardLicences(("mit",)).further is None
    assert CardLicences(("mit", "isc")).further == FurtherLicences(
        ("isc",), "model card"
    )


def test_an_object_repeated_by_aliases_is_read_once() -> None:
    texts = ["mit"]
    assert card_licences([texts, *["isc"] * 9], "c.md").texts == ("isc",)
