# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Say, once for a fragment, which words of a closed list its provenance
holds that this version does not know (``fragment-unsupported/word``).

The words are noted when the fragment is opened
(:meth:`LaterWords.open_fragment`), of what the merge takes in: a record
left out, or a list of source outcomes dropped, is not. They are said once
the merged document is settled (:meth:`LaterWords.say`): each is kept as
written, or went with provenance that the merge superseded, as one of a
known word does (the reason for no conclusion, beside a conclusion).

See also: :mod:`pitloom.core.claim.later_words` (which word is one) and
:mod:`pitloom.assemble.spdx3._run_record_merge` (the checks of a
fragment).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_reason_class import comment_strings
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._fragments_rewrite import ENVELOPE_TYPES
from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core import claim as cm
from pitloom.core.claim.later_words import (
    LaterWord,
    claim_record_words,
    claim_string_words,
    conflict_words,
    is_later_word,
    outcome_words,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.messages.fragment_merges import say_words_superseded, say_words_unknown

__all__ = ["LaterWords"]

log = logging.getLogger(__name__)


def _records(value: object) -> Iterator[object]:
    """The claim records of *value*, a map of field to a record or a list
    of them."""
    for entry in value.values() if isinstance(value, dict) else ():
        yield from entry if isinstance(entry, list) else (entry,)


def _fields_words(statement: dict[str, Any]) -> Iterator[LaterWord]:
    """The words of a ``fields/2`` statement."""
    for record in _records(statement.get("field")):
        yield from claim_record_words(record)
    outcomes = statement.get(cm.SOURCE_OUTCOME_KEY)
    for text in outcomes if isinstance(outcomes, list) else ():
        if isinstance(text, str):
            yield from outcome_words(text)
    marks = statement.get(cm.STAND_IN_MAP)
    for technique in marks.values() if isinstance(marks, dict) else ():
        if isinstance(technique, str) and is_later_word(technique):
            yield LaterWord("", "stand_in", technique)


def _default_words(statement: dict[str, Any]) -> Iterator[LaterWord]:
    """The words of the defaults of a run record."""
    for record in _records(statement.get("default")):
        yield from claim_record_words(record)
        applies = record.get("applies_to") if isinstance(record, dict) else None
        for word in applies if isinstance(applies, list) else ():
            if isinstance(word, str) and is_later_word(word):
                yield LaterWord("", "applies_to", word)


def _statement_words(statement: dict[str, Any]) -> Iterator[LaterWord]:
    """The words of *statement*, an Annotation's."""
    schema = statement.get("schema")
    if schema == cm.FIELDS_SCHEMA_V2:
        yield from _fields_words(statement)
    elif schema == cm.CONFLICT_SCHEMA:
        yield from conflict_words(statement)
    elif schema == ENRICHMENT_SCHEMA_URL:
        for record in _records(statement.get("field")):
            yield from claim_record_words(record)
    elif schema == cm.RUN_SCHEMA:
        yield from _default_words(statement)


def _words(obj: spdx3.SHACLObject) -> Iterator[LaterWord]:
    comment = getattr(obj, "comment", None)
    for is_outcome, text in comment_strings(str(comment)) if comment else ():
        yield from outcome_words(text) if is_outcome else claim_string_words(text)
    if not isinstance(obj, spdx3.Annotation):
        return
    try:
        statement = json.loads(obj.statement or "")
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return
    if isinstance(statement, dict):
        yield from _statement_words(statement)


class _Holder(NamedTuple):
    """An object of the fragment *file*, *spdx_id* there, that holds
    *words*, each as ``<key>=<word>``."""

    file: str
    spdx_id: str
    obj: spdx3.SHACLObject
    words: frozenset[str]


def _shown_words(obj: spdx3.SHACLObject) -> frozenset[str]:
    return frozenset(f"{one.key}={one.word}" for one in _words(obj))


def _content_key(obj: spdx3.SHACLObject) -> str:
    """What stands for *obj*, not an element and so with no id: its type and
    comment, which the merged document holds, of this object or an equal
    one, or does not."""
    return f"{type(obj).__name__}\n{getattr(obj, 'comment', None)}"


def _written(objects: Iterable[spdx3.SHACLObject]) -> Iterator[spdx3.SHACLObject]:
    """The objects of the merged document *objects* that are written: a
    ``CreationInfo`` only as that of an element."""
    for obj in objects:
        if isinstance(obj, spdx3.Element):
            yield obj
            if isinstance(obj.creationInfo, spdx3.CreationInfo):
                yield obj.creationInfo
        elif not isinstance(obj, spdx3.CreationInfo):
            yield obj


def _words_by_element(
    objects: Iterable[spdx3.SHACLObject],
) -> dict[str, set[str]]:
    """The words *objects*, of the merged document, hold, by the id of the
    element they tell of (an Annotation's is its subject), else by
    :func:`_content_key`."""
    found: dict[str, set[str]] = {}
    for obj in _written(objects):
        words = _shown_words(obj)
        if words:
            if isinstance(obj, spdx3.Annotation):
                of = str(_endpoint_id(obj.subject))
            elif isinstance(obj, spdx3.Element):
                of = str(obj.spdxId)
            else:
                of = _content_key(obj)
            found.setdefault(of, set()).update(words)
    return found


def _parted(
    holders: Iterable[tuple[_Holder, set[str]]],
) -> dict[str, tuple[dict[str, str], dict[str, str]]]:
    """By file, the words of *holders*, each with those its element holds in
    the merged document: the ones it still has, and the ones it has not, each
    word with the first id that held it."""
    found: dict[str, tuple[dict[str, str], dict[str, str]]] = {}
    for one, held in holders:
        kept, gone = found.setdefault(one.file, ({}, {}))
        for word in one.words:
            into = kept if word in held else gone
            into[word] = min(one.spdx_id, into.get(word, one.spdx_id))
    return found


def _key(obj: spdx3.SHACLObject, about: Callable[[spdx3.SHACLObject], str]) -> str:
    """The key in :func:`_words_by_element` of *obj*, of a fragment."""
    return about(obj) if isinstance(obj, spdx3.Element) else _content_key(obj)


class LaterWords:
    """The words of a closed list that the fragments of a merge hold and
    this version does not know."""

    def __init__(self) -> None:
        self._holders: list[_Holder] = []

    def open_fragment(
        self, objects: Iterable[spdx3.SHACLObject], file: str, given: Mapping[int, str]
    ) -> None:
        """Note the words of *objects*, the fragment *file*'s, its envelopes,
        which are not merged, aside. An element the merge renamed is named by
        the id in *given* (by object id), the fragment's own."""
        for obj in objects:
            words = _shown_words(obj)
            if words and not isinstance(obj, ENVELOPE_TYPES):
                own = given.get(id(obj)) or getattr(obj, "spdxId", None)
                self._holders.append(_Holder(file, str(own or "-"), obj, words))

    def say(
        self,
        objects: Iterable[spdx3.SHACLObject],
        about: Callable[[spdx3.SHACLObject], str],
        project_dir: Path,
    ) -> None:
        """One ``INFO:`` for each fragment with such words that *objects*, the
        merged document, hold of the same element, and one for each with
        words they do not: each word once, sorted, and the first element (by
        id) that held one. *about*: the id in the merged document of what an
        element of a fragment tells of; *project_dir*: where the files of the
        fragments, as named, are relative to."""
        if not self._holders:
            return
        held = _words_by_element(objects)
        parted = _parted(
            (one, held.get(_key(one.obj, about), set())) for one in self._holders
        )
        for file, (kept, gone) in parted.items():
            path = project_dir / file
            if kept:
                say_words_unknown(
                    log, path, file, min(kept.values()), tuple(sorted(kept))
                )
            if gone:
                say_words_superseded(
                    log, path, file, min(gone.values()), tuple(sorted(gone))
                )
