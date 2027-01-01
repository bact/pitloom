# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a value stands, a chain of keys, and what is made of the keys: the
RFC 6901 pointer a line shows and the path that says how a string is read,
each in one step from the place above.

See also: :mod:`pitloom.export._spdx3_credentials._statements` (the strings
of a statement, each at its place).
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Any, Final, NamedTuple

from pitloom.core.model_keys import ENRICHED_DATASET_PREFIX
from pitloom.core.unkept_params import unescaped_masked
from pitloom.core.unshown import UNSHOWN
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import masked_given_path, normalised
from pitloom.export._spdx3_credentials._fields import KeyPath, is_value_key
from pitloom.export._spdx3_credentials._hit import shows_token

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

__all__ = [
    "POINTER_CHARACTERS",
    "Pointers",
    "At",
    "Paths",
    "as_url",
    "json_nodes",
    "pointer_text",
    "url_forms",
]


class At(NamedTuple):
    """Where a value stands: a *key* (an index as text) as written, under
    *parent*, ``None`` for the top. A chain, so a deep value costs one link;
    its text is made and masked (:func:`pointer_text`) only for a line."""

    parent: At | None
    key: str

    def keys(self) -> list[str]:
        """Each key from the top down to this one."""
        found = []
        at: At | None = self
        while at is not None:
            found.append(at.key)
            at = at.parent
        return found[::-1]


#: The most characters of a pointer kept: twice what a line shows of one. A
#: statement holds as many places as it is long, each as deep.
POINTER_CHARACTERS: Final = 1000


def pointer_text(keys: Iterable[str], shown: dict[str, str]) -> str:
    """The RFC 6901 pointer of *keys*, each credential in a key masked: the
    masker of the whole line reads no URL whose ``/`` is written ``~1``,
    and no scp-style address behind the pointer's ``/``. *shown*: each key
    masked before in this check, filled here."""
    parts = [""]
    for key in keys:
        if key not in shown:
            masked = _masked_key(key)
            shown[key] = masked.replace("~", "~0").replace("/", "~1")
        parts.append(shown[key])
    return "/".join(parts)


# pylint: disable-next=too-few-public-methods
class Pointers:
    """The :func:`pointer_text` of each place asked for, a long one cut to
    its first :data:`POINTER_CHARACTERS` characters, each key and each place
    above it read once."""

    def __init__(self) -> None:
        self._shown: dict[str, str] = {}  # each key masked
        #: By the id of a place, held so that no other takes it.
        self._texts: dict[int, tuple[At, str]] = {}

    def text(self, place: At | None) -> str:
        """The pointer of *place*, its start when it is long; ``""`` for
        ``None``, the top."""
        steps: list[At] = []
        at: At | None = place
        while at is not None and id(at) not in self._texts:
            steps.append(at)
            at = at.parent
        text = "" if at is None else self._texts[id(at)][1]
        for step in reversed(steps):
            if len(text) < POINTER_CHARACTERS:
                text += pointer_text((step.key,), self._shown)
                text = text[:POINTER_CHARACTERS]
            self._texts[id(step)] = (step, text)
        return text


def _masked_key(key: str) -> str:
    """*key* with each credential in it masked, as it is when it holds none;
    of an added dataset's key, ``dataset.<name>``, in the name."""
    name = key.removeprefix(ENRICHED_DATASET_PREFIX)
    pairs = ((read, masked_given_path(read)) for read in url_forms(name))
    shown = next((masked for read, masked in pairs if masked != read), name)
    # What only escapes hide is masked here, before ``/`` is written ``~1``.
    shown = unescaped_masked(shown)
    if shows_token(shown, name):
        return UNSHOWN
    return key if shown == name else key[: len(key) - len(name)] + shown


def url_forms(name: str) -> tuple[str, str]:
    """The *name* of a dataset, any text of a model card, as a URL
    (:func:`as_url`): as written and with its display escapes written back,
    as the detector reads a value."""
    return as_url(name), as_url(unescape_display_controls_any(name))


def as_url(text: str) -> str:
    """*text* as it is; an address with no scheme (``//u:p@h/d``, one
    separator or more, ``\\`` too, as a client reads them) with one."""
    plain = normalised(text)
    return "https:" + plain if plain.startswith(("/", "\\")) else text


def json_nodes(data: object, top: At) -> Iterator[tuple[At, object]]:
    """Each ``(place, node)`` of *data*, a decoded JSON value at *top*,
    itself first, in key order. Iterative: no nesting exhausts the stack
    (``json.loads`` bounds the depth)."""
    stack: list[tuple[At, object]] = [(top, data)]
    while stack:
        at, node = stack.pop()
        yield at, node
        if isinstance(node, dict):
            stack.extend(
                (At(at, str(key)), node[key])
                for key in sorted(node, key=str, reverse=True)
            )
        elif isinstance(node, list):
            stack.extend(
                (At(at, str(index)), node[index])
                for index in range(len(node) - 1, -1, -1)
            )


class Paths:
    """The :class:`~pitloom.export._spdx3_credentials._fields.KeyPath` of each
    place under *top* whose parent was given (:meth:`add`), one step each.
    None is kept unless they are *used*."""

    def __init__(self, top: At, *, used: bool) -> None:
        path = KeyPath()
        for key in top.keys():
            path = path.below(key)
        #: By the id of a place, which is held so that no other takes it: the
        #: hash of a chain reads all of it.
        self._paths = {id(top): (top, path)}
        self._used = used
        #: Each key read once: many strings may stand under a long one. Of
        #: this statement alone: a key may hold a credential.
        self.is_value_key = functools.cache(is_value_key)

    def of(self, place: At) -> KeyPath:
        """The path of the string at *place*."""
        return self._paths[id(place.parent)][1].below(place.key)

    def add(self, place: At, node: Any) -> None:
        """Keep the path of *place*, for what stands under its *node*."""
        if self._used and isinstance(node, (dict, list)):
            path = self._paths[id(place.parent)][1].below(place.key)
            self._paths[id(place)] = (place, path)
