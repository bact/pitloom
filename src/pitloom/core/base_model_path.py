# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A card's local path (``./m``, ``../org/m``, ``/data/m``, ``C:\\m``) as a
base model, and the GGUF entry llama.cpp's ``gguf-py`` writes from it.

A path names a place, not a model; it is recorded as stated, never
resolved. It names the same base model as a GGUF entry only where
``gguf-py``'s own transform of the card's text
(``gguf.metadata.Metadata.apply_metadata_heuristic``, gguf 0.19.0:
``get_model_id_components``, ``id_to_title`` and the ``repo_url`` it
builds, :func:`written_entry`) gives exactly that entry's display name,
organisation and ``repo_url``, as the GGUF reader reads them, and no other
text the card states gives the same entry (owner ruling R-03): the model's
own tooling wrote the entry from that text. Otherwise the two are two
base models, said once (:class:`PathFold`).

See also: :mod:`pitloom.core.base_model_display` (the identity of a
statement, and the display name ``gguf-py`` writes from a Hub id) and
:mod:`pitloom.core.base_model_fold` (the fold, which joins them).
"""

from __future__ import annotations

import heapq
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core.base_model_display import entry_key, id_to_title
from pitloom.core.base_model_key import names_hub_model

if TYPE_CHECKING:
    from pitloom.core.base_model_display import Statement

__all__ = ["PathFold", "WrittenEntry", "fold_paths", "is_local_path", "written_entry"]

#: A text that starts as a local path, POSIX or Windows: ``/``, ``\\``
#: (a root, or a ``\\\\server\\share``), ``./``, ``../``, ``~/``,
#: ``~user/`` (each also with ``\\``), a drive (``C:/``, ``C:\\``) or a
#: ``file:`` URL. ``gguf-py`` reads the first part of ``./m`` and ``../m``
#: as no owner.
_LOCAL_PATH_RE: Final = re.compile(
    r"\.{1,2}[/\\]|~[^/\\\s]*[/\\]|[/\\]|[A-Za-z]:[/\\]|file:", re.IGNORECASE
)
#: The schemes ``gguf-py`` reads a card's text as a URL by.
_URL_SCHEMES: Final = ("http://", "https://", "ssh://")
#: The Hub URL ``gguf-py`` reads a model id from (its ``re.match``).
_HUB_URL_RE: Final = re.compile(r"https?://huggingface.co/([^/]+/[^/]+)$")
#: The Hub page ``gguf-py`` writes for an id with an owner.
_HUB_PAGE: Final = "https://huggingface.co/"


class WrittenEntry(NamedTuple):
    """The GGUF base-model entry ``gguf-py`` writes from one card text, as
    the GGUF reader reads it (a blank value is none): its display *name*,
    *organization* and *repo_url*."""

    name: str | None
    organization: str | None
    repo_url: str | None


def _stated(value: str | None) -> str | None:
    """*value* as the GGUF reader reads it: stripped, a blank one none."""
    return None if value is None else value.strip() or None


def _components(model_id: str) -> tuple[str | None, str | None]:
    """The full name and the owner ``gguf-py``'s ``get_model_id_components``
    reads from *model_id*: a text with a space is a name alone; else the
    owner is what precedes the first ``/``, none when it starts with
    ``.``."""
    if " " in model_id:
        return model_id, None
    if "/" not in model_id:
        return model_id, None
    owner, full_name = model_id.split("/", 1)
    return full_name, None if owner.startswith(".") else owner


def written_entry(text: str) -> WrittenEntry:
    """The entry ``gguf-py`` (gguf 0.19.0) writes from the card's base
    model *text*: a URL is its ``repo_url``, with the name and the
    organisation of the id a Hub URL ends in; any other text's full name
    and owner through ``id_to_title``, its ``repo_url`` the Hub page of
    ``<owner>/<name>`` when it has an owner (``/data/m`` has the empty one:
    ``https://huggingface.co//data/m``)."""
    if text.startswith(_URL_SCHEMES):
        hub = _HUB_URL_RE.match(text) if "huggingface.co" in text else None
        if hub is None:
            return WrittenEntry(None, None, _stated(text))
        full_name, owner = _components(hub.group(1))
    else:
        full_name, owner = _components(text)
    name = None if full_name is None else _stated(id_to_title(full_name))
    organization = None if owner is None else _stated(id_to_title(owner))
    if text.startswith(_URL_SCHEMES):
        return WrittenEntry(name, organization, _stated(text))
    repo_url = None if owner is None else f"{_HUB_PAGE}{owner}/{full_name}"
    return WrittenEntry(name, organization, _stated(repo_url))


def is_local_path(text: str) -> bool:
    """Whether the base model *text* is a local path: it starts as one
    (:data:`_LOCAL_PATH_RE`: ``/data/m``, ``./m``, ``..\\m``, ``~user/m``,
    ``C:\\m``, ``\\\\server\\share\\m``, ``file:///m``) and names no Hub
    model."""
    return bool(_LOCAL_PATH_RE.match(text)) and not names_hub_model(text)


class PathFold(NamedTuple):
    """What a model's local paths are (:func:`fold_paths`): the keys each
    statement joined by its path's written entries gains (*keys*, by its
    index), and each path that stays a base model of its own beside a GGUF
    display name (*apart*, by its index): the index of another card text
    that gives the entry ``gguf-py`` writes from it, the least by text
    (``None``: no GGUF entry is that one, or several are, *several*: the
    count of those, by the path's index; owner ruling R-03, 2026-12-21)."""

    keys: dict[int, frozenset[str]]
    apart: dict[int, int | None]
    several: dict[int, int]


def fold_paths(
    statements: Sequence[Statement], raw: Sequence[str] | None = None
) -> PathFold:
    """Join each local path (:func:`is_local_path`) of *statements* (a card
    text: no detail) to the GGUF display names that are the entry
    ``gguf-py`` writes from it (:func:`written_entry`, of its text as
    stated, *raw*: ``gguf-py`` does not strip it; ``None``: as given),
    when no other card text gives that entry and only one entry (a
    statement and its repeats) is it: they share a key (:func:`entry_key`).
    A text and its repeats are one statement, whatever their surrounding
    white space: it joins each entry one of its spellings is, and is set
    apart, with why, only when none is, where the model states a GGUF
    entry (two releases ``gguf-py`` wrote from one path tell no one apart;
    an entry with a Hub ``repo_url`` and no display name is none a path
    gives, so the path is apart beside it too). Each statement is
    transformed once: linear in the statements."""
    held = _gather(statements, raw)
    found = PathFold({}, {}, {})
    if all(detail is None for _, detail in statements):
        return found
    # The two least texts of each entry (another text than one is either),
    # and how many entries are it (a statement and its repeats one).
    least = {w: heapq.nsmallest(2, texts) for w, texts in held.texts.items()}
    counts = {
        w: len({statements[i] for i in named}) for w, named in held.entries.items()
    }
    for text, spelt in held.paths.items():
        # Each spelling of the text as stated (" ./m" and "./m" give two
        # entries), in an order of their own: the text is one statement.
        order = sorted(spelt, key=_entry_order)
        reasons = [
            _reason(text, held.texts[w], least[w], counts.get(w, 0)) for w in order
        ]
        joined = [
            (entry_key(*w), held.entries[w])
            for w, (other, count) in zip(order, reasons, strict=True)
            if count == 1 and other is None
        ]
        for key, named in joined:
            for index in (*held.places[text], *named):
                found.keys[index] = found.keys.get(index, frozenset()) | {key}
        if not joined:
            other, count = reasons[0]
            for index in held.places[text]:
                _set_apart(found, index, other, count)
    return found


class _Held(NamedTuple):
    """What :func:`fold_paths` reads of the statements."""

    #: The indices of each GGUF entry (a display name).
    entries: dict[WrittenEntry, list[int]]
    #: The card texts that give each entry, each by its first index.
    texts: dict[WrittenEntry, dict[str, int]]
    #: The entries each local path's spellings give.
    paths: dict[str, dict[WrittenEntry, None]]
    #: The indices of each local path.
    places: dict[str, list[int]]


def _gather(statements: Sequence[Statement], raw: Sequence[str] | None) -> _Held:
    """The entries, card texts and local paths of *statements*, as
    :func:`fold_paths` reads them."""
    held = _Held({}, {}, {}, {})
    for index, (text, detail) in enumerate(statements):
        if detail is None:
            written = written_entry(text if raw is None else raw[index])
            held.texts.setdefault(written, {}).setdefault(text, index)
            if is_local_path(text):
                held.paths.setdefault(text, {})[written] = None
                held.places.setdefault(text, []).append(index)
        elif detail.display:
            entry = WrittenEntry(text, detail.organization, detail.repo_url)
            held.entries.setdefault(entry, []).append(index)
    return held


def _reason(
    text: str, held: dict[str, int], least: list[str], count: int
) -> tuple[int | None, int]:
    """Why the path *text* would not join an entry: the index of another
    card text of the entry's texts *held* (*least*: the two least), else
    ``None``; and *count*, the entries that are it."""
    return next((held[t] for t in least if t != text), None), count


def _entry_order(entry: WrittenEntry) -> tuple[str, ...]:
    """A total order of written entries (a value ``None`` first)."""
    return tuple("" if value is None else f" {value}" for value in entry)


def _set_apart(found: PathFold, index: int, other: int | None, count: int) -> None:
    """Set the path at *index* apart in *found*: *other* the index of a
    card text that gives its entry too, else ``None`` and *count* the
    entries that are it (none, or several)."""
    found.apart[index] = other
    if other is None and count > 1:
        found.several[index] = count
