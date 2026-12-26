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

import logging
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
from tests._code_records import coded
from tests._license_graph import graph_of, project_graph
from tests._root_licence import MIT_TEXT, main_package
from tests.provenance_helpers import licence_claims

from ._licence_claims_shared import MATCHED, TOOL, claim_of

pytestmark = pytest.mark.usefixtures("licenseid_db_path")

_Facets = dict[str, Any]

#: Words of a caller that no claim could be read from, and are none.
_NO_CLAIM = "Source: a | Asserter: nobody"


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
        ({"license": _NO_CLAIM}, "license_name", _NO_CLAIM),
        ({"license": "  "}, "license_name", None),
        ({"license": caller_claim("license", "told")}, None, "told"),
    ],
    ids=["none", "words", "like-a-claim", "blank", "claim"],
)
@pytest.mark.parametrize("name", ["MIT", MIT_TEXT.decode()], ids=["id", "text"])
def test_a_library_callers_licence_is_the_callers_claim(
    name: str, given: dict[str, cm.Claim | str], location: str | None, note: str | None
) -> None:
    """Also of a whole licence text: the match adds nothing to the words."""
    declared = _claims(name, **given)[0]
    assert "method" not in declared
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
    assert declared["resolution"] == {
        "1": "Apache2 -> Apache-2.0 (separator, version_spelling)"
    }
    assert declared["expansion"] == {
        "2": "GPL-2.0+ -> GPL-2.0-or-later (plus_to_or_later)"
    }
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
    "resolution": (
        claim_of("a", resolutions=((2, "p > q"),)),
        {"resolution": {"2": "p > q"}},
    ),
    "expansion": (claim_of("a", expansions=((1, "p"),)), {"expansion": {"1": "p"}}),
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


_STEP = "Apache 2.0 -> Apache-2.0 (separator)"
_RESPELT_BESIDE = {"tool": "foo 1", "change": ["respelled"]}


@pytest.mark.parametrize(
    ("name", "claim", "expected"),
    [
        # A claim holds one tool, the caller's; the change is said whole.
        (
            "Apache 2.0",
            _SOUND["tool"][0],
            {**_RESPELT_BESIDE, "written": "Apache 2.0", "resolution": {"1": _STEP}},
        ),
        (
            "MIT OR Apache2",
            _SOUND["tool"][0],
            {
                **_RESPELT_BESIDE,
                "written": "MIT OR Apache2",
                "resolution": {
                    "2": "Apache2 -> Apache-2.0 (separator, version_spelling)"
                },
            },
        ),
        # The sign between the operands: no operand has a step.
        ("MIT/Zlib", _SOUND["tool"][0], {**_RESPELT_BESIDE, "written": "MIT/Zlib"}),
        ("MIT/MIT", _SOUND["tool"][0], {**_RESPELT_BESIDE, "written": "MIT/MIT"}),
        # A claim of a match has no written value.
        (
            "Apache 2.0",
            _SOUND["matched"][0],
            {**_RESPELT_BESIDE, "resolution": {"1": _STEP}},
        ),
        # A change of form has no tool.
        ("apache-2.0", _SOUND["tool"][0], {"tool": "foo 1", "change": ["form"]}),
        (
            "Apache 2.0",
            _SOUND["plain"][0],
            {
                "tool": TOOL,
                "change": ["respelled"],
                "written": "Apache 2.0",
                "resolution": {"1": _STEP},
            },
        ),
    ],
    ids=["callers-tool", "compound", "sign", "one-twice", "matched", "form", "no-tool"],
)
def test_how_a_value_was_changed_beside_the_callers_tool(
    name: str, claim: cm.Claim, expected: _Facets
) -> None:
    found = _claims(name, license=claim)[0]
    keys = ("tool", "change", "written", "resolution")
    assert {key: found[key] for key in keys if key in found} == expected


_TEXT = MIT_TEXT.decode()


@pytest.mark.parametrize("as_text", [False, True], ids=["entry", "claim-text"])
@pytest.mark.parametrize(
    ("claim", "expected"),
    [
        (claim_of("a", note="n"), {**MATCHED, "source": "a", "note": "n"}),
        (claim_of("a", value="MIT"), MATCHED),
        (claim_of("a", value=" ".join(_TEXT.split())), MATCHED),
        (claim_of("a", tool="foo 1"), {"tool": "foo 1"}),
        (claim_of("a", **_BY_TEXT), _BY_TEXT),
        # What the SBOM's author declares holds no match.
        (claim_of("a", asserter=cm.SBOM_AUTHOR), {"asserter": "sbom-author"}),
    ],
    ids=["plain", "id", "same-text", "tool", "matched", "author"],
)
def test_a_callers_claim_of_a_whole_text_comes_through_with_the_match(
    claim: cm.Claim, expected: _Facets, as_text: bool
) -> None:
    given = cm.claim_text(claim) if as_text else claims_entry(claim)
    found = _claims(_TEXT, license=given)[0]
    assert (found["value"], found["source"]) == ("MIT", "a")
    assert expected.items() <= found.items()
    matched = {key: found[key] for key in MATCHED if key in found}
    assert matched.items() <= expected.items()


def test_a_claim_beside_the_callers_first_gets_no_match() -> None:
    entry = claims_entry(claim_of("a"), claim_of("b", value="ISC"))
    first, second = _claims(_TEXT, license=entry)[:2]
    assert (first["method"], second["source"]) == ("matched", "b")
    assert "method" not in second


@pytest.mark.parametrize("name", ["MIT", _TEXT], ids=["id", "text"])
def test_a_caller_may_name_licenseid_alone(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Its version can be read: only one that cannot is said."""
    claim = claim_of("a", **{**MATCHED, "tool": "licenseid"})
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert _claims(name, license=claim)[0]["tool"] == "licenseid"
    assert "tool-version-unreadable" not in {code for code, _ in coded(caplog)}


@pytest.mark.parametrize(
    ("written", "shown"),
    [("\ufeffAcme terms", ["Acme terms", "Acme terms"]), ("\ufeff", [])],
    ids=["led", "alone"],
)
def test_a_byte_order_mark_is_no_licence(written: str, shown: list[str]) -> None:
    assert [c["value"] for c in _claims(written, written)] == shown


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
@pytest.mark.parametrize("name", ["MIT", _TEXT], ids=["id", "text"])
def test_a_callers_claim_of_another_licence_is_refused(
    name: str, slot: str, stated: str
) -> None:
    claim = claim_of("a.txt", value=stated)
    with pytest.raises(CodedValueError) as raised:
        _claims(name, "MIT", **{slot: claim})
    assert raised.value.pitloom_code == "claim-invalid/entry"
    text = str(raised.value)
    assert f"FILE=a.txt: {slot}: " in text
    assert f"states '{stated.strip()}', the licence given is 'MIT'" in text


_UNSOUND: dict[str, cm.ClaimText] = {
    "asserter-basis-pair": ClaimEntry.of((claim_of("a", asserter=cm.AI_AGENT),)),
    "source-missing": ClaimEntry.of(
        (cm.Claim(field="license", asserter=cm.ORIGINATOR, basis=cm.DECLARED),)
    ),
    "value-not-in-list": cm.ClaimText(_NO_CLAIM),
    "repeated-key": cm.ClaimText("Source: a | Source: b"),
    "no-key": cm.ClaimText(" "),
}


@pytest.mark.handed_in_bad_data
@pytest.mark.parametrize("slot", ["license", "license_concluded"])
@pytest.mark.parametrize("rule", _UNSOUND)
@pytest.mark.parametrize("name", ["MIT", _TEXT], ids=["id", "text"])
def test_a_callers_claim_that_breaks_a_rule_is_refused_by_its_key(
    name: str, rule: str, slot: str
) -> None:
    """A claim string that does not read whole too, where plain words that
    look like one are words."""
    entry = _UNSOUND[rule]
    with pytest.raises(CodedValueError, match=rf" {slot}: .*\({rule}\)") as raised:
        _claims(name, "MIT", **{slot: entry})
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
