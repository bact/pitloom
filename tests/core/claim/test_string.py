# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the claim string and record: the fixed key order, the
sanitiser on every value, the one ``Tool`` and the round trip through
:func:`~pitloom.core.claim._string.parse_claim_string`.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._string`, ``test_string_parse.py``
(the parser's problems and its time on a long input).
"""

from __future__ import annotations

import json

import pytest

from pitloom.core.claim._records import ChangeSteps, Claim, SourceRef
from pitloom.core.claim._string import (
    KEY_ORDER,
    NUMBERED_KEYS,
    claim_record,
    claim_string,
    parse_claim_string,
)
from pitloom.core.claim._vocab import CHANGE_KINDS

_LICENSE_FILE = Claim(
    field="license",
    source=SourceRef(label="LICENSE", kind="package-file"),
    asserter="originator",
    method="matched",
    technique="license-text",
    tool="licenseid==0.10.0",
    basis="declared",
)

#: One claim per record kind the design names, each written with no
#: problem (README "Worked examples", change.md "Keys").
_KINDS: tuple[Claim, ...] = (
    Claim(
        field="license",
        source=SourceRef(
            label="pyproject.toml", kind="manifest", location="project.license"
        ),
        asserter="originator",
        basis="declared",
    ),
    _LICENSE_FILE,
    Claim(
        field="hash",
        source=SourceRef(label="data.bin", kind="artifact-content"),
        asserter="sbom-tool",
        method="derived",
        technique="content-hash",
        basis="not-measured",
        reason="over-cap",
    ),
    Claim(
        field="size",
        source=SourceRef(label="w.bin", kind="artifact-content", container="a.zip"),
        asserter="sbom-tool",
        method="derived",
        basis="lower-bound",
        budget="1048576",
        count="3",
    ),
    Claim(
        field="license",
        source=SourceRef(label="PyPI JSON API", kind="registry"),
        package="requests==2.32.3",
        asserter="originator",
        tool="licenseid==0.10.0",
        basis="declared",
        change=ChangeSteps(written="apache 2", kinds=("form", "respelled")),
        superseded="GPL-2.0 -> GPL-2.0-only",
        resolutions=("apache 2 -> Apache-2.0 (separator)", "b -> c"),
        expansions=("+ -> -or-later",),
    ),
    Claim(
        field="version",
        asserter="sbom-tool",
        method="synthesized",
        technique="file-name-stem",
        basis="inferred",
        rule="latest",
        value="1.0",
        note="picked over 0.9",
    ),
    Claim(field="dataset", asserter="ai-agent", basis="inferred", value=""),
)
_KIND_IDS = ("manifest", "matched", "not-measured", "budget", "change", "rule", "ai")


@pytest.mark.parametrize("claim", _KINDS, ids=_KIND_IDS)
def test_round_trip_per_record_kind(claim: Claim) -> None:
    text = claim_string(claim)
    parsed = parse_claim_string(text, field=claim.field)
    assert not parsed.problems
    assert parsed.claim == claim
    assert claim_string(parsed.claim) == text


def test_element_is_not_written_and_comes_from_the_caller() -> None:
    claim = Claim(field="license", element="SPDXRef-x", asserter="originator")
    text = claim_string(claim)
    assert "SPDXRef-x" not in text
    assert "license" not in text
    assert parse_claim_string(text, field="license", element="SPDXRef-x").claim == (
        claim
    )


def test_the_worked_example_reads_as_the_design_writes_it() -> None:
    assert claim_string(_LICENSE_FILE) == (
        "Source: LICENSE | Kind: package-file | Asserter: originator"
        " | Method: matched | Technique: license-text"
        " | Tool: licenseid==0.10.0 | Basis: declared"
    )


def test_every_key_is_written_in_key_order() -> None:
    everything = Claim(
        field="f",
        source=SourceRef(label="s", kind="config", location="l", container="c"),
        package="p",
        asserter="sbom-author",
        method="parsed",
        technique="t",
        tool="tool",
        basis="declared",
        reason="r",
        budget="b",
        count="n",
        change=ChangeSteps(written="w", kinds=("cut",)),
        superseded="sup",
        rule="ru",
        value="v",
        note="no",
        resolutions=("r1", "r2"),
        expansions=("e1",),
    )
    keys = [seg.partition(":")[0] for seg in claim_string(everything).split(" | ")]
    stems = [key.partition("-")[0] for key in keys]
    assert stems == sorted(stems, key=KEY_ORDER.index)
    assert set(stems) == set(KEY_ORDER)
    assert keys.count("Resolution-1") == keys.count("Resolution-2") == 1
    assert "Expansion-1" in keys


def test_key_order_is_one_tuple_with_the_numbered_stems_after_change() -> None:
    assert len(set(KEY_ORDER)) == len(KEY_ORDER)
    assert NUMBERED_KEYS < set(KEY_ORDER)
    change = KEY_ORDER.index("Change")
    assert {KEY_ORDER[change + 1], KEY_ORDER[change + 2]} == NUMBERED_KEYS
    assert KEY_ORDER[:2] == ("Source", "Kind")
    assert KEY_ORDER[-1] == "Note"


@pytest.mark.parametrize(
    ("claim", "expected"),
    [
        (Claim(field="f"), ""),
        (Claim(field="f", change=ChangeSteps()), ""),
        (Claim(field="f", source=SourceRef(label="")), "Source: "),
        (
            Claim(field="f", change=ChangeSteps(kinds=CHANGE_KINDS[:3])),
            "Change: form, respelled, expanded",
        ),
    ],
    ids=["nothing", "empty-change", "empty-label", "change-joined"],
)
def test_what_is_written_for_an_edge(claim: Claim, expected: str) -> None:
    assert claim_string(claim) == expected


@pytest.mark.parametrize(
    ("claim_tool", "change_tool", "written"),
    [
        ("a==1", None, "a==1"),
        (None, "b==2", "b==2"),
        ("a==1", "b==2", "a==1"),
        (None, None, None),
    ],
    ids=["claim", "change", "both", "none"],
)
def test_one_tool_claim_first(
    claim_tool: str | None, change_tool: str | None, written: str | None
) -> None:
    claim = Claim(
        field="f",
        tool=claim_tool,
        change=ChangeSteps(kinds=("respelled",), tool=change_tool),
    )
    text = claim_string(claim)
    assert text.count("Tool: ") == (written is not None)
    if written is not None:
        assert f"Tool: {written}" in text
    parsed = parse_claim_string(text, field="f").claim
    assert parsed.tool == written
    assert parsed.change == ChangeSteps(kinds=("respelled",))


# A value with a separator, an equals sign, spaces at its ends and display
# controls built in code (no invisible character typed).
_RLO = chr(0x202E)
_LONE = chr(0xDCFF)


@pytest.mark.parametrize(
    ("value", "kept"),
    [
        ("a | Source: forged", "a / Source: forged"),
        ("a|b", "a/b"),
        ("KEY=VALUE x=1", "KEY=VALUE x=1"),
        (" lead", " lead"),
        ("trail ", "trail "),
        ("  ", "  "),
        ("", ""),
        ("x: y, z", "x: y, z"),
        (f"evil{_RLO}txt", "evil\\u202etxt"),
        (f"name{_LONE}", "name\\udcff"),
    ],
    ids=[
        "forge",
        "pipe",
        "equals",
        "lead",
        "trail",
        "blank",
        "empty",
        "colon",
        "bidi",
        "surrogate",
    ],
)
@pytest.mark.parametrize("key", ["label", "note", "value", "resolution"])
def test_a_value_cannot_forge_a_segment(key: str, value: str, kept: str) -> None:
    claim = {
        "label": Claim(field="f", source=SourceRef(label=value), basis="declared"),
        "note": Claim(field="f", note=value, basis="declared"),
        "value": Claim(field="f", value=value, basis="declared"),
        "resolution": Claim(field="f", resolutions=(value, "x"), basis="declared"),
    }[key]
    text = claim_string(claim)
    assert text.count(" | ") == (2 if key == "resolution" else 1)
    parsed = parse_claim_string(text, field="f")
    assert not parsed.problems
    read = parsed.claim
    got = {
        "label": read.source.label if read.source else None,
        "note": read.note,
        "value": read.value,
        "resolution": read.resolutions[0] if read.resolutions else None,
    }[key]
    assert got == kept
    assert read.basis == "declared"
    assert claim_record(claim)[{"label": "source"}.get(key, key)] in (kept, [kept, "x"])


def test_record_has_kebab_case_keys_sorted_and_lists_in_order() -> None:
    claim = _KINDS[4]
    record = claim_record(claim)
    assert list(record) == sorted(record)
    assert all(key == key.lower() for key in record)
    assert record == {
        "asserter": "originator",
        "basis": "declared",
        "change": ["form", "respelled"],
        "expansion": ["+ -> -or-later"],
        "kind": "registry",
        "package": "requests==2.32.3",
        "resolution": ["apache 2 -> Apache-2.0 (separator)", "b -> c"],
        "source": "PyPI JSON API",
        "superseded": "GPL-2.0 -> GPL-2.0-only",
        "tool": "licenseid==0.10.0",
        "written": "apache 2",
    }
    assert json.loads(json.dumps(record)) == record


@pytest.mark.parametrize("claim", _KINDS, ids=_KIND_IDS)
def test_record_and_string_carry_the_same_keys(claim: Claim) -> None:
    keys = {
        seg.partition(":")[0].partition("-")[0].lower()
        for seg in claim_string(claim).split(" | ")
    }
    assert keys == set(claim_record(claim))


def test_record_of_an_empty_claim_is_empty() -> None:
    assert not claim_record(Claim(field="f"))


def test_record_tool_is_the_one_tool() -> None:
    claim = Claim(field="f", change=ChangeSteps(written="w", tool="b==2"))
    assert claim_record(claim) == {"tool": "b==2", "written": "w"}


@pytest.mark.parametrize(
    ("brk", "escaped"),
    [("\n", "\\u000a"), ("\r", "\\u000d"), ("\r\n", "\\u000d\\u000a")],
    ids=["lf", "cr", "crlf"],
)
def test_a_line_break_in_a_value_is_escaped_to_one_line(brk: str, escaped: str) -> None:
    """The string is one line; the parser reads the escape back as written,
    not as the line break (the documented round-trip limit); the JSON record
    keeps the break."""
    claim = Claim(field="f", asserter="ai-agent", note=f"a{brk}b", value=brk)
    text = claim_string(claim)
    assert brk in str(claim.note)
    assert len(text.splitlines()) == 1
    assert "\r" not in text and "\n" not in text
    assert text == f"Asserter: ai-agent | Value: {escaped} | Note: a{escaped}b"
    parsed = parse_claim_string(text, field="f")
    assert not parsed.problems
    assert (parsed.claim.note, parsed.claim.value) == (f"a{escaped}b", escaped)
    assert claim_record(claim)["note"] == f"a{brk}b"
