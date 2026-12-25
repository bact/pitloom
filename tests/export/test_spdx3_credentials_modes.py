# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The two ``url-credentials`` modes of
:func:`pitloom.export._spdx3_credentials.check_graph_credentials`: ``warn``
(the default) writes a value holding a credential with one ``WARNING:``,
``refuse`` refuses the SBOM; a value accepted by its fingerprint is the
quieter ``accepted`` line in either mode. One test per side of each
``mode and not accepted``.

See also: tests/export/test_spdx3_credentials.py (the ``refuse`` mode in
depth) and tests/test_credential_surfaces.py (every surface).
"""

from __future__ import annotations

import copy
import json
import logging
from datetime import datetime, timezone
from typing import Any

import pytest
from spdx_python_model.bindings.v3_0_1 import model as spdx_model

from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    find_graph_credentials,
)
from pitloom.export._spdx3_credentials._check import _raw_written
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import code_of

_SECRET = "S3CRET"
_URL = f"https://u:{_SECRET}@h.example/x"
_OTHER = f"{_URL}/other"
_WRITTEN = "credentials-unsafe/written"
_ACCEPTED = "credentials-unsafe/accepted"
_REFUSED = "credentials-unsafe/refused"


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(r, CODE_ATTR, "") for r in caplog.records]


def _policy(refuse: bool, accepted: bool) -> CredentialPolicy:
    entries = frozenset([fingerprint(_URL)] if accepted else [])
    return CredentialPolicy(accepted=entries, refuse=refuse)


@pytest.mark.parametrize(
    ("refuse", "accepted", "codes"),
    [
        (False, False, [_WRITTEN]),
        (False, True, [_ACCEPTED]),
        (True, False, [_REFUSED]),
        (True, True, [_ACCEPTED]),
    ],
    ids=["warn", "warn-accepted", "refuse", "refuse-accepted"],
)
def test_the_mode_and_the_acceptance_decide_what_is_said(
    refuse: bool, accepted: bool, codes: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    graph = [{"spdxId": "urn:a", "software_homePage": _URL}]
    before = copy.deepcopy(graph)
    with caplog.at_level(logging.WARNING):
        if refuse and not accepted:
            with pytest.raises(ValueError) as caught:
                check_graph_credentials(graph, _policy(refuse, accepted))
            assert code_of(caught.value) == _REFUSED
        else:
            check_graph_credentials(graph, _policy(refuse, accepted))
    assert _codes(caplog) == codes and graph == before
    assert _SECRET not in caplog.text


def test_the_warn_mode_names_the_place_and_fingerprint_of_each_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = [
        {"spdxId": "urn:a", "software_homePage": _URL},
        {"spdxId": "urn:b", "software_downloadLocation": _OTHER},
    ]
    with caplog.at_level(logging.WARNING):
        check_graph_credentials(graph, CredentialPolicy())
    assert _codes(caplog) == [_WRITTEN, _WRITTEN]
    first, second = caplog.messages
    assert f"(urn:a /software_homePage, {fingerprint(_URL)})" in first
    assert f"(urn:b /software_downloadLocation, {fingerprint(_OTHER)})" in second
    assert all(r.levelno == logging.WARNING for r in caplog.records)


def test_the_warn_mode_writes_one_value_accepted_and_warns_of_the_other(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = [{"spdxId": "urn:a", "software_homePage": _URL, "build_buildType": _OTHER}]
    with caplog.at_level(logging.WARNING):
        check_graph_credentials(graph, _policy(refuse=False, accepted=True))
    assert _codes(caplog) == [_ACCEPTED, _WRITTEN]
    assert fingerprint(_OTHER) in caplog.messages[1]


@pytest.mark.parametrize("refuse", [False, True], ids=["warn", "refuse"])
def test_a_weak_value_is_only_warned_of_in_either_mode(
    refuse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [{"software_downloadLocation": "https://h/x?code=ABC"}]
    with caplog.at_level(logging.WARNING):
        check_graph_credentials(graph, CredentialPolicy(refuse=refuse))
    assert _codes(caplog) == ["credentials-unsafe"]


@pytest.mark.parametrize(
    ("url", "code", "level"),
    [
        ("https://h/x?code=***", "credentials-unsafe/masked", logging.INFO),
        ("https://h/x?code=***#k_key=***", "credentials-unsafe/masked", logging.INFO),
        ("https://h/x?code=***&k_key=AB", "credentials-unsafe", logging.WARNING),
        ("https://h/x?code=", "credentials-unsafe", logging.WARNING),
        ("https://h/x?code=%2A%2A%2A", "credentials-unsafe", logging.WARNING),
        ("ssh://git@h/x", "credentials-unsafe", logging.WARNING),
    ],
    ids=["masked", "both-masked", "one-unmasked", "empty", "encoded", "account"],
)
def test_a_weak_value_written_masked_is_said_masked(
    url: str, code: str, level: int, caplog: pytest.LogCaptureFixture
) -> None:
    """Owner ruling R-05 (2026-12-21): a weak parameter whose every value
    is written ``***`` (a base model's ``code`` or ``model_key``) is said
    masked in the SBOM, once per value; one written as it is keeps the
    line saying so."""
    graph = [
        {"spdxId": "urn:a", "software_downloadLocation": url},
        {"spdxId": "urn:b", "software_homePage": url},
    ]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        check_graph_credentials(graph, CredentialPolicy())
    assert [(_codes(caplog), r.levelno) for r in caplog.records] == [([code], level)]
    masked = code.endswith("/masked")
    assert ("states its value masked" in caplog.messages[0]) is masked
    assert ("states it as written" in caplog.messages[0]) is not masked


def test_two_weak_values_shown_alike_are_said_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The weak line names no element: two values masked alike would say
    one line twice, word for word."""
    graph = [
        {"spdxId": "urn:a", "software_downloadLocation": "https://h/x?code=ABC"},
        {"spdxId": "urn:b", "software_downloadLocation": "https://h/x?code=XYZ"},
        {"spdxId": "urn:c", "software_downloadLocation": "https://h/y?code=ABC"},
    ]
    with caplog.at_level(logging.WARNING):
        check_graph_credentials(graph, CredentialPolicy())
    assert _codes(caplog) == ["credentials-unsafe"] * 2
    assert len(set(caplog.messages)) == 2


def _stated(value: str) -> dict[str, Any]:
    """An annotation whose enrichment statement states *value*."""
    statement = {
        "schema": ENRICHMENT_SCHEMA_URL,
        "field": {"license": {"value": value}},
    }
    return {
        "spdxId": "urn:s",
        "type": "Annotation",
        "contentType": "application/json",
        "statement": json.dumps(statement),
    }


_X = "https://h/x?code="


@pytest.mark.parametrize(
    ("locator", "other", "level"),
    [
        (f"{_X}***", {"description": f"see {_X}ABC, the model"}, logging.WARNING),
        (f"{_X}***", {"name": f"{_X}ABC"}, logging.WARNING),
        (f"{_X}***", _stated(f" {_X}ABC "), logging.WARNING),
        (
            "https://h/x%E2%80%AE?code=***",
            _stated("https://h/x\\u202e?code=ABC"),
            logging.WARNING,
        ),
        (f"{_X}***&code=***", {"description": f"{_X}***&code=ABC"}, logging.WARNING),
        (f"{_X}***", {"description": f"see {_X}***, the model"}, logging.INFO),
        (
            f"{_X}***",
            {"description": "https://h/y?code=ABC https://h/x?id=1"},
            logging.INFO,
        ),
        (f"{_X}***&code=***", {"description": f"{_X}***&code=***"}, logging.INFO),
        (
            f"{_X}***",
            {"description": f"{_X}*** https://h/y?code=ABC"},
            logging.INFO,
        ),
    ],
    ids=[
        "prose",
        "name",
        "padded-statement",
        "escaped-statement",
        "second-value",
        "prose-masked",
        "other-address",
        "both-masked",
        "masked-beside-other-address",
    ],
)
def test_a_masked_value_another_string_states_is_said_as_written(
    locator: str,
    other: dict[str, Any],
    level: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A locator's ``code`` masked is said masked only when no string of
    the SBOM, prose and statement text included, states that address with
    a value there; else it is the one line, the warning, whatever white
    space or display escape tells the two spellings apart."""
    graph = [{"spdxId": "urn:a", "software_homePage": locator}, other]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        check_graph_credentials(graph, CredentialPolicy())
    assert [r.levelno for r in caplog.records] == [level]
    masked = level == logging.INFO
    assert (_codes(caplog) == ["credentials-unsafe/masked"]) is masked
    assert ("ABC" in caplog.text) is False


_D = "https://h/d?"
_MASKED = "credentials-unsafe/masked"
_WEAK = "credentials-unsafe"


def _homepages(*urls: str) -> list[dict[str, Any]]:
    return [
        {"spdxId": f"urn:{i}", "software_homePage": url} for i, url in enumerate(urls)
    ]


@pytest.mark.parametrize(
    ("graph", "codes"),
    [
        (_homepages(f"{_D}code=***&id=1", f"{_D}code=***&id=2"), [_MASKED] * 2),
        (
            _homepages(f"{_D}id=1&code=***&x=1", f"{_D}id=1&code=***&x=2"),
            [_MASKED] * 2,
        ),
        (_homepages(f"{_D}code=***", f"{_D}code=***&id=2"), [_MASKED] * 2),
        (
            [
                *_homepages(f"{_D}code=***&id=1"),
                {"description": f"see {_D}code=***, or the page"},
            ],
            [_MASKED],
        ),
        (
            [
                *_homepages(f"{_D}code=***&id=1", f"{_D}code=***&id=2"),
                {"description": f"from {_D}code=SECA&id=1"},
            ],
            [_WEAK, _MASKED],
        ),
    ],
    ids=["two-addresses", "shared-text", "prefix", "prose-mask", "beside-a-value"],
)
def test_another_mask_at_one_address_is_no_value(
    graph: list[dict[str, Any]], codes: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    """Another locator's ``***``, or prose quoting one, states no value of
    an address: only a value there makes a masked locator said as
    written."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        check_graph_credentials(graph, CredentialPolicy())
    assert _codes(caplog) == codes
    assert "SECA" not in caplog.text


def test_many_masked_locators_over_a_large_graph() -> None:
    """A few hundred masked locators beside prose that states every other
    one's value: each is said as it is, the rest masked."""
    count = 300
    graph: list[dict[str, Any]] = _homepages(
        *(f"https://h/{i:04d}?code=***&id={i}" for i in range(count))
    )
    prose = " ".join(f"https://h/{i:04d}?code=V{i}&id={i}" for i in range(0, count, 2))
    graph.append({"spdxId": "urn:d", "description": "x" * 50_000 + prose})
    found = find_graph_credentials(graph)
    raw = _raw_written(graph, [f.value for f in found if f.finding.weak])
    assert raw == {f"https://h/{i:04d}?code=***&id={i}" for i in range(0, count, 2)}


def test_a_stale_fingerprint_is_said_in_the_warn_mode_too(
    caplog: pytest.LogCaptureFixture,
) -> None:
    stale = fingerprint("https://u:p@elsewhere.example/")
    policy = CredentialPolicy(accepted=frozenset([stale]))
    with caplog.at_level(logging.WARNING):
        check_graph_credentials([{"software_homePage": _URL}], policy)
    assert _codes(caplog) == ["option-no-effect", _WRITTEN]


def test_the_exporter_writes_in_the_warn_mode_by_default(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A call site that forgets the run's policy warns, never fails."""
    exporter = Spdx3JsonExporter()
    exporter.add_package(
        spdx_model.software_Package(
            spdxId="urn:a#P",
            name="p",
            software_homePage=_URL,
            creationInfo=spdx_model.CreationInfo(
                specVersion="3.0.1",
                created=datetime(2026, 1, 1, tzinfo=timezone.utc),
                createdBy=["urn:agent"],
            ),
        )
    )
    with caplog.at_level(logging.WARNING):
        text = exporter.to_json()
    assert f'"{_URL}"' in text and _codes(caplog) == [_WRITTEN]


@pytest.mark.parametrize(
    ("one", "two", "refuse"),
    [
        ({}, {}, False),
        ({"refuse": True}, {}, True),
        ({}, {"refuse": True}, True),
        ({"refuse": True}, {"refuse": True}, True),
    ],
    ids=["neither", "self", "other", "both"],
)
def test_union_and_inheriting_refuse_when_either_does(
    one: dict[str, Any], two: dict[str, Any], refuse: bool
) -> None:
    """A flag turns refusal on, never off; a project the fragment merges into
    that refuses makes the fragment refuse too."""
    first, second = CredentialPolicy(**one), CredentialPolicy(**two)
    assert first.union(second).refuse is refuse
    assert first.inheriting(second).refuse is refuse
