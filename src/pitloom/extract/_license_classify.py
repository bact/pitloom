# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Classify a licence value as an SPDX expression, licence text,
``NOASSERTION`` or ``NONE``, in canonical form, with the provenance notes
that record a rewrite. The value's strength (absent, placeholder, none,
real) is the licence row of :mod:`pitloom.core.value_strength`; LicenseID
reads every real value as an expression; this module keeps Pitloom's own
rules around it: the named individuals, the values too long or on several
lines to read, the warnings.

See also: :mod:`pitloom.extract._license` (detection, re-exports these
names), :mod:`pitloom.extract._license_resolve` (the reading) and
:mod:`pitloom.assemble.spdx3._license_elements` (the element builder).
"""

from __future__ import annotations

import dataclasses
import logging
import re
from dataclasses import dataclass
from typing import Final, Literal

from pitloom.core.license_text_ref import empty_blank_lines
from pitloom.core.value_strength import (
    LICENCE_NOASSERTION,
    LICENCE_NONE,
    Strength,
    classify,
    is_placeholder,
)
from pitloom.extract._license_resolve import (
    DeclaredResolution,
    Refusal,
    is_licence_id,
    refusal,
    resolve_value,
    say_resolved,
)
from pitloom.messages.licence_expressions import warn_license_refused
from pitloom.messages.text import warn_license_surrogates

_logger = logging.getLogger(__name__)


#: Matches AND/OR/WITH/NOT only when they stand alone as their own token
_SPDX_OPERATOR_CASING_RE = re.compile(
    r"(?<![\w-])(and|or|with|not)(?![\w-])", re.IGNORECASE
)


LicenseKind = Literal["expression", "text", "noassertion", "none"]

#: The strength of each kind: an expression and a text are real values.
_STRENGTH_OF_KIND: dict[LicenseKind, Strength] = {
    "expression": Strength.REAL,
    "text": Strength.REAL,
    "noassertion": Strength.PLACEHOLDER,
    "none": Strength.NONE,
}


@dataclass(frozen=True)
class ClassifiedLicense:
    """A licence value sorted by what it is. *value* is what to record
    (the canonical expression, the stripped text, or ``NOASSERTION``/``NONE``);
    *raw* is the input, for provenance; *resolution*, LicenseID's reading
    that made an expression (``None`` for any other kind), not compared."""

    kind: LicenseKind
    value: str
    raw: str
    resolution: DeclaredResolution | None = dataclasses.field(
        default=None, compare=False
    )

    @property
    def strength(self) -> Strength:
        """The value strength of the licence: ``noassertion`` is a
        placeholder, ``none`` a none, any other kind real."""
        return _STRENGTH_OF_KIND[self.kind]


#: Longer or multi-line values are licence text; they are not read (a
#: licence body is text, not an expression to resolve).
_MAX_EXPRESSION_LENGTH = 200

_EXPRESSION_OPERATOR_RE = re.compile(r"(?<![\w-])(?:AND|OR|WITH|NOT)(?![\w-])")
_EXPRESSION_TOKEN_RE = re.compile(r"[A-Za-z0-9.+:\-]+")
#: The strengths whose words (the licence row of
#: :mod:`pitloom.core.value_strength`) stand for a named individual; a
#: placeholder (``UNKNOWN`` too: a source saying it does not know) is
#: ``NOASSERTION``. Value: ``(kind, canonical value)``.
_INDIVIDUAL_BY_STRENGTH: dict[Strength, tuple[LicenseKind, str]] = {
    Strength.PLACEHOLDER: ("noassertion", LICENCE_NOASSERTION),
    Strength.NONE: ("none", LICENCE_NONE),
}
#: A lone surrogate (not UTF-8 encodable) in a licence value.
_SURROGATE_RE = re.compile("[\ud800-\udfff]")
#: What :func:`_classify` gives as the refusal of a value that is no text.
_NO_REFUSAL = Refusal("")


def _replace_surrogates(raw: str, warn: bool) -> str:
    """*raw* with each lone surrogate replaced by U+FFFD: it cannot be
    encoded, so it would fail the serialisation of the SBOM. Said once per
    value, ``text-malformed``, when *warn*."""
    cleaned = _SURROGATE_RE.sub("\ufffd", raw)
    if warn:
        warn_license_surrogates(_logger, value=raw, once=raw)
    return cleaned


def _looks_like_expression(stripped: str) -> bool:
    """Whether *stripped* has an operator (any case) or parenthesis and a
    word LicenseID reads as a licence id (:func:`~pitloom.extract.\
_license_resolve.is_licence_id`; a ``+`` after it left out)."""
    cased = _SPDX_OPERATOR_CASING_RE.sub(lambda m: m.group(1).upper(), stripped)
    if not ("(" in cased or ")" in cased or _EXPRESSION_OPERATOR_RE.search(cased)):
        return False
    return any(
        is_licence_id(token.removesuffix("+"))
        for token in _EXPRESSION_TOKEN_RE.findall(cased)
        if not _EXPRESSION_OPERATOR_RE.fullmatch(token)
    )


def classify_license(
    raw: str | None, *, warn: bool = True, is_classifier: bool = False
) -> ClassifiedLicense | None:
    """Sort *raw* into an SPDX expression, licence text, ``NOASSERTION`` or
    ``NONE``; ``None`` when it states no licence (absent, blank).

    The words ``UNKNOWN``, ``NOASSERTION`` and ``NONE`` match in any case. A
    single-line value of at most :data:`_MAX_EXPRESSION_LENGTH` characters
    in which LicenseID reads an expression is recorded as that
    expression, in its canonical form (``mit and apache-2.0`` ->
    ``Apache-2.0 AND MIT``, ``LGPL-2.0+`` -> ``LGPL-2.0-or-later``,
    ``Apache2`` -> ``Apache-2.0``, ``MIT License`` -> ``MIT``; see
    :func:`~pitloom.extract._license_resolve.resolve_value`).
    Anything else is text, stripped, its lines of
    blank space emptied (:func:`empty_blank_lines`); text that
    has an operator or parenthesis and a known id, so looks like a broken
    expression, also gets one ``WARNING:`` per value per process, unless
    *warn* is false (a comparison, not a record of the value).
    *is_classifier*: *raw* is the name of a ``License ::`` classifier, whose
    own meaning the expression is: that LicenseID reads one is not said.
    """
    return _classify(raw, warn, is_classifier=is_classifier)[0]


def is_broken_expression(value: str) -> bool:
    """Whether *value* is text that names a licence as an expression does and
    is none (``MIT OR Foo``, ``dual licensed under MIT or Apache-2.0``):
    recorded, it gets the ``WARNING:`` of :func:`classify_license`. Not a
    remark in parentheses (``MIT (see LICENSE)``), which gets it too."""
    read = classify_license(value, warn=False)
    if read is None or read.kind != "text" or "\n" in read.value:
        return False
    return (
        len(read.value) <= _MAX_EXPRESSION_LENGTH
        and _SPDX_OPERATOR_CASING_RE.search(read.value) is not None
        and _looks_like_expression(read.value)
    )


#: A word that a sentence about licences has and no name on the SPDX License List.
_SENTENCE_WORD_RE = re.compile(
    r"\b(?:licen[cs]ed|under|either|your|option|choose|this|is|are|may)\b",
    re.IGNORECASE,
)


def is_sentence(value: str) -> bool:
    """Whether *value*, one line, is a sentence that offers licences (``Licensed under
    either of MIT or Apache-2.0``), not names joined by operators (``MIT OR Foo``,
    ``GPL-2.0 WITH linking exception``): it has an operator, a word no name has,
    and is no expression LicenseID reads."""
    stripped = value.strip()
    if (
        "\n" in stripped
        or _SPDX_OPERATOR_CASING_RE.search(stripped) is None
        or _SENTENCE_WORD_RE.search(stripped) is None
    ):
        return False
    read = classify_license(stripped, warn=False)
    return read is not None and read.kind == "text"


def _classify(
    raw: str | None,
    warn: bool,
    field: str | None = None,
    *,
    is_classifier: bool = False,
) -> tuple[ClassifiedLicense | None, Refusal]:
    """:func:`classify_license` and, for text, why it is not an expression
    (:class:`~pitloom.extract._license_resolve.Refusal`);
    :data:`_NO_REFUSAL` for any other kind. A value LicenseID re-spells is said once
    (:func:`~pitloom.extract._license_resolve.say_resolved`) when it is
    recorded: *warn*, or the *field* it was read from is given; not the name
    of a classifier (*is_classifier*)."""
    if raw and _SURROGATE_RE.search(raw):
        raw = _replace_surrogates(raw, warn)
    stated = classify("licence", raw)
    if stated is None:
        return None, _NO_REFUSAL
    raw = stated.value
    if stated.strength in _INDIVIDUAL_BY_STRENGTH:
        kind, value = _INDIVIDUAL_BY_STRENGTH[stated.strength]
        return ClassifiedLicense(kind, value, raw), _NO_REFUSAL
    stripped = raw.strip()
    if "\n" in stripped or len(stripped) > _MAX_EXPRESSION_LENGTH:
        reason = (
            "more than one line"
            if "\n" in stripped
            else f"longer than {_MAX_EXPRESSION_LENGTH} characters, not parsed"
        )
        text = ClassifiedLicense("text", empty_blank_lines(stripped), raw)
        return text, Refusal(reason)
    resolved = resolve_value(stripped)
    if resolved is None:
        return _text_of(stripped, raw, warn)
    is_recorded = warn or field is not None
    if is_recorded and not is_classifier and resolved.expression != stripped:
        say_resolved(stripped, resolved, field)
    read = ClassifiedLicense("expression", resolved.expression, raw, resolved)
    return read, _NO_REFUSAL


def _text_of(stripped: str, raw: str, warn: bool) -> tuple[ClassifiedLicense, Refusal]:
    """The single-line *stripped* value, in which LicenseID reads no
    expression, as text, with why it is not one."""
    refused = refusal(stripped)
    if warn and _looks_like_expression(stripped):
        _warn_refused(stripped, refused)
    return ClassifiedLicense("text", stripped, raw), refused


def _warn_refused(value: str, refused: Refusal, field: str | None = None) -> None:
    """One ``WARNING:`` per *value* per process, by whichever caller comes
    first, that it is recorded as licence text: malformed or invalid by
    LicenseID's category (*refused*), naming the *field* it was read from."""
    where = {"field": field} if field else {}
    warn_license_refused(
        _logger,
        malformed=refused.malformed,
        once=value,
        license=value,
        license_reason=refused.reason,
        **where,
    )


def warn_unless_expression(value: str | None, field: str) -> None:
    """One ``WARNING:`` per value per process when *value*, read from
    *field*, a field that holds an SPDX license expression only (PEP 639
    ``project.license``, Core Metadata ``License-Expression``, a file's
    ``SPDX-License-Identifier`` tag, GGUF ``general.license``, a PyPI
    record's ``license_expression``), is not one
    that Pitloom reads (``Acme-Terms``, ``MIT OR Foo``, a licence text), so is
    recorded as licence text. An expression, ``NOASSERTION``/``UNKNOWN``,
    ``NONE`` and a blank value are quiet. A field that may hold free text
    (Core Metadata ``License``, ``project.license.text``) never calls this.

    The key is the one :func:`classify_license`'s broken-expression warning
    uses, so a value is said once, by whichever comes first."""
    classified, refused = _classify(value, False, field)
    if classified is None or classified.kind != "text":
        return
    _warn_refused(classified.value, refused, field)


#: What a model card or file puts in a licence field for "a licence, not
#: named here" (the name is in another field) or "not applicable": a
#: placeholder, not a claim.
VAGUE_LICENSE_VALUES: frozenset[str] = frozenset(
    {"other", "custom", "unknown", "unlicensed", "n/a"}
)


def is_proprietary(value: str | None) -> bool:
    """Whether *value* is the one word ``Proprietary``, in any case: a claim
    that the licence is no open one, whichever it is. A classifier
    (``Other/Proprietary License``) does not say which of the two it means."""
    return value is not None and value.strip().casefold() == "proprietary"


def is_vague_license_value(value: str | None) -> bool:
    """Whether *value* is one of :data:`VAGUE_LICENSE_VALUES`, in any case."""
    return value is not None and value.strip().lower() in VAGUE_LICENSE_VALUES


def same_value(first: str, second: str) -> bool:
    """Whether two classified values are one: equal, or a ``License ::``
    classifier and its name (its last part, ``BSD License``)."""
    return _name_of(first) == _name_of(second)


def _name_of(value: str) -> str:
    """The name of a ``License ::`` classifier; another *value* itself."""
    return value.rpartition(" :: ")[2] if value.startswith("License :: ") else value


def licence_identity(value: str) -> str | None:
    """What *value* is one licence by: two are one (:func:`same_licence`)
    when theirs are equal. ``None`` for a value that states none."""
    read = classify_license(value, warn=False)
    return None if read is None else _name_of(read.value)


def same_licence(first: str, second: str) -> bool:
    """Whether *first* and *second* state one licence once classified
    (:func:`classify_license`): ``mit`` and ``MIT``, ``GPL-2.0+`` and
    ``GPL-2.0-or-later``, ``MIT License`` and ``MIT`` (LicenseID reads each
    as its id), ``mit OR apache-2.0`` and ``Apache-2.0 OR MIT``; text that
    is no expression (a licence URL) only as written, but for a classifier
    and its name (:func:`same_value`). The placeholders
    ``NOASSERTION`` and ``UNKNOWN`` read as one value; a value that states
    none compares as empty."""
    return licence_identity(first) == licence_identity(second)


_ADDRESS: Final = re.compile(r"\b\w{1,20}://[^\s()<>\[\]\"']+")


def without_addresses(value: str) -> str:
    """*value* without its URLs, which are no text of a licence, however long."""
    return _ADDRESS.sub("", value)


def is_weak_licence(value: str | None) -> bool:
    """Whether *value* is a placeholder (``NOASSERTION``/``UNKNOWN``, any
    case), not a claim. ``NONE`` is a statement, not weak."""
    return is_placeholder("licence", value)
