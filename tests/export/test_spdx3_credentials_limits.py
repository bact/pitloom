# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The exporter's masking of a conflict record that masks its own copy alone,
and of a text masked wherever it stands
(:class:`pitloom.export._spdx3_credentials.Limits`).

See also: test_spdx3_credentials_conflicts.py (every other record) and
tests/assemble/test_licence_record_credentials.py (the licences).
"""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.unshown import UNSHOWN
from pitloom.export._spdx3_credentials import (
    Limits,
    check_graph_credentials,
    mask_graph_values,
)

_SECRET = "Zq7SECRET"
_URL = f"https://u:{_SECRET}@h.example/x"
_MASKED = "https://***:***@h.example/x"
_TEXT, _SHOWN = f"see {_URL}", f"see {_MASKED}"
_KEPT = "the record states it masked, another field of the SBOM as written"
_GONE = "the SBOM states it masked"


def _record(name: str, *values: str) -> dict[str, Any]:
    statement = {
        "candidate": [{"source": "a", "value": value} for value in values],
        "field": "license",
        "kind": "conflict",
        "schema": "https://bact.github.io/pitloom/provenance/conflict/1",
    }
    return {
        "type": "Annotation",
        "spdxId": f"#{name}",
        "contentType": "application/json",
        "statement": json.dumps(statement, separators=(",", ":"), sort_keys=True),
    }


def _licence(text: str, name: str = "simplelicensing_licenseText") -> dict[str, Any]:
    return {"type": "simplelicensing_SimpleLicensingText", "spdxId": "#L", name: text}


def _checked(
    graph: list[dict[str, Any]],
    limits: Limits,
    caplog: pytest.LogCaptureFixture,
    **policy: Any,
) -> list[str]:
    """What is said of *graph*, masked by *limits*; masking it again, and
    checking it in the ``refuse`` mode, changes and says nothing more."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        stated = mask_graph_values(graph, limits)
        check_graph_credentials(graph, CredentialPolicy(**policy), stated=stated)
    once = json.dumps(graph)
    mask_graph_values(graph, limits)
    assert json.dumps(graph) == once
    assert _SECRET not in caplog.text
    return [record.getMessage() for record in caplog.records]


@pytest.mark.parametrize("refuse", [False, True])
def test_a_record_of_its_own_masks_no_other_copy(
    refuse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    prose = _licence(_TEXT, "description")
    graph = [prose, _record("own", "MIT", _TEXT)]
    (line,) = _checked(graph, Limits(own={"#own"}), caplog, refuse=refuse)
    assert graph == [prose, _record("own", "MIT", _SHOWN)]
    assert line.startswith(f"URL={_SHOWN}: ") and _KEPT in line


#: The body of a made-up token.
_BODY = "Ab3cDe5fGh7jKl9mNp2q"


@pytest.mark.parametrize(
    ("text", "elsewhere", "says"),
    [
        ("x-glpat-Ab3cDe5fG\x01h7jKl9mNp2q?token=made-up", True, _KEPT),
        (f"glpat-{_BODY} xglpat-{_BODY}", False, _GONE),
    ],
    ids=["control-in-it", "in-a-word-too"],
)
def test_a_record_of_its_own_shows_no_part_of_a_token(
    text: str, elsewhere: bool, says: str, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [_licence(text, "description")] if elsewhere else []
    graph.append(_record("own", "MIT", text))
    (line,) = _checked(graph, Limits(own={"#own"}), caplog)
    assert line.startswith(f"URL={UNSHOWN}: ") and says in line


def test_a_licence_that_is_a_url_is_said_as_written_or_refused(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Beside a record of its own that masks it."""
    graph = [_licence(_URL), _record("own", "MIT", _URL)]
    stated = mask_graph_values(graph, Limits(own={"#own"}))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        check_graph_credentials(graph, CredentialPolicy(), stated=stated)
    (line,) = [record.getMessage() for record in caplog.records]
    assert "/simplelicensing_licenseText, sha256:" in line
    assert "states it as written" in line and _SECRET not in line
    with pytest.raises(ValueError):
        check_graph_credentials(graph, CredentialPolicy(refuse=True), stated=stated)


@pytest.mark.parametrize(
    ("others", "texts", "lines"),
    [
        ([], [_TEXT], 1),
        ([_record("other", _TEXT)], [], 1),
        ([_record("other", _URL)], [], 2),
        ([], [_URL], 1),
    ],
    ids=["a-text", "a-record", "a-credential-of-a-record", "a-credential-of-a-text"],
)
def test_what_something_else_holds_is_masked_everywhere(
    others: list[dict[str, Any]],
    texts: list[str],
    lines: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = [_licence(_TEXT), _record("own", "MIT", _TEXT), *others]
    said = _checked(graph, Limits({"#own"}, texts), caplog)
    assert _SECRET not in json.dumps(graph)
    assert graph[:2] == [_licence(_SHOWN), _record("own", "MIT", _SHOWN)]
    assert [_GONE in line for line in said] == [True] * lines


@pytest.mark.parametrize("licence", ["MIT", _TEXT, f"{_TEXT} now"])
def test_a_text_no_record_holds(licence: str, caplog: pytest.LogCaptureFixture) -> None:
    """It is masked, and told of only when the SBOM had it."""
    graph = [_licence(licence)]
    said = _checked(graph, Limits(texts=[_TEXT]), caplog)
    assert graph == [_licence(licence.replace(_TEXT, _SHOWN))]
    assert len(said) == (licence != "MIT")


def test_two_credentials_shown_alike_are_told_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One in a record masked alone, another in a record masked everywhere."""
    other = _TEXT.replace(_SECRET, "Other9SECRET")
    graph = [_record("own", "MIT", _TEXT), _record("other", "MIT", other)]
    (line,) = _checked(graph, Limits(own={"#own"}), caplog)
    assert graph == [_record(name, "MIT", _SHOWN) for name in ("own", "other")]
    assert line.startswith(f"URL={_SHOWN}: ") and _GONE in line


def test_each_record_is_told_by_what_the_sbom_states(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Of two own records, one value stands elsewhere; a value told of as a
    field's own finding is not told of again."""
    link = _URL.replace("/x", "/field")
    graph = [
        _licence(_TEXT, "description"),
        _licence(link, "software_downloadLocation"),
        _record("own", _TEXT, "see https://a:Zq7SECRET2@h.example/gone"),
        _record("more", link),
    ]
    said = _checked(graph, Limits(own={"#own", "#more"}), caplog)
    assert [(_KEPT in one, _GONE in one) for one in said] == [
        (True, False),
        (False, True),
        (False, False),
    ]
    assert "/field: holds a credential (#L /software_downloadLocation" in said[2]
