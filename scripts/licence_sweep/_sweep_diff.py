# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Compare the records of two swept trees: every record that moved,
grouped by the kind of move.

A record is matched by its kind and id. One record can move in several
ways and is then listed under each. The ``meta`` record (which
``pitloom`` ran) is never a move. Two runs of one tree on one corpus
give no move at all.

See also: ``_sweep_run.py`` (the records), ``__main__.py`` (writes the
diff).
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from typing import Any

from _sweep_corpus import SweepError

Record = dict[str, Any]
#: (kind of move, what it was, what it is)
Move = tuple[str, Any, Any]

#: Every kind of move, in the order the diff lists them.
KINDS: tuple[str, ...] = (
    "record gained",
    "record lost",
    "declared changed",
    "concluded gained",
    "concluded lost",
    "concluded changed",
    "conflict gained",
    "conflict lost",
    "provenance key changed",
    "provenance value changed",
    "source outcome gained",
    "source outcome lost",
    "root changed",
    "stderr line changed",
    "stderr order changed",
    "sbom bytes changed",
    "outcome changed",
    "reading changed",
    "detection changed",
    "corpus file changed",
    "typed conclusion changed",
    "typed statement changed",
)
_DETECTION = (
    "rows",
    "row_count",
    "best_similarity",
    "held",
    "tag",
    "warnings",
    "chars",
    "strip",
)


def _concluded(before: list[str], after: list[str]) -> Iterator[Move]:
    if before == after:
        return
    if not before:
        yield "concluded gained", before, after
    elif not after:
        yield "concluded lost", before, after
    else:
        yield "concluded changed", before, after


def _multiset(kind: str, before: list[str], after: list[str]) -> Iterator[Move]:
    lost = sorted((Counter(before) - Counter(after)).elements())
    gained = sorted((Counter(after) - Counter(before)).elements())
    if lost:
        yield f"{kind} lost", lost, []
    if gained:
        yield f"{kind} gained", [], gained


def _place(entry: Record) -> str:
    return f"[{entry['place']}]" if entry.get("place") else ""


def _key_triples(provenance: list[Record]) -> list[list[str]]:
    """Which key stands where: (role, where and field, key), sorted,
    each once; the second claim of one field is ``field[1]``, so a claim
    more or less is a move."""
    triples = {
        (p["role"], f"{p['on']}.{p['field']}{_place(p)}", key)
        for p in provenance
        for key in p["keys"]
    }
    return [list(t) for t in sorted(triples)]


def _provenance(before: Record, after: Record) -> Iterator[Move]:
    """A key that appears on, or leaves, a role's licences is a key
    change. With the same keys and the same licences, another value (a
    ``rule``, a ``method``) is a value change; a value that differs only
    because the licence did is the licence's move, not a second one."""
    old, new = before["provenance"], after["provenance"]
    if old == new:
        return
    if _key_triples(old) != _key_triples(new):
        yield "provenance key changed", _key_triples(old), _key_triples(new)
        return
    same_licences = all(
        before[role] == after[role] for role in ("declared", "concluded")
    )
    if same_licences:
        yield "provenance value changed", old, new


def _element(before: Record, after: Record) -> Iterator[Move]:
    """Another order of the same source outcomes is no move here: only
    ``sbom bytes changed`` tells it."""
    if before["declared"] != after["declared"]:
        yield "declared changed", before["declared"], after["declared"]
    yield from _concluded(before["concluded"], after["concluded"])
    yield from _multiset("conflict", before["conflicts"], after["conflicts"])
    yield from _provenance(before, after)
    yield from _multiset(
        "source outcome", before.get("outcomes", []), after.get("outcomes", [])
    )
    if before["root"] != after["root"]:
        yield "root changed", before["root"], after["root"]


def _target(before: Record, after: Record) -> Iterator[Move]:
    was, now = Counter[str](before["stderr"]), Counter[str](after["stderr"])
    lost, gained = sorted((was - now).elements()), sorted((now - was).elements())
    if lost or gained:
        yield "stderr line changed", lost, gained
    elif before["stderr"] != after["stderr"]:
        yield "stderr order changed", before["stderr"], after["stderr"]
    # Any move of the document, a licence fact or not.
    was_bytes, now_bytes = before.get("sbom_sha256"), after.get("sbom_sha256")
    if was_bytes != now_bytes:
        yield "sbom bytes changed", was_bytes, now_bytes
    old = {k: before.get(k) for k in ("error", "network_attempts", "licence_files")}
    new = {k: after.get(k) for k in ("error", "network_attempts", "licence_files")}
    if old != new:
        yield "outcome changed", old, new


def _file(before: Record, after: Record) -> Iterator[Move]:
    if before["sha256"] != after["sha256"]:
        yield "corpus file changed", before["sha256"], after["sha256"]
    # The reading with the distribution's own stated licence, where
    # one was made, moves as one more reading.
    old = {**before["readings"], "(own)": before.get("own")}
    new = {**after["readings"], "(own)": after.get("own")}
    moved = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
    if moved:
        yield (
            "reading changed",
            {k: old.get(k) for k in moved},
            {k: new.get(k) for k in moved},
        )
    was = {k: before.get(k) for k in _DETECTION}
    now = {k: after.get(k) for k in _DETECTION}
    if was != now:
        changed = sorted(k for k in _DETECTION if was[k] != now[k])
        yield (
            "detection changed",
            {k: was[k] for k in changed},
            {k: now[k] for k in changed},
        )


def _typed(before: Record, after: Record) -> Iterator[Move]:
    """What the typed modules conclude for an element, and what they
    read each of its statements as."""
    if before["conclusion"] != after["conclusion"]:
        yield "typed conclusion changed", before["conclusion"], after["conclusion"]
    was = {k: before[k] for k in ("statements", "no_text")}
    now = {k: after[k] for k in ("statements", "no_text")}
    if was != now:
        yield "typed statement changed", was, now


def _typed_skipped(before: Record, after: Record) -> Iterator[Move]:
    if before["reason"] != after["reason"]:
        yield "typed statement changed", before["reason"], after["reason"]


_COMPARE: dict[str, Callable[[Record, Record], Iterator[Move]]] = {
    "element": _element,
    "target": _target,
    "file": _file,
    "typed": _typed,
    "typed-skipped": _typed_skipped,
}


def _keyed(records: Iterable[Record]) -> dict[tuple[str, str], Record]:
    keyed: dict[tuple[str, str], Record] = {}
    for record in records:
        if record["record"] == "meta":
            continue
        key = (str(record["record"]), str(record["id"]))
        if key in keyed:
            raise SweepError(f"two records share the id {key}")
        keyed[key] = record
    return keyed


def diff_records(
    base: Iterable[Record], head: Iterable[Record]
) -> dict[str, list[Record]]:
    """The moves from *base* to *head*, by kind: each a dict of the
    record's kind and ``id``, ``before`` and ``after``. Kinds with no
    move are absent, so an unchanged tree gives ``{}``. Sorted by id
    within a kind; the kinds in :data:`KINDS` order."""
    old, new = _keyed(base), _keyed(head)
    moves: dict[str, list[Record]] = {}

    def add(kind: str, key: tuple[str, str], before: Any, after: Any) -> None:
        moves.setdefault(kind, []).append(
            {"record": key[0], "id": key[1], "before": before, "after": after}
        )

    for key in sorted(set(old) | set(new)):
        if key not in old:
            add("record gained", key, None, new[key])
        elif key not in new:
            add("record lost", key, old[key], None)
        else:
            for kind, before, after in _COMPARE[key[0]](old[key], new[key]):
                add(kind, key, before, after)
    return {kind: moves[kind] for kind in KINDS if kind in moves}


def lost_licences(base: Iterable[Record], head: Iterable[Record]) -> list[str]:
    """The id of each element that has a licence in *base*, declared or
    concluded, and none in *head*, its record gone or not. ``NOASSERTION``
    counts as a licence: it is what a source said."""
    was, now = (
        {str(r["id"]) for r in records if r["record"] == "element" and _has_one(r)}
        for records in (base, head)
    )
    return sorted(was - now)


def _has_one(record: Record) -> bool:
    return bool(record["declared"] or record["concluded"])


def render_diff(moves: dict[str, list[Record]], base: Record, head: Record) -> str:
    """The diff as text: the two trees, the counts of every kind (zero
    included), then each move under its kind."""
    lines = [
        "# Licence sweep: base -> head",
        "",
        f"base: {json.dumps(base, sort_keys=True)}",
        f"head: {json.dumps(head, sort_keys=True)}",
        "",
        "## Counts",
        "",
    ]
    lines.extend(f"{len(moves.get(kind, [])):6d}  {kind}" for kind in KINDS)
    lines.append(f"{sum(len(v) for v in moves.values()):6d}  moves in all")
    for kind, found in moves.items():
        lines.extend(["", f"## {kind} ({len(found)})", ""])
        for move in found:
            lines.append(f"- {move['record']} {move['id']}")
            lines.append(f"    before: {json.dumps(move['before'], sort_keys=True)}")
            lines.append(f"    after:  {json.dumps(move['after'], sort_keys=True)}")
    return "\n".join(lines) + "\n"
