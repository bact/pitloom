# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Provenance settings (:class:`ProvenanceConfig`) and the provenance-string
helpers: the parser :func:`parse_provenance_value`, the builders
:func:`provenance_source`, :func:`provenance_segment` and
:func:`provenance_note` with their sanitiser :func:`sanitize_provenance_text`,
and :func:`escape_provenance_comment_part`.

``extract`` and ``assemble`` both write and read provenance strings, so the
helpers sit below both and neither imports the other for them.
"""

from __future__ import annotations

import operator
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import rfc8785

from pitloom.core.internal_error import InternalError
from pitloom.core.model_keys import INPUT_KEY, OUTPUT_KEY
from pitloom.core.untrusted_text import (
    DISPLAY_CONTROLS,
    escape_display_controls,
    escape_lone_surrogates,
)
from pitloom.messages.config import (
    SIZE_MAXIMUM,
    ConfigPlace,
    Parameter,
    invalid_type,
    invalid_value,
)

DEFAULT_PROVENANCE_SCHEMA = "pitloom/2"
#: The provenance schemas an encoder writes: a drift test holds it equal to
#: the schema ids of :mod:`pitloom.assemble.spdx3._provenance_encoders`.
KNOWN_PROVENANCE_SCHEMAS: frozenset[str] = frozenset({DEFAULT_PROVENANCE_SCHEMA})
#: How metadata provenance may be recorded (``ProvenanceConfig.format``).
VALID_PROVENANCE_FORMATS: frozenset[str] = frozenset({"annotation", "comment", "both"})
#: How much of it (``ProvenanceConfig.detail``).
VALID_PROVENANCE_DETAIL: frozenset[str] = frozenset({"minimal", "full"})
#: When source metadata is kept (``ProvenanceConfig.preserve_source_metadata``).
VALID_PRESERVE_SOURCE_METADATA: frozenset[str] = frozenset({"auto", "always", "never"})

#: Segment-key normalisation for "Key: value | Key: value" strings. The
#: grammar's segment order is Source | Field | Method | Evidence | Reason;
#: ``Evidence`` and ``Reason`` are written only by
#: :func:`pitloom.core.evidence.evidence_segment`. Any other known key
#: (:data:`PROVENANCE_SEGMENT_KEYS`, a numbered one) passes through
#: lower-cased; text before a ``:`` that is no known key is a note.
_KEY_MAP = {
    "source": "source",
    "field": "location",
    "method": "method",
    "package": "package",
    "role": "role",
    "evidence": "evidence",
    "reason": "reason",
}

#: SPDX property of an ``ai_AIPackage`` -> the provenance fields that write it,
#: as ``pitloom.assemble.spdx3._ai_package`` assigns them. A property is
#: generated when every one of these fields present is.
PROVENANCE_PROPERTY_FIELDS = {
    "description": frozenset({"description"}),
    "ai_domain": frozenset({"domain"}),
    "ai_informationAboutApplication": frozenset({INPUT_KEY, OUTPUT_KEY}),
}

#: Smallest possible non-empty JCS-encoded JSON object (e.g. ``{"a":""}``),
#: computed from the real serialiser so it can't silently drift from it.
MIN_SOURCE_METADATA_BYTES = len(rfc8785.dumps({"a": ""}))


#: The default stage of :func:`require_max_source_metadata_bytes`: a library
#: caller's keyword.
_BUDGET_PARAMETER = Parameter("max_source_metadata_bytes")


def budget_problem(value: object) -> str | None:
    """Why *value* is no metadata budget: the ``expected`` id (see
    :data:`~pitloom.messages.config.EXPECTED`) ``"integer"`` (not an integer;
    a ``bool`` or a ``float`` is none) or ``"budget"`` (negative, or below
    :data:`MIN_SOURCE_METADATA_BYTES` without being ``0``) or ``"size"`` (over
    :data:`~pitloom.messages.config.SIZE_MAXIMUM`), else ``None``. The
    pure check of :func:`require_max_source_metadata_bytes`, which the
    command-line flag route calls instead of its raise."""
    if isinstance(value, bool):
        return "integer"
    try:
        number = operator.index(value)  # type: ignore[arg-type]
    except TypeError:
        return "integer"
    if number > SIZE_MAXIMUM:
        return "size"
    return "budget" if number != 0 and number < MIN_SOURCE_METADATA_BYTES else None


def require_max_source_metadata_bytes(
    value: object,
    where: ConfigPlace | Parameter = _BUDGET_PARAMETER,
) -> int:
    """*value* as an ``int`` when it is ``0`` (no cap) or a budget of at least
    :data:`MIN_SOURCE_METADATA_BYTES`, the smallest annotation that holds any
    metadata. A smaller one is an error, never a silent "unlimited".

    The one validator for every surface that takes the budget but the
    command-line flag (:func:`budget_problem`): the config key,
    ``ConfigOverrides`` and the library kwargs. *where* is the stage: a
    :class:`~pitloom.messages.config.ConfigPlace` (a configuration file)
    raises ``config-invalid``, a :class:`~pitloom.messages.config.Parameter`
    (a library caller's value) ``option-invalid``. Any
    :func:`operator.index`-able integer (a ``numpy.int64``) passes; a ``bool``
    or a ``float`` does not.

    Raises:
        TypeError: at a ``Parameter`` stage, *value* is not an integer
            (a :class:`~pitloom.messages.CodedTypeError`).
        ValueError: *value* is negative, below the minimum without being
            ``0`` or over the maximum, or any invalid value from a file
            (``config-invalid``); a
            :class:`~pitloom.messages.CodedValueError`.
    """
    problem = budget_problem(value)
    if problem is not None:
        raise invalid_value(where, problem, got=value)
    return operator.index(value)  # type: ignore[arg-type]


# The characters that structure the provenance comment, each written as
# its \uXXXX escape: ";" ends an entry, a line break starts a new one, and
# ":" (in the field part only) ends the field name.
_COMMENT_SOURCE_ESCAPES = {ord(char): f"\\u{ord(char):04x}" for char in ";\r\n"}
_COMMENT_FIELD_ESCAPES = {
    **_COMMENT_SOURCE_ESCAPES,
    ord(":"): "\\u003a",
}


def escape_provenance_comment_part(text: str, *, field: bool = False) -> str:
    """*text*, one part of a ``"<field>: <source>; ..."`` provenance comment
    entry, with the characters that structure the comment written as
    ``\\uXXXX``, the spelling of the display escape
    (:func:`~pitloom.core.untrusted_text.escape_display_controls`): ``;``,
    CR and LF in either part, and ``:`` too in the *field* part. A field
    or a file name read from a model cannot then forge or split an entry;
    a usual key (``properties.general.name``) is unchanged."""
    return text.translate(_COMMENT_FIELD_ESCAPES if field else _COMMENT_SOURCE_ESCAPES)


#: An escaped backslash, else one escape the comment writer may write,
#: matched left to right in one pass by
#: :func:`unescape_provenance_comment_part`.
_COMMENT_ESCAPED = re.compile(r"\\(\\|u003b|u000d|u000a|u003a)")
#: What the reader undoes in a source: its ``;``. A source a builder wrote
#: holds no CR or LF of its own (:func:`sanitize_provenance_text` writes
#: them ``\\u000a``, ``\\u000d``), so their escapes there are the value's
#: and are left for its parser.
_COMMENT_SOURCE_UNESCAPES = {"u003b": ";"}
_COMMENT_FIELD_UNESCAPES = {
    "u003b": ";",
    "u000d": "\r",
    "u000a": "\n",
    "u003a": ":",
}


def unescape_provenance_comment_part(text: str, *, field: bool = False) -> str:
    """*text*, one part of a provenance comment entry, with the comment
    writer's escapes undone (:func:`escape_provenance_comment_part`): of a
    source its ``;``; of a *field* name its ``;``, CR, LF and ``:``. One
    scan, left to right: an escaped backslash (``\\\\``) is passed over as
    it is, so the six characters ``\\u003b`` a value held (written
    ``\\\\u003b``) stay six characters for the value's own parser, apart
    from an escaped ``;``. Any other text is kept."""
    table = _COMMENT_FIELD_UNESCAPES if field else _COMMENT_SOURCE_UNESCAPES
    return _COMMENT_ESCAPED.sub(lambda match: table.get(match[1], match[0]), text)


#: The keys :func:`provenance_segment` writes a value under, as spelled in
#: the string. ``Source`` is :func:`provenance_source`'s (one per string);
#: ``Evidence`` and ``Reason`` are
#: :func:`pitloom.core.evidence.evidence_segment`'s, a fixed vocabulary.
#: ``Value`` carries a fact no SPDX property holds (a downloaded archive's
#: URL or digest, :mod:`pitloom.assemble.spdx3.provenance_acquisition`).
#: ``Rule`` names the rule that decided a licence read from a licence file
#: (:mod:`pitloom.extract._license_rules`). ``Narrowed-From`` holds the name
#: of a family of licences another source states, of which the licence is one
#: (:mod:`pitloom.extract._license_family`).
PROVENANCE_SEGMENT_KEYS: frozenset[str] = frozenset(
    {
        "Deprecated-License-Id",
        "Field",
        "File",
        "Method",
        "Narrowed-From",
        "Normalized-From",
        "Note",
        "Package",
        "Role",
        "Rule",
        "Tool",
        "Value",
    }
)

#: The numbered keys of a licence value's resolution steps
#: (``Resolution-1``, ``Expansion-1``).
_NUMBERED_SEGMENT_KEY = re.compile(r"(?:Resolution|Expansion)-[1-9][0-9]*")

#: Every key :func:`parse_provenance_value` reads, lower-cased: the segment
#: keys, ``Source`` and the ``Evidence``/``Reason`` pair; with the numbered
#: keys, the closed set no free text can extend.
_KNOWN_KEYS: frozenset[str] = frozenset(
    key.lower() for key in PROVENANCE_SEGMENT_KEYS | {"Source", "Evidence", "Reason"}
)
_NOTE_KEY = "note"


#: The escapes written before the display escape, in its ``\\uXXXX``
#: spelling: the backslash first, so a value's own six characters
#: ``\\u007c`` stay apart from an escape; ``|``, so no value is read as a
#: separator; LF and CR, so the text is one line.
_VALUE_ESCAPES = str.maketrans(
    {"\\": "\\\\", "|": "\\u007c", "\n": "\\u000a", "\r": "\\u000d"}
)
#: One escape :func:`sanitize_provenance_text` writes, matched left to
#: right in one pass by :func:`unescape_provenance_value`.
_VALUE_ESCAPED = re.compile(r"\\(\\|u[0-9a-f]{4})")
_PIPE_ESCAPE = "u007c"


def provenance_json_text(text: str) -> str:
    """*text*, untrusted, as a string of a JSON provenance record (a claim
    record, a candidate, an ``agrees`` entry, a conflict record): each code
    point of :data:`~pitloom.core.untrusted_text.DISPLAY_CONTROLS` and each
    lone surrogate written as ``\\uXXXX``
    (:func:`~pitloom.core.untrusted_text.escape_display_controls`,
    :func:`~pitloom.core.untrusted_text.escape_lone_surrogates`); nothing
    else changed: a ``|`` separates nothing there, so ``a|b`` stays
    ``a|b``."""
    return escape_display_controls(escape_lone_surrogates(text))


def _escape_spaces(text: str) -> str:
    """*text* with each code point written as its ``\\uXXXX`` escape (every
    white space code point is in the Basic Multilingual Plane)."""
    return "".join(f"\\u{ord(char):04x}" for char in text)


def sanitize_provenance_text(text: str) -> str:
    """*text*, untrusted, as one value of a one-line provenance string: of
    today's form (:func:`provenance_source`, :func:`provenance_segment`,
    :func:`provenance_note`) and of a claim string
    (:func:`pitloom.core.claim.claim_string`), the one escape of both.

    Each backslash is written ``\\\\``, each ``|`` ``\\u007c`` and each LF
    and CR ``\\u000a`` and ``\\u000d``; then each code point of
    :data:`~pitloom.core.untrusted_text.DISPLAY_CONTROLS` and each lone
    surrogate as ``\\uXXXX`` (:func:`provenance_json_text`); then each white
    space code point at either end as its ``\\uXXXX``
    (:func:`parse_provenance_value` strips a segment). The backslash goes
    first, so every escape follows a single backslash: two values never
    read alike, none forges a segment and the text is one line;
    :func:`unescape_provenance_value` gives the value back but for a
    display control or lone surrogate, which stays escaped. Left as they
    are: TAB inside the value, ``;``, ``,`` and ``:`` (only the first
    ``:`` of a segment ends its key). No length cap. Clean text comes back
    unchanged."""
    shown = provenance_json_text(text.translate(_VALUE_ESCAPES))
    end = len(shown.rstrip())
    start = min(len(shown) - len(shown.lstrip()), end)
    return (
        _escape_spaces(shown[:start]) + shown[start:end] + _escape_spaces(shown[end:])
    )


def _unescaped(match: re.Match[str]) -> str:
    """The text of one escape matched by :data:`_VALUE_ESCAPED`: a
    backslash, a pipe or a white space code point; a display escape (or
    a lone surrogate's) is kept as written."""
    escape = match[1]
    if escape == "\\":
        return escape
    if escape == _PIPE_ESCAPE:
        return "|"
    char = chr(int(escape[1:], 16))
    return char if char.isspace() and char not in DISPLAY_CONTROLS else match[0]


def unescape_provenance_value(text: str) -> str:
    """*text*, a value :func:`sanitize_provenance_text` wrote, with its
    backslash, pipe and white space escapes turned back, left to right; any
    other backslash kept as it is. A display escape (``\\u202e``) stays six
    characters, as written."""
    return _VALUE_ESCAPED.sub(_unescaped, text) if "\\" in text else text


def provenance_source(label: str, *, file: str | None = None) -> str:
    """``"Source: <label>"``, plus ``" | File: <file>"`` when *file* is
    given, both through :func:`sanitize_provenance_text`: the first part of a
    provenance string."""
    source = f"Source: {sanitize_provenance_text(label)}"
    return source if file is None else provenance_segment(source, "File", file)


def provenance_segment(base: str, key: str, value: str) -> str:
    """*base*, a provenance string, with ``" | <key>: <value>"`` appended,
    *value* through :func:`sanitize_provenance_text`; *base* is taken as built (by
    :func:`provenance_source` or this function).

    Raises:
        pitloom.core.internal_error.InternalError: *key* is neither in
            :data:`PROVENANCE_SEGMENT_KEYS` nor a numbered
            ``Resolution-<n>``/``Expansion-<n>`` key (a programming error).
    """
    if key not in PROVENANCE_SEGMENT_KEYS and not _NUMBERED_SEGMENT_KEY.fullmatch(key):
        raise InternalError(f"unknown provenance segment key: {key!r}")
    return f"{base} | {key}: {sanitize_provenance_text(value)}"


def _is_segment_of(segment: str, key: str) -> bool:
    return segment.partition(":")[0].strip().lower() == key.lower()


def without_provenance_segment(value: str, key: str) -> str:
    """*value*, a provenance string, without its segments of *key* (any case)."""
    kept = [s.strip() for s in value.split("|") if not _is_segment_of(s, key)]
    return " | ".join(kept)


def provenance_note(text: str) -> str:
    """*text*, free text (a declared requirement, a sentence holding a URL),
    as one provenance note segment, through :func:`sanitize_provenance_text`:
    after ``"Note: "`` when it holds a ``:``, so no part of it is read as a
    key (``pkg @ https://x/p.whl`` is no ``pkg @ https`` key), as itself
    otherwise. Join several with ``" | "``."""
    shown = sanitize_provenance_text(text)
    return f"Note: {shown}" if ":" in shown else shown


def _is_known_key(key: str) -> bool:
    """Whether *key*, lower-cased, is a key :func:`parse_provenance_value`
    reads (:data:`_KNOWN_KEYS`, a numbered ``resolution-<n>``)."""
    return key in _KNOWN_KEYS or bool(_NUMBERED_SEGMENT_KEY.fullmatch(key.capitalize()))


def _segments(value: str) -> Iterator[tuple[str | None, str]]:
    """Each segment of *value*, a provenance string, split on ``|`` first
    and only then read: ``(key, value as written)`` for a known key
    (lower-cased, :func:`_is_known_key`), ``(None, note as written)`` for a
    note (any other segment, or a ``Note:`` segment's value). An escaped
    ``|`` (``\\u007c``) is no separator, so a note may end or start with
    one."""
    for raw in value.split("|"):
        segment = raw.strip()
        if not segment:
            continue
        key, sep, val = segment.partition(":")
        key = key.strip().lower()
        if not sep or not _is_known_key(key):
            yield None, segment
        elif key == _NOTE_KEY:
            yield None, val.strip()
        else:
            yield key, val.strip()


def parse_provenance_value(value: str, *, unescape: bool = True) -> dict[str, str]:
    """Parse ``"Source: X | Field: Y"`` into a structured dict.

    A segment is ``Key: value`` only for a known key (:func:`_is_known_key`),
    case-insensitive; any other segment, ``:`` or not, is a note, as is the
    value of a ``Note:`` segment. The notes, in order, are joined by
    ``" | "`` into ``note`` (:func:`provenance_notes` gives them apart).
    Each value and note comes back as the builders were given it
    (:func:`unescape_provenance_value`), but for a display control, which
    stays escaped; with *unescape* false, as written (a string an earlier
    Pitloom wrote, which escaped no backslash). The string is split first,
    each segment read after."""
    read = unescape_provenance_value if unescape else str
    parsed: dict[str, str] = {}
    notes: list[str] = []
    for key, val in _segments(value):
        if key is None:
            notes.append(read(val))
        else:
            parsed[_KEY_MAP.get(key, key)] = read(val)
    if notes:
        parsed[_NOTE_KEY] = joined_notes(notes)
    return parsed


def joined_notes(notes: Iterable[object]) -> str:
    """*notes* joined by ``" | "``, the ``note`` of
    :func:`parse_provenance_value` and of a record an earlier Pitloom
    wrote (a list now: :func:`provenance_record`)."""
    return " | ".join(str(note) for note in notes)


def provenance_notes(value: str, *, unescape: bool = True) -> list[str]:
    """The notes of *value*, a provenance string, in order, each read on
    its own (with *unescape* false, as written): a note that held a ``|``
    of its own stays one note, which the ``note`` of
    :func:`parse_provenance_value`, joined, cannot show."""
    read = unescape_provenance_value if unescape else str
    return [read(val) for key, val in _segments(value) if key is None]


def provenance_record(value: str) -> dict[str, str | list[str]]:
    """*value*, a provenance string, as the record of a ``fields``
    statement's ``legacy`` map holds it: each key's value as
    :func:`parse_provenance_value` reads it, but ``note`` a list of the
    notes, each exact (:func:`provenance_notes`), absent when there is
    none. A list, not the notes joined: a note may hold ``" | "``."""
    record: dict[str, str | list[str]] = dict(parse_provenance_value(value))
    if _NOTE_KEY in record:
        record[_NOTE_KEY] = provenance_notes(value)
    return record


def require_provenance_choices(
    fmt: object, schema: object, detail: object, preserve: object, *, owner: str
) -> None:
    """Refuse a provenance *fmt*, *schema*, *detail* or *preserve* (source
    metadata) that is not one of :data:`VALID_PROVENANCE_FORMATS`,
    :data:`KNOWN_PROVENANCE_SCHEMAS`, :data:`VALID_PROVENANCE_DETAIL` or
    :data:`VALID_PRESERVE_SOURCE_METADATA`, in that order: ``option-invalid`` naming
    the parameter *owner* (``ProvenanceConfig.``, ``PitloomConfig.provenance_``)
    plus the setting's name. A configuration file's value is checked when
    parsed (``config-invalid``), so it never reaches here.

    Raises:
        pitloom.messages.CodedValueError: One is not (a ``ValueError``).
    """
    for value, choices, name, expected in (
        (fmt, VALID_PROVENANCE_FORMATS, "format", "one-of-format"),
        (schema, KNOWN_PROVENANCE_SCHEMAS, "schema", "one-of-schema"),
        (detail, VALID_PROVENANCE_DETAIL, "detail", "one-of-detail"),
        (
            preserve,
            VALID_PRESERVE_SOURCE_METADATA,
            "preserve_source_metadata",
            "one-of-preserve",
        ),
    ):
        if not isinstance(value, str):
            raise invalid_type(Parameter(owner + name), expected, value)
        if value not in choices:
            raise invalid_value(Parameter(owner + name), expected, got=value)


@dataclass(frozen=True)
class ProvenanceConfig:
    """Configuration settings for SPDX 3 metadata provenance annotations.

    Attributes:
        format: How to record metadata provenance ("annotation", "comment", "both").
        schema: Schema id for provenance Annotations.
        detail: Provenance detail level ("minimal", "full").
        preserve_source_metadata: How to preserve source metadata
            ("auto", "always", "never").
        max_source_metadata_bytes: Byte budget for the serialised
            artifact-metadata Annotation.statement; 0 (default) means
            unlimited, below :data:`MIN_SOURCE_METADATA_BYTES` is an error. See
            :func:`require_max_source_metadata_bytes`.
    """

    format: str = "both"
    schema: str = DEFAULT_PROVENANCE_SCHEMA
    detail: str = "minimal"
    preserve_source_metadata: str = "auto"
    max_source_metadata_bytes: int = 0

    def __post_init__(self) -> None:
        """Reject an invalid format, schema, detail, preserve setting or
        budget when built, however it got here, not when provenance is
        first written; keep the budget as a plain int.

        Raises:
            pitloom.messages.CodedValueError: A value is not one the setting
                takes (``option-invalid``, a ``ValueError``).
        """
        require_provenance_choices(
            self.format,
            self.schema,
            self.detail,
            self.preserve_source_metadata,
            owner="ProvenanceConfig.",
        )
        object.__setattr__(
            self,
            "max_source_metadata_bytes",
            require_max_source_metadata_bytes(
                self.max_source_metadata_bytes,
                Parameter("ProvenanceConfig.max_source_metadata_bytes"),
            ),
        )
