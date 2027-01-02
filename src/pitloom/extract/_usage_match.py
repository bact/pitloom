# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a path found in Python code names a model file.

A model is found by the file name its scan recorded. A path found in code
names it when its last component is that name and the directories before it,
if any, end the model's own path. ``"model.ftz"`` names every model called
``model.ftz``; ``"data/model.ftz"`` only one under a ``data`` directory. A
part that is not known (``%s``, ``{}``, a part of an f-string) hides the
directories before it.

See also: :mod:`pitloom.extract._usage_paths` (which joins the paths) and
:mod:`pitloom.extract._usage_ast` (what each is used for).
"""

from __future__ import annotations

import functools
import itertools
import re
import string
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple, TypeAlias

from pitloom.core.internal_error import reraise_internal

__all__ = [
    "Templates",
    "UsageModel",
    "after_first_separator",
    "join_path",
    "join_paths",
    "literal_text",
    "matches",
]

#: A path that starts at a root: ``/x``, ``C:/x`` (separators are read as
#: ``/`` first).
_ROOTED: Final = re.compile(r"^(?:[A-Za-z]:)?/")
_ROOT_START: Final = re.compile(r"^(?:[A-Za-z]:)?[/\\]")
#: A drive (``C:``) or the home directory: a leading component that says where
#: the path starts, not what directory it holds.
_START: Final = re.compile(r"^(?:~|[A-Za-z]:)$")
#: A component with a format placeholder: not known.
_UNKNOWN: Final = re.compile(r"[%{]")
#: No path can hold it.
_NUL: Final = "\x00"
#: The templates of each kind kept read: as many of the longest kind
#: (``_usage_paths._MAX_PATH_CHARS``) as a file under the scan's size cap holds.
_KEPT_TEMPLATES: Final = 256
_FORMATTER: Final = string.Formatter()
#: The name of a ``str.format`` field ends where its attribute or index starts.
_FIELD_HEAD: Final = re.compile(r"[.\[]")
_PERCENT_SPEC: Final = re.compile(
    r"%(?:\((?P<key>[^)]*)\))?(?P<flags>[#0\- +]*)(?P<width>\d+|\*)?"
    r"(?:\.(?P<prec>\d+|\*))?[hlL]?(?P<conv>[a-zA-Z%])"
)


@dataclass(frozen=True)
class UsageModel:
    """A model file as the usage scan looks for it.

    Attributes:
        name: The file name, with no directory.
        paths: The paths the model has in the SBOM (its distribution path and
            its project path), POSIX separators.
    """

    name: str
    paths: tuple[str, ...]


def literal_text(value: object) -> str | None:
    """The text of a string or bytes literal (a bytes path, decoded as a
    POSIX file system name is; Windows reads one as strict UTF-8); ``None``
    for any other value, and for one holding a NUL, which no path can
    hold. Where a bytes literal is a path at all is for the caller
    (:class:`pitloom.extract._usage_paths.PathReader`) to say."""
    if isinstance(value, bytes):
        value = value.decode("utf-8", "surrogateescape")
    if isinstance(value, str) and _NUL not in value:
        return value
    return None


def after_first_separator(text: str) -> str | None:
    """What follows the first separator of *text*, ``None`` when there is
    none or nothing follows: the first component may be only the end of one
    (the text came after something not known), so it is left out."""
    for index, char in enumerate(text):
        if char in "/\\":
            return text[index + 1 :].lstrip("/\\") or None
    return None


def join_path(left: str | None, right: str) -> str:
    """*right* appended to *left* as a path component; a rooted *right*
    replaces it, as in ``os.path.join``."""
    if left is None or _ROOT_START.match(right):
        return right
    head = left.rstrip("/\\")
    return f"{head}/{right}"


def join_paths(parts: Sequence[str | None]) -> str | None:
    """*parts* joined; what comes after the last part that is not known.
    ``None`` when the last part is not known. As :func:`join_path` of each in
    turn, in time in the length of them all: what is joined is kept in pieces."""
    pieces: list[str] = []
    known = False
    for part in parts:
        if part is None or not known or _ROOT_START.match(part):
            known = part is not None
            pieces = [part or ""]
            continue
        head = ""
        while pieces and not head:
            head = pieces.pop().rstrip("/\\")
        pieces += [head, "/", part]
    return "".join(pieces) if known else None


class _Field(NamedTuple):
    """A placeholder of a template that one argument may fill: that at
    *position*, or the one of the *name*."""

    position: int | None = None
    name: str | None = None


#: The end of a template, read once: its texts and its fields, after the last
#: placeholder that no argument makes known, and whether there was one.
_Tail: TypeAlias = "tuple[bool, tuple[str | _Field, ...]]"
_NO_FIELD: Final = _Field()


def _tail(parts: Sequence[str | _Field]) -> _Tail:
    """What can be known of a template of *parts*, each run of texts as one.
    :data:`_NO_FIELD` is a placeholder that is never known."""
    cut = False
    kept: list[str | _Field] = []
    for is_text, run in itertools.groupby(parts, lambda part: isinstance(part, str)):
        if is_text:
            kept.append("".join(str(part) for part in run))
            continue
        for part in run:
            if part == _NO_FIELD:
                cut = True
                kept.clear()
            else:
                kept.append(part)
    return cut, tuple(kept)


def _filled(
    tail: _Tail, args: Sequence[str | None], kwargs: Mapping[str, str | None]
) -> str | None:
    """A template of *tail* as a path, its fields filled in: after the last
    that is not known, only what follows its first separator is. Read from
    the end, no further than that one."""
    cut, parts = tail
    found: list[str] = []
    for part in reversed(parts):
        text: str | None
        if isinstance(part, str):
            text = part
        elif part.position is None:
            text = kwargs.get(part.name or "")
        else:
            text = args[part.position] if part.position < len(args) else None
        if text is None:
            cut = True
            break
        found.append(text)
    rendered = "".join(reversed(found))
    return after_first_separator(rendered) if cut else rendered or None


def _format_field(head: str) -> _Field:
    """The argument a ``str.format`` field names: by position (decimal
    digits, as in CPython: ``{\u0663}`` is position 3, ``{\u00b2}`` a keyword)
    or by keyword."""
    if not head.isdecimal():
        return _Field(name=head)
    try:
        return _Field(int(head))
    # more digits than ``sys.set_int_max_str_digits`` allows
    except ValueError as exc:
        reraise_internal(exc)
        return _NO_FIELD


def _format_tail(template: str) -> _Tail | None:
    """*template* of ``str.format``, read; ``None`` when Python refuses it."""
    parts: list[str | _Field] = []
    index: int | None = 0
    try:
        for literal, name, spec, conversion in _FORMATTER.parse(template):
            parts.append(literal)
            if name is None:
                continue
            head = _FIELD_HEAD.split(name, 1)[0]
            field = _format_field(head) if head else _Field(index)
            if not head and index is not None:
                index += 1
            if "{" in (spec or ""):  # it takes arguments too
                index = None
            plain = head == name and conversion in (None, "s")
            parts.append(field if plain and spec in (None, "", "s") else _NO_FIELD)
    except ValueError as exc:
        reraise_internal(exc)
        return None
    return _tail(parts)


def _percent_tail(template: str) -> _Tail:
    """*template* of ``%``, read."""
    parts: list[str | _Field] = []
    index: int | None = 0
    end = 0
    for match in _PERCENT_SPEC.finditer(template):
        parts.append(template[end : match.start()])
        end = match.end()
        conv, key = match.group("conv"), match.group("key")
        if conv == "%":
            parts.append("%")
            continue
        field = _Field(index) if key is None else _Field(name=key)
        if key is None and index is not None:
            index += 1
        if "*" in match.group(0):
            index = None
        bare = conv == "s" and not any(
            match.group(group) for group in ("flags", "width", "prec")
        )
        parts.append(field if bare else _NO_FIELD)
    return _tail([*parts, template[end:]])


class Templates:
    """The templates of one file, each read once however often it is used."""

    def __init__(self) -> None:
        # Bounded: a file may make a template anew for each use.
        self._format = functools.lru_cache(_KEPT_TEMPLATES)(_format_tail)
        self._percent = functools.lru_cache(_KEPT_TEMPLATES)(_percent_tail)

    def format(
        self,
        template: str,
        args: Sequence[str | None],
        kwargs: Mapping[str, str | None],
    ) -> str | None:
        """``template.format(*args, **kwargs)`` with known arguments filled in.
        A positional argument past the end of *args* (what follows a ``*args``
        that is not known) is not known; neither is a field with an attribute,
        an index, a conversion other than ``!s`` or a format spec."""
        tail = self._format(template)
        return None if tail is None else _filled(tail, args, kwargs)

    def percent(
        self, template: str, values: Sequence[str | None] | Mapping[str, str | None]
    ) -> str | None:
        """``template % values`` with known values filled in: positional ones
        for a sequence, ``%(name)s`` ones for a mapping. Only a bare ``%s`` takes
        a value; ``%%`` is a percent sign; a ``*`` width takes an argument and
        leaves the later ones not known."""
        tail = self._percent(template)
        if isinstance(values, Mapping):
            return _filled(tail, (), values)
        return _filled(tail, values, {})


def _components(path: str) -> list[str]:
    """*path*'s components, ``.`` and empty ones dropped, ``..`` applied to
    the known component before it, and anything before an unknown placeholder
    cleared."""
    found: list[str] = []
    for part in path.replace("\\", "/").split("/"):
        if part in ("", "."):
            continue
        if _UNKNOWN.search(part):
            found = [part]
        elif part == "..":
            if found and not _UNKNOWN.search(found[-1]):
                found.pop()
        elif not found and _START.match(part):
            continue
        else:
            found.append(part)
    return found


def matches(text: str, model: UsageModel) -> bool:
    """Whether *text*, a path (or the end of one) found in code, names
    *model*: see the module docstring."""
    if model.name not in text:
        return False
    norm = text.replace("\\", "/")
    if norm.endswith("/"):
        return False
    rooted = bool(_ROOTED.match(norm)) or norm.startswith("~")
    parts = _components(norm)
    if parts and _UNKNOWN.search(parts[0]):
        parts, rooted = parts[1:], False
    if not parts or parts[-1] != model.name:
        return False
    if not rooted:
        return len(parts) == 1 or any(
            _components(path)[-len(parts) :] == parts for path in model.paths
        )
    for path in model.paths:
        own = _components(path)
        if own == parts or (len(own) > 1 and parts[-len(own) :] == own):
            return True
    return False
