# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merge keeps the text of every text field: the words beside a credential
masked, and the form feed of a description quoting a licence text.

See also: tests/export/test_spdx3_credentials_conflicts.py (the masking) and
tests/test_display_escape_base_agreement.py (the display escape).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.__main__ import main
from pitloom.assemble.spdx3 import _display_text
from pitloom.assemble.spdx3._fragments_stated import field_of
from pitloom.core.untrusted_text import escape_display_controls_in_iri
from pitloom.export._spdx3_credentials._fields import (
    URL_FIELDS,
    URL_READING,
    is_url_record_field,
)

pytestmark = pytest.mark.platform  # fragments written and read

_AT = "https://e.example/"
#: The types that have, between them, every text field but a security one.
_TYPES = (
    spdx3.ai_AIPackage,
    spdx3.dataset_DatasetPackage,
    spdx3.simplelicensing_SimpleLicensingText,
    spdx3.simplelicensing_LicenseExpression,
)
#: Each text field a merge can keep, and whether it holds a list.
_TEXT_FIELDS = {
    prop: is_list
    # pylint: disable-next=protected-access
    for prop, escape, is_list in _display_text._FIELDS
    if escape is not escape_display_controls_in_iri
    and prop != "standardName"
    and not prop.startswith("security_")
}


def _type_of(prop: str) -> str:
    """The compact type name of an element that has *prop*."""
    return next(one.__name__ for one in _TYPES if hasattr(one(), prop))


def _write(path: Path, *elements: dict[str, Any]) -> None:
    author = {"type": "Person", "spdxId": _AT + "p", "name": "P"}
    info = {
        "@id": "_:c",
        "type": "CreationInfo",
        "specVersion": "3.0.1",
        "created": "2026-01-01T00:00:00Z",
        "createdBy": [_AT + "p"],
    }
    graph = [info, *({**one, "creationInfo": "_:c"} for one in (author, *elements))]
    context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
    data = {"@context": context, "@graph": graph}
    path.write_bytes(json.dumps(data).encode())


def _merged(folder: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, dict[str, Any]]:
    """The elements of the merge of *folder*, by id."""
    out = folder.with_suffix(".json")
    argv = ["loom", "merge", str(folder), "-o", str(out)]
    monkeypatch.setattr("sys.argv", argv)
    assert main() in (0, None)
    graph = json.loads(out.read_bytes())["@graph"]
    return {one["spdxId"]: one for one in graph if "spdxId" in one}


def _two_that_differ(tmp_path: Path, prop: str, *values: str) -> Path:
    """A folder of fragments, each with one of *values* as an element's *prop*."""
    folder = tmp_path / "in"
    folder.mkdir()
    for number, value in enumerate(values):
        held = [value] if _TEXT_FIELDS[prop] else value
        element = {"type": _type_of(prop), "spdxId": _AT + "x", prop: held}
        if prop != "simplelicensing_licenseText" and "Text" in element["type"]:
            element["simplelicensing_licenseText"] = "T"
        if element["type"] == "dataset_DatasetPackage":
            element["dataset_datasetType"] = ["text"]
        _write(folder / f"{number}.json", element)
    return folder


@pytest.mark.parametrize(
    "text, written",
    [
        ("https://h.example/?token=Zq7S9 more, here", "https://h.example/?token=***"),
        ("https://h.example/?token=Zq7S9\tmore, here", "https://h.example/?token=***"),
        ("https://u:Zq7S9@h.example/ more, here", "https://***:***@h.example/"),
        ("https://h.example: ask me@x.example", None),
    ],
    ids=["parameter", "tab", "password", "email"],
)
@pytest.mark.parametrize("prop", sorted(_TEXT_FIELDS))
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_words_after_a_url_stay(
    prop: str,
    text: str,
    written: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Two fragments state *prop* differently, the kept value a text that
    starts with a URL."""
    other = f"or {text}"
    folder = _two_that_differ(tmp_path, prop, text, other)
    found = _merged(folder, monkeypatch)
    kept = found[_AT + "x"][prop]
    if _TEXT_FIELDS[prop]:
        assert kept == [text, other]  # no conflict: both, as stated
        return
    if prop.startswith("simplelicensing_"):  # no conflict: two licences
        assert {one[prop] for one in found.values() if prop in one} == {text, other}
        assert "Zq7S9" not in caplog.text and "different licences" in caplog.text
        assert not any(
            '"conflict"' in one.get("statement", "") for one in found.values()
        )
        return
    if prop == "comment":
        assert kept == f"{text}; {other}"
        return
    shown = text if written is None else written + text[-len(" more, here") :]
    assert kept == shown
    (record,) = (
        json.loads(one["statement"])
        for one in found.values()
        if '"kind":"conflict"' in one.get("statement", "")
    )
    assert [one["value"] for one in record["candidate"]] == [shown, f"or {shown}"]
    masked = [m for m in caplog.messages if "states it masked" in m]
    assert bool(masked) == (written is not None)
    assert "Zq7S9" not in caplog.text
    # It may be a password with a space in it: told of, not rewritten.
    assert ("as written" in caplog.text) == (written is None)

    # Merged again, it says the same.
    again = tmp_path / "again"
    again.mkdir()
    (again / "m.json").write_bytes(folder.with_suffix(".json").read_bytes())
    assert _merged(again, monkeypatch)[_AT + "x"][prop] == shown


def test_a_merge_of_a_merged_sbom_and_its_fragments_says_each_value_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One text in a URL field and in a description, each read as its own."""
    text = "https://h.example/?token=Zq7S9 more"
    folder = tmp_path / "in"
    folder.mkdir()
    for name, value in (("a", text), ("b", "https://o.example/")):
        held = {"software_homePage": value, "description": value, "name": "x"}
        element = {"type": "software_Package", "spdxId": _AT + "x", **held}
        _write(folder / f"{name}.json", element)
    first = _merged(folder, monkeypatch)
    (folder / "c.json").write_bytes(folder.with_suffix(".json").read_bytes())
    second = _merged(folder, monkeypatch)
    masks = {
        "home_page_url": "https://h.example/?token=***",
        "description": "https://h.example/?token=*** more",
    }
    for found in (first, second):
        assert found[_AT + "x"]["software_homePage"] == masks["home_page_url"]
        assert found[_AT + "x"]["description"] == masks["description"]
        records = [
            json.loads(one["statement"])
            for one in found.values()
            if '"kind":"conflict"' in one.get("statement", "")
        ]
        assert {
            one["field"]: sorted(c["value"] for c in one["candidate"])
            for one in records
        } == {of: [mask, "https://o.example/"] for of, mask in masks.items()}


@pytest.mark.parametrize("control, kept", [("\f", "\f"), ("\u202e", "\\u202e")])
def test_a_relationship_s_description_keeps_a_form_feed_alone(
    control: str,
    kept: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """As ``--describe-relationship`` writes it, quoting a licence text."""
    folder = tmp_path / "in"
    folder.mkdir()
    ends = {"from": _AT + "x", "to": [_AT + "l"]}
    _write(
        folder / "a.json",
        {"type": "software_Package", "spdxId": _AT + "x", "name": "x"},
        {
            "type": "simplelicensing_SimpleLicensingText",
            "spdxId": _AT + "l",
            "simplelicensing_licenseText": "One\fTwo",
        },
        {
            "type": "Relationship",
            "spdxId": _AT + "r",
            "relationshipType": "other",
            "description": f"x hasDeclaredLicense: One{control}Two",
            "summary": "a\fb",
            **ends,
        },
    )
    relation = _merged(folder, monkeypatch)[_AT + "r"]
    assert relation["description"] == f"x hasDeclaredLicense: One{kept}Two"
    assert relation["summary"] == "a\\u000cb"
    (said,) = (m for m in caplog.messages if "control characters" in m)
    assert ("description" in said) == (kept != control)


def test_the_field_of_a_url_property_is_read_as_a_url() -> None:
    """The masker knows each name a merge gives the field of one."""
    names = {field_of(k, None) for k, v in URL_FIELDS.items() if v == URL_READING}
    assert {"home_page_url", "download_url"} <= names
    assert [name for name in sorted(names) if not is_url_record_field(name)] == []
    assert not is_url_record_field(field_of("description", None))
