# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The search for a root's licence, run with its stated licence, and
rules that join a root's files: tried on one tree's records.

The other trials read each file alone with nothing stated. Pitloom
passes the stated licence to each reading: a notice of the stated
licence then gives it, and a stated variant settles a twin. So each
file of an installed distribution is read once more, with what its
Core Metadata states (:func:`stated_of`, the ``own`` reading of a file
record), and two trials use that reading. "States" is as Pitloom
declares it from the metadata: a ``License-Expression``, a ``License``
value or a classifier, normalised (``Apache 2.0`` is ``Apache-2.0``);
an id Pitloom read from the distribution's own file is not stated
(``_sweep_counters.from_metadata``). The trials:

- the search over the files the dependency route reads, in its order,
  beside what is stated (:func:`stated_search_trial`): what a root
  would end with were it read as a project is (D11);
- where those files give more than one id, what each rule that joins
  them gives beside the stated expression (:func:`join_trial`).

Neither is a reading by Pitloom's own routes: the dependency route
runs the search only where the metadata states no id, and passes the
licence its classifiers name. A dependency with no licence file in
the records (none installed, or left out by ``--files``) counts as one
whose route reads no file, and with no element of the environment
target (``--only``) both trials are empty.

See also: ``_sweep_search.py`` (the order of a root's files, the
search), ``_sweep_wheels.py`` (D11, each file read alone).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from _sweep_corpus import at_dist_top
from _sweep_counters import from_metadata, pep503, terms, unclaimed
from _sweep_search import PASSED_OVER, file_name, file_reading, outcome, roots, today

Record = dict[str, Any]
Key = tuple[str, str]

#: What the search ends with beside what the metadata states.
SEARCH_OUTCOMES = (
    "states an id, the search ends with another: a conflict",
    "states an id, the search ends with one term of it",
    "states an id, the search ends with it",
    "states an id, the search ends at a file of several texts",
    "states an id, no file read gives an id",
    "states an id, the route reads no file",
    "states no id, the search ends with an id: gains a licence",
    "states no id, the search ends with none",
    "states no id, the route reads no file",
)

#: Which ids of a root's files a rule joins: the one today's search
#: ends with; every id of a file right in ``.dist-info`` or its
#: ``licenses/``; every id of a file the route reads; and those with
#: the ids LicenseID names in a file of several texts.
JOIN_RULES = (
    "the first id",
    "every id at the top",
    "every id",
    "every id, with those of a file of several texts",
)

#: The ids a rule joins beside the terms of the stated expression.
JOIN_OUTCOMES = (
    "the stated expression, term for term",
    "some terms of the stated expression",
    "an id the stated expression does not name",
    "no id",
    "nothing stated",
)


def _stated(records: list[Record], target: str) -> dict[Key, list[str]]:
    """The dependencies of *target* (PEP 503 name, version) with the
    SPDX expressions their metadata states itself. One with no licence
    fact at all has no element record, and is in no trial."""
    found: dict[Key, list[str]] = {}
    silent = unclaimed(records)
    for element in records:
        if element["record"] != "element" or element["target"] != target:
            continue
        name = element["id"].split(" :: ", 1)[1].split(" ")
        if len(name) == 3 and not element["root"]:
            found[(pep503(name[1]), name[2])] = from_metadata(element, silent)
    return found


def _key(record: Record) -> Key:
    return (pep503(record["dist"]), str(record["version"]))


def stated_of(
    records: Iterable[Record], target: str = "env:installed"
) -> dict[str, str]:
    """The licence files of the installed distributions (shown path) to
    the one SPDX expression the metadata of theirs states, as the
    element of *target* has it; a distribution that states none, or
    more than one, has no entry."""
    records = list(records)
    stated = _stated(records, target)
    found = {}
    for record in records:
        if record["record"] == "file" and record["kind"] == "dist":
            own = stated.get(_key(record), [])
            if len(own) == 1:
                found[str(record["id"])] = own[0]
    return found


def _routes(records: list[Record]) -> dict[Key, list[Record]]:
    """By distribution, the files the dependency route reads, in its
    order."""
    dists = [r for r in records if r["record"] == "file" and r["kind"] == "dist"]
    return {_key(files[0]): files for files in roots(dists).values()}


def _words(expression: str) -> list[str]:
    """The words of *expression*, case-folded and sorted: two spellings
    of one expression with its terms in another order are alike."""
    return sorted(expression.casefold().split())


def _search_outcome(stated: list[str], gives: list[str]) -> tuple[int, str]:
    """The index in :data:`SEARCH_OUTCOMES` of a root that states
    *stated* and whose files give *gives*, and what the search ends
    with."""
    ends = today(gives)[0]
    if not stated:
        return (8 if not gives else 6 if ends != "-" else 7), ends
    if not gives:
        return 5, ends
    if ends == "-":
        return (3 if "several texts" in gives else 4), ends
    if any(_words(ends) == _words(s) for s in stated):
        return 2, ends
    return (1 if any(terms(ends) <= terms(s) for s in stated) else 0), ends


def stated_search_trial(
    records: Iterable[Record], target: str = "env:installed"
) -> dict[str, list[str]]:
    """Each dependency of *target* as a root: the search over the files
    the dependency route reads, each read with the stated licence,
    beside what is stated, by :data:`SEARCH_OUTCOMES`. One line a
    distribution: what is stated, each file and what it gives, then
    what the search ends with (``-`` for none)."""
    records = list(records)
    routes = _routes(records)
    out: dict[str, list[str]] = {name: [] for name in SEARCH_OUTCOMES}
    for key, stated in sorted(_stated(records, target).items()):
        files = routes.get(key, [])
        gives = [outcome(record, own=True) for record in files]
        index, ends = _search_outcome(stated, gives)
        shown = " ".join(
            f"{file_name(r)}={g}" for r, g in zip(files, gives, strict=True)
        )
        line = f"{' '.join(key)}: stated={'+'.join(stated) or '-'} {shown}".rstrip()
        out[SEARCH_OUTCOMES[index]].append(f"{line} -> {ends}")
    return out


def _joined(files: list[Record]) -> dict[str, list[str]]:
    """The ids each of :data:`JOIN_RULES` joins over the route *files*,
    in the order found, an id once however it is spelt."""
    gives = [outcome(record, own=True) for record in files]
    first = today(gives)[0]
    found: dict[str, list[str]] = {rule: [] for rule in JOIN_RULES}
    found[JOIN_RULES[0]] = [] if first == "-" else [first]
    for record, given in zip(files, gives, strict=True):
        several = [str(i) for i in file_reading(record, own=True).get("several") or []]
        ids = [] if given in (*PASSED_OVER, "several texts") else [given]
        for rule, more in (
            (JOIN_RULES[1], ids if at_dist_top(record["id"]) else []),
            (JOIN_RULES[2], ids),
            (JOIN_RULES[3], ids or several),
        ):
            have = {i.casefold() for i in found[rule]}
            found[rule].extend(
                i for i in dict.fromkeys(more) if i.casefold() not in have
            )
    return found


def _join_outcome(stated: list[str], ids: list[str]) -> str:
    """Which of :data:`JOIN_OUTCOMES` the joined *ids* are beside the
    expressions *stated*."""
    if not ids:
        return JOIN_OUTCOMES[3]
    if not stated:
        return JOIN_OUTCOMES[4]
    named = set().union(*(terms(s) for s in stated))
    joined = set().union(*(terms(i) for i in ids))
    if joined == named:
        return JOIN_OUTCOMES[0]
    return JOIN_OUTCOMES[1] if joined < named else JOIN_OUTCOMES[2]


def join_trial(
    records: Iterable[Record], target: str = "env:installed"
) -> dict[str, list[str]]:
    """The dependencies of *target* whose files give more than one id
    (under the widest of :data:`JOIN_RULES`), under each rule, by
    :data:`JOIN_OUTCOMES`. One line a distribution: what is stated,
    then the ids the rule joins."""
    records = list(records)
    stated = _stated(records, target)
    out: dict[str, list[str]] = {
        f"{rule}: {name}": [] for rule in JOIN_RULES for name in JOIN_OUTCOMES
    }
    for key, files in sorted(_routes(records).items()):
        joined = _joined(files)
        if key not in stated or len(joined[JOIN_RULES[-1]]) < 2:
            continue
        for rule, ids in joined.items():
            name = _join_outcome(stated[key], ids)
            line = f"{' '.join(key)}: stated={'+'.join(stated[key]) or '-'}"
            out[f"{rule}: {name}"].append(f"{line} joined={'+'.join(ids) or '-'}")
    return out


def stated_trials(records: Iterable[Record]) -> dict[str, dict[str, list[str]]]:
    """Both trials, by name."""
    records = list(records)
    return {
        "the search with the stated licence (D11)": stated_search_trial(records),
        "rules that join a root's files (D11)": join_trial(records),
    }
