# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Untrusted text shown to a reader, with its invisible controls visible.

Text read from a model file or a Hugging Face card (a name, a label, a
hyperparameter key, a dataset id) can hold a bidi control that reorders
what a reader sees (U+202E turns ``txt.exe`` into ``exe.txt`` on screen),
an invisible character that hides a difference between two names, or a
control a terminal acts on once the SBOM is decoded (ESC).
:data:`DISPLAY_CONTROLS` is the one set of such code points; each helper
below writes them in the spelling its context needs:

- :func:`escape_display_controls`: display text, as the literal six
  characters ``\\uXXXX`` (four lowercase hex digits; a code point above
  U+FFFF as its UTF-16 surrogate pair, two such escapes, as JSON spells it);
- :func:`escape_display_controls_in_json`: the same, inside JSON text;
- :func:`escape_display_controls_in_iri`: an IRI or URL, percent-encoded
  (lossless: the IRI still names the same resource).

The same set is used by :func:`pitloom.core.iri.iri_segment` (percent-encoded
in a minted ``spdxId``) and by
:func:`pitloom.core.provenance.sanitize_provenance_text` (a file or
key name in a provenance string). :func:`pitloom.logging_config.loggable`
and :func:`pitloom.core.file_names.escape_file_name_part` cover it too.

A lone surrogate (U+D800 to U+DFFF, which ``json.loads`` accepts from
``"\\ud800"``) is not a display control: no UTF-8 text can hold it, so it
is written as text where model metadata is read
(:func:`escape_lone_surrogates`), in the same spelling, and in every
element of an SBOM as it is written
(:func:`escape_lone_surrogates_in_elements`; a non-UTF-8 POSIX file name).

Layering with RFC 8785 (JCS, :mod:`pitloom.core.canonical_json`): JCS is a
lossless serialisation. Its string rule (section 3.2.2.2) writes ``\\b``,
``\\t``, ``\\n``, ``\\f``, ``\\r``, ``\\"`` and ``\\\\`` with their short
escapes, every other C0 control (U+0000 to U+001F) as ``\\u00xx`` in lowercase
hex, and everything else as it is, as UTF-8: U+007F, the bidi controls and
code points above U+FFFF included (no surrogate pairs). Pitloom's escape is
a display-safety content transform applied to the text *before*
serialisation, so the two compose and intentionally do not align: JCS then
writes the escape's backslash as ``\\\\``, and a reader decoding the JSON
gets the six characters ``\\u202e``, never U+202E. The spelling matches the
one JCS uses for its own ``\\u00xx`` escapes, four lowercase hex digits.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any, NamedTuple

from pitloom.core.canonical_json import canonical_json, canonical_json_bytes, json_int
from pitloom.core.internal_error import reraise_internal
from pitloom.core.json_encoding import parser_limit
from pitloom.core.scalar_text import key_text

__all__ = [
    "DISPLAY_CONTROLS",
    "FILE_SYSTEM_PATH",
    "ChangedElement",
    "canonical_json_of_read",
    "escape_display_controls",
    "escape_display_controls_in_iri",
    "escape_display_controls_in_json",
    "escape_display_controls_in_license_text",
    "escape_lone_surrogates",
    "escape_lone_surrogates_in",
    "escape_lone_surrogates_in_elements",
    "holds_display_escape",
    "json_may_hold_display_controls",
    "unescape_display_controls",
    "unescape_display_controls_any",
    "unescape_display_controls_in_iri",
]

#: The code points every display-safety helper neutralises: a fixed list
#: (not derived from Unicode properties, so output is identical across
#: Python versions) of invisible or text-direction-changing code points.
#: Variation selectors and some rarer Cf/Default_Ignorable code points
#: are left out. The C0 controls but TAB, LF and CR, DEL and the C1 controls
#: (U+0000-U+0008, U+000B, U+000C, U+000E-U+001F, U+007F-U+009F); U+00AD
#: SOFT HYPHEN; U+034F COMBINING GRAPHEME JOINER; U+061C ARABIC LETTER MARK;
#: U+180E MONGOLIAN VOWEL SEPARATOR; the zero-width characters and the
#: LEFT-TO-RIGHT and RIGHT-TO-LEFT MARK (U+200B-U+200F); U+2028 LINE and
#: U+2029 PARAGRAPH SEPARATOR; the bidi embeddings and overrides
#: (U+202A-U+202E); U+2060 WORD JOINER and the invisible operators
#: (U+2061-U+2064); the bidi isolates and the deprecated format characters
#: (U+2066-U+206F); U+FEFF (byte order mark); the interlinear annotation
#: characters (U+FFF9-U+FFFB); and the tag characters (U+E0000-U+E007F).
DISPLAY_CONTROLS: frozenset[str] = frozenset(
    chr(code_point)
    for code_point in (
        *range(0x00, 0x09),
        0x0B,
        0x0C,
        *range(0x0E, 0x20),
        *range(0x7F, 0xA0),
        0xAD,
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
    )
)


def _escape(code_point: int) -> str:
    """*code_point* as ``\\uXXXX``; above U+FFFF, its UTF-16 surrogate pair."""
    if code_point <= 0xFFFF:
        return f"\\u{code_point:04x}"
    offset = code_point - 0x10000
    return _escape(0xD800 + (offset >> 10)) + _escape(0xDC00 + (offset & 0x3FF))


_ESCAPES = {ord(char): _escape(ord(char)) for char in DISPLAY_CONTROLS}
# A licence text keeps its form feed (a page break of the text as published).
_LICENSE_TEXT_ESCAPES = {char: text for char, text in _ESCAPES.items() if char != 0x0C}
#: Each escape :func:`escape_display_controls` writes, back to its code point;
#: the longest first (a tag character's surrogate pair before its halves).
_UNESCAPES = {_escape(ord(char)): char for char in DISPLAY_CONTROLS}
_UNESCAPE_RE = re.compile(
    "|".join(map(re.escape, sorted(_UNESCAPES, key=len, reverse=True)))
)
#: The same, each backslash once or twice (JSON text writes it twice).
_ANY_UNESCAPE_RE = re.compile(
    "|".join(
        re.escape(escape).replace(re.escape("\\"), re.escape("\\") + "{1,2}")
        for escape in sorted(_UNESCAPES, key=len, reverse=True)
    )
)

# Each code point as its UTF-8 bytes, percent-encoded in upper case (RFC 3986).
_IRI_ESCAPES = {
    ord(char): "".join(f"%{byte:02X}" for byte in char.encode("utf-8"))
    for char in DISPLAY_CONTROLS
}
#: Each escape :func:`escape_display_controls_in_iri` writes, back to its
#: code point.
_IRI_UNESCAPES = {escape: chr(char) for char, escape in _IRI_ESCAPES.items()}
_IRI_UNESCAPE_RE = re.compile(
    "|".join(map(re.escape, sorted(_IRI_UNESCAPES, key=len, reverse=True)))
)

_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def escape_display_controls(text: str) -> str:
    """*text* with each code point of :data:`DISPLAY_CONTROLS` written as
    the six characters ``\\u`` and its four lowercase hex digits (a tag
    character as its surrogate pair, twelve characters); *text* itself when
    it holds none.

    Not reversible: a ``\\u202e`` already in *text* as six characters stays
    as it is, so the result alone cannot tell it from an escaped control.
    Where the original matters, keep it elsewhere (the artifact-metadata
    annotation keeps a model's metadata as read).
    """
    return text.translate(_ESCAPES)


def escape_display_controls_in_license_text(text: str) -> str:
    """:func:`escape_display_controls` for a licence text, or text quoting
    one: U+000C FORM FEED stays as it is. Licence texts as published hold
    it as a page break (the GNU licences), it changes no reading order and
    hides nothing, and JSON writes it as ``\\f``."""
    return text.translate(_LICENSE_TEXT_ESCAPES)


def unescape_display_controls(text: str) -> str:
    """*text* with each escape :func:`escape_display_controls` writes turned
    back into its code point: what a reader of the original saw, for a
    check that must see it (a format character inside a parameter name a
    client drops). Not the original where *text* held such an escape as
    six characters of its own (that function's note); for a check, never
    for output."""
    if "\\u" not in text:
        return text
    return _UNESCAPE_RE.sub(lambda match: _UNESCAPES[match[0]], text)


def holds_display_escape(text: str) -> bool:
    """Whether *text* holds an escape :func:`escape_display_controls`
    writes: how a writer handed text escaped earlier (a provenance string,
    :func:`pitloom.core.provenance.sanitize_provenance_text`) knows to say
    so. True too for text that held those six characters as its own (that
    function's note): a reader of the result cannot tell the two apart
    either."""
    return "\\u" in text and _UNESCAPE_RE.search(text) is not None


def _escape_strings(value: Any) -> Any:
    """*value*, decoded JSON, with every string, key or value, escaped."""
    if isinstance(value, str):
        return escape_display_controls(value)
    if isinstance(value, list):
        return [_escape_strings(item) for item in value]
    if isinstance(value, dict):
        return {
            escape_display_controls(key): _escape_strings(item)
            for key, item in value.items()
        }
    return value


#: An escape of a JSON string, or a control itself, with a backslash in front
#: that escapes nothing: each escape is read whole, so the ``u001b`` after an
#: escaped backslash is text.
_CONTROL = f"[{''.join(map(re.escape, sorted(DISPLAY_CONTROLS)))}]"
_JSON_ESCAPE_RE = re.compile(
    r"\\u[dD][89abAB][0-9a-fA-F]{2}\\u[dD][c-fC-F][0-9a-fA-F]{2}"
    r"|\\u[0-9a-fA-F]{4}|\\[\"\\/bfnrt]"
    rf"|(?P<stray>\\?)(?P<control>{_CONTROL})"
)


def _escape_json_escape(match: re.Match[str]) -> str:
    """One match of :data:`_JSON_ESCAPE_RE`, as the JSON of the escape of the
    control it stands for; itself when it stands for none."""
    char = match["control"]
    stray = match["stray"]
    if char is None:
        char = json.loads(f'"{match[0]}"')
    if char not in DISPLAY_CONTROLS:
        return match[0]
    return ((stray or "") + _escape(ord(char))).replace("\\", "\\\\")


#: What a control, or a lone surrogate, can be written as in a JSON string, a
#: backslash in front or not (an escaped one then: the text is read to tell).
_ESCAPED_CONTROL_RE = re.compile(r"\\[ubf]")


def json_may_hold_display_controls(text: str) -> bool:
    """Whether :func:`escape_display_controls_in_json` can change *text*, which
    is RFC 8785 text: found without decoding it. Of other JSON text it may
    change more (``NaN``, a repeated key)."""
    return not DISPLAY_CONTROLS.isdisjoint(text) or bool(
        _ESCAPED_CONTROL_RE.search(text)
    )


def escape_display_controls_in_json(text: str) -> str:
    """JSON *text* whose strings, keys and values, are each
    :func:`escape_display_controls`'d: decoding the result gives the
    escaped strings. The text is decoded first, since JCS writes a C0
    control as an escape (``\\u001b``), and written back with RFC 8785 only
    when a string changed; *text* itself otherwise. Text that is not JSON is
    escaped as display text; JSON over a limit of the parser (nesting, the
    digits of an integer), or nested too deeply to be walked or written, has
    the same controls escaped where they stand, the rest as it is.

    Written back, a lone surrogate the text escaped (``"\\ud800"``, which
    no UTF-8 can hold) is :func:`escape_lone_surrogates`'d too. Two keys of
    one object that escape to the same text (``a`` and U+202E, and the
    seven characters ``a\\u202e``) are one key: the later one in the text
    stays, as a JSON parser keeps a repeated key."""
    try:
        data = json.loads(text, parse_int=json_int)
        shown = _escape_strings(data)
        if shown == data:
            return text
        return canonical_json(escape_lone_surrogates_in(shown)[0])
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        if parser_limit(exc) is not None:
            return _JSON_ESCAPE_RE.sub(_escape_json_escape, text)
        return escape_display_controls(text)


def escape_display_controls_in_iri(text: str) -> str:
    """IRI or URL *text* with each code point of :data:`DISPLAY_CONTROLS`
    percent-encoded as its UTF-8 bytes (``%E2%80%AE`` for U+202E), as RFC
    3987 section 4.1 asks for bidi controls; *text* itself when it holds
    none. Lossless, unlike :func:`escape_display_controls`: a ``\\`` is not
    valid in a URL."""
    return text.translate(_IRI_ESCAPES)


def unescape_display_controls_in_iri(text: str) -> str:
    """*text* with each escape :func:`escape_display_controls_in_iri` writes
    (upper case, as it writes them) turned back into its code point: what a
    reader of the original saw, for a check that must see it (a format
    character in front of a scheme a client drops). For a check, never for
    output: a URL that held the percent-encoded bytes itself reads so too."""
    if "%" not in text:
        return text
    return _IRI_UNESCAPE_RE.sub(lambda match: _IRI_UNESCAPES[match[0]], text)


def unescape_display_controls_any(text: str) -> str:
    """*text* with every escape a display-safety helper of this module
    writes turned back into its code point, whichever wrote it: the
    percent-encoded bytes of :func:`escape_display_controls_in_iri`, the
    ``\\uXXXX`` of :func:`escape_display_controls` and the same behind the
    second backslash :func:`escape_display_controls_in_json` leaves in JSON
    text. For a check that reads a value whose field it cannot trust to
    name the escape used (the credential check); never for output."""
    plain = unescape_display_controls_in_iri(text)
    if "\\u" not in plain:
        return plain
    return _ANY_UNESCAPE_RE.sub(
        lambda match: _UNESCAPES[match[0].replace("\\\\", "\\")], plain
    )


def escape_lone_surrogates(text: str) -> str:
    """*text* with each lone surrogate (U+D800 to U+DFFF) written as the six
    characters ``\\udXXX``, in lowercase hex; *text* itself without one. A
    string holding one cannot be encoded as UTF-8: not in an SBOM, a hash
    seed or a file."""
    return _LONE_SURROGATE.sub(lambda match: _escape(ord(match.group())), text)


#: A dataclass field's ``metadata`` key: the field holds the path of a file
#: as the file system (or an archive) spells it, which is matched against
#: other such paths, so :func:`escape_lone_surrogates_in` leaves it as read.
#: The export escapes what it writes of it.
FILE_SYSTEM_PATH = "pitloom.file_system_path"


def escape_lone_surrogates_in(value: Any) -> tuple[Any, bool]:
    """*value* with :func:`escape_lone_surrogates` applied to every string
    it holds: inside a list, a tuple, a dict (keys too) or a dataclass,
    whose fields are set in place. Returns the value, the same object when
    nothing changed (a ``str`` subclass, such as a claim string's marker,
    kept), and whether anything did. A :data:`FILE_SYSTEM_PATH` field is not
    touched."""
    if isinstance(value, str):
        shown = escape_lone_surrogates(value)
        if shown == value:
            return value, False
        return shown, True
    if isinstance(value, (list, tuple)):
        return _escape_lone_surrogates_in_sequence(value)
    if isinstance(value, dict):
        return _escape_lone_surrogates_in_dict(value)
    changed_any = False
    for name, spec in getattr(value, "__dataclass_fields__", {}).items():
        if spec.metadata.get(FILE_SYSTEM_PATH):
            continue
        shown, changed = escape_lone_surrogates_in(getattr(value, name))
        if changed:
            object.__setattr__(value, name, shown)
            changed_any = True
    return value, changed_any


def _escaped_copy(value: object) -> object:
    """A copy of *value* with each lone surrogate written as text: every
    mapping a dict (keys as text), every list, tuple or set a list, a set's
    sorted once escaped."""
    if isinstance(value, str):
        return escape_lone_surrogates(value)
    if isinstance(value, Mapping):
        return {
            escape_lone_surrogates(key_text(key)): _escaped_copy(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_escaped_copy(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted(map(_escaped_copy, value), key=canonical_json_bytes)
    return value


def canonical_json_of_read(value: object) -> str:
    """:func:`~pitloom.core.canonical_json.canonical_json` of *value*, a
    collection read from a file.

    RFC 8785 cannot write a lone surrogate (``"\\ud800"``, which
    ``json.loads`` accepts) in a string or a key, and raises
    :class:`ValueError`: a collection holding one is written from a copy with
    each escaped (:func:`escape_lone_surrogates`), as a PT2 tag is.

    Raises:
        RecursionError: *value* is nested too deeply to serialise or copy.
    """
    try:
        return canonical_json(value)
    except ValueError as exc:
        reraise_internal(exc)
        return canonical_json(_escaped_copy(value))


class ChangedElement(NamedTuple):
    """An SBOM element whose text held lone surrogates, as a warning names
    it: a file by its ``name`` (its path), any other element by its
    ``spdxId`` (else the ``@id`` of a blank node, the ``type``, else
    ``element``), as it was before. The label is never empty."""

    #: A ``software_File`` with a name.
    is_file: bool
    label: str


def _changed_element(element: dict[str, Any]) -> ChangedElement:
    name = element.get("name")
    if element.get("type") == "software_File" and name:
        return ChangedElement(True, str(name))
    label = element.get("spdxId") or element.get("@id") or element.get("type")
    return ChangedElement(False, str(label or "element"))


def escape_lone_surrogates_in_elements(
    elements: list[dict[str, Any]],
) -> list[ChangedElement]:
    """Each JSON object of *elements* (the decoded ``@graph`` of an SBOM)
    with :func:`escape_lone_surrogates_in` applied, in place. Returns each
    object that changed (:class:`ChangedElement`), in the order of
    *elements*: a project file whose POSIX name is not UTF-8
    (``b"\\xff.py"`` read as ``"\\udcff.py"``) reaches the output as the
    text ``\\udcff.py``."""
    changed: list[ChangedElement] = []
    for element in elements:
        label = _changed_element(element)
        if escape_lone_surrogates_in(element)[1]:
            changed.append(label)
    return changed


def _escape_lone_surrogates_in_sequence(
    value: list[Any] | tuple[Any, ...],
) -> tuple[Any, bool]:
    """:func:`escape_lone_surrogates_in` for a list or a (named) tuple: a
    new one of the same type when an item changed."""
    pairs = [escape_lone_surrogates_in(item) for item in value]
    if not any(changed for _, changed in pairs):
        return value, False
    items = [item for item, _ in pairs]
    if hasattr(value, "_fields"):  # a named tuple
        return type(value)(*items), True
    return type(value)(items), True


def _escape_lone_surrogates_in_dict(value: dict[Any, Any]) -> tuple[Any, bool]:
    """:func:`escape_lone_surrogates_in` for a dict, in place, its order
    kept; of two keys that escape to the same text, the later one stays."""
    items = [
        (escape_lone_surrogates_in(key), escape_lone_surrogates_in(item))
        for key, item in value.items()
    ]
    if not any(k_changed or v_changed for (_, k_changed), (_, v_changed) in items):
        return value, False
    rebuilt = {key: item for (key, _), (item, _) in items}
    value.clear()
    value.update(rebuilt)
    return value, True
