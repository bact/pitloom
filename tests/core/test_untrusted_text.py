# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.untrusted_text`.

See also: :mod:`tests.assemble.test_display_text_escape` (the escape in the
SBOM, on every surface), :mod:`tests.assemble.test_display_text_related` (a
Hugging Face model's base model, datasets and references).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple
from unittest.mock import Mock

import pytest
import rfc8785

from pitloom.core import untrusted_text
from pitloom.core.canonical_json import canonical_json
from pitloom.core.file_names import escape_file_name_part
from pitloom.core.iri import iri_segment
from pitloom.core.provenance import provenance_json_text, sanitize_provenance_text
from pitloom.core.untrusted_text import (
    DISPLAY_CONTROLS,
    escape_display_controls,
    escape_display_controls_in_iri,
    escape_display_controls_in_json,
    escape_lone_surrogates,
    escape_lone_surrogates_in,
    holds_display_escape,
    json_may_hold_display_controls,
    unescape_display_controls_any,
    unescape_display_controls_in_iri,
)
from pitloom.logging_config import loggable

_LIMIT = RecursionError("deep")

_ESCAPED = [
    *range(0x00, 0x09),
    0x0B,
    0x0C,
    *range(0x0E, 0x20),
    *range(0x7F, 0xA0),
    0x00AD,
    0x034F,
    0x061C,
    0x180E,
    *range(0x200B, 0x2010),
    0x2028,
    0x2029,
    *range(0x202A, 0x202F),
    *range(0x2060, 0x2065),
    *range(0x2066, 0x2070),
    0xFEFF,
    *range(0xFFF9, 0xFFFC),
    *range(0xE0000, 0xE0080),
]
# The neighbours of each range, and other format characters, stay as they are.
_KEPT = [
    *(0x09, 0x0A, 0x0D, 0x20, 0x7E, 0xA0, 0xAC, 0xAE, 0x034E, 0x0350),
    *(0x061B, 0x061D, 0x180D, 0x180F, 0x200A, 0x2010, 0x2027, 0x202F, 0x205F),
    *(0x2065, 0x2070, 0xFEFE, 0xFF00, 0xFFF8, 0xFFFC, 0x0E01, 0xE0080),
    0x1F600,
]


def test_the_set_is_the_documented_one() -> None:
    assert DISPLAY_CONTROLS == frozenset(map(chr, _ESCAPED))
    assert len(DISPLAY_CONTROLS) == 225


@pytest.mark.parametrize("code_point", _ESCAPED, ids=lambda c: f"U+{c:04X}")
def test_each_control_is_written_as_its_escape(code_point: int) -> None:
    shown = escape_display_controls(f"a{chr(code_point)}b")
    if code_point <= 0xFFFF:
        assert shown == f"a\\u{code_point:04x}b"
    else:  # as JSON spells it: decoding the escape gives the code point back
        assert json.loads(f'"{shown}"') == f"a{chr(code_point)}b"
        assert len(shown) == 14 and shown.startswith("a\\udb40\\udc")


@pytest.mark.parametrize("code_point", _KEPT, ids=lambda c: f"U+{c:04X}")
def test_a_neighbour_is_kept(code_point: int) -> None:
    text = f"a{chr(code_point)}b"
    assert escape_display_controls(text) == text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("evil\u202etxt.exe", "evil\\u202etxt.exe"),  # in the middle
        ("\ufeffname", "\\ufeffname"),  # a BOM at the start
        ("\u2067\u2067", "\\u2067\\u2067"),  # every one, not the first only
        ("a\\u202eb", "a\\u202eb"),  # already the text of an escape: kept
        ("C:\\models\\x", "C:\\models\\x"),  # a backslash is not escaped
        ("", ""),
    ],
    ids=["middle", "bom-start", "repeated", "literal-escape", "backslash", "empty"],
)
def test_adversarial_text(text: str, expected: str) -> None:
    shown = escape_display_controls(text)
    assert shown == expected
    assert escape_display_controls(shown) == shown  # stable on its own output
    assert not DISPLAY_CONTROLS & set(shown)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ev\\u202eil.gguf", True),
        ("\\ufeff", True),
        ("a\\udb40\\udc01", True),  # a tag character's surrogate pair
        ("ev\u202eil.gguf", False),  # the control itself is no escape
        ("a\\u202Eb", False),  # upper-case hex: not what is written
        ("\\u0041 \\u00e9 \\ud83d\\ude00", False),  # no display control
        ("C:\\users\\u202", False),
        ("", False),
    ],
    ids=["rlo", "bom", "tag", "raw", "upper", "other", "cut", "empty"],
)
def test_text_holding_an_escape_is_told(text: str, expected: bool) -> None:
    assert holds_display_escape(text) is expected
    # every text the escape changes holds one afterwards
    assert holds_display_escape(escape_display_controls(f"{text}\u200b"))


def test_the_json_form_decodes_to_the_escaped_strings() -> None:
    data = {"k\u202e": ["v\u2066", 1, {"\ufeff": "a\\u202eb", "c": "\x1b[31m"}]}
    text = escape_display_controls_in_json(canonical_json(data))
    assert json.loads(text) == {
        "k\\u202e": ["v\\u2066", 1, {"\\ufeff": "a\\u202eb", "c": "\\u001b[31m"}]
    }
    assert not DISPLAY_CONTROLS & set(text)


@pytest.mark.parametrize(
    ("text", "decoded"),
    [
        ('{"a": "\\ud800\u202e"}', {"a": "\\ud800\\u202e"}),
        ('["\\udfff", "\\u001b"]', ["\\udfff", "\\u001b"]),
        ('{"\\ud800": "\u202e"}', {"\\ud800": "\\u202e"}),
    ],
    ids=["beside-a-control", "beside-another-string", "in-a-key"],
)
def test_the_json_form_escapes_a_lone_surrogate_it_writes_back(
    text: str, decoded: object
) -> None:
    """A lone surrogate the JSON text escapes (``\\ud800``) is written as
    text when the text is written back: RFC 8785 cannot encode it."""
    shown = escape_display_controls_in_json(text)
    assert json.loads(shown) == decoded
    shown.encode("utf-8")  # no lone surrogate left


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ('{"a\u202e": 1, "a\\\\u202e": 2}', 2),
        ('{"a\\\\u202e": 1, "a\u202e": 2}', 2),
    ],
    ids=["control-first", "escape-text-first"],
)
def test_the_json_form_keeps_the_later_of_two_keys_spelt_alike(
    text: str, kept: int
) -> None:
    """Two keys that escape to the same text are one key, the later one in
    the text, whichever of them held the control."""
    assert json.loads(text) != {"a\\u202e": kept}  # two keys before
    assert json.loads(escape_display_controls_in_json(text)) == {"a\\u202e": kept}


@pytest.mark.parametrize(
    ("number", "kept"),
    [
        (1e16, 1e16),  # RFC 8785 writes it 10000000000000000
        (-(2.0**60), -(2.0**60)),
        (2**60 + 1, "1152921504606846977"),  # no double: a string already
        (2**53 - 1, 2**53 - 1),
        (1.5e300, 1.5e300),
    ],
    ids=["integral-double", "negative-double", "big-int", "max-safe-int", "big"],
)
def test_the_json_form_keeps_a_number_a_number(number: object, kept: object) -> None:
    text = escape_display_controls_in_json(canonical_json({"a": number, "b": "\u202e"}))
    # JCS spells a double's shortest decimal: read the number back as one
    assert json.loads(text, parse_int=float) == {"a": kept, "b": "\\u202e"}


def test_an_integer_literal_over_any_double_is_its_text() -> None:
    text = f'{{"a": {"9" * 400}, "b": "\u202e"}}'
    assert json.loads(escape_display_controls_in_json(text))["a"] == "9" * 400


@pytest.mark.parametrize(
    "text",
    ['{"b": 1, "a": "x"}', "not json \u202e", "not json", "NaN", '{"a": NaN}'],
    ids=["json-without-a-control", "text-with-one", "text-without-one", "nan", "held"],
)
def test_the_json_form_keeps_text_without_a_control(text: str) -> None:
    """JSON with nothing to escape is kept as written, not re-serialised;
    text that is not JSON is escaped as text."""
    expected = escape_display_controls(text)
    assert escape_display_controls_in_json(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://h/o/a\u202eb", "https://h/o/a%E2%80%AEb"),
        ("https://h/\u061c\ufeff", "https://h/%D8%9C%EF%BB%BF"),
        ("https://h/o/a%20b?q=1#f", "https://h/o/a%20b?q=1#f"),  # kept as is
    ],
    ids=["rlo", "two-and-three-bytes", "plain"],
)
def test_an_iri_is_percent_encoded(text: str, expected: str) -> None:
    assert escape_display_controls_in_iri(text) == expected
    assert unescape_display_controls_in_iri(expected) == text


def test_every_escape_is_written_back_whichever_helper_wrote_it() -> None:
    every = "".join(sorted(DISPLAY_CONTROLS))
    text = f"a{every}b"
    # JSON text writes a C0 control as an escape of its own
    shown = "".join(c for c in text if c >= " ")
    in_json = escape_display_controls_in_json(canonical_json({"k": shown}))
    assert json.loads(unescape_display_controls_any(in_json)) == {"k": shown}
    mixed = escape_display_controls(text) + escape_display_controls_in_iri(text)
    assert unescape_display_controls_any(mixed) == text + text
    # nothing else: a backslash of the text, another escape, plain text
    for plain in ("a\\\\n", "a\\u0041", "a%20b", "plain", "\\\\"):
        assert unescape_display_controls_any(plain) == plain


def test_only_what_the_iri_escape_writes_is_written_back() -> None:
    """Upper case, a display control's bytes: any other percent-encoding
    stays (``%20``, a lower-case one, a cut one)."""
    for text in ("a%20b", "a%e2%80%aeb", "a%E2%80b", "%E2%80%B0", "plain"):
        assert unescape_display_controls_in_iri(text) == text
    every = "".join(sorted(DISPLAY_CONTROLS))
    assert unescape_display_controls_in_iri(escape_display_controls_in_iri(every)) == (
        every
    )


#: JSON strings as written, each with what a reader of the result decodes.
_WRITTEN = {
    r"\u001b[31m": r"\u001b[31m",
    r"\\u001b": r"\u001b",  # an escaped backslash: text already
    r"\\\u001b": r"\\u001b",
    r"\u202E": r"\u202e",
    r"\uDB40\udc01": r"\udb40\udc01",  # U+E0001, a tag character
    r"\ud83d\ude00\b\f": "\U0001f600" + r"\u0008\u000c",
    r"\n\t\/\"\\": '\n\t/"\\',
    "\u202e": r"\u202e",
    r"\\" + "\u202e": "\\" + r"\u202e",
}
_OVER = {"deep": "[" * 600 + "]" * 600, "digits": "9" * 5000}


@pytest.mark.parametrize("over", [None, "limit"])
@pytest.mark.parametrize("written", _WRITTEN)
def test_the_json_form_escapes_a_written_escape_over_a_limit_too(
    written: str, over: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = f'{{"{written}":["{written}"]}}'
    if over is not None:
        monkeypatch.setattr(untrusted_text, "_escape_strings", Mock(side_effect=_LIMIT))
    shown = escape_display_controls_in_json(text)
    assert json.loads(shown) == {_WRITTEN[written]: [_WRITTEN[written]]}
    assert escape_display_controls_in_json(shown) == shown


@pytest.mark.parametrize("over", _OVER)
@pytest.mark.parametrize("written", _WRITTEN)
def test_the_json_form_over_a_real_limit(written: str, over: str) -> None:
    """The rest of the text stays byte for byte."""
    rest = f',"n":{_OVER[over]}}}'
    shown = escape_display_controls_in_json(f'{{"a":"{written}"{rest}')
    assert shown.endswith(rest)
    assert json.loads(shown.removesuffix(rest) + "}") == {"a": _WRITTEN[written]}


def test_a_backslash_before_a_control_after_a_limit_gives_no_control_back() -> None:
    """The parser stops at the number, before the backslash that escapes
    nothing: both are text of the result."""
    start = f'{{"n":{_OVER["digits"]},"a":'
    shown = escape_display_controls_in_json(f'{start}"\\\u202e"}}')
    assert shown == start + r'"\\\\u202e"}'


def test_an_escape_in_text_that_is_not_json_is_text() -> None:
    assert escape_display_controls_in_json(r"a \u001b b") == r"a \u001b b"


def test_jcs_writes_the_controls_raw_and_the_escape_backslash_escaped() -> None:
    """The layering the module docstring states, against the real library:
    JCS escapes only C0 controls, ``"`` and ``\\``, in lowercase hex."""
    controls = "".join(sorted(c for c in DISPLAY_CONTROLS if c >= "\x20"))
    assert rfc8785.dumps(controls) == f'"{controls}"'.encode()
    assert rfc8785.dumps("\x1f\x7f\U0001f600") == '"\\u001f\x7f\U0001f600"'.encode()
    shown = escape_display_controls("a\u202eb\x1f")
    assert rfc8785.dumps(shown) == b'"a\\\\u202eb\\\\u001f"'


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a\ud800b", "a\\ud800b"),
        ("\udfff\udc00", "\\udfff\\udc00"),
        ("\U0001f600 a\\ud800", "\U0001f600 a\\ud800"),  # a pair, a literal
    ],
    ids=["high", "low-twice", "kept"],
)
def test_a_lone_surrogate_is_written_as_text(text: str, expected: str) -> None:
    shown = escape_lone_surrogates(text)
    assert shown == expected
    shown.encode("utf-8")  # encodable now


@dataclass(frozen=True)
class _Frozen:
    name: str
    tags: tuple[str, ...]


class _Pair(NamedTuple):
    key: str
    value: int


def test_lone_surrogates_are_escaped_through_every_container() -> None:
    mapping = {"k\udc00": ["v\ud800", _Pair("p\ud801", 1)], "plain": 1}
    frozen = _Frozen("n\udfff", ("t\ud802", "x"))
    holder = {"a": mapping, "b": frozen}
    result, changed = escape_lone_surrogates_in(holder)
    assert changed and result is holder and holder["a"] is mapping
    assert mapping == {"k\\udc00": ["v\\ud800", _Pair("p\\ud801", 1)], "plain": 1}
    assert list(mapping) == ["k\\udc00", "plain"]  # order kept
    assert holder["b"] is frozen and frozen == _Frozen("n\\udfff", ("t\\ud802", "x"))
    clean = {"a": [1, "b"], "c": _Pair("d", 2)}
    assert escape_lone_surrogates_in(clean) == (clean, False)
    assert escape_lone_surrogates_in(object)[1] is False


class _Marked(str):
    """A ``str`` whose type is a marker, as a claim string's is."""

    __slots__ = ()


def test_a_string_left_as_it_is_keeps_its_type() -> None:
    """A dict rebuilt for one escaped key keeps every other value as the
    object it was: a marker type is not lost (without it, a claim string is
    plain text)."""
    marked = _Marked("Source: m.keras")
    provenance = {"a\ud800": _Marked("x"), "b": marked}
    escape_lone_surrogates_in(provenance)
    assert provenance["b"] is marked
    assert [type(value) for value in provenance.values()] == [_Marked, _Marked]
    assert escape_lone_surrogates_in(marked) == (marked, False)
    assert not isinstance(escape_lone_surrogates_in(_Marked("\ud800"))[0], _Marked)


# Every helper that claims to neutralise the invisible and bidi controls, and
# whether it touches only that set (the rest of a name kept, but for the code
# points its own rule changes too) or more (None).
_IRI_OWN = frozenset({0x09, 0x0A, 0x0D, 0x20, 0xFFF8, 0xFFFC, 0xE0080})  # no ipchar
_HELPERS: dict[str, tuple[Callable[[str], str], frozenset[int] | None]] = {
    "escape_display_controls": (escape_display_controls, frozenset()),
    "escape_display_controls_in_iri": (escape_display_controls_in_iri, frozenset()),
    "provenance_json_text": (provenance_json_text, frozenset()),
    "sanitize_provenance_text": (sanitize_provenance_text, None),
    "iri_segment": (iri_segment, _IRI_OWN),
    "loggable": (loggable, None),
    "escape_file_name_part": (escape_file_name_part, None),
}


@pytest.mark.parametrize("helper", _HELPERS)
def test_every_bidi_helper_covers_the_one_set(helper: str) -> None:
    """Drift guard: a control added to (or dropped from) the set reaches
    every helper, and the exact ones touch nothing else."""
    function, own = _HELPERS[helper]
    for char in DISPLAY_CONTROLS:
        assert char not in function(f"a{char}b"), f"U+{ord(char):04X}"
    if own is not None:
        for code_point in set(_KEPT) - own:
            assert function(f"a{chr(code_point)}b") == f"a{chr(code_point)}b"


def test_json_that_may_hold_a_display_control_is_told_without_decoding() -> None:
    """Every one, as JSON writes it, and nothing of ordinary text."""
    for control in sorted(DISPLAY_CONTROLS):
        for text in (canonical_json(["a" + control]), json.dumps({control: 1})):
            assert json_may_hold_display_controls(text)
            assert escape_display_controls_in_json(text) != text
    text = canonical_json({'k"': ["line\n\ttab \\ / \xe9 \U0001f600", 1.5, None]})
    assert not json_may_hold_display_controls(text)
    assert escape_display_controls_in_json(text) == text
