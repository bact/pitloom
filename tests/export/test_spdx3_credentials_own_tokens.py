# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An access token on its own is told of wherever it stands in an SBOM, in
Pitloom's own text, in text copied from a source and in prose, by the token
alone; a conflict record states it masked.

See also: tests/export/test_spdx3_credentials_old_form.py (statements and
comment lines read as text of another tool).
"""

from __future__ import annotations

import json
import logging
from contextlib import nullcontext
from typing import Any

import pytest

from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    find_graph_credentials,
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

_OWN: dict[str, tuple[dict[str, str], str]] = {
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
    "line-unknown-key": (_line("version", "Zork"), "/comment/version"),
    "prose-line-unknown-key": (_line("description", "Zork"), "/comment/description"),
    "line-key": (
        {"comment": f"Metadata provenance/1: version: Source: a | {_NOTE}: b"},
        "/comment/version",
    ),
    "line-key-twice": (
        {"comment": f"Metadata provenance/1: version: Source: a | Source: {_NOTE}"},
        "/comment/version",
    ),
    "line-field": (
        {"comment": f"Metadata provenance/1: {_NOTE}: Source: a"},
        "/comment",
    ),
    "outcome-line-unknown-key": (
        {"comment": f"Source outcome/1: Source: a | Outcome: failed | Zork: {_NOTE}"},
        "/comment/source_outcome/0",
    ),
    "entry-with-no-field": ({"comment": f"Metadata provenance/1: {_NOTE}"}, "/comment"),
}

#: Text copied from a source, prose included.
_COPIED: dict[str, tuple[dict[str, str], str]] = {
    "metadata": (
        _statement("artifact-metadata", metadata={"general.note": _NOTE}),
        "/statement/metadata/general.note",
    ),
    "metadata-key": (
        _statement("artifact-metadata", metadata={_NOTE: 1}),
        "/statement/metadata",
    ),
    **{
        key: (_claimed(field, key), f"/statement/field/{field}/0/{key}")
        for field, key in (("description", "before"), ("license", "written"))
    },
    "summary-list": (
        _statement("fields", field={"summary": {"value": ["a", _NOTE]}}),
        "/statement/field/summary/value/1",
    ),
    "hyperparameter": (
        _claimed("hyperparameter.prompt", "value"),
        "/statement/field/hyperparameter.prompt/0/value",
    ),
    "copied-enrichment": (
        _statement("enrichment", field={"description": {"value": _NOTE}}),
        "/statement/field/description/value",
    ),
    "line": (_line("description", "Value"), "/comment/description/value"),
    "other-comment": ({"comment": _NOTE}, "/comment"),
    "other-tool": (
        {
            "contentType": "application/json",
            "statement": json.dumps({"schema": "https://o.example/1", "note": _NOTE}),
        },
        "/statement",
    ),
    **{
        field: ({field: _NOTE}, f"/{field}")
        for field in (
            *("name", "software_packageVersion", "description", "summary"),
            *("software_copyrightText", "simplelicensing_licenseText"),
            *("ai_limitation", "aFieldOfALaterVersion"),
        )
    },
    "licence-text": (
        {"simplelicensing_licenseText": f"line\n{_NOTE}"},
        "/simplelicensing_licenseText",
    ),
    "licence-name": (
        {"type": "simplelicensing_SimpleLicensingText", "name": _NOTE},
        "/name",
    ),
    "name-of-its-text": (
        {
            "type": "simplelicensing_SimpleLicensingText",
            "name": _NOTE,
            "simplelicensing_licenseText": f"{_NOTE}\nmore",
        },
        "/simplelicensing_licenseText",
    ),
    "format": ({"summary": _NOTE.replace("ghp_", "g\u200bhp_")}, "/summary"),
    "after-format": ({"summary": _NOTE.replace("ghp_", "x\u200bghp_")}, "/summary"),
    "conflict-id": (_conflict(element=_NOTE), "/statement/element"),
    "conflict-no-kind": (_conflict(kind="x", used=_NOTE), "/statement/used"),
}
_PLACES = {**_OWN, **_COPIED}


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
@pytest.mark.parametrize("place", sorted(_PLACES))
def test_a_token_is_told_of_alone(
    place: str, refuse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    element, pointer = _PLACES[place]
    (record,) = _said(caplog, element, refuse=refuse)
    kind = "refused" if refuse else "written"
    assert vars(record)["pitloom_code"] == f"credentials-unsafe/{kind}"
    line = record.getMessage()
    shown = "read with ghp_***, NEIGHBOUR" if place == "name" else "ghp_***"
    assert f"URL={shown}: holds a credential (urn:0 " in line
    assert f" {pointer}, sha256:" in line
    assert _TOKEN not in line


@pytest.mark.parametrize("refuse", [False, True], ids=["warn", "refuse"])
@pytest.mark.parametrize("field", ["version", "dataset_noise"])
def test_a_token_in_a_candidate_is_stated_masked_and_refused(
    field: str, refuse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    values = [{"source": "a", "value": _NOTE}, {"source": "b", "value": "2"}]
    graph: list[dict[str, Any]] = [
        {"type": "Annotation", **_conflict(field=field, candidate=values)}
    ]
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        stated = mask_graph_values(graph)
        with pytest.raises(ValueError) if refuse else nullcontext():
            check_graph_credentials(
                graph, CredentialPolicy(refuse=refuse), stated=stated
            )
    (record,) = caplog.records
    kind = "refused" if refuse else "conflict-masked"
    assert vars(record)["pitloom_code"] == f"credentials-unsafe/{kind}"
    assert _TOKEN not in graph[0]["statement"]


@pytest.mark.parametrize(
    "place",
    ["claim-line", "outcome-line", "entry-with-no-field", "key", "note", "description"],
)
def test_a_token_in_a_given_sbom_is_told_of_once(
    place: str, caplog: pytest.LogCaptureFixture
) -> None:
    """At the place a given SBOM's other strings are, by its whole value."""
    element, _ = _PLACES[place]
    graph = [{"spdxId": "urn:0", **element}]
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        check_graph_credentials(graph, CredentialPolicy(), every_string=True)
    (record,) = caplog.records
    value = element.get("comment", _NOTE)
    assert fingerprint(value) in record.getMessage()


@pytest.mark.parametrize("beside", ["NEIGHBOUR", "10067x"], ids=["shown", "hidden"])
def test_a_given_sbom_shows_a_name_as_another_does(
    beside: str, caplog: pytest.LogCaptureFixture
) -> None:
    graph = [{"spdxId": "urn:0", "name": f"{beside} {_TOKEN}"}]
    check_graph_credentials(graph, CredentialPolicy(), every_string=True)
    (record,) = caplog.records
    shown = f"{beside} ghp_***" if beside.isalpha() else "ghp_***"
    assert f"URL={shown}: holds a credential (urn:0 /name, " in record.getMessage()


_ADDRESS = "https://u:S3CRET@h.example/x"
#: A value that holds a credential, and what makes it another's.
_LONGER = [
    ("https://h.example/x?session=ab", "&token=S3CRET"),
    ("https://h.example/x?token=abc", "S3CRET"),
    ("https://u:pw@h.example", ".org/x"),
]


@pytest.mark.parametrize(
    ("segment", "places"),
    [
        (f"Zork: {_ADDRESS}", ["/comment/v"]),
        (f"Agrees: a ({_ADDRESS}); b (c)", ["/comment/v/agrees"]),
        (f"Agrees: a, {_TOKEN}, c", ["/comment/v/agrees"]),
        (
            f"Note: {_TOKEN} | Zork: {_TOKEN} {_ADDRESS}",
            ["/comment/v/note", "/comment/v"],
        ),
        ("Zork: a", []),
        (rf"Agrees: a ({_ADDRESS})\u003b b (c)", ["/comment/v/agrees"]),
        *(
            (f"Note: {told} | {key}: {told}{more}", ["/comment/v/note", "/comment/v"])
            for key in ("Note", "Zork")
            for told, more in _LONGER
        ),
        ("AKIAABCDEFGHIJKLMNOP: b", ["/comment/v"]),
        ("AKIAABCDEFGHIJKLMNOP", ["/comment/v"]),
        (_ADDRESS, ["/comment/v"]),
        (f"{_ADDRESS}: b", ["/comment/v"]),
    ],
)
def test_a_segment_no_claim_states_is_told_of_once(
    segment: str, places: list[str]
) -> None:
    comment = f"Metadata provenance/1: v: Source: b | {segment}"
    graph = [{"spdxId": "urn:0", "type": "software_Package", "comment": comment}]
    assert [found.pointer for found in find_graph_credentials(graph)] == places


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
    text = f"{_TOKEN} see https://h.example/x?session=ab"
    (record,) = _said(caplog, _claimed("version", "note", text))
    assert "URL=ghp_***: " in record.getMessage()


def test_a_masked_token_is_not_told_of(caplog: pytest.LogCaptureFixture) -> None:
    assert not _said(caplog, _claimed("version", "note", "read with ghp_***, x"))


def test_file_names_with_a_token_past_the_tenth_are_counted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    names = [f"src/{n}/{_TOKEN}.py" for n in range(12)]
    files = [{"type": "software_File", "name": name} for name in names]
    lines = [record.getMessage() for record in _said(caplog, *files)]
    shown = [f"URL=src/{n}/ghp_***.py: " in line for n, line in enumerate(lines)]
    assert shown == [True] * 10 + [False]
    assert "2 more" in lines[-1]


def test_an_accepted_token_is_not_refused(caplog: pytest.LogCaptureFixture) -> None:
    policy = CredentialPolicy(refuse=True, accepted=frozenset({fingerprint(_NOTE)}))
    graph = [{"spdxId": "urn:0", "type": "software_Package", "description": _NOTE}]
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        check_graph_credentials(graph, policy)
    (record,) = caplog.records
    assert vars(record)["pitloom_code"] == "credentials-unsafe/accepted"


def test_a_url_in_the_field_of_a_comment_line_is_told_of() -> None:
    comment = f"Metadata provenance/1: {_ADDRESS}: Source: b"
    (found,) = find_graph_credentials([{"spdxId": "urn:0", "comment": comment}])
    assert found.pointer == "/comment/https:~1~1***:***@h.example~1x"


@pytest.mark.parametrize(
    "beside",
    [
        _TOKEN.replace("B", "B\ufe0f", 1),
        _TOKEN.replace("B", "B\n", 1),
        _TOKEN.replace("_", "%5F"),
        _TOKEN.replace("B", "B-", 1),
        "x" + "a1B2" * 9,
        "wJalrXUtnFEMI/K",
        "3f2504e0-4f89",
        "password=letmein",
        "u:letmein",
        "git@letmein",
        "Bearer letmein",
    ],
)
def test_a_name_that_may_show_a_secret_is_not_shown(
    beside: str, caplog: pytest.LogCaptureFixture
) -> None:
    (record,) = _said(caplog, {"name": f"{_TOKEN}-{beside}"})
    assert record.getMessage().startswith("URL=ghp_***: ")


@pytest.mark.parametrize(
    "mask", ["https://***:***@h.org/x", "https://h.org/?token=***"]
)
@pytest.mark.parametrize(
    "token",
    [f"for docs\n{_TOKEN}\nmore", _TOKEN.replace("B", "\\u200bB", 1)],
    ids=["line", "escaped"],
)
@pytest.mark.parametrize("field", ["description", "comment", "note", "text"])
def test_a_token_beside_a_mask_is_told_of(
    field: str, token: str, mask: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The mask alone is no credential; a token the text holds too is one."""

    def element(text: str) -> dict[str, str]:
        if field == "note":
            return _claimed("version", "note", text)
        key = "simplelicensing_licenseText" if field == "text" else field
        return {key: text}

    assert not _said(caplog, element(f"see {mask} for docs"))
    (record,) = _said(caplog, element(f"see {mask} {token}"))
    assert record.getMessage().startswith("URL=ghp_***: holds a credential ")
    with pytest.raises(ValueError, match="the SBOM is refused"):
        check_graph_credentials(
            [{"spdxId": "urn:0", **element(f"see {mask} {token}")}],
            CredentialPolicy(refuse=True),
        )


@pytest.mark.parametrize(
    ("name", "text"),
    [
        (_TOKEN, f"word{_TOKEN}"),
        (_TOKEN.replace("B", "\\u200bB", 1), "x"),
        (_TOKEN.replace("B", "\\u200bB", 1), f"word{_TOKEN}"),
        (_TOKEN, f"{_TOKEN[:-4]}zzz9 {_TOKEN}"),
        (_TOKEN, "x"),
    ],
    ids=["glued", "escaped", "escaped-and-glued", "second", "none"],
)
def test_a_token_its_licence_text_does_not_tell_of_is_told_of_in_the_name(
    name: str, text: str
) -> None:
    kind = "simplelicensing_SimpleLicensingText"
    graph = [{"type": kind, "name": name, "simplelicensing_licenseText": text}]
    assert "/name" in [found.pointer for found in find_graph_credentials(graph)]
    with pytest.raises(ValueError, match="the SBOM is refused"):
        check_graph_credentials(graph, CredentialPolicy(refuse=True))


_ESCAPED = "".join(f"\\u{ord(char):04x}" for char in _TOKEN)


@pytest.mark.parametrize(
    ("element", "pointer"),
    [
        ({_TOKEN: 1}, "/"),
        ({"x": [{"y": {f"a {_TOKEN}": 1}}]}, "/x/0/y"),
        ({"x": [{_TOKEN: 1}, {_TOKEN: 2}]}, "/x/0"),
        ({"statement": f'{{"a": "{_ESCAPED}"}}'}, "/statement"),
        ({"statement": f'{{"a": "{_ESCAPED}", "b": "{_TOKEN}"}}'}, "/statement"),
    ],
    ids=["key", "key-within", "key-of-two", "escaped", "escaped-and-not"],
)
def test_a_token_in_a_key_or_escaped_is_told_of_once(
    caplog: pytest.LogCaptureFixture, element: dict[str, Any], pointer: str
) -> None:
    graph = [{"spdxId": "urn:0", "type": "x", "name": "n", **element}]
    assert [found.pointer for found in find_graph_credentials(graph)] == [pointer]
    (record,) = _said(caplog, element)
    assert record.getMessage().startswith("URL=ghp_***: holds a credential ")


@pytest.mark.parametrize(
    ("weak", "every_string"),
    [("https://h.org/x?code=abc", False), ("a", False), ("a", True)],
    ids=["weak", "no", "given"],
)
def test_an_escaped_token_is_refused_beside_a_weak_value(
    weak: str, every_string: bool
) -> None:
    graph = [{"spdxId": "urn:0", "statement": f'{{"u":"{weak}","a":"{_ESCAPED}"}}'}]
    policy = CredentialPolicy(refuse=True)
    with pytest.raises(ValueError, match="the SBOM is refused"):
        check_graph_credentials(graph, policy, every_string=every_string)


def test_only_the_escapes_of_a_statement_are_undone() -> None:
    """In other text a backslash is one: a path, an expression."""
    graph = [{"spdxId": "urn:0", "x": _ESCAPED, "description": _ESCAPED}]
    assert not find_graph_credentials(graph)


@pytest.mark.parametrize("every_string", [False, True], ids=["own", "given"])
@pytest.mark.parametrize("place", ["h.org/x", "github.com/o/r"])
def test_what_is_told_of_beside_a_weak_value_is_the_token(
    place: str, every_string: bool
) -> None:
    text = f'{{"u":"ssh://git@{place}?code=abc","a":"{_ESCAPED}"}}'
    graph = [{"spdxId": "urn:0", "statement": text}]
    (found,) = find_graph_credentials(graph, every_string=every_string)
    assert not found.finding.weak
