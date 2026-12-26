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

from pitloom.core.claim._records import Agreeing, ChangeSteps, Claim, SourceRef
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
    tool="licenseid 0.10.0",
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
        tool="licenseid 0.10.0",
        basis="declared",
        change=ChangeSteps(written="apache 2", kinds=("form", "respelled")),
        superseded="GPL-2.0 -> GPL-2.0-only",
        resolutions=((1, "apache 2 -> Apache-2.0 (separator)"), (3, "b -> c")),
        expansions=((2, "+ -> -or-later"),),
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
    Claim(
        field="base_model_match",
        source=SourceRef(label="model.safetensors", kind="artifact-content"),
        asserter="sbom-tool",
        method="matched",
        technique="weight-comparison",
        tool="cisco-ai-provenance-kit 1.2.0",
        reference="deep-signals-v2 sha256:8021d7e6",
        basis="detected",
        agrees=(Agreeing(source="README.md"),),
        note="pipeline_score 1.0",
    ),
)
_KIND_IDS = (
    "manifest",
    "matched",
    "not-measured",
    "budget",
    "change",
    "rule",
    "ai",
    "reference",
)


def test_reference_is_written_after_the_tool_it_belongs_to() -> None:
    """``Reference`` names the reference set of a match: after ``Tool``,
    before ``Basis``; in the record under ``reference``."""
    claim = _KINDS[-1]
    assert claim_string(claim) == (
        "Source: model.safetensors | Kind: artifact-content"
        " | Asserter: sbom-tool | Method: matched"
        " | Technique: weight-comparison | Tool: cisco-ai-provenance-kit 1.2.0"
        " | Reference: deep-signals-v2 sha256:8021d7e6 | Basis: detected"
        " | Agrees: README.md | Note: pipeline_score 1.0"
    )
    assert claim_record(claim)["reference"] == "deep-signals-v2 sha256:8021d7e6"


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
        " | Tool: licenseid 0.10.0 | Basis: declared"
    )


def test_every_key_is_written_in_key_order() -> None:
    everything = Claim(
        field="f",
        source=SourceRef(
            label="s", kind="config", location="l", container="c", listed="li"
        ),
        package="p",
        asserter="sbom-author",
        method="parsed",
        technique="t",
        tool="tool",
        reference="ref",
        basis="declared",
        agrees=(Agreeing(source="a"),),
        reason="no-reader",
        budget="b",
        count="n",
        change=ChangeSteps(written="w", kinds=("cut",)),
        superseded="sup",
        rule="ru",
        value="v",
        note="no",
        resolutions=((1, "r1"), (2, "r2")),
        expansions=((1, "e1"),),
    )
    keys = [seg.partition(":")[0] for seg in claim_string(everything).split(" | ")]
    stems = [k if k in KEY_ORDER else k.partition("-")[0] for k in keys]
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
        ("a | Source: forged", "a | Source: forged"),
        ("a|b", "a|b"),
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
        "resolution": Claim(
            field="f", resolutions=((1, value or "e"), (2, "x")), basis="declared"
        ),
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
        "resolution": dict(read.resolutions).get(1),
    }[key]
    if key == "resolution":
        kept = kept or "e"  # a number has no empty value
    assert got == kept
    assert read.basis == "declared"
    stated = claim_record(claim)[{"label": "source"}.get(key, key)]
    assert stated == ({"1": kept, "2": "x"} if key == "resolution" else kept)


def test_record_has_kebab_case_keys_sorted_and_lists_in_order() -> None:
    claim = _KINDS[4]
    record = claim_record(claim)
    assert list(record) == sorted(record)
    assert all(key == key.lower() for key in record)
    assert record == {
        "asserter": "originator",
        "basis": "declared",
        "change": ["form", "respelled"],
        "expansion": {"2": "+ -> -or-later"},
        "kind": "registry",
        "package": "requests==2.32.3",
        "resolution": {"1": "apache 2 -> Apache-2.0 (separator)", "3": "b -> c"},
        "source": "PyPI JSON API",
        "superseded": "GPL-2.0 -> GPL-2.0-only",
        "tool": "licenseid 0.10.0",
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


# A backslash, built so no formatter or reader mistakes it for an escape.
_BS = chr(0x5C)
_RLO = chr(0x202E)


@pytest.mark.parametrize(
    ("value", "escaped"),
    [
        ("a\nb", "a" + _BS + "u000ab"),
        ("a\rb", "a" + _BS + "u000db"),
        ("a\r\nb", "a" + _BS + "u000d" + _BS + "u000ab"),
        (_BS, _BS + _BS),
        (_BS + "u000a", _BS + _BS + "u000a"),
        ("a" + _BS, "a" + _BS + _BS),
        (_BS + _BS + "\n", _BS * 4 + _BS + "u000a"),
    ],
    ids=["lf", "cr", "crlf", "backslash", "literal-escape", "trailing", "mixed"],
)
def test_a_value_round_trips_through_the_string_exactly(
    value: str, escaped: str
) -> None:
    """The string is one line; its own escapes (backslash, LF, CR) are read
    back to the value as it was; the JSON record keeps the value."""
    claim = Claim(field="f", asserter="ai-agent", note=f"<{value}>", value=value)
    text = claim_string(claim)
    assert len(text.splitlines()) == 1
    assert "\r" not in text and "\n" not in text
    assert text == f"Asserter: ai-agent | Value: {escaped} | Note: <{escaped}>"
    parsed = parse_claim_string(text, field="f")
    assert not parsed.problems
    assert parsed.claim == claim
    assert claim_record(claim)["value"] == value


#: Labels a claim must keep apart (as the old form's builders must).
_HOSTILE_LABELS = [
    "a|b", "a/b", "a" + _BS + "u007cb", "a%b", "a||b", "|", "a|", "|a",
    "a: b", "a\nb", "a ", "\N{LATIN SMALL LETTER A WITH DIAERESIS}",
]  # fmt: skip


def test_hostile_labels_stay_apart_and_read_back() -> None:
    """Each label: one string per label, as many segments as a clean
    one's, one line, read back as given; the record holds it as given."""
    written = []
    for label in _HOSTILE_LABELS:
        claim = Claim(field="f", source=SourceRef(label=label), basis="declared")
        text = claim_string(claim)
        written.append(text)
        assert text.count("|") == 1 and "\n" not in text, label
        parsed = parse_claim_string(text, field="f")
        assert parsed.claim == claim and not parsed.problems, label
        assert claim_record(claim)["source"] == label
    assert len(set(written)) == len(_HOSTILE_LABELS)


def test_a_line_feed_and_its_spelling_are_two_strings() -> None:
    """The escaping is injective: a real LF and the six characters of its
    escape are written apart."""
    real = Claim(field="f", asserter="ai-agent", value="\n")
    spelt = Claim(field="f", asserter="ai-agent", value=_BS + "u000a")
    assert real.value != spelt.value
    assert claim_string(real) != claim_string(spelt)


def test_a_bar_and_a_slash_stay_apart() -> None:
    """A ``|`` is written ``\\u007c`` and comes back as itself, apart from a
    ``/`` and from the six characters of its escape."""
    texts = {}
    for value in ("a|b", "a/b", _BS + "u007c"):
        claim = Claim(field="f", asserter="ai-agent", value=value)
        texts[value] = claim_string(claim)
        parsed = parse_claim_string(texts[value], field="f")
        assert (parsed.claim.value, parsed.problems) == (value, ())
        assert claim_record(claim)["value"] == value
    assert texts["a|b"] == "Asserter: ai-agent | Value: a\\u007cb"
    assert len(set(texts.values())) == 3


def test_a_display_control_and_its_spelling_stay_apart() -> None:
    """The value is escaped before the sanitiser: its escape of a display
    control follows one backslash, a value's own spelling of it two; the
    parser gives back the sanitiser's six characters, not the code point."""
    real = Claim(field="f", asserter="ai-agent", value=_RLO)
    spelt = Claim(field="f", asserter="ai-agent", value=_BS + "u202e")
    assert real.value != spelt.value
    assert claim_string(real) == "Asserter: ai-agent | Value: " + _BS + "u202e"
    assert claim_string(spelt) == "Asserter: ai-agent | Value: " + _BS * 2 + "u202e"
    assert parse_claim_string(claim_string(real), field="f").claim.value == (
        _BS + "u202e"
    )
    assert parse_claim_string(claim_string(spelt), field="f").claim == spelt


def test_a_backslash_the_writer_did_not_double_is_kept() -> None:
    """A lone backslash before anything but its own escapes is read as
    written."""
    text = "Asserter: ai-agent | Value: a" + _BS + "x" + _BS
    parsed = parse_claim_string(text, field="f")
    assert (parsed.claim.value, parsed.problems) == ("a" + _BS + "x" + _BS, ())
