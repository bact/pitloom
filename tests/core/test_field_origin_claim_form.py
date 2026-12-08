# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim-form helpers of project metadata: one entry of one or more
claims, a stand-in mark, a TOML key, a location of several keys, a table
written per part, a backend's ``Tool``.

See also: ``tests/core/test_legacy_entry.py``.
"""

from __future__ import annotations

from importlib.metadata import version

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim import entry as ce
from pitloom.core.field_origin import (
    backend_tool,
    dotted_key,
    located,
    project_url_field,
    stated_claim,
    stated_claim_entry,
    table_entry,
)
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry, stand_in_mark

_SOURCE = cm.SourceRef(label="pyproject.toml", kind=cm.KIND_MANIFEST, location="k")


def test_claims_entry_checks_each_claim() -> None:
    with pytest.raises(InternalError, match="needs a claim"):
        claims_entry()
    with pytest.raises(InternalError, match="breaks"):
        claims_entry(cm.Claim(field="name", source=_SOURCE))
    with pytest.raises(InternalError, match="with a source"):
        claims_entry(
            cm.Claim(
                field="name",
                asserter=cm.SBOM_TOOL,
                method=cm.SYNTHESIZED,
                basis=cm.INFERRED,
            )
        )


def test_stated_claim_entry() -> None:
    entry = stated_claim_entry("name", _SOURCE)
    assert entry == (
        "Source: pyproject.toml | Kind: manifest | Location: k | "
        "Asserter: originator | Basis: declared"
    )
    assert entry.claims == (stated_claim("name", _SOURCE),)


def test_stand_in_mark() -> None:
    stand_in = cm.StandIn(field="name", technique=cm.STAND_IN_ROOT, value="x")
    mark = stand_in_mark(stand_in)
    assert isinstance(mark, ce.StandInText)
    assert mark.technique == "stand-in-root"


@pytest.mark.parametrize(
    ("keys", "expected"),
    [
        (("project", "urls", "Homepage"), "project.urls.Homepage"),
        (("project", "urls", "Bug Tracker"), 'project.urls."Bug Tracker"'),
        (("project", "urls", "a.b, c"), 'project.urls."a.b, c"'),
        (("project", "urls", 'say "hi"'), 'project.urls."say \\"hi\\""'),
        (("project", "urls", "Döku"), 'project.urls."Döku"'),
    ],
    ids=["bare", "space", "dot-comma", "quote", "non-ascii"],
)
def test_dotted_key(keys: tuple[str, ...], expected: str) -> None:
    assert dotted_key(*keys) == expected


@pytest.mark.parametrize(
    ("keys", "expected"),
    [((), None), (("a",), "a"), (("a", "b"), ("a", "b"))],
    ids=["none", "one", "two"],
)
def test_located(keys: tuple[str, ...], expected: object) -> None:
    assert located(iter(keys)) == expected


def test_table_entry_parts_and_whole() -> None:
    whole = stated_claim("urls", _SOURCE)
    part = stated_claim("urls", cm.SourceRef(label="a", kind=cm.KIND_MANIFEST))
    entry = table_entry(whole, [("Source", part)])
    assert [c.field for c in entry.claims] == ["project_url.Source"]
    assert table_entry(whole, []).claims == (whole,)
    assert project_url_field("Homepage") == "project_url.Homepage"


def test_backend_tool() -> None:
    assert backend_tool("hatchling") == f"hatchling {version('hatchling')}"
