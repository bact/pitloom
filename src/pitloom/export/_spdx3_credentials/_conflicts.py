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
import re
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
    is_url_record_field,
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


#: White space that ends a URL in text, as written or display-escaped.
_SPACE_RE: Final = re.compile(r"\s|\\u(?:000[bc]|001[c-f]|0085|2028|2029)")
_ESCAPED_SPACE_RE: Final = re.compile(r"(\\u(?:000[bc]|001[c-f]|0085|2028|2029))")


def _is_prose(text: str, *, url: bool) -> bool:
    """Whether a URL *text* starts with ends at the white space in it: when
    there is some and *text* is not the value of a URL field (*url*)."""
    return not url and _SPACE_RE.search(text.strip()) is not None


def _shown(text: str, *, whole: bool, free: bool) -> str:
    """*text* as the masker of a path (*whole*) or a line masks it, an
    escaped white space being one there too; *free*: also a parameter of a
    line that stands in no URL."""
    if whole:
        return masked_given_path(text)
    parts = _ESCAPED_SPACE_RE.split(text)
    return "".join(
        masked_given_path(part, line=True, free_params=free) for part in parts
    )


def _secret_masked(text: str, pieces: Pieces, *, prose: bool) -> str:
    """*text*, a string of a conflict record (a value or prose), with each
    credential in it masked; as it is when it holds none, or only what may
    be one (a weak finding: an ``ssh`` user name, a ``session``
    parameter). *prose*: a URL that *text* starts with ends at white space.
    *pieces*, which has learnt *text*, masks each credential
    where it stands; the masker of a line then hides what else it reads
    (an HTTP header, a PURL qualifier)."""
    plain = unescape_display_controls_any(text)
    found = find_url_credentials(plain, account=True, embedded=True)
    masked = pieces.replaced(text, prose=prose)
    if found and all(finding.weak for finding in found):
        return masked
    # One URL is read whole, so white space in a value ends nothing.
    whole = not prose and is_one_url(plain)
    shown = _shown(masked, whole=whole, free=prose and is_one_url(plain))
    if shown == text and whole and holds_url_credentials(plain, account=True):
        return sanitize_url(masked, weak=False)
    return shown


def masked_record_value(text: str, field_name: str) -> str:
    """*text*, one value of the field *field_name*, as a conflict record of
    it alone is written: a merge knows by it a value an earlier SBOM states
    masked."""
    pieces = Pieces()
    prose = _is_prose(text, url=is_url_record_field(field_name))
    pieces.learn(text, prose=prose)
    return _secret_masked(text, pieces, prose=prose)


@dataclass
class Records:
    """What the conflict records of one graph held a credential in."""

    #: Each string of a record masked, to its mask, read as text.
    masks: dict[str, str] = field(default_factory=dict)
    #: The same of a string masked in the record alone.
    own: dict[str, str] = field(default_factory=dict)
    #: Those of :attr:`masks` that no record holds and nothing stated yet.
    unmet: set[str] = field(default_factory=set)
    #: The same as :attr:`masks`, read as the value of a URL field: it differs
    #: where the string holds white space.
    whole: dict[str, str] = field(default_factory=dict)
    #: What a value that copies such a string is masked to, by whether it is
    #: the value of a URL field.
    copies: dict[tuple[str, bool], str] = field(default_factory=dict)
    #: Each credential of :attr:`masks` and :attr:`whole`.
    pieces: Pieces = field(default_factory=Pieces)
    #: Each line of them masked, to its mask, both without surrounding space.
    lines: dict[str, str] = field(default_factory=dict)
    #: The credentials of the graph before any was masked.
    before: list[GraphFinding] = field(default_factory=list)
    _starts: list[str] | None = None
    #: Whether a statement left as written cannot be read, so it may hold
    #: any of them.
    unsure: bool = False
    #: What :meth:`note` found held: keys of pieces.
    _held: set[str] = field(default_factory=set)

    def add(self, raw: str, masked: str, *, url: bool = False) -> None:
        """Hold that *raw*, a string of a record of a URL field (*url*) or
        another, is written *masked*."""
        self.copies[raw, url] = masked
        if url:
            self.whole[raw] = masked
            if _SPACE_RE.search(raw.strip()):
                return  # each of its credentials is a piece
        self.masks[raw] = masked
        for line, mask in zip(raw.split("\n"), masked.split("\n"), strict=False):
            if line != mask:
                self.lines[line.strip()] = mask.strip()

    def __bool__(self) -> bool:
        """Whether a record held a credential."""
        return bool(self.masks or self.whole)

    def mask_of(self, text: str, *, url: bool) -> str | None:
        """What *text*, a value of a URL field (*url*) or another, is masked
        to as the string of a record it is; ``None`` when it is none."""
        return self.copies.get((text, url))

    def copied(self, text: str, *, url: bool = False) -> str:
        """*text*, not a string of a conflict record, with each credential of
        one in it masked; *url*: it is the value of a URL field."""
        if not self:
            return text
        masked = self.mask_of(text, url=url)
        if masked is not None:
            self.unmet.discard(self.masks.get(text, masked))
        else:
            masked = self.pieces.replaced(text, prose=_is_prose(text, url=url))
            masked = "\n".join(
                self.lines.get(line, line) for line in masked.split("\n")
            )
            if masked != text:
                self.unmet.clear()
        return masked

    def note(self, texts: Iterable[str]) -> None:
        """Hold what each of *texts*, strings left as written, keeps of the
        records, its escapes undone too: a few passes over each, however
        many records there are."""
        forms = (
            one for text in texts for one in dict.fromkeys((text, undo_escapes(text)))
        )
        for text in forms if self else ():
            self._held.update(self.pieces.found(text))

    def staying(self) -> set[str]:
        """The masks of the records of which a noted string keeps a
        credential; all of them when :attr:`unsure`."""
        read = [(*pair, False) for pair in self.masks.items()]
        read += [(*pair, True) for pair in self.whole.items()]
        if self.unsure:
            return {masked for _, masked, _ in read}
        found: set[str] = set()
        for raw, masked, url in read if self._held else ():
            one = Pieces()
            one.learn(raw, prose=_is_prose(raw, url=url))
            if not self._held.isdisjoint(one.keys()):
                found.add(masked)
        return found

    def own_written(self, texts: Iterable[str]) -> set[str]:
        """The masks of :attr:`own` whose credential one of *texts*, the
        strings of the graph as written, still states."""
        pieces = {raw: Pieces() for raw in self.own}
        every = Pieces()
        for raw, one in pieces.items():
            prose = _is_prose(raw, url=False)
            one.learn(raw, prose=prose)
            every.learn(raw, prose=prose)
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
        return self.lines[self._starts[at]][: len(start)] + "..."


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


def _masked_node(node: Any, key: str, records: Records, free: bool, url: bool) -> Any:
    """*node*, at *key* of a conflict statement, each string and key as
    *records* masks it; *free*: the record's values are free text;
    *url*: they are URLs."""
    if isinstance(node, dict):
        found: dict[str, Any] = {}
        for name, item in node.items():
            shown: str = records.mask_of(name, url=url) or str(name)
            while shown in found:  # two keys alike once masked: both kept
                shown += " "
            found[shown] = _masked_node(item, name, records, free, url)
        return found
    if isinstance(node, list):
        return [_masked_node(item, key, records, free, url) for item in node]
    if not isinstance(node, str) or key in _KEPT_KEYS:
        return node
    node = records.mask_of(node, url=url) or node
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
    except (ValueError, RecursionError) as exc:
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


class _Found(NamedTuple):
    """One conflict record of a graph (:func:`_record`)."""

    element: dict[str, Any]
    data: Any
    strings: list[str]
    #: Whether it is of a URL field.
    url: bool


def _found_in(graph: list[dict[str, Any]]) -> list[_Found]:
    """Each conflict record of *graph*."""
    found: list[_Found] = []
    for element in graph:
        record = _record(element)
        if record is not None:
            data, strings = record
            named = data.get("field")
            url = isinstance(named, str) and is_url_record_field(named)
            found.append(_Found(element, data, strings, url))
    return found


def _alone(found: _Found, texts: Collection[str], shared: Pieces) -> Records:
    """What the record *found* alone masks: each of its strings with a
    credential, but for one of *texts* or of a credential that is *shared*."""
    alone = Records()
    for value in dict.fromkeys(found.strings):
        one, prose = Pieces(), _is_prose(value, url=found.url)
        one.learn(value, prose=prose)
        if value in texts or not shared.keys().isdisjoint(one.keys()):
            continue
        masked = _secret_masked(value, one, prose=prose)
        if masked != value:
            alone.add(value, masked, url=found.url)
    return alone


def _mask_own(found: list[_Found], limits: Limits, records: Records) -> None:
    """Mask, in place, each string of a record of ``limits.own`` in that
    record alone, unless another record or a text of *limits* holds its
    credential: that one is masked everywhere."""
    own = [one for one in found if one.element.get("spdxId") in limits.own]
    shared = Pieces()
    whole = dict.fromkeys((text, False) for text in limits.texts)
    others = (one for one in found if one.element.get("spdxId") not in limits.own)
    whole.update({(text, one.url): None for one in others for text in one.strings})
    for text, url in whole if own else ():
        shared.learn(text, prose=_is_prose(text, url=url))
    for one in own:
        alone = _alone(one, {text for text, _ in whole}, shared)
        if alone:
            masked_data = _masked_node(one.data, "", alone, True, one.url)
            one.element["statement"] = canonical_json(masked_data)
            records.own.update({**alone.masks, **alone.whole})


def _records_of(values: dict[tuple[str, bool], None]) -> Records:
    """What *values*, each string of a record and whether it is of a URL
    field, hold: read by its own field, and by one of the other kind for the
    value that copies it there."""
    records = Records()

    def masked_as(value: str, url: bool) -> str:
        prose = _is_prose(value, url=url)
        return _secret_masked(value, records.pieces, prose=prose)

    for value, url in values:
        records.pieces.learn(value, prose=_is_prose(value, url=url))
    for value, url in values:
        masked = masked_as(value, url)
        if masked != value:
            records.add(value, masked, url=url)
            if (value, not url) not in values:
                records.copies[value, not url] = masked_as(value, not url)
    return records


def _masked_statements(
    found: list[_Found], records: Records
) -> list[tuple[dict[str, Any], str]]:
    """The element of each record *found* that *records* masks a string of,
    or that is not in the canonical form, with its statement so written."""
    changed: list[tuple[dict[str, Any], str]] = []
    for element, data, strings, url in found:
        field_name = data.get("field")
        free = isinstance(field_name, str) and field_name in FREE_TEXT_RECORD_FIELDS
        try:
            masked_data = _masked_node(data, "", records, free, url)
            # A record with no credential stays byte for byte, in any form.
            if masked_data == data and not any(
                records.mask_of(value, url=url) for value in strings
            ):
                continue
            statement_text = canonical_json(masked_data)
        except (RecursionError, ValueError) as exc:
            reraise_internal(exc)
            continue
        changed.append((element, statement_text))
    return changed


def mask_conflict_records(
    graph: list[dict[str, Any]], limits: Limits = NO_LIMITS
) -> Records:
    """Mask, in place, each credential in a conflict record of *graph*, by its
    *limits*; what was masked. A record not in the canonical form is written
    in it."""
    alone = Records()
    if limits.own:
        _mask_own(_found_in(graph), limits, alone)
    found = _found_in(graph)
    held = {(value, one.url): None for one in found for value in one.strings}
    records = _records_of({**dict.fromkeys((t, False) for t in limits.texts), **held})
    records.own = alone.own
    records.unmet = {*records.masks.values()} - {*map(records.copies.get, held)}
    changed = _masked_statements(found, records)
    if records:
        records.before = find_graph_credentials(graph)
    for element, statement_text in changed:
        element["statement"] = statement_text
    return records
