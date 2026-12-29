# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An access token on its own in Pitloom's provenance text is told of, by the
token alone; one in text copied from a source is not.

See also: tests/export/test_spdx3_credentials_old_form.py (statements and
comment lines read as text of another tool).
"""

from __future__ import annotations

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
from pitloom.messages import code_of

_TOKEN = "ghp_" + "a1B2" * 9
#: The token beside a word no line may show.
_NOTE = f"read with {_TOKEN}, NEIGHBOUR"


def _statement(of: str, /, **data: Any) -> dict[str, str]:
    text = json.dumps({"schema": f"{SCHEMA_BASE}{of}/1", **data})
    return {"contentType": "application/json", "statement": text}


def _claimed(name: str, key: str, text: str = _NOTE) -> dict[str, str]:
    return _statement("fields", field={name: [{"source": "a", key: text}]})


def _conflict(**data: Any) -> dict[str, str]:
    """A conflict record in the form Pitloom writes, with *data*."""
    values = [{"source": "a", "value": "1"}, {"source": "b", "value": "2"}]
    record = {"field": "version", "candidate": values, "kind": "conflict"}
    return _statement("conflict", **{**record, **data})


def _line(field: str, key: str) -> dict[str, str]:
    return {"comment": f"Metadata provenance/1: {field}: Source: a | {key}: {_NOTE}"}


_OUTCOME = f"Source: a | Outcome: failed | Note: {_NOTE}"

_OWN = {
    "note": (_claimed("version", "note"), "/statement/field/version/0/note"),
    "value": (_claimed("version", "value"), "/statement/field/version/0/value"),
    "note-of-prose": (
        _claimed("description", "note"),
        "/statement/field/description/0/note",
    ),
    "key": (
        _statement("fields", field={_NOTE: []}),
        "/statement/field",
    ),
    "top-key": (_statement("fields", **{_NOTE: 1}), "/statement"),
    "dataset-key": (
        _statement("enrichment", field={f"dataset.{_NOTE}": {}}),
        "/statement/field",
    ),
    "listed": (
        _statement("unification", fragment=["a.json", _NOTE]),
        "/statement/fragment/1",
    ),
    "outcome": (
        _statement("fields", source_outcome=[_OUTCOME]),
        "/statement/source_outcome/0/note",
    ),
    "enrichment": (
        _statement("enrichment", field={"name": {"value": _NOTE}}),
        "/statement/field/name/value",
    ),
    "unification": (
        _statement("unification", criterion=_NOTE),
        "/statement/criterion",
    ),
    "purl": (
        _claimed("package_url", "value"),
        "/statement/field/package_url/0/value",
    ),
    "project-url": (
        _claimed("project_url.Docs", "value"),
        "/statement/field/project_url.Docs/0/value",
    ),
    "purl-line": (_line("package_url", "Value"), "/comment/package_url/value"),
    "run": (_statement("run", setting={"a": _NOTE}), "/statement/setting/a"),
    "claim-line": (_line("version", "Note"), "/comment/version/note"),
    "prose-line": (_line("description", "Note"), "/comment/description/note"),
    "outcome-line": (
        {"comment": f"Source outcome/1: {_OUTCOME}"},
        "/comment/source_outcome/0/note",
    ),
    "entry-with-no-field": ({"comment": f"Metadata provenance/1: {_NOTE}"}, "/comment"),
}

_COPIED = {
    "metadata": _statement("artifact-metadata", metadata={"general.note": _NOTE}),
    "metadata-key": _statement("artifact-metadata", metadata={_NOTE: 1}),
    "description": _claimed("description", "value"),
    "licence": _claimed("license", "written"),
    "before": _claimed("description", "before"),
    "after": _claimed("description", "after"),
    "listed": _statement("fields", field={"summary": {"value": ["a", _NOTE]}}),
    "model-card": _claimed("information_about_training", "value"),
    "hyperparameter": _claimed("hyperparameter.prompt", "value"),
    "numbers-alone": {"comment": f"Metadata provenance/1: 1: Value: {_NOTE}"},
    "enrichment": _statement("enrichment", field={"description": {"value": _NOTE}}),
    "line": _line("description", "Value"),
    "other-comment": {"comment": _NOTE},
    "other-tool": {
        "contentType": "application/json",
        "statement": json.dumps({"schema": "https://o.example/1", "note": _NOTE}),
    },
}


def _said(
    caplog: pytest.LogCaptureFixture, *elements: dict[str, str], refuse: bool = False
) -> list[logging.LogRecord]:
    """The lines of an SBOM of *elements*, which stays as it is."""
    graph: list[dict[str, Any]] = [
        {"spdxId": f"urn:{n}", "type": "Annotation", **element}
        for n, element in enumerate(elements)
    ]
    before = json.dumps(graph)
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        stated = mask_graph_values(graph)
        try:
            check_graph_credentials(
                graph, CredentialPolicy(refuse=refuse), stated=stated
            )
        except ValueError as exc:
            assert refuse and code_of(exc) == "credentials-unsafe/refused"
        else:
            assert not (refuse and caplog.records)
    assert json.dumps(graph) == before
    return list(caplog.records)


@pytest.mark.parametrize("refuse", [False, True], ids=["warn", "refuse"])
@pytest.mark.parametrize("place", sorted(_OWN))
def test_a_token_in_provenance_is_told_of_alone(
    place: str, refuse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    element, pointer = _OWN[place]
    (record,) = _said(caplog, element, refuse=refuse)
    kind = "refused" if refuse else "written"
    assert vars(record)["pitloom_code"] == f"credentials-unsafe/{kind}"
    line = record.getMessage()
    assert "URL=ghp_***: holds a credential (urn:0 " in line
    assert f" {pointer}, sha256:" in line
    assert _TOKEN not in line


@pytest.mark.parametrize("place", sorted(_COPIED))
def test_a_token_in_copied_text_is_not(
    place: str, caplog: pytest.LogCaptureFixture
) -> None:
    assert _TOKEN in json.dumps(_COPIED[place])
    assert not _said(caplog, _COPIED[place])


@pytest.mark.parametrize("refuse", [False, True], ids=["warn", "refuse"])
@pytest.mark.parametrize("field", ["version", "dataset_noise"])
def test_a_token_in_a_candidate_is_stated_masked_and_refuses_nothing(
    field: str, refuse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    values = [{"source": "a", "value": _NOTE}, {"source": "b", "value": "2"}]
    graph: list[dict[str, Any]] = [
        {"type": "Annotation", **_conflict(field=field, candidate=values)}
    ]
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        stated = mask_graph_values(graph)
        check_graph_credentials(graph, CredentialPolicy(refuse=refuse), stated=stated)
    (record,) = caplog.records
    assert vars(record)["pitloom_code"] == "credentials-unsafe/conflict-masked"
    assert _TOKEN not in graph[0]["statement"]


@pytest.mark.parametrize(
    "place", ["claim-line", "outcome-line", "entry-with-no-field", "key", "note"]
)
def test_a_token_in_a_given_sbom_is_told_of_once(
    place: str, caplog: pytest.LogCaptureFixture
) -> None:
    """At the place a given SBOM's other strings are, by its whole value."""
    element, _ = _OWN[place]
    graph = [{"spdxId": "urn:0", **element}]
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        check_graph_credentials(graph, CredentialPolicy(), every_string=True)
    (record,) = caplog.records
    value = element.get("comment", _NOTE)
    assert fingerprint(value) in record.getMessage()


def test_a_url_is_shown_rather_than_a_token_before_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = f"{_TOKEN} see https://u:S3CRET@h.example/x"
    (record,) = _said(caplog, _claimed("version", "note", text))
    assert "URL=https://***:***@h.example/x: " in record.getMessage()


def test_the_statement_and_its_comment_line_are_told_of_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    (record,) = _said(caplog, _OWN["note"][0], _OWN["claim-line"][0])
    assert fingerprint(_NOTE) in record.getMessage()


def test_a_token_is_told_of_rather_than_a_weak_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = f"https://h.example/x?session=ab\n{_TOKEN}"
    (record,) = _said(caplog, _claimed("version", "note", text))
    assert "URL=ghp_***: " in record.getMessage()


def test_a_masked_token_is_not_told_of(caplog: pytest.LogCaptureFixture) -> None:
    assert not _said(caplog, _claimed("version", "note", "read with ghp_***, x"))
