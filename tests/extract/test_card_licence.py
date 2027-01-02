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
from pitloom.extract.card_licence import CardLicences, OtherLicence, card_licences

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
            assert card_licences({"license": value}, "c.md") == expected
    assert caplog.messages == ([f"FILE=c.md: {said}"] if said else [])


_LINK = "https://acme.example/LICENSE"
_AT = "#/license"
_AT_NAME = (_AT, "#/license_name")
_AT_BOTH = (*_AT_NAME, "#/license_link")
_ACME_LINK = f"Acme ({_LINK})"


@pytest.mark.parametrize(
    ("value", "name", "link", "texts", "pointers", "vague"),
    [
        (["mit", "other"], "Acme", None, ("mit", "Acme"), (_AT, _AT_NAME), None),
        (["mit", "other"], "Acme", _LINK, ("mit", _ACME_LINK), (_AT, _AT_BOTH), None),
        (["Other", "mit"], "Acme", None, ("Acme", "mit"), (_AT_NAME, _AT), None),
        (["other", "mit", "OTHER"], "Acme", None, ("Acme", "mit"), None, None),
        (["mit", "other", "unknown"], "Acme", None, ("mit", "Acme"), None, "unknown"),
        # a name that is an SPDX licence, with a link that is none
        (["mit", "other"], "ISC", _LINK, ("mit", "ISC"), (_AT, _AT_NAME), None),
        # the list states that licence itself
        (["mit", "other"], "MIT License", None, ("mit",), (_AT,), None),
        (["other", "mit"], "MIT", None, ("mit",), (_AT,), None),
        (["other", "MIT"], "MIT", None, ("MIT",), (_AT,), None),
        # the list states the name: once, with its link
        (["acme", "other"], "Acme", _LINK, (_ACME_LINK,), (_AT_BOTH,), None),
        (["other", "acme"], "Acme", _LINK, (_ACME_LINK,), (_AT_BOTH,), None),
        (["other", "acme"], "Acme", None, ("acme",), (_AT,), None),
        # a link that reads as another licence than the name
        (
            ["mit", "other"],
            "MIT",
            "https://www.apache.org/licenses/LICENSE-2.0",
            ("mit", "MIT (https://www.apache.org/licenses/LICENSE-2.0)"),
            (_AT, _AT_BOTH),
            None,
        ),
        (["mit", "other"], "Acme", "LICENSE", ("mit", "Acme (LICENSE)"), None, None),
        # no name: left out as it was
        (["mit", "other"], None, _LINK, ("mit",), (_AT,), "other"),
        (["mit", "other"], " ", _LINK, ("mit",), (_AT,), "other"),
        (["mit", "other"], "other", _LINK, ("mit",), (_AT,), "other"),
        (["mit", "other"], "custom", _LINK, ("mit",), (_AT,), "other"),
        (["mit", "other"], "NOASSERTION", _LINK, ("mit",), (_AT,), "other"),
        ("other", "see LICENSE", _LINK, (), (), "other"),
        # the one licence of the card
        ("other", "Acme", _LINK, (_ACME_LINK,), (_AT_BOTH,), None),
        (["other"], "Acme", _LINK, (_ACME_LINK,), (_AT_BOTH,), None),
        (["other", "unknown"], "Acme", _LINK, (_ACME_LINK,), (_AT_BOTH,), "unknown"),
        (["other", "NOASSERTION"], "Acme", None, ("Acme",), None, "NOASSERTION"),
        # no other: the name is not read
        (["mit", "unknown"], "Acme", _LINK, ("mit",), (_AT,), "unknown"),
        (["mit", "isc"], "Acme", _LINK, ("mit", "isc"), (_AT, _AT), None),
    ],
    ids=str,
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_name_of_an_other(
    value: object,
    name: str | None,
    link: str | None,
    texts: tuple[str, ...],
    pointers: tuple[object, ...] | None,
    vague: str | None,
) -> None:
    card = {"license": value, "license_name": name, "license_link": link}
    found = card_licences(card, "c.md")
    assert (found.texts, found.vague) == (texts, vague)
    if pointers is not None:
        assert tuple(at for _, at in found.stated) == pointers


@pytest.mark.parametrize(
    ("name", "link", "texts", "key"),
    [
        (3, _LINK, ("mit",), "license_name"),
        (["Acme", "Foo"], None, ("mit",), "license_name"),
        ("Acme", 7, ("mit", "Acme"), "license_link"),
    ],
    ids=str,
)
def test_a_name_or_link_that_is_no_text_is_said(
    name: object,
    link: object,
    texts: tuple[str, ...],
    key: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    card = {"license": ["mit", "other"], "license_name": name, "license_link": link}
    for _ in range(2):  # said once per card
        assert card_licences(card, "c.md").texts == texts
    said = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert said == [f"FILE=c.md: model card {key} is not a text; not read"]


def test_what_an_other_is_named() -> None:
    card = {"license": ["mit", "other"], "license_name": "Acme", "license_link": _LINK}
    assert card_licences(card, "c.md").other == OtherLicence(
        _ACME_LINK, "Acme", _AT_BOTH
    )


def test_the_licences_after_the_first() -> None:
    assert CardLicences(("mit",)).further is None
    assert CardLicences(("mit", "isc")).further == FurtherLicences(
        ("isc",), "model card"
    )


def test_an_object_repeated_by_aliases_is_read_once() -> None:
    texts = ["mit"]
    assert card_licences({"license": [texts, *["isc"] * 9]}, "c.md").texts == ("isc",)
