# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests of the credential lines that name an id or a whole value: an
element's id, the SBOM a stale fingerprint was given for, a conflict record's
value, and weak values shown alike.

See also: tests/export/test_spdx3_credentials_quoted.py (what a line quotes of
a text). All credentials are made up.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_credentials._find import element_name

#: A password a ``?`` cuts from its ``@``, and how a line masks it.
_CUT_PASSWORD = "https://u:S3CRET?code=1 two@h.example/x"
_CUT_SHOWN = "https://u:***?code=***"


@pytest.mark.parametrize(
    ("spdx_id", "named"),
    [
        (_CUT_PASSWORD, _CUT_SHOWN),
        ("https://u:p@h.example/x", "https://***:***@h.example/x"),
        # Nothing is masked: the tag stays, two images are told apart.
        ("docker://ubuntu:22.04-slim", "docker://ubuntu:22.04-slim"),
        ("urn:a:b", "urn:a:b"),
        ("u" * 500, "u" * 500),
        ("u" * 501, "u" * 500 + "..."),
    ],
    ids=["cut-password", "password", "tag", "urn", "limit", "long"],
)
def test_an_element_is_named_by_its_id_masked_and_cut(spdx_id: str, named: str) -> None:
    assert element_name({"spdxId": spdx_id}) == named


def test_a_stale_fingerprint_names_the_sbom_masked(
    caplog: pytest.LogCaptureFixture,
) -> None:
    policy = CredentialPolicy(accepted=frozenset({"sha256:" + "0" * 16}))
    graph = [{"type": "SpdxDocument", "spdxId": _CUT_PASSWORD}]
    check_graph_credentials(graph, policy)
    (line,) = (one for one in caplog.messages if "matches no URL" in one)
    assert line.endswith(_CUT_SHOWN)


def test_a_conflict_line_masks_what_follows_a_host(
    caplog: pytest.LogCaptureFixture,
) -> None:
    value = "https://me@corp.example:S3CRET/x@h.example/y"
    statement = {
        "schema": SCHEMA_BASE + "conflict/1",
        "kind": "conflict",
        "field": "software_homePage",
        "candidates": [{"value": value, "source": "a.py"}],
    }
    graph: list[dict[str, Any]] = [
        {
            "spdxId": "urn:a",
            "contentType": "application/json",
            "statement": json.dumps(statement),
        }
    ]
    stated = mask_graph_values(graph)
    check_graph_credentials(graph, CredentialPolicy(), stated=stated)
    (line,) = (one for one in caplog.messages if "conflict record" in one)
    assert line.startswith("URL=https://***:***@corp.example:***: ")


def test_weak_values_shown_alike_are_one_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = [
        {"spdxId": f"urn:{n}", "software_homePage": f"docker://ubuntu:{tag}?code=1"}
        for n, tag in enumerate(("22.04", "24.04"))
    ]
    check_graph_credentials(graph, CredentialPolicy())
    assert len(caplog.messages) == 1
    assert caplog.messages[0].startswith("URL=docker://ubuntu:***?code=***: ")


def test_a_masked_value_shown_like_a_written_one_has_its_own_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """They are two values, though a line shows neither tag."""
    caplog.set_level("INFO")
    graph = [
        {"spdxId": "urn:1", "software_homePage": "docker://ubuntu:22.04?code=1"},
        {"spdxId": "urn:2", "software_homePage": "docker://ubuntu:24.04?code=***"},
    ]
    check_graph_credentials(graph, CredentialPolicy())
    assert [record.levelname for record in caplog.records] == ["WARNING", "INFO"]
