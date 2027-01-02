# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Reading one SPDX 3 JSON-LD fragment file into an object set: the one
reader of a fragment, for the merge and for ``loom fragment list``.

A failure is raised as :class:`~pitloom.messages.fragments.FragmentReadError`
tagged with the stage that raised it, never classified by the exception's
type afterwards: a :class:`json.JSONDecodeError`, a
:class:`UnicodeDecodeError` and the RFC 8785 errors are all
:class:`ValueError`. A programming error
(:class:`~pitloom.core.internal_error.InternalError`) and
:class:`MemoryError` are never wrapped.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge) and
:func:`pitloom.messages.fragments.warn_fragment_unread` (the line a caller
says for a failure).
"""

from __future__ import annotations

import io
import json
import logging
import math
import os
import re
from pathlib import Path
from typing import Any, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text_elements import escape_fragment_display_text
from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.given_file import document_cap, exceeded_cap
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.json_encoding import (
    encoded_as_utf8,
    parser_limit,
    proven_encoding,
)
from pitloom.core.path_confine import open_regular_file
from pitloom.core.path_probe import is_missing_errno, is_regular_file
from pitloom.core.rfc8785_text import rfc8785_text
from pitloom.core.scalar_text import DECIMAL_PROPERTIES, scalar_text
from pitloom.core.spdx_object_set import PitloomObjectSet
from pitloom.core.untrusted_text import escape_lone_surrogates_in
from pitloom.messages.files import (
    AGAIN_MERGE,
    DISCOVERY_USE,
    dir_unlistable_os_error,
    sbom_not_utf8_text,
)
from pitloom.messages.fragments import FragmentReadError
from pitloom.messages.text import warn_lone_surrogates

log = logging.getLogger(__name__)

#: An escape in JSON text: a surrogate pair, a lone surrogate (its four hex
#: digits the group), or any other (a ``\\\\`` before a ``u`` among them).
_JSON_ESCAPE = re.compile(
    r"\\u[dD][89abAB][0-9a-fA-F]{2}\\u[dD][c-fC-F][0-9a-fA-F]{2}"
    r"|\\u([dD][89a-fA-F][0-9a-fA-F]{2})"
    r"|\\."
)


class ParsedFragment(NamedTuple):
    """A fragment's JSON and its objects."""

    #: The JSON as parsed, a lone surrogate written as text.
    data: Any
    #: The SPDX 3 objects it holds.
    objects: spdx3.SHACLObjectSet


def _is_fragment_file(path: Path) -> bool:
    """Whether *path* is a regular file; so is one the system will not say:
    its read then says why it is left out."""
    try:
        return is_regular_file(path)
    except OSError:
        return True


def fragment_files(
    fragments_dir: Path, *, shown: str | os.PathLike[str] | None = None
) -> list[str]:
    """The ``*.json`` files directly in *fragments_dir* (``loom merge``'s
    input), as names relative to it, sorted by name: the order they merge
    in, so an earlier name wins a unification.

    Raises:
        pitloom.messages.CodedOSError: The system refuses the listing
            (``dir-unlistable``, naming *shown*, default *fragments_dir*),
            which :meth:`pathlib.Path.glob` would take for an empty one.
    """
    try:
        os.scandir(fragments_dir).close()
    except OSError as exc:
        if not is_missing_errno(exc):
            named = fragments_dir if shown is None else shown
            error = dir_unlistable_os_error(exc, directory=named, use=DISCOVERY_USE)
            raise error from exc
    return sorted(
        f.relative_to(fragments_dir).as_posix()
        for f in fragments_dir.glob("*.json")
        if _is_fragment_file(f)
    )


def read_fragment_bytes(fragment_path: Path) -> bytes:
    """The bytes of the fragment at *fragment_path*, a regular file.

    Raises:
        pitloom.messages.fragments.FragmentReadError: Stage ``read``: the
            file could not be read (an :class:`OSError`, a path no file can
            have), or is over a cap (:func:`~pitloom.core.given_file.exceeded_cap`).
    """
    try:
        with open_regular_file(fragment_path) as handle:
            raw = handle.read(document_cap().limit + 1)
    except (InternalError, MemoryError):
        raise
    except Exception as exc:
        raise FragmentReadError("read", exc) from exc
    if (cap := exceeded_cap(raw)) is not None:
        raise FragmentReadError("read", ValueError(cap.reason))
    return raw


def _json_of(raw: bytes) -> tuple[Any, bool]:
    """*raw* parsed as JSON, each lone surrogate written as text, and
    whether there was one.

    ``json.loads(bytes)``, never ``json.loads(raw.decode())``: it strips a
    UTF-8 BOM, which a decoded ``str`` would fail on. It also reads UTF-16
    and UTF-32, which no SBOM may be in, so those are refused first.

    Raises:
        pitloom.messages.fragments.FragmentReadError: Stage ``json``: not
            JSON, not UTF-8, or nested deeper than the parser recurses.
    """
    if not encoded_as_utf8(raw):
        encoding = proven_encoding(raw)
        why = sbom_not_utf8_text(encoding=encoding, again=AGAIN_MERGE)
        raise FragmentReadError("json", ValueError(why))
    try:
        return escape_lone_surrogates_in(json.loads(raw))
    except (InternalError, MemoryError):
        raise
    except Exception as exc:
        limit = parser_limit(exc)
        raise FragmentReadError("json", limit or exc, limit=limit is not None) from exc


def _check_decimals(objects: spdx3.SHACLObjectSet) -> None:
    """Refuse a NaN or an infinity in an ``xsd:decimal`` property
    (:data:`~pitloom.core.scalar_text.DECIMAL_PROPERTIES`), which the
    bindings read from ``"INF"``, ``"NaN"`` or ``"1e999"`` and no SBOM can
    hold.

    Raises:
        pitloom.messages.fragments.FragmentReadError: Stage ``spdx``.
    """
    for item in objects.foreach():
        for name in DECIMAL_PROPERTIES:
            value = getattr(item, name, None)
            if value is not None and not math.isfinite(value):
                cause = ValueError(f"{name} is {scalar_text(value)}, not a decimal")
                raise FragmentReadError("spdx", cause)


def _escape_statement(statement: object) -> str | None:
    """*statement*, a provenance statement of Pitloom's schemas, with each
    lone surrogate written as text and every other character as it is;
    ``None`` when there is none, or it is no such statement (another tool's
    stays as written). The text is changed, not the value: one of any depth
    that a reader can parse."""
    if not isinstance(statement, str):
        return None
    shown = _JSON_ESCAPE.sub(
        lambda found: f"\\\\u{found[1].lower()}" if found[1] else found[0], statement
    )
    if shown == statement:
        return None
    try:
        value = json.loads(statement)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    schema = value.get("schema") if isinstance(value, dict) else None
    return shown if str(schema).startswith(SCHEMA_BASE) else None


def _escape_statements(objects: spdx3.SHACLObjectSet) -> bool:
    """:func:`_escape_statement` of each ``Annotation`` of *objects*, in place:
    JSON in a string, so its ``\\ud800`` is no surrogate of the fragment's own
    JSON. Whether there was one."""
    lone = False
    for item in objects.foreach_type(spdx3.Annotation):
        shown = _escape_statement(item.statement)
        if shown is not None:
            item.statement = shown
            lone = True
    return lone


def _shape_fault(data: object) -> ValueError | None:
    """What is wrong with the shape of *data*, a fragment's JSON the bindings
    do not read (they read an object, or an array of them): their own words
    for it are of Python types. ``None`` when the fault is another."""
    if isinstance(data, list):
        if all(isinstance(item, dict) for item in data):
            return None
        return ValueError("an array holding an element that is not an object")
    return None if isinstance(data, dict) else ValueError("not a JSON object")


def parse_fragment(raw: bytes, *, file: str | os.PathLike[str]) -> ParsedFragment:
    """The fragment *raw* (the bytes of *file*, which a lone-surrogate
    ``WARNING:`` names) as JSON and as SPDX 3 objects.

    A lone surrogate in a string (``"\\ud800"``, which no UTF-8 output can
    hold), or in one of a provenance statement, is written as text, with one
    ``WARNING:``. The fragment's JSON
    must also be RFC 8785 serialisable, as the merged document is: an
    integer beyond +-(2**53 - 1) (``dataset_datasetSize``) or a number past
    a double has no JCS spelling, and one such value would otherwise fail
    the whole document's serialisation.

    Raises:
        pitloom.messages.fragments.FragmentReadError: Stage ``json`` (see
            :func:`_json_of`), or stage ``spdx``: no RFC 8785 spelling,
            the SPDX 3 bindings do not read it, or a decimal property is
            NaN or infinite.
    """
    data, lone = _json_of(raw)
    try:
        rfc8785_text(data)
        if lone:
            raw = json.dumps(data).encode("ascii")
        objects = PitloomObjectSet()
        spdx3.JSONLDDeserializer().read(io.BytesIO(raw), objects)
    except (InternalError, MemoryError):
        raise
    except Exception as exc:
        raise FragmentReadError("spdx", _shape_fault(data) or exc) from exc
    _check_decimals(objects)
    lone = _escape_statements(objects) or lone
    if lone:
        warn_lone_surrogates(log, file=file)
    return ParsedFragment(data, objects)


def read_fragment_set(
    fragment_path: Path, *, file: str | os.PathLike[str] | None = None
) -> spdx3.SHACLObjectSet:
    """The objects of the fragment at *fragment_path*
    (:func:`read_fragment_bytes`, then :func:`parse_fragment`); a
    lone-surrogate ``WARNING:`` names *file*, else *fragment_path*.

    Raises:
        pitloom.messages.fragments.FragmentReadError: The read failed, at
            the stage it names.
    """
    raw = read_fragment_bytes(fragment_path)
    shown = fragment_path if file is None else file
    return parse_fragment(raw, file=shown).objects


def escaped_fragment(
    fragment_set: spdx3.SHACLObjectSet, file: str | os.PathLike[str]
) -> spdx3.SHACLObjectSet:
    """*fragment_set*, the objects of a fragment a merge takes, with their
    display text escaped in place
    (:mod:`pitloom.assemble.spdx3._display_text_elements`, whose
    ``WARNING:`` names *file*): every comparison of the merge is then of
    text as the document writes it."""
    escape_fragment_display_text(fragment_set.objects, os.fspath(file))
    return fragment_set
