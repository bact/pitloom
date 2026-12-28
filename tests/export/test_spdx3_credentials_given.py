# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.export._spdx3_credentials` on a given SBOM
(``embed-wheel --sbom``, every string read), on an id whose credential only
a percent-decode shows, and on a statement that gives a key twice: no line
or error shows a secret at any decode depth.

See also: test_spdx3_credentials.py and test_spdx3_credentials_references.py
in this folder, tests/core/url_masking/test_url_masking_decode.py (the
detector and masker at each depth).
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest

from pitloom import __main__
from pitloom.assemble import (
    ConfigOverrides,
    embed_wheel_sbom,
    generate_merged_sbom,
)
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    find_graph_credentials,
)
from pitloom.export._spdx3_credentials._find import graph_strings
from pitloom.messages import code_of
from tests._assembling import build_model
from tests._author_routes import CREATED, write_wheel
from tests.cli.shared import FRAGMENT_FIXTURE

#: The ``refuse`` mode: these tests are about what is refused.
_REFUSE = CredentialPolicy(refuse=True)

_REFUSED = "credentials-unsafe/refused"
_SECRETS = ("S3CRET", "SE/CRET")
_URL = "https://u:S3CRET@h.example/x"
_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_PACKAGE = {"type": "software_Package", "spdxId": "https://ex.org/p", "name": "d"}
_FIXTURES = Path(__file__).parent.parent / "fixtures"


def _shows_a_secret(text: str) -> bool:
    """Whether *text*, or a percent-decode of it however deep, shows a
    planted secret."""
    for _ in range(8):
        if any(secret in text for secret in _SECRETS):
            return True
        plain = unquote(text)
        if plain == text:
            return False
        text = plain
    return True


def _package(**fields: Any) -> dict[str, Any]:
    return {"@context": _CONTEXT, "@graph": [{**_PACKAGE, **fields}]}


#: A given SBOM's shapes a compact-key read misses: each holds ``_URL``.
_GIVEN: dict[str, str] = {
    "top-level": json.dumps({**_package(), "software_downloadLocation": _URL}),
    "context-url": json.dumps(
        {"@context": "https://u:S3CRET@h.example/c.jsonld", "@graph": [_PACKAGE]}
    ),
    "context-term": json.dumps(
        {"@context": [_CONTEXT, {"dl": {"@id": _URL}}], "@graph": [_PACKAGE]}
    ),
    "expanded-key": json.dumps(
        _package(**{"https://spdx.org/rdf/3.0.1/terms/Software/downloadLocation": _URL})
    ),
    "prefixed-key": json.dumps(_package(**{"spdx:Software/downloadLocation": _URL})),
    "value-object": json.dumps(_package(software_downloadLocation={"@value": _URL})),
    "escaped-key": json.dumps(_package()).replace(
        '"name": "d"', f'"name": "d", "software_download\\u004cocation": "{_URL}"'
    ),
}


@pytest.mark.platform
@pytest.mark.parametrize("name", sorted(_GIVEN))
def test_a_given_sbom_is_refused_wherever_a_url_stands(
    name: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``embed-wheel --sbom`` embeds the bytes as given, so every string of
    the document is read as a URL value, not only a compact field."""
    sbom = tmp_path / "given.json"
    sbom.write_bytes(_GIVEN[name].encode())
    assert "S3CRET" in sbom.read_text(encoding="utf-8")
    wheel = write_wheel(tmp_path, "Metadata-Version: 2.4\nName: d\nVersion: 1.0\n")
    before = wheel.read_bytes()
    with caplog.at_level(logging.ERROR), pytest.raises(ValueError) as caught:
        embed_wheel_sbom(
            wheel, sbom_path=sbom, overrides=ConfigOverrides(credentials=_REFUSE)
        )
    assert code_of(caught.value) == _REFUSED and wheel.read_bytes() == before
    assert not _shows_a_secret(caplog.text + str(caught.value))


@pytest.mark.parametrize(
    "path",
    [
        *sorted((_FIXTURES / "fragments").glob("*.json")),
        _FIXTURES / "sentimentdemo-handcrafted.spdx3.json",
    ],
    ids=lambda path: path.stem,
)
def test_a_fixture_sbom_read_whole_holds_no_credential(path: Path) -> None:
    """Every string read: no SBOM Pitloom's fixtures hold is refused or
    warned of (a false-positive guard)."""
    document = json.loads(path.read_bytes())
    graph = document.get("@graph", [document])
    rest = {key: value for key, value in document.items() if key != "@graph"}
    assert not find_graph_credentials([*graph, rest], every_string=True)


#: Ids whose credential a percent-decode shows, then a deeper one breaks
#: (``%252F``) or a format character hides (``%E2%80%8B``).
_DECODED: dict[str, list[dict[str, Any]]] = {
    "slash": [{"spdxId": "https://ex.org/P/https:%2F%2Fu:SE%252FCRET@h"}],
    "format": [{"spdxId": "https://ex.org/P/https%E2%80%8B:%2F%2Fu:S3CRET@h"}],
    "reference": [
        {"spdxId": "https://ex.org/r", "to": ["urn:x:https:%2F%2Fu:SE%252FCRET@h"]}
    ],
}


@pytest.mark.parametrize("name", sorted(_DECODED))
def test_an_id_a_decode_shows_a_credential_in_is_refused_and_masked(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR), pytest.raises(ValueError) as caught:
        check_graph_credentials(_DECODED[name], CredentialPolicy(refuse=True))
    assert code_of(caught.value) == _REFUSED and caplog.records
    assert not _shows_a_secret(caplog.text + str(caught.value))


def test_a_model_named_by_an_encoded_credential_shows_it_nowhere(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The model's id (``iri_segment`` of its name) and the element name a
    refusal line prints are both masked at every depth."""
    model = AiModelMetadata(name="https://u:SE%2FCRET@h/m")
    with caplog.at_level(logging.WARNING), pytest.raises(ValueError) as caught:
        build_model(model, CREATED).to_json(credentials=_REFUSE)
    assert code_of(caught.value) == _REFUSED
    assert not _shows_a_secret(caplog.text + str(caught.value))


@pytest.mark.parametrize(
    "name",
    ["ssh://git@github.com/org/m", "git+ssh://git@github.com/org/m.git"],
    ids=["ssh", "git+ssh"],
)
def test_a_model_named_by_an_ssh_account_is_written_with_a_warning(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        text = build_model(AiModelMetadata(name=name), CREATED).to_json()
    assert f'"{name}"' in text
    assert caplog.records and all(r.levelno == logging.WARNING for r in caplog.records)
    with pytest.raises(ValueError):
        build_model(
            AiModelMetadata(name=name.replace("git@", "git:S3CRET@")), CREATED
        ).to_json(credentials=_REFUSE)


_TOKEN = "ghp_" + "a1B2" * 9
_OTHER = "https://h.example/x?token=OTHER"


@pytest.mark.parametrize(
    ("statement", "pointer"),
    [
        ({"a": [{"b": f"see {_URL}"}]}, "/statement/a/0/b"),
        ({"a": [{_URL: 1}]}, "/statement/a/0/https:~1~1***:***@h.example~1x"),
        ({"a": {"b": f"x/{_TOKEN}"}}, "/statement/a/b"),
        ({"a": {f"x/{_TOKEN}": {}}}, "/statement/a/x~1ghp_***"),
        (
            {"field": {f"x.{_URL}": {}}},
            "/statement/field/x.https:~1~1***:***@h.example~1x",
        ),
    ],
    ids=["value", "key", "value-token", "key-token", "field-key"],
)
def test_each_string_and_key_of_a_statement_is_read_not_its_text(
    statement: dict[str, Any], pointer: str
) -> None:
    """A given SBOM's statement of Pitloom's, at any depth: what reading it
    as one value found is found, each beside another credential."""
    schema = SCHEMA_BASE + "enrichment/2"
    text = json.dumps({"schema": schema, "z": _OTHER, "m:x@y:z": "", **statement})
    element = {"contentType": "application/json", "statement": text}
    found = find_graph_credentials([element], every_string=True)
    assert [item.pointer for item in found] == [pointer, "/statement/z"]


@pytest.mark.parametrize("content_type", ["application/json", "text/plain"])
def test_a_statement_of_another_schema_is_read_as_one_value(content_type: str) -> None:
    text = json.dumps(["https://h.example", _OTHER])
    element = {"contentType": content_type, "statement": text}
    found = find_graph_credentials([element], every_string=True)
    assert [item.pointer for item in found] == ["/statement"]


def test_the_strings_of_a_graph_are_as_written_and_as_read_back() -> None:
    text = json.dumps({"schema": SCHEMA_BASE + "enrichment/2", "a": 'say "x"'})
    element = {"contentType": "application/json", "statement": text, "summary": "s"}
    assert {text, "s", 'say "x"'} <= set(graph_strings([element]))


_OWN = f'"schema":"{SCHEMA_BASE}fields/2"'
#: A statement that gives a key twice: a JSON reader keeps the last value,
#: the SBOM holds the statement with both.
_TWICE: dict[str, str] = {
    "value": f'{{{_OWN},"a":"{_URL}","a":"ok"}}',
    "schema": f'{{"schema":"{_URL}",{_OWN}}}',
    "below": f'{{{_OWN},"a":[{{"b":{{"c":["{_URL}"]}},"b":1,"b":2}}]}}',
    "key-below": f'{{{_OWN},"a":{{"{_URL}":1}},"a":1}}',
    "dataset": f'{{{_OWN},"field":{{"dataset.{_URL[6:]}":1}},"field":{{}}}}',
    "note": f'{{{_OWN},"legacy":{{"n":{{"note":"why | {_URL}: b","note":"ok"}}}}}}',
    "outcome": f'{{{_OWN},"source_outcome":["Source: {_URL}"],"source_outcome":[]}}',
}


@pytest.mark.parametrize("every_string", [False, True], ids=["build", "given"])
@pytest.mark.parametrize("name", sorted(_TWICE))
def test_a_value_a_repeated_key_hides_is_read(name: str, every_string: bool) -> None:
    text = _TWICE[name]
    assert "S3CRET" in text and "S3CRET" not in json.dumps(json.loads(text))
    element = {"contentType": "application/json", "statement": text}
    found = find_graph_credentials([element], every_string=every_string)
    assert [item.pointer for item in found] == ["/statement"]
    assert "S3CRET" in found[0].value


@pytest.mark.platform
@pytest.mark.parametrize("name", ["value", "schema"])
def test_embed_wheel_refuses_a_value_a_repeated_key_hides(
    name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sbom = tmp_path / "given.json"
    note = {"contentType": "application/json", "statement": _TWICE[name]}
    sbom.write_text(json.dumps(_package(**note)), encoding="utf-8")
    wheel = write_wheel(tmp_path, "Metadata-Version: 2.4\nName: d\nVersion: 1.0\n")
    before = wheel.read_bytes()
    argv = ["embed-wheel", str(wheel), "--sbom", str(sbom), "--refuse-url-credentials"]
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    assert __main__.main() != 0
    said = capsys.readouterr()
    assert f"[{_REFUSED}]" in said.err and wheel.read_bytes() == before
    assert not _shows_a_secret(said.out + said.err)


@pytest.mark.parametrize(
    ("more", "at"),
    [
        (f"Evil: {_URL}", ""),
        (f"Note: a | Note: {_URL}", ""),
        (f"Change: {_URL}", ""),
        (f"{_URL}: a", ""),
        (_URL, ""),
        (f"Note: {_URL}", "/note"),
        (f"Note: a\\\\b {_URL}", "/note"),
    ],
    ids=["unknown", "twice", "other", "key", "no-key", "read", "read-escaped"],
)
def test_each_segment_of_a_source_outcome_is_read_once(more: str, at: str) -> None:
    text = f"Source: a | Kind: card | Outcome: failed | Reason: tool-failed | {more}"
    data = {"schema": SCHEMA_BASE + "fields/2", "source_outcome": [text]}
    element = {"contentType": "application/json", "statement": json.dumps(data)}
    found = find_graph_credentials([element], every_string=True)
    assert [i.pointer for i in found] == [f"/statement/source_outcome/0{at}"]


@pytest.mark.parametrize("every_string", [False, True], ids=["build", "given"])
def test_a_string_that_names_no_outcome_is_read_by_segment(every_string: bool) -> None:
    text = f"plain | Evil: {_URL}"
    data = {"schema": SCHEMA_BASE + "fields/2", "source_outcome": [text]}
    element = {"contentType": "application/json", "statement": json.dumps(data)}
    found = find_graph_credentials([element], every_string=every_string)
    assert [i.pointer for i in found] == ["/statement/source_outcome/0/evil"]


def test_the_line_of_a_segment_s_value_shows_nothing_of_its_key() -> None:
    """The key, a URL with no scheme, is a finding of its own."""
    text = f"Source: a | Outcome: failed | //u:HIDDEN@h.example/d: {_URL}"
    data = {"schema": SCHEMA_BASE + "fields/2", "source_outcome": [text]}
    element = {"contentType": "application/json", "statement": json.dumps(data)}
    found = find_graph_credentials([element], every_string=True)
    assert [item.shown for item in found] == ["//u:HIDDEN@h.example/d", _URL]


_SCP = "u:S3CRET@h.example:o/r"


@pytest.mark.parametrize("every_string", [False, True], ids=["build", "given"])
@pytest.mark.parametrize(
    ("hidden", "values"),
    [
        (f"why | {_SCP}", [_SCP]),
        (f"why | {_URL}", [_URL]),
        (f"{_URL} | why", [_URL]),
        (f"Source: {_SCP} | Outcome: used", [_SCP]),
        (f"{_URL}: b", [f"{_URL}: b"]),
        (f"see {_URL}: b", [f"see {_URL}"]),
        (f"{_URL} | Note: {_SCP}", [_URL, _SCP]),
        ("https://u:S3CRET | x@h.example/", ["https://u:S3CRET | x@h.example/"]),
        (f"https://h.example/?code=a | {_URL}", ["https://h.example/?code=a", _URL]),
        ("why | nothing: here", []),
    ],
    ids=["scp", "url", "first", "segment", "key", "word-key"]
    + ["two", "whole", "weak-and-strong", "none"],
)
def test_a_hidden_string_is_read_in_parts_each_secret_once(
    hidden: str, values: list[str], every_string: bool
) -> None:
    """The value of a finding is what an accepted fingerprint names."""
    text = f'{{{_OWN},"a":{json.dumps(hidden)},"a":"ok"}}'
    element = {"contentType": "application/json", "statement": text}
    found = find_graph_credentials([element], every_string=every_string)
    assert [item.value for item in found] == values


def test_a_key_given_once_hides_nothing() -> None:
    text = f'{{{_OWN},"a":"{_URL}","b":"ok"}}'
    element = {"contentType": "application/json", "statement": text}
    assert [item.pointer for item in find_graph_credentials([element])] == [
        "/statement/a"
    ]


@pytest.mark.platform
@pytest.mark.parametrize("name", sorted(_TWICE.keys() - {"outcome"}))
def test_a_merge_refuses_a_value_a_repeated_key_hides(
    name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """But an outcome of no known kind, which a merge drops, said."""
    data = json.loads(FRAGMENT_FIXTURE.read_bytes())
    package = next(e for e in data["@graph"] if e["type"].endswith("Package"))
    note = {
        "type": "Annotation",
        "spdxId": "https://ex.org/note",
        "creationInfo": package["creationInfo"],
        "annotationType": "other",
        "subject": package["spdxId"],
        "contentType": "application/json",
        "statement": _TWICE[name],
    }
    data["@graph"].append(note)
    (tmp_path / "a.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="refused") as refused:
        generate_merged_sbom(tmp_path, credentials=_REFUSE)
    assert code_of(refused.value) == _REFUSED
    said = capsys.readouterr()
    assert "/statement" in said.err
    assert not _shows_a_secret(said.out + said.err + str(refused.value))
