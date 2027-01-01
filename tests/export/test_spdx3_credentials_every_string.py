# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests that the credential check reads every string of a graph
(:mod:`pitloom.export._spdx3_credentials`), whatever field holds it, but for
a short list of prose; that ordinary text is no credential; and that a large
graph is read in time.

See also: tests/export/test_spdx3_credentials.py (each URL field) and
tests/export/test_spdx3_credentials_comment.py (provenance comments).
"""

from __future__ import annotations

import inspect
import logging
import time
from typing import Any

import pytest
from spdx_python_model.bindings.v3_0_1 import model as spdx_model

from pitloom.core.credential_policy import CredentialPolicy
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    find_graph_credentials,
)
from pitloom.export._spdx3_credentials._fields import PROSE_FIELDS

_SECRET = "FAKEpw12345"
_URL = f"https://u:{_SECRET}@ex.org/x.whl"
_REFUSE = CredentialPolicy(refuse=True)


def _string_props() -> set[str]:
    """Every compact name of a property of the SPDX 3.0.1 bindings that
    holds a free string or an IRI."""
    names: set[str] = set()
    for cls in vars(spdx_model).values():
        props = vars(cls).get("_OBJ_COMPACT_PROPS") if inspect.isclass(cls) else None
        for compact, prop in (props or {}).items():
            kind = prop.prop if prop.prop is not None else prop.reg()
            inner = kind.prop if isinstance(kind, spdx_model.ListProp) else kind
            if isinstance(
                inner,
                (spdx_model.StringProp, spdx_model.AnyURIProp, spdx_model.ObjectProp),
            ):
                names.add(compact)
    return names


_READ = sorted(_string_props() - PROSE_FIELDS)


def test_the_strings_not_read_are_prose_of_a_source() -> None:
    """The whole list: a field added to it, or to the model, is a decision."""
    assert PROSE_FIELDS <= _string_props()
    assert sorted(PROSE_FIELDS) == [
        "ai_informationAboutApplication",
        "ai_informationAboutTraining",
        "ai_limitation",
        "ai_modelDataPreprocessing",
        "ai_modelExplainability",
        "dataset_dataCollectionProcess",
        "dataset_dataPreprocessing",
        "dataset_intendedUse",
        "description",
        "simplelicensing_licenseText",
        "software_attributionText",
        "software_copyrightText",
        "software_sourceInfo",
        "summary",
    ]


@pytest.mark.parametrize(
    "value",
    [
        _URL,
        f"see {_URL} for it",
        f"pkg:pypi/{_URL}",
        f"pkg:pypi/foo@%3D%3D%3Dhttps:%2F%2Fu:{_SECRET}%40ex.org%2Fx",
        f"-e git+{_URL}#egg=x",
        f"foo==={_URL}",
        f"https://ex.org/x?token={_SECRET}",
        "https://FAKEtoken12345@ex.org/x",
        f"https://:{_SECRET}@ex.org/x",
        f"HTTPS://u:{_SECRET}@ex.org/x",
    ],
    ids=["url", "in-text", "purl-name", "purl-version", "editable", "arbitrary"]
    + ["query", "token-only", "empty-user", "upper-case"],
)
def test_a_credential_in_any_string_field_is_refused(
    value: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Each string property the bindings have, and one no model has yet."""
    assert {"name", "software_packageVersion", "comment", "key", "to"} <= set(_READ)
    missed = []
    for name in [*_READ, "future_field"]:
        graph = [{"spdxId": "urn:a", name: value}]
        found = find_graph_credentials(graph)
        if [item.finding.weak for item in found] != [False]:
            missed.append(name)
    assert not missed
    with caplog.at_level(logging.ERROR), pytest.raises(ValueError) as caught:
        check_graph_credentials([{"spdxId": "urn:a", "name": value}], _REFUSE)
    said = caplog.text + str(caught.value)
    assert "/name, sha256:" in said and "FAKE" not in said


@pytest.mark.parametrize(
    "value",
    [
        "requests",
        "@scope/name",
        "npm:@scope/name@1.2",
        "%40scope/name",
        "a@h.example",
        "A. Writer <a@h.example>",
        "see https://h.example, or mail a@h.example",
        "https://h.example/@user/x",
        "git@github.com:o/r.git",
        "meet-10:30@ab:c.json",
        r"C:\Users\a@b\x.py",
        "extras: a, b",
        "a=b",
        "==1.0",
        "100%",
        "https://***:***@h.example/x",
        "see https://h.example/x?token=*** for it",
        "pkg:npm/%40scope/name@1.0?vcs_url=git%2Bhttps://github.com/o/r%40abc",
        "pkg:pypi/foo@1.0?vcs_url=git+https://github.com/o/r@v1",
    ],
)
def test_ordinary_text_is_no_credential(
    value: str, caplog: pytest.LogCaptureFixture
) -> None:
    fields = ["name", "software_packageVersion", "comment", "statement", "future"]
    if value.startswith(("pkg:", "https://***")):
        fields.append("software_packageUrl")
    if value.startswith("meet-"):  # a file's name; a version is none
        fields.remove("software_packageVersion")
    with caplog.at_level(logging.INFO):
        for name in fields:
            check_graph_credentials([{"spdxId": "urn:a", name: value}], _REFUSE)
    assert not caplog.records


def test_the_name_of_a_licence_that_is_its_text_is_prose() -> None:
    text: dict[str, Any] = {"spdxId": "urn:a", "name": _URL}
    assert find_graph_credentials([text])
    text["type"] = "simplelicensing_SimpleLicensingText"
    assert not find_graph_credentials([text])


def test_a_credential_that_no_url_shows_is_named_not_shown(
    caplog: pytest.LogCaptureFixture,
) -> None:
    value = f"pkg:pypi/foo@https:%2F%2Fu:{_SECRET}%40ex.org%2Fx"
    with caplog.at_level(logging.WARNING):
        check_graph_credentials(
            [{"spdxId": "urn:a", "software_packageUrl": value}], CredentialPolicy()
        )
    (line,) = caplog.messages
    assert "(not shown)" in line and "FAKE" not in line


def test_a_large_graph_is_read_in_time() -> None:
    """50,000 packages: a generous bound on a linear walk."""
    graph = [
        {
            "spdxId": f"https://spdx.org/spdxdocs/d-1#Package-{i}",
            "type": "software_Package",
            "name": f"@scope/package-{i}",
            "comment": f"extras: a, b{i}",
            "software_packageVersion": f"1.{i}",
            "software_packageUrl": f"pkg:npm/%40scope/package-{i}@1.{i}",
        }
        for i in range(50_000)
    ]
    start = time.monotonic()
    assert not find_graph_credentials(graph)
    assert time.monotonic() - start < 120


_SCP = f"alice:{_SECRET}@h.example:o/r"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("software_packageVersion", _SCP),
        ("software_packageUrl", f"pkg:pypi/foo@{_SCP}"),
        ("software_homePage", f"//u:{_SECRET}@h.example/x"),
        ("name", f"//u:{_SECRET}@h.example/x"),
        *(
            ("comment", f"see https://u:a{mark}{_SECRET}@h.example/x now")
            for mark in "'\"`<"
        ),
    ],
)
def test_a_form_only_a_wider_reading_finds_is_refused(
    field: str, value: str, caplog: pytest.LogCaptureFixture
) -> None:
    """An scp-style version, a URL with no scheme, a quote in a password."""
    with caplog.at_level(logging.ERROR), pytest.raises(ValueError):
        check_graph_credentials([{"spdxId": "urn:a", field: value}], _REFUSE)
    assert f"/{field}, sha256:" in caplog.text and _SECRET not in caplog.text


@pytest.mark.parametrize("field", ["name", "comment", "software_homePage"])
@pytest.mark.parametrize("name", ["token", "page_token"])
def test_an_empty_secret_parameter_is_no_credential(field: str, name: str) -> None:
    for value in (f"https://h.example/x?{name}=", f"https://h.example/?{name}=&a=b"):
        assert not find_graph_credentials([{"spdxId": "urn:a", field: value}])


_LONG = f"https://u:{_SECRET}{'a' * 200}@h.example"
#: A licence's text on one line, a URL with a parameter named like a secret.
_MIT = "MIT License (see https://h.example/licence?key=mit) FOR A PARTICULAR"


@pytest.mark.parametrize(
    ("text", "name", "found"),
    [
        (_LONG, f"{_LONG[:57]}...", True),
        (f"MIT OR {_LONG}", f"MIT OR {_LONG[:50]}...", True),
        (f"See {_LONG}", f"See {_LONG[:50]}...", True),
        (f"Acme ({_LONG})", "Acme", True),
        ("Acme, mail a@h.example (https://h.example/x)", "Acme", False),
        (f"{_MIT} PURPOSE AND NONINFRINGEMENT.".ljust(501, "."), "MIT", False),
        (f"MIT AND ({_LONG})", "MIT", True),
        (f"{_LONG}\nMore.", f"{_LONG[:57]}...", False),
        (_LONG, _LONG, True),
        (f"\n{_LONG}\n", None, True),
    ],
    ids=[
        "url",
        "expression",
        "sentence",
        "name-and-link",
        "no-credential",
        "whole-text-on-a-line",
        "group",
        "lines",
        "whole",
        "unnamed",
    ],
)
def test_a_licence_of_one_line_is_read_whole(
    text: str, name: str | None, found: bool
) -> None:
    """Not by its name, which may be cut."""
    element = {"type": "simplelicensing_SimpleLicensingText", "name": name}
    graph = [{**element, "simplelicensing_licenseText": text}]
    assert bool(find_graph_credentials(graph)) is found
