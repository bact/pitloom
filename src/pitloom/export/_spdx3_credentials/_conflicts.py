# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in a value a conflict record holds is written masked (owner
ruling, 2026-12-24), wherever the SBOM states that value, an id apart:
:func:`mask_conflict_records`, over every ``conflict`` Annotation of the graph
as written, whoever built it (a metadata, licence, base-model or dependency
conflict, a merged fragment's), then :meth:`Records.copied` for each other
string. The copy a record alone has to mask (:class:`Limits`) is masked in
that record, and what else states the value stays as it is.

It runs on the graph, after every comparison: two values that differ only in
the credential are still two values, and two candidates.

See also: :mod:`pitloom.export._spdx3_credentials._mask` (the walk of the
other strings) and :mod:`pitloom.export._spdx3_credentials._check` (the lines
said).
"""

from __future__ import annotations

import json
from bisect import bisect_left
from collections.abc import Collection, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any, Final, NamedTuple

from pitloom.core.canonical_json import canonical_json, json_int
from pitloom.core.internal_error import reraise_internal
from pitloom.core.unkept_params import undo_escapes
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import (
    find_url_credentials,
    holds_url_credentials,
    masked_given_path,
    sanitize_url,
)
from pitloom.export._spdx3_credentials._fields import (
    FREE_TEXT_RECORD_FIELDS,
    JSON_CONTENT_TYPE,
    PITLOOM_SCHEMA_PREFIX,
    STATEMENT_ID_KEYS,
)
from pitloom.export._spdx3_credentials._find import (
    GraphFinding,
    find_graph_credentials,
)
from pitloom.export._spdx3_credentials._pieces import Pieces, is_one_url

__all__ = [
    "NO_LIMITS",
    "Limits",
    "Records",
    "mask_conflict_records",
    "masked_record_value",
]

#: The keys of a conflict statement that hold no value: its ids and its form.
_KEPT_KEYS = STATEMENT_ID_KEYS | {"kind", "schema"}


class Limits(NamedTuple):
    """Which conflict records mask no other copy of what they hold."""

    #: The ids of the records masked in their own copy alone.
    own: Collection[str] = ()
    #: The texts masked wherever the SBOM states them, in those records too,
    #: whether or not a record holds them.
    texts: Collection[str] = ()


#: Every record masks each copy.
NO_LIMITS: Final = Limits()


def _secret_masked(text: str, pieces: Pieces) -> str:
    """*text*, a string of a conflict record (a value or prose), with each
    credential in it masked; as it is when it holds none, or only what may
    be one (a weak finding: an ``ssh`` user name, a ``session``
    parameter). *pieces*, which has learnt *text*, masks each credential
    where it stands; the masker of a line then hides what else it reads
    (an HTTP header, a PURL qualifier)."""
    plain = unescape_display_controls_any(text)
    found = find_url_credentials(plain, account=True, embedded=True)
    masked = pieces.replaced(text)
    if found and all(finding.weak for finding in found):
        return masked
    # One URL is read whole, so white space in a value ends nothing.
    whole = is_one_url(plain)
    shown = masked_given_path(masked, line=not whole)
    if shown == text and whole and holds_url_credentials(plain, account=True):
        return sanitize_url(masked, weak=False)
    return shown


def masked_record_value(text: str) -> str:
    """*text*, one value, as a conflict record of it alone is written: a
    merge knows by it a value an earlier SBOM states masked."""
    pieces = Pieces()
    pieces.learn(text)
    return _secret_masked(text, pieces)


@dataclass
class Records:
    """What the conflict records of one graph held a credential in."""

    #: Each string of a record masked, to its mask.
    masks: dict[str, str] = field(default_factory=dict)
    #: The same of a string masked in the record alone.
    own: dict[str, str] = field(default_factory=dict)
    #: Those of :attr:`masks` that no record holds and nothing stated yet.
    unmet: set[str] = field(default_factory=set)
    #: Each credential of :attr:`masks`.
    pieces: Pieces = field(default_factory=Pieces)
    #: Each line of them masked, to its mask, both without surrounding space.
    lines: dict[str, str] = field(default_factory=dict)
    #: Each string this wrote.
    produced: set[str] = field(default_factory=set)
    #: The credentials of the graph before any was masked.
    before: list[GraphFinding] = field(default_factory=list)
    _starts: list[str] | None = None
    #: Whether a statement left as written cannot be read, so it may hold
    #: any of them.
    unsure: bool = False
    #: What :meth:`note` found held: keys of pieces.
    _held: set[str] = field(default_factory=set)

    def add(self, raw: str, masked: str) -> None:
        """Hold that *raw*, a string of a record, is written *masked*."""
        self.masks[raw] = masked
        for line, mask in zip(raw.split("\n"), masked.split("\n"), strict=False):
            if line != mask:
                self.lines[line.strip()] = mask.strip()

    def copied(self, text: str) -> str:
        """*text*, not a string of a conflict record, with each credential of
        one in it masked."""
        if not self.masks:
            return text
        masked = self.masks.get(text)
        if masked is not None:
            self.unmet.discard(masked)
        else:
            masked = self.pieces.replaced(text)
            masked = "\n".join(
                self.lines.get(line, line) for line in masked.split("\n")
            )
            if masked != text:
                self.unmet.clear()
        if masked != text:
            self.produced.add(masked)
        return masked

    def note(self, texts: Iterable[str]) -> None:
        """Hold what each of *texts*, strings left as written, keeps of the
        records, its escapes undone too: a few passes over each, however
        many records there are."""
        forms = (
            one for text in texts for one in dict.fromkeys((text, undo_escapes(text)))
        )
        for text in forms if self.masks else ():
            self._held.update(self.pieces.found(text))

    def staying(self) -> set[str]:
        """The masks of the records of which a noted string keeps a
        credential; all of them when :attr:`unsure`."""
        if self.unsure:
            return set(self.masks.values())
        found: set[str] = set()
        for raw, masked in self.masks.items() if self._held else ():
            one = Pieces()
            one.learn(raw)
            if not self._held.isdisjoint(one.keys()):
                found.add(masked)
        return found

    def own_written(self, texts: Iterable[str]) -> set[str]:
        """The masks of :attr:`own` whose credential one of *texts*, the
        strings of the graph as written, still states."""
        pieces = {raw: Pieces() for raw in self.own}
        every = Pieces()
        for raw, one in pieces.items():
            one.learn(raw)
            every.learn(raw)
        held: set[str] = set()
        for text in texts if pieces else ():
            held |= every.found(text)
        return {
            self.own[raw]
            for raw, one in pieces.items()
            if not held.isdisjoint(one.keys())
        }

    def cut(self, name: str) -> str:
        """*name*, the first words of a text cut with ``...``, masked when it
        is the start of a line of a conflict record that was masked."""
        start = name.removesuffix("...")
        if start == name or not start:
            return name
        if self._starts is None:
            self._starts = sorted(self.lines)
        at = bisect_left(self._starts, start)
        if at == len(self._starts) or not self._starts[at].startswith(start):
            return name
        # The mask's start: the cut may fall before what shows that a
        # credential is one.
        masked = self.lines[self._starts[at]][: len(start)] + "..."
        self.produced.add(masked)
        return masked


def _strings(node: Any, key: str) -> Iterator[str]:
    """Each string and key of *node*, at *key* of a conflict statement, that
    may hold a value."""
    if isinstance(node, dict):
        for name, item in node.items():
            yield name
            yield from _strings(item, name)
    elif isinstance(node, list):
        for item in node:
            yield from _strings(item, key)
    elif isinstance(node, str) and key not in _KEPT_KEYS:
        yield node


def _masked_node(node: Any, key: str, records: Records, free: bool) -> Any:
    """*node*, at *key* of a conflict statement, each string and key as
    *records* masks it; *free*: the record's values are free text."""
    if isinstance(node, dict):
        found: dict[str, Any] = {}
        for name, item in node.items():
            shown: str = records.masks.get(name, str(name))
            while shown in found:  # two keys alike once masked: both kept
                shown += " "
            found[shown] = _masked_node(item, name, records, free)
        return found
    if isinstance(node, list):
        return [_masked_node(item, key, records, free) for item in node]
    if not isinstance(node, str) or key in _KEPT_KEYS:
        return node
    node = records.masks.get(node, node)
    if free and key in ("note", "value"):
        return records.pieces.freed(node)
    return node


def _conflict_statement(element: dict[str, Any]) -> tuple[Any, list[Any]] | None:
    """The data of *element*'s statement when it is a conflict record of a
    schema Pitloom writes, in any JSON form, and each value a repeated key
    dropped from it; else ``None``."""
    text = element.get("statement")
    if element.get("contentType") != JSON_CONTENT_TYPE or not isinstance(text, str):
        return None
    dropped: list[Any] = []

    def pairs(found: list[tuple[str, Any]]) -> dict[str, Any]:
        node: dict[str, Any] = {}
        for name, item in found:
            if name in node:
                dropped.append({name: node[name]})
            node[name] = item
        return node

    try:
        data = json.loads(text, parse_int=json_int, object_pairs_hook=pairs)
    except ValueError as exc:
        reraise_internal(exc)
        return None
    if not isinstance(data, dict) or data.get("kind") != "conflict":
        return None
    schema = data.get("schema")
    if isinstance(schema, str) and schema.startswith(PITLOOM_SCHEMA_PREFIX):
        return data, dropped
    return None


def _record(element: dict[str, Any]) -> tuple[Any, list[str]] | None:
    """The data of *element*'s conflict record and each string of it that
    may hold a value; else ``None``, as for one too deeply nested."""
    try:
        statement = _conflict_statement(element)
        if statement is None:
            return None
        data, dropped = statement
        return data, list(_strings([data, *dropped], ""))
    except RecursionError as exc:
        reraise_internal(exc)
    return None


def _records_of(
    graph: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], Any, list[str]]]:
    """Each element of *graph* that is a conflict record, with
    :func:`_record` of it."""
    read = ((element, _record(element)) for element in graph)
    return [(element, *record) for element, record in read if record is not None]


def _mask_own(graph: list[dict[str, Any]], limits: Limits, records: Records) -> None:
    """Mask, in place, each string of a record of ``limits.own`` in that
    record alone, unless another record or a text of *limits* holds its
    credential: that one is masked everywhere."""
    found = _records_of(graph) if limits.own else []
    own = [one for one in found if one[0].get("spdxId") in limits.own]
    shared = Pieces()
    whole = set(limits.texts)
    others = (one for one in found if one[0].get("spdxId") not in limits.own)
    whole.update(text for one in others for text in one[2])
    for text in whole:
        shared.learn(text)
    for element, data, strings in own:
        alone = Records()
        for value in dict.fromkeys(strings):
            one = Pieces()
            one.learn(value)
            if value in whole or not shared.keys().isdisjoint(one.keys()):
                continue
            masked = _secret_masked(value, one)
            if masked != value:
                alone.add(value, masked)
        if alone.masks:
            masked_data = _masked_node(data, "", alone, True)
            element["statement"] = canonical_json(masked_data)
            records.own.update(alone.masks)
            records.produced.update(alone.masks.values())


def mask_conflict_records(
    graph: list[dict[str, Any]], limits: Limits = NO_LIMITS
) -> Records:
    """Mask, in place, each credential in a conflict record of *graph*, by its
    *limits*; what was masked. A record not in the canonical form is written
    in it."""
    records = Records()
    _mask_own(graph, limits, records)
    found = _records_of(graph)
    held = {value: None for _, _, strings in found for value in strings}
    values = {**dict.fromkeys(limits.texts), **held}
    for value in values:
        records.pieces.learn(value)
    for value in values:
        masked = _secret_masked(value, records.pieces)
        if masked != value:
            records.add(value, masked)
    records.unmet = {*records.masks.values()} - {*map(records.masks.get, held)}
    changed: list[tuple[dict[str, Any], str]] = []
    for element, data, strings in found:
        field_name = data.get("field")
        free = isinstance(field_name, str) and field_name in FREE_TEXT_RECORD_FIELDS
        try:
            masked_data = _masked_node(data, "", records, free)
            # A record with no credential stays byte for byte, in any form.
            if masked_data == data and not any(v in records.masks for v in strings):
                continue
            statement_text = canonical_json(masked_data)
        except (RecursionError, ValueError) as exc:
            reraise_internal(exc)
            continue
        changed.append((element, statement_text))
    if records.masks:
        records.before = find_graph_credentials(graph)
        records.produced.update(records.masks.values())
    for element, statement_text in changed:
        element["statement"] = statement_text
    return records
