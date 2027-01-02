# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Reading an SBOM's bytes as JSON, once: whether it is broken, its graph, and
the extension a wheel stores it under.

See also: :mod:`pitloom._sbom_format` (its format, its subject, and an SBOM
given to embed).
"""

from __future__ import annotations

import codecs
import functools
import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any, NamedTuple

from pitloom.core.internal_error import reraise_internal
from pitloom.core.json_encoding import encoded_as_utf8, proven_encoding
from pitloom.core.sbom_extension import SPDX3_JSONLD_EXTENSION
from pitloom.messages import CodedValueError
from pitloom.messages.files import AGAIN_EMBED, SBOM_USE, sbom_not_utf8_error
from pitloom.messages.text import JSON_MALFORMED, NOT_OBJECT_LINE, json_failure

#: How the IRI of every SPDX 3 JSON-LD context starts.
_SPDX3_CONTEXT = "https://spdx.org/rdf/3."


def names_spdx3_context(document: dict[str, Any]) -> bool:
    """Whether *document*'s ``@context`` is, or lists, SPDX 3's own."""
    context = document.get("@context")
    return any(
        isinstance(item, str) and item.startswith(_SPDX3_CONTEXT)
        for item in (context if isinstance(context, list) else [context])
    )


class _NonJsonConstant(ValueError):
    """``NaN``, ``Infinity`` or ``-Infinity`` in a given SBOM: its text is the
    failure (the DETAIL) of the ``json-malformed`` line
    :func:`refuse_unusable_given_sbom` says."""


def reject_constant(name: str) -> object:
    """``json.loads``' hook for ``NaN``/``Infinity``: Python reads them, RFC 8259
    does not have them."""
    raise _NonJsonConstant(f"{name} is not a JSON value")


class ParsedSbom(NamedTuple):
    """An SBOM's bytes as Python's JSON reader reads them."""

    #: Read only: every check of one SBOM shares it.
    value: Any
    #: The first ``NaN``, ``Infinity`` or ``-Infinity`` in it, which is not
    #: JSON though Python reads it.
    constant: str | None


@functools.lru_cache(maxsize=1)
def parsed_sbom(data: bytes) -> ParsedSbom:
    """*data* read as JSON. The last document is kept, until the end of its
    :func:`one_sbom_check`, so every check of one SBOM reads one parse: read
    again from a deeper call, a nesting near the recursion limit (Python 3.11
    and earlier) could pass one check and fail the next.

    Raises:
        ValueError: *data* is not JSON (``UnicodeDecodeError`` too).
        RecursionError: It is nested too deeply.
    """
    constants: list[str] = []

    def note(name: str) -> float:
        constants.append(name)
        return float(name.replace("Infinity", "inf"))

    value = json.loads(data, parse_constant=note)
    return ParsedSbom(value, constants[0] if constants else None)


#: Whether the code runs inside a :func:`one_sbom_check`.
_in_check: ContextVar[bool] = ContextVar("pitloom_sbom_check", default=False)


@contextmanager
def one_sbom_check() -> Iterator[None]:
    """Around the checks of one SBOM (a function that makes them has it by
    :func:`~pitloom.core.invocation.run_within`): its parse (:func:`parsed_sbom`),
    several times its size, is let go at the end. Inside another it does nothing:
    the parse is the outermost one's, so a command that embeds one SBOM in several
    wheels reads it once."""
    outermost = not _in_check.get()
    try:
        # Inside the "try": an interrupt here does not leave it set.
        _in_check.set(True)
        yield
    finally:
        if outermost:
            _in_check.set(False)
            parsed_sbom.cache_clear()


def sbom_graph(data: bytes) -> list[Any] | None:
    """Parse *data* as JSON and return its ``@graph`` list, the document
    itself as the one element of an SPDX 3 document that has no ``@graph``, no
    element for one whose ``@graph`` is no list, or ``None`` if *data* isn't
    recognisable JSON-LD (bad JSON, or none of these)."""
    try:
        doc = parsed_sbom(data).value
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    if not isinstance(doc, dict):
        return None
    graph = doc.get("@graph")
    if isinstance(graph, list):
        return graph
    if not names_spdx3_context(doc):
        return None
    return [] if "@graph" in doc else [doc]


def embedded_extension(data: bytes) -> str:
    """The extension *data*, an SBOM, is stored under in a wheel: its
    format's own for CycloneDX JSON (``.cdx.json``) and SPDX 2 JSON
    (``.spdx.json``), else ``.spdx3.json``."""
    try:
        document = parsed_sbom(data).value
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return SPDX3_JSONLD_EXTENSION
    if isinstance(document, dict) and "@context" not in document:
        if document.get("bomFormat") == "CycloneDX":
            return ".cdx.json"
        if str(document.get("spdxVersion")).startswith("SPDX-2"):
            return ".spdx.json"
    return SPDX3_JSONLD_EXTENSION


def refuse_not_utf8(file: Path | str, data: bytes, again: str) -> None:
    """Refuse *data*, the bytes of the SBOM *file* (as the message names it),
    when they are not UTF-8, which JSON must be; *again* as
    :func:`~pitloom.messages.files.sbom_not_utf8_error`. A UTF-8 byte order
    mark passes.

    Raises:
        ValueError: They are not (``file-unreadable/not-utf8``).
    """
    if not encoded_as_utf8(data):
        encoding = proven_encoding(data)
        raise sbom_not_utf8_error(file, encoding=encoding, again=again)


#: What may stand before the first character of a JSON text: white space and a
#: byte order mark, with the zeros UTF-16 and UTF-32 write.
_BEFORE_JSON = codecs.BOM_UTF8 + codecs.BOM_UTF16_LE + b"\0 \t\r\n"


def _opens_as_json_object(data: bytes) -> bool:
    """Whether the first character of *data*, in any encoding of ASCII, opens a
    JSON object, as each JSON format of an SBOM is and no XML or tag-value
    document does."""
    return data.lstrip(_BEFORE_JSON).startswith(b"{")


def refuse_broken_member(member: str, data: bytes, shown: str) -> None:
    """Refuse an SBOM embedded in a wheel whose content no JSON SBOM can have.
    *member* is its name in the wheel, *shown* the name the message gives it.

    A JSON SBOM of any name and format (SPDX 3, SPDX 2, CycloneDX) is refused
    when it is not UTF-8. One whose name says SPDX 3 (``.spdx3.json``, in any
    letter case) is JSON whatever it holds, and is also refused when it does
    not parse (cut short, empty, not JSON, ``NaN``), or its top level is not
    an object. A JSON object passes, SPDX 3 or not: another format under this
    name is unsupported, not broken, and the checks skip it.

    Raises:
        ValueError: The content is broken (``file-unreadable/not-utf8``,
            ``json-malformed``).
    """
    named_spdx3 = member.lower().endswith(SPDX3_JSONLD_EXTENSION)
    if named_spdx3 or _opens_as_json_object(data):
        refuse_not_utf8(shown, data, AGAIN_EMBED)
    if not named_spdx3:
        return
    try:
        document, constant = parsed_sbom(data)
        if constant is not None:
            reject_constant(constant)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        raise CodedValueError(
            JSON_MALFORMED, file=shown, use=SBOM_USE, **json_failure(exc)
        ) from exc
    if not isinstance(document, dict):
        raise CodedValueError(
            JSON_MALFORMED, line=NOT_OBJECT_LINE, file=shown, use=SBOM_USE
        )
