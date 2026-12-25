# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A mask Pitloom wrote is no credential: an SBOM that states one can be read
again, in the ``refuse`` mode too; what stands beside a mask still counts.

See also: tests/export/test_spdx3_credentials_conflicts.py (the masking).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom
from pitloom.assemble.spdx3._fragments_stated import field_of
from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from pitloom.export._spdx3_credentials import check_graph_credentials, mask_graph_values
from pitloom.export._spdx3_credentials._fields import (
    URL_FIELDS,
    URL_READING,
    is_url_record_field,
)
from tests.export.test_spdx3_credentials_conflicts import _S, _conflict

pytestmark = pytest.mark.platform  # fragments written and read

_REFUSE = CredentialPolicy(refuse=True)
_AT = "https://h.example/"
_TOKEN = "ghp_" + "a" * 36


def _checked(value: str) -> None:
    graph: list[dict[str, Any]] = [{"type": "P", "software_homePage": value}]
    check_graph_credentials(graph, _REFUSE)


@pytest.mark.parametrize(
    "value",
    [
        "https://***:***@h.example/",
        "https://***:***@***",
        "https://h.example/ghp_***",
        "***:***@h.example:o/r",
        f"{_AT}?token=***",
        f"{_AT}?token=***&sig=***&x=1",
        f"{_AT}?a=1;token=***;b=2",
        f"{_AT}#token=***",
        f"{_AT}?token=***.",
        f"{_AT}?token=*** more text",
        f"{_AT}?to%6Ben=***",
        f"{_AT}?q=https%3A%2F%2Fh%2F%3Ftoken%3D***",
        f"{_AT}?q=https%3A%2F%2Fh%2F%3Ftoken%3D***%26x%3D1",
        f"{_AT}?q=https%3A%2F%2Fh%2F%3Bsig%3D***%3Bx%3D1",
        f"foo @ {_AT}?token=***",
        f"{_AT}?q=https%3A%2F%2Fh%2F%3Fa%3D1%26token%3D***",
        "https%3A%2F%2F***:***@h.example/",
        f"{_AT}?token=***\\u000cb",
        f"{_AT}?token=***\\u2028b",
    ],
)
def test_a_mask_is_no_credential(value: str, caplog: pytest.LogCaptureFixture) -> None:
    _checked(value)
    assert not caplog.messages


@pytest.mark.parametrize(
    "value",
    [
        "https://***:pw9x@h.example/",
        "https://u:S9x***:***@h.example/",
        "https://S9xk***:***@h.example/",
        "https://u:S9x ***:***@h.example/",
        "https://u:S9x=***:***@h.example/",
        f"{_AT}?https://u:S9x@h2.example/x=***",
        f"{_AT}?{_TOKEN}=***",
        f"{_AT}?token=***\\u200bS9x",
        "https://Zq7S9xkLm2@h.example/?token=***",
        f"https://***:***@h.example/{_TOKEN}",
        "https://***:***@h.example/?token=S9x",
        f"{_AT}?token=***S9x",
        f"{_AT}?token=S9x***",
        f"{_AT}?token=***;S9x",
        f"{_AT}?token=***%53x",
        f"{_AT}?token=***&password=S9x",
        f"{_AT}?token=*** more?password=S9x",
        f"{_AT}?token=*** https://u:S9x@h.example/",
        f"{_AT}?q=https%3A%2F%2Fh%2F%3Ftoken%3D***%26password%3DS9x",
    ],
)
def test_a_credential_beside_a_mask_is_refused(value: str) -> None:
    with pytest.raises(ValueError, match="credential"):
        _checked(value)


@pytest.mark.parametrize("accepted", [True, False])
def test_a_mask_beside_a_record_that_held_a_credential_is_none(
    accepted: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """The record's own value alone refuses the SBOM, unless accepted."""
    value = "https://u:S9xk@h.example/new"
    accept = (fingerprint(value),) if accepted else ()
    pages = [f"{_AT}?token=***", value]
    graph = [_conflict(value, of="home_page_url")]
    graph += [{"type": "P", "software_homePage": page} for page in pages]
    policy = CredentialPolicy(refuse=True, accepted=frozenset(accept))
    stated = mask_graph_values(graph)
    if accepted:
        check_graph_credentials(graph, policy, stated=stated)
    else:
        with pytest.raises(ValueError, match="1 URL value"):
            check_graph_credentials(graph, policy, stated=stated)
    assert "S9xk" not in json.dumps(graph) and "S9xk" not in caplog.text


@pytest.mark.parametrize("secret", ["?token=S9xk", "?token=S9xk\fb", "u:S9xk@"])
@pytest.mark.parametrize("prop", ["software_homePage", "description"])
def test_a_merged_sbom_that_states_masks_can_be_merged_again(
    prop: str, secret: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    url = f"{_AT}{secret}" if "?" in secret else _AT.replace("//", f"//{secret}")
    parts, again = tmp_path / "parts", tmp_path / "again"
    parts.mkdir()
    again.mkdir()
    for name, value in (("a", url), ("b", f"{_AT}other")):
        graph = [
            {
                "@id": "_:c",
                "type": "CreationInfo",
                "specVersion": "3.0.1",
                "created": "2026-01-01T00:00:00Z",
                "createdBy": [_AT + "p"],
            },
            {"type": "Person", "spdxId": _AT + "p", "creationInfo": "_:c"},
            {
                "type": "software_Package",
                "spdxId": _AT + "x",
                "name": "x",
                "creationInfo": "_:c",
                prop: value,
            },
        ]
        context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
        document = {"@context": context, "@graph": graph}
        (parts / f"{name}.json").write_bytes(json.dumps(document).encode())
    once = generate_merged_sbom(parts)
    assert "S9xk" not in once and "***" in once
    (again / "once.json").write_bytes(once.encode())
    caplog.clear()
    twice = generate_merged_sbom(again, credentials=_REFUSE)
    assert "***" in twice
    assert "credential" not in caplog.text


@pytest.mark.parametrize(
    "of, value, prop, stated, written",
    [
        (
            "home_page_url",
            f"https://john.smith: {_S}@h.example/x",
            "description",
            f"https://john.smith: {_S}@h.example/x",
            "https://***:***@h.example/x",
        ),
        (
            "description",
            f"https://h.example/x?token={_S} more",
            "software_homePage",
            f"https://g.example/x?token={_S} TAIL",
            "https://g.example/x?token=***",
        ),
        (
            "description",
            f"https://h.example/x?token={_S} more",
            "description",
            f"https://g.example/x?token={_S} words",
            "https://g.example/x?token=*** words",
        ),
        (
            "description",
            f"https://u:{_S}@h.example/what now?session=abc12",
            "description",
            f"https://u:{_S}@h.example/what now?session=abc12",
            "https://***:***@h.example/what now?session=***",
        ),
        (
            "description",
            f"bob:{_S}\fTAIL@h.example:o/r",
            "description",
            f"see\fbob:{_S}\fTAIL@h.example:o/r",
            "see\f***:***@h.example:o/r",
        ),
    ],
    ids=["host-like-user", "url-field", "text-field", "weak-after-space", "scp"],
)
def test_a_copy_is_masked_as_far_as_its_field_goes(
    of: str, value: str, prop: str, stated: str, written: str
) -> None:
    graph = [_conflict(value, of=of), {"type": "software_Package", prop: stated}]
    mask_graph_values(graph)
    assert graph[1][prop] == written
    assert _S not in json.dumps(graph)
    before = json.dumps(graph)
    mask_graph_values(graph)
    assert json.dumps(graph) == before


def test_a_mask_before_a_comma_stays_as_it_is() -> None:
    """A second masking takes no more of the text."""
    graph = [_conflict(f"https://h.example/x?a=1&password={_S};b=1, more text")]
    mask_graph_values(graph)
    before = json.dumps(graph)
    assert "more text" in before and _S not in before
    mask_graph_values(graph)
    assert json.dumps(graph) == before


def test_a_merge_names_each_url_property_as_the_masker_knows_it() -> None:
    """The masker reads the ``field`` a merge writes: a name one of them alone
    has would have a URL field read as text."""
    named = {
        key: field_of(key, None)
        for key, reading in URL_FIELDS.items()
        if reading is URL_READING
    }
    assert named["software_homePage"] == "home_page_url"
    assert [key for key, name in named.items() if not is_url_record_field(name)] == []
    assert not is_url_record_field(field_of("description", None))
