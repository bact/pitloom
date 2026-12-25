# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence claims of a library caller: ``license_name=`` and
``license_concluded=`` with words, a claim or nothing in ``provenance``.

See also: test_license_package_claims.py (the claims Pitloom's readers make)
and tests/core/test_invalid_claim.py (the errors of a caller's entry).
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.license_text_ref import text_ref
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.messages import CodedValueError
from tests._assembling import build
from tests._license_graph import graph_of, project_graph
from tests._root_licence import main_package
from tests.provenance_helpers import licence_claims

from ._licence_claims_shared import MATCHED, TOOL, claim_of

pytestmark = pytest.mark.usefixtures("licenseid_db_path")

_Facets = dict[str, Any]


def _claims(
    name: str | None, concluded: str | None = None, /, **given: Any
) -> list[_Facets]:
    """The licence claims of a project a library caller describes; *given*
    are the entries of its provenance: a claim, or text."""
    entries = {
        key: claims_entry(one) if isinstance(one, cm.Claim) else one
        for key, one in given.items()
    }
    metadata = ProjectMetadata(
        name="demo", license_name=name, license_concluded=concluded, provenance=entries
    )
    document = DocumentModel(project=metadata, creation_metadata=CreationMetadata())
    graph = graph_of(build(document, provenance=ProvenanceConfig(detail="full")))
    return licence_claims(graph, main_package(graph))


@pytest.mark.parametrize(
    ("given", "location", "note"),
    [
        ({}, "license_name", None),
        ({"license": "Source: a wiki"}, "license_name", "Source: a wiki"),
        ({"license": caller_claim("license", "told")}, None, "told"),
    ],
    ids=["none", "words", "claim"],
)
def test_a_library_callers_licence_is_the_callers_claim(
    given: dict[str, cm.Claim | str], location: str | None, note: str | None
) -> None:
    declared = _claims("MIT", **given)[0]
    assert (declared["value"], declared["asserter"]) == ("MIT", "sbom-author")
    assert (declared["kind"], declared.get("note")) == ("caller", note)
    assert declared.get("location") == location


@pytest.mark.parametrize("words", [None, "told"])
def test_the_two_licences_of_a_caller_are_told_apart_by_argument(
    words: str | None,
) -> None:
    given = {} if words is None else {"license": words, "license_concluded": words}
    claims = _claims("MIT", "MIT", **given)
    assert [(c["location"], c.get("note")) for c in claims] == [
        ("license_name", words),
        ("license_concluded", words),
    ]


def test_the_change_of_a_callers_value_is_whole() -> None:
    """With no provenance: read by LicenseID, as a manifest's value is."""
    declared = _claims("Apache2 OR GPL-2.0+ OR GPL-2.0")[0]
    assert declared["change"] == ["respelled", "expanded"]
    assert declared["written"] == "Apache2 OR GPL-2.0+ OR GPL-2.0"
    assert declared["tool"] == TOOL
    assert declared["resolution"] == [
        "Apache2 -> Apache-2.0 (separator, version_spelling)"
    ]
    assert declared["expansion"] == [
        "",
        "GPL-2.0+ -> GPL-2.0-or-later (plus_to_or_later)",
    ]
    assert declared["superseded"].startswith("GPL-2.0 (")


_TOOL_CLAIM: _Facets = {"asserter": cm.SBOM_TOOL, "note": "n"}
_STEPS = cm.ChangeSteps(written="Apache 2", kinds=("respelled",), tool="foo 1")
_CHANGE = {"change": ["respelled"], "written": "Apache 2", "tool": "foo 1"}
_BY_NAME = {"method": cm.PARSED, "technique": cm.TECHNIQUE_LICENSE_NAME}
_BY_TEXT = {**MATCHED, "tool": "foo 1"}
#: Sound claims a library caller may give, by what each states, with the
#: facets the SBOM then holds as given.
_SOUND: dict[str, tuple[cm.Claim, _Facets]] = {
    "plain": (claim_of("a"), {"source": "a"}),
    "agent": (
        claim_of("a", asserter=cm.AI_AGENT, basis=cm.INFERRED),
        {"asserter": "ai-agent", "basis": "inferred"},
    ),
    "not-measured": (
        claim_of("a", **_TOOL_CLAIM, basis=cm.NOT_MEASURED, reason="tool-missing"),
        {"basis": "not-measured", "reason": "tool-missing", "note": "n"},
    ),
    "lower-bound": (
        claim_of("a", **_TOOL_CLAIM, basis=cm.LOWER_BOUND, budget="1 B"),
        {"basis": "lower-bound", "budget": "1 B"},
    ),
    "tool": (claim_of("a", tool="foo 1"), {"tool": "foo 1"}),
    "change": (claim_of("a", change=_STEPS), _CHANGE),
    "by-name": (claim_of("a", change=_STEPS, **_BY_NAME), {**_BY_NAME, **_CHANGE}),
    "matched": (claim_of("a", **_BY_TEXT), _BY_TEXT),
    "resolution": (claim_of("a", resolutions=("p > q",)), {"resolution": ["p > q"]}),
    "expansion": (claim_of("a", expansions=("p",)), {"expansion": ["p"]}),
    "superseded": (claim_of("a", superseded="zz"), {"superseded": "zz"}),
}
_VALUES = ("Apache-2.0", "Apache 2.0", "apache-2.0", "GPL-2.0", "GPL-2.0+", "UNKNOWN")


@pytest.mark.parametrize("slot", ["license", "license_concluded"])
@pytest.mark.parametrize("name", _SOUND)
def test_a_sound_claim_of_a_caller_stays_sound_and_keeps_its_facets(
    name: str, slot: str
) -> None:
    claim, kept = _SOUND[name]
    assert not cm.claim_problems(claim)
    for value in _VALUES:
        given = {slot: claim}
        declared = slot == "license"
        claims = _claims(value, **given) if declared else _claims("MIT", value, **given)
        found = claims[0 if declared else -1]
        assert kept.items() <= found.items(), value
        assert ("value" in found) == (name not in ("not-measured", "lower-bound"))


@pytest.mark.parametrize(
    ("claim", "expected"),
    [
        # A claim holds one tool: LicenseID's change is its Resolution alone.
        (_SOUND["tool"][0], {"tool": "foo 1"}),
        (
            _SOUND["plain"][0],
            {"tool": TOOL, "change": ["respelled"], "written": "Apache 2.0"},
        ),
    ],
    ids=["callers-tool", "no-tool"],
)
def test_how_a_value_was_changed_beside_the_callers_tool(
    claim: cm.Claim, expected: _Facets
) -> None:
    found = _claims("Apache 2.0", license=claim)[0]
    assert found["resolution"] == ["Apache 2.0 -> Apache-2.0 (separator)"]
    keys = ("tool", "change", "written")
    assert {key: found[key] for key in keys if key in found} == expected


_LONG = "Terms\n" + "one word " * 20


@pytest.mark.parametrize(
    ("stated", "name", "value", "written"),
    [
        ("MIT", "MIT", "MIT", None),
        ("mit", "MIT", "MIT", None),
        ("Apache 2.0", "Apache-2.0", "Apache-2.0", "Apache 2.0"),
        ("Apache-2.0", "Apache 2.0", "Apache-2.0", "Apache 2.0"),
        (" Apache2 ", "Apache 2.0", "Apache-2.0", "Apache2"),
        ("NOASSERTION", "UNKNOWN", "NOASSERTION", "UNKNOWN"),
        ("BSD License", "License :: OSI Approved :: BSD License", None, None),
        (_LONG, _LONG, text_ref(_LONG.strip()), None),
        (text_ref(_LONG.strip()), _LONG, text_ref(_LONG.strip()), None),
    ],
    ids=["same", "case", "claim", "name", "both", "word", "trove", "text", "ref"],
)
def test_a_callers_claim_takes_the_licence_as_recorded(
    stated: str, name: str, value: str | None, written: str | None
) -> None:
    """Its own spelling, else the argument's, is what was written; a change of
    form has none."""
    found = _claims(name, license=claim_of("a", value=stated))[0]
    assert found["value"] == (value or name)
    assert found.get("written") == written
    assert found.get("change") == (
        ["respelled"] if written else ["form"] if stated == "mit" else None
    )


@pytest.mark.handed_in_bad_data
@pytest.mark.parametrize("slot", ["license", "license_concluded"])
@pytest.mark.parametrize("stated", ["Apache-2.0", " "], ids=["other", "blank"])
def test_a_callers_claim_of_another_licence_is_refused(slot: str, stated: str) -> None:
    claim = claim_of("a.txt", value=stated)
    with pytest.raises(CodedValueError) as raised:
        _claims("MIT", "MIT", **{slot: claim})
    assert raised.value.pitloom_code == "claim-invalid/entry"
    text = str(raised.value)
    assert f"FILE=a.txt: {slot}: " in text
    assert f"states '{stated.strip()}', the licence given is 'MIT'" in text


_UNSOUND = {
    "asserter-basis-pair": claim_of("a", asserter=cm.AI_AGENT),
    "source-missing": cm.Claim(
        field="license", asserter=cm.ORIGINATOR, basis=cm.DECLARED
    ),
}


@pytest.mark.handed_in_bad_data
@pytest.mark.parametrize("slot", ["license", "license_concluded"])
@pytest.mark.parametrize("rule", _UNSOUND)
def test_a_callers_claim_that_breaks_a_rule_is_refused_by_its_key(
    rule: str, slot: str
) -> None:
    entry = ClaimEntry.of((_UNSOUND[rule],))
    with pytest.raises(CodedValueError, match=rf" {slot}: .*\({rule}\)") as raised:
        _claims("MIT", "MIT", **{slot: entry})
    assert raised.value.pitloom_code == "claim-invalid/entry"


@pytest.mark.parametrize("name", [None, "  "], ids=["none", "blank"])
def test_an_entry_of_a_licence_the_caller_does_not_give_is_dropped(
    name: str | None,
) -> None:
    given = {"license": "Source: x", "license_concluded": "Source: y"}
    metadata = ProjectMetadata(
        name="demo", license_name=name, provenance={**given, "version": "Source: z"}
    )
    text = str(project_graph(metadata))
    assert "Source: x" not in text and "Source: y" not in text
    assert _claims(name, **given) == []
