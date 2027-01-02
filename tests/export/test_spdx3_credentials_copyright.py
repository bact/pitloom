# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A URL with a credential in the copyright notices of a file or a package is
told of or refused as in any other field, and the SBOM states them unchanged.

See also: test_spdx3_credentials_every_string.py (every string field).
"""

from __future__ import annotations

import copy
import json
import logging
from typing import Any

import pytest

from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_credentials._find import find_graph_credentials

_NOTICE = "2020 Foo https://u:made-up@h.example/x <jane@h.example>"
_NOTICES = f"2019 Bar https://bar.example, Jane <jane@bar.example>\n{_NOTICE}"
_SHOWN = "URL=https://***:***@h.example/x: "


def _file(text: str) -> dict[str, Any]:
    return {"type": "software_File", "spdxId": "urn:f", "software_copyrightText": text}


def _said(
    graph: list[dict[str, Any]],
    policy: CredentialPolicy,
    caplog: pytest.LogCaptureFixture,
    *,
    every_string: bool = False,
) -> list[str]:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        stated = mask_graph_values(graph)
        check_graph_credentials(graph, policy, every_string=every_string, stated=stated)
    return [record.getMessage() for record in caplog.records]


@pytest.mark.parametrize("every_string", [False, True], ids=["own", "given"])
@pytest.mark.parametrize("text", [_NOTICE, _NOTICES], ids=["one-line", "lines"])
def test_a_url_in_a_notice_is_one_line_and_stays(
    text: str, every_string: bool, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_file(text), {**_file(text), "spdxId": "urn:g"}]
    before = copy.deepcopy(graph)
    (line,) = _said(graph, CredentialPolicy(), caplog, every_string=every_string)
    assert line.startswith(_SHOWN) and "(urn:f /software_copyrightText, " in line
    assert graph == before


def test_a_url_in_a_notice_is_refused_or_accepted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with pytest.raises(ValueError, match="1 URL value"):
        _said([_file(_NOTICE)], CredentialPolicy(refuse=True), caplog)
    caplog.clear()
    accepted = frozenset({fingerprint(_NOTICE)})
    policy = CredentialPolicy(refuse=True, accepted=accepted)
    (line,) = _said([_file(_NOTICE)], policy, caplog)
    assert line.startswith(_SHOWN) and " accepts; " in line


@pytest.mark.parametrize("every_string", [False, True], ids=["own", "given"])
@pytest.mark.parametrize(
    "text",
    [
        "2020 Foo https://h.example, Jane <jane@h.example>",
        "2020 Foo (https://h.example) jane@h.example",
        "2021 Jane: jane@h.example\n2022 Bob:bob@h.example",
        "2020 The Foo Authors (ssh://git@h.example/foo)",
        "2020 https://h.example/@jane",
        "2020 Jane Doe:jane@h.example:80",
        "NOASSERTION",
    ],
    ids=["comma", "brackets", "colon", "account", "path", "port", "none"],
)
def test_a_notice_with_addresses_alone_says_nothing(
    text: str, every_string: bool
) -> None:
    graph = [_file(text)]
    found = find_graph_credentials(graph, every_string=every_string)
    assert not [item for item in found if not item.finding.weak]


def test_a_statement_that_copies_a_notice_is_read_alike(
    caplog: pytest.LogCaptureFixture,
) -> None:
    record = {
        "schema": f"{SCHEMA_BASE}fields/1",
        "fields": {"copyright_text": {"value": _NOTICE}},
    }
    graph = [
        {
            "type": "Annotation",
            "spdxId": "urn:a",
            "contentType": "application/json",
            "statement": json.dumps(record),
        }
    ]
    (line,) = _said(graph, CredentialPolicy(), caplog)
    assert line.startswith(_SHOWN) and "/copyright_text/value" in line
