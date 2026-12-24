# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The counters the rulings of 2026-12-04 need, from one tree's records.

Each counter is a list of small rows (the files or elements behind the
count), so the report can show the list and a threshold can be tried on
its ``similarity`` values. File counters read the row LicenseID ranks
first with nothing stated; element counters read the SBOM records.

See also: ``_sweep_files.py``, ``_sweep_sbom.py`` (the records),
``_sweep_trials.py`` (the thresholds tried on them),
``_sweep_report.py`` (how the counters are written).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from typing import Any

from _sweep_trials import GATE, MIN_CHARS, is_fragment, top_rows, trials

Record = dict[str, Any]
Rows = list[dict[str, Any]]

_WITH = re.compile(r"\sWITH\s", re.IGNORECASE)
_TERM = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+:-]*")
_OPERATORS = frozenset({"and", "or", "with"})


def _first(record: Record) -> dict[str, Any] | None:
    rows = record["rows"]
    return rows[0] if rows else None


def _reading(record: Record) -> str:
    """The reading with nothing stated, in one word or two."""
    reading = record["readings"][""]
    for key in ("expression", "notice", "several", "error"):
        if reading.get(key):
            value = reading[key]
            shown = "+".join(value) if isinstance(value, list) else value
            return shown if key == "expression" else f"{key}:{shown}"
    return "none"


def _row(record: Record, **more: Any) -> dict[str, Any]:
    first = _first(record) or {}
    return {
        "id": record["id"],
        "sha256": record["sha256"][:12],
        "first": first.get("expression"),
        "method": first.get("method"),
        "score": first.get("score"),
        "similarity": first.get("similarity"),
        "coverage": first.get("coverage"),
        "reading": _reading(record),
        **more,
    }


def fragment_first(files: Iterable[Record]) -> Rows:
    """Files where a fragment ranks first: a notice, a sentence (D8a).
    ``second`` is the next row of another text, with its ``similarity``
    (the ``FSL-1.1-ALv2`` kind, which holds Apache 2.0 whole)."""
    found = []
    for record in files:
        first = _first(record)
        if first is None or not is_fragment(first):
            continue
        twins = {first["expression"], *(first.get("same_text") or [])}
        rest = [r for r in record["rows"][1:] if r["expression"] not in twins]
        other: dict[str, Any] = rest[0] if rest else {}
        found.append(
            _row(
                record,
                chars=record["chars"],
                texts=first.get("texts"),
                second=other.get("expression"),
                second_similarity=other.get("similarity"),
            )
        )
    return found


def tagged(files: Iterable[Record]) -> Rows:
    """Files that hold an ``SPDX-License-Identifier`` tag (D9), with what
    stands beside it: ``beside_chars`` characters, and LicenseID's first
    row for them when they are long enough to be a text."""
    found = []
    for record in files:
        tag = record["tag"]
        if tag is None:
            continue
        beside = tag["beside_first"] or {}
        found.append(
            _row(
                record,
                tags=tag["ids"],
                beside_chars=tag["beside_chars"],
                text_beside=bool(tag["beside_first"]),
                beside=beside.get("expression"),
                beside_similarity=beside.get("similarity"),
            )
        )
    return found


def ties(files: Iterable[Record]) -> Rows:
    """Files where rows of two texts share the top score, at or over the
    gate (D8b): the tied ids sorted, each with its ``similarity``."""
    found = []
    for record in files:
        top = top_rows(record)
        if not top or top[0]["score"] < GATE:
            continue
        twins = {top[0]["expression"], *(top[0].get("same_text") or [])}
        if all(r["expression"] in twins for r in top[1:]):
            continue
        tied = sorted((r["expression"], r.get("similarity")) for r in top)
        found.append(_row(record, tied=[f"{e}={s}" for e, s in tied]))
    return found


def under_gate(files: Iterable[Record]) -> Rows:
    """Files whose first row scores under the gate (D8b: a near miss, or
    a file that matches nothing)."""
    found = []
    for record in files:
        first = _first(record)
        if first is not None and first["score"] < GATE:
            found.append(_row(record, best_similarity=record["best_similarity"]))
    return found


def no_row(files: Iterable[Record]) -> Rows:
    """Files long enough to be a text for which LicenseID has no row;
    ``held`` is what its ``texts()`` finds whole in them."""
    return [
        _row(r, chars=r["chars"], held=r["held"])
        for r in files
        if not r["rows"] and r["chars"] >= MIN_CHARS
    ]


def low_similarity(files: Iterable[Record], below: float = GATE) -> Rows:
    """Files long enough to be a text whose best ``similarity``, over
    every row LicenseID gave, is under *below*; sorted by it."""
    found = [
        _row(r, best_similarity=r["best_similarity"], chars=r["chars"])
        for r in files
        if r["chars"] >= MIN_CHARS
        and isinstance(r["best_similarity"], (int, float))
        and r["best_similarity"] < below
    ]
    return sorted(found, key=lambda row: (row["best_similarity"], row["id"]))


def too_short(files: Iterable[Record]) -> Rows:
    """Files under :data:`MIN_CHARS` characters, which Pitloom does not
    read as a text; a tag or an id line among them is a statement missed
    (D8)."""
    return [_row(r, chars=r["chars"]) for r in files if r["chars"] < MIN_CHARS]


def answer_under_similarity(files: Iterable[Record]) -> Rows:
    """Files that give an id today although the first row's
    ``similarity`` is under the gate its ``score`` passes: what a gate
    on ``similarity`` would lose (D10, "left to the plan")."""
    found = []
    for record in files:
        first = _first(record)
        if first is None or not record["readings"][""].get("expression"):
            continue
        similarity = first.get("similarity")
        if isinstance(similarity, (int, float)) and similarity < GATE:
            found.append(_row(record, texts=first.get("texts")))
    return sorted(found, key=lambda row: (row["similarity"], row["id"]))


def has_with(expression: str) -> bool:
    """Whether *expression* holds a ``WITH`` operator."""
    return bool(_WITH.search(expression))


def terms(expression: str) -> set[str]:
    """The ids *expression* names, case-folded."""
    found = {t.casefold() for t in _TERM.findall(expression)}
    return found - _OPERATORS


def _statements(element: Record) -> list[str]:
    stated = [*element["declared"], *element["concluded"]]
    for line in element["conflicts"]:
        stated.extend(
            part.split(" <- ")[0].split("=", 1)[1] for part in line.split(" || ")
        )
    return sorted(set(stated))


def one_sided_with(elements: Iterable[Record]) -> Rows:
    """Elements with two licence statements (declared, concluded, a
    conflict's candidates) of which only one has a ``WITH`` (D4)."""
    found = []
    for element in elements:
        stated = _statements(element)
        marks = {has_with(s) for s in stated}
        if len(marks) == 2:
            found.append({"id": element["id"], "statements": stated})
    return found


def wheel_roots_without_licence(records: Iterable[Record]) -> Rows:
    """Wheel targets that hold a licence file and whose root element
    ends with no declared and no concluded licence (D11)."""
    records = list(records)
    wheels = {
        r["id"]: r
        for r in records
        if r["record"] == "target" and r["kind"] == "wheel" and r["licence_files"]
    }
    found = []
    for element in records:
        if element["record"] != "element" or not element["root"]:
            continue
        target = wheels.get(element["target"])
        if target and not element["declared"] and not element["concluded"]:
            found.append(
                {"id": element["id"], "licence_files": target["licence_files"]}
            )
    return found


_NO_ASSERTION = "expandedlicensing_NoAssertionLicense"


def pep503(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def unclaimed(records: Iterable[Record]) -> frozenset[tuple[str, str]]:
    """The installed distributions (PEP 503 name, version) with a
    licence file whose Core Metadata names no licence (``claims`` of
    the file record)."""
    return frozenset(
        (pep503(r["dist"]), r["version"])
        for r in records
        if r["record"] == "file" and r["kind"] == "dist" and not r.get("claims", True)
    )


def from_metadata(
    element: Record, silent: frozenset[tuple[str, str]] = frozenset()
) -> list[str]:
    """The declared SPDX expressions the metadata states itself (a
    custom ``LicenseRef-`` of its own among them): not "no assertion"
    (``UNKNOWN``), not a text element, not read from a file. An id is
    read from a file where:

    - its provenance names one, on the element's own relationship or on
      the licence element for this package (a licence element that
      several packages share carries the provenance of one of them, so
      another's file does not count);
    - the element declares a text beside it
      (``LicenseRef-loom-text-``): the metadata states words (``BSD
      License``), which Pitloom keeps, and the id is its file's;
    - the distribution is in *silent* (:func:`unclaimed`): its metadata
      names no licence, and such an id carries no provenance of a file
      where another package states the same one.

    A test compares this with Pitloom's own test of whether it reads
    the files of an installed distribution. A ``License`` header that holds
    a licence's text, or a name passed over for a classifier, states the id
    here, though Pitloom also reads the files. Two stated values are
    taken as not stated: one with a ``:`` (``DocumentRef-x:...``) and a
    ``LicenseRef-loom-text-`` written in the metadata itself; a
    ``License`` value that is a Git LFS pointer is taken as stated."""
    if any(d.startswith("LicenseRef-loom-text-") for d in element["declared"]):
        return []
    words = element["id"].split(" :: ", 1)[-1].split(" ")
    own = pep503(words[1]) if len(words) > 1 else ""
    if len(words) == 3 and (own, words[2]) in silent:
        return []
    from_file = {
        p["value"]
        for p in element["provenance"]
        if p["role"] == "declared"
        and "file" in p["keys"]
        and (p["on"] == "rel" or pep503(str(p["keys"].get("package", ""))) == own)
    }
    return [
        d
        for d in element["declared"]
        if d not in from_file and ":" not in d and d != _NO_ASSERTION
    ]


def _dist_readings(records: Iterable[Record]) -> dict[tuple[str, str], Rows]:
    """By distribution (PEP 503 name, version): its licence files that
    read as an id alone, with the ids that share the text."""
    readings: dict[tuple[str, str], Rows] = {}
    for record in records:
        expression = record["readings"][""].get("expression")
        if record["kind"] != "dist" or not expression:
            continue
        key = (pep503(record["dist"]), record["version"])
        twins = sorted(str(t) for t in record["rows"][0].get("same_text") or [])
        file = {"file": record["id"], "read": expression, "twins": twins}
        readings.setdefault(key, []).append(file)
    return readings


def _against(element: Record, stated: str, file: dict[str, Any]) -> dict[str, Any]:
    read = str(file["read"])
    return {
        "id": element["id"],
        "stated": stated,
        "file": file["file"],
        "read": read,
        "twin": stated in file["twins"],
        "term": terms(read) <= terms(stated),
        "top": str(file["file"]).count("/") <= 3,
        "one_sided_with": has_with(read) != has_with(stated),
    }


def metadata_against_file(
    records: Iterable[Record], target: str = "env:installed"
) -> Rows:
    """Dependencies of *target* whose Core Metadata states an SPDX
    licence and one of whose licence files, read alone, gives another
    id (D11's dependency setting would compare these). ``twin``: the
    stated id has the file's text (only the variant parts them);
    ``term``: the file's id is one term of the stated expression (D6);
    ``top``: the file is right in ``.dist-info`` or its ``licenses/``,
    not a bundled part's deeper down."""
    records = list(records)
    readings = _dist_readings(r for r in records if r["record"] == "file")
    silent = unclaimed(records)
    found: Rows = []
    for element in records:
        if element["record"] != "element" or element["target"] != target:
            continue
        name = element["id"].split(" :: ", 1)[1].split(" ")
        files = readings.get((pep503(name[1]), name[2]), []) if len(name) == 3 else []
        found.extend(
            _against(element, stated, file)
            for stated in from_metadata(element, silent)
            for file in files
            if str(file["read"]).casefold() != stated.casefold()
        )
    return found


def reading_counts(files: Iterable[Record]) -> dict[str, dict[str, int]]:
    """For each stated value (``""``: nothing stated), how many files
    gave an id, several texts, a notice, an error or nothing; and how
    many answers each rule decided."""
    outcomes: dict[str, Counter[str]] = {}
    for record in files:
        for stated, reading in record["readings"].items():
            count = outcomes.setdefault(stated, Counter())
            kind = next(
                (
                    k
                    for k in ("expression", "several", "notice", "error")
                    if reading.get(k)
                ),
                "none",
            )
            count["answer" if kind == "expression" else kind] += 1
            if reading.get("rule"):
                count[f"rule:{reading['rule']}"] += 1
    return {stated: dict(sorted(c.items())) for stated, c in sorted(outcomes.items())}


def element_counts(records: Iterable[Record]) -> dict[str, int]:
    """Totals over the SBOM records: targets, failures, elements with a
    declared or concluded licence, conflicts, and each ``rule``."""
    count: Counter[str] = Counter()
    for record in records:
        if record["record"] == "target":
            count["targets"] += 1
            count["targets failed"] += record["error"] is not None
            count["stderr lines"] += len(record["stderr"])
            count["network attempts"] += record["network_attempts"]
        elif record["record"] == "element":
            count["elements"] += 1
            count["roots"] += record["root"]
            count["roots with no licence"] += record["root"] and not (
                record["declared"] or record["concluded"]
            )
            count["with declared"] += bool(record["declared"])
            count["with concluded"] += bool(record["concluded"])
            count["with conflict"] += bool(record["conflicts"])
            rules = {
                (entry["role"], entry["keys"]["rule"])
                for entry in record["provenance"]
                if "rule" in entry["keys"]
            }
            count.update(f"rule on {role}: {rule}" for role, rule in rules)
    return dict(sorted(count.items()))


FILE_COUNTERS: dict[str, Callable[[Iterable[Record]], Rows]] = {
    "fragment ranks first": fragment_first,
    "holds an SPDX-License-Identifier tag": tagged,
    "tie at the top": ties,
    "first row under the gate": under_gate,
    "no row from LicenseID": no_row,
    "best similarity under the gate": low_similarity,
    "under 100 characters": too_short,
    "an id although similarity is under the gate": answer_under_similarity,
}


def counters(records: list[Record]) -> dict[str, Any]:
    """Every counter of one tree's *records*, by name: ``lists`` (the
    rows behind each count), ``readings`` and ``elements`` (totals)."""
    files = [r for r in records if r["record"] == "file"]
    elements = [r for r in records if r["record"] == "element"]
    lists: dict[str, Rows] = {
        name: count(files) for name, count in FILE_COUNTERS.items()
    }
    lists["only one side has a WITH"] = one_sided_with(elements)
    lists["wheel root with a licence file and no licence"] = (
        wheel_roots_without_licence(records)
    )
    lists["metadata states an SPDX licence, a file reads as another"] = (
        metadata_against_file(records)
    )
    return {
        "files": len(files),
        "distinct files": len({r["sha256"] for r in files}),
        "lists": lists,
        "trials": trials(files),
        "readings": reading_counts(files),
        "elements": element_counts(records),
    }
