# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Compare two trees' runs: bytes first, then content facts.

Bytes: each saved file of a run (SBOM, stdout, stderr, exit status) is
the same or not. Facts: the :class:`~_cs_facts.Fact` records of the base
and of the head, keyed by (run, element, field), are classified as value
changed, provenance changed only, record added or record lost. A run that
had facts on the base side and has none on the head side is listed apart:
an input that lost every record.

See also: ``_cs_facts.py``, ``_cs_report.py``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import NamedTuple

import _cs_constants as k
from _cs_facts import Fact, usable_sbom

#: The files a run saves, by the name they are compared under.
FILES = ("sbom", "stdout", "stderr", "exit")


class RunFiles(NamedTuple):
    """What one run of one tree produced: its exit status, its output
    streams and its SBOM (``None``: none was written), as bytes."""

    exit_code: int
    stdout: bytes
    stderr: bytes
    sbom: bytes | None
    timed_out: bool = False

    def file(self, name: str) -> bytes | None:
        """The bytes of the file *name* (one of :data:`FILES`)."""
        if name == "exit":
            return str(self.exit_code).encode("ascii")
        return {"sbom": self.sbom, "stdout": self.stdout, "stderr": self.stderr}[name]


class Change(NamedTuple):
    """One difference between the fact of the base and of the head: its
    class, and either side's fact (``None`` for the side without it)."""

    kind: str
    base: Fact | None
    head: Fact | None

    @property
    def fact(self) -> Fact:
        """The fact that identifies the change (the head's, else the base's)."""
        found = self.head or self.base
        if found is None:
            raise ValueError("a change holds at least one fact")
        return found


class RunStatus(NamedTuple):
    """How one run of one *side* ended: its *exit_code*, its SBOM (*sbom*:
    ``yes`` usable, ``unusable`` written but not usable, ``no`` none), the
    exit code the corpus *expected* of it, and whether it *timed_out*."""

    run: str
    side: str
    exit_code: int
    sbom: str
    expected: int
    timed_out: bool = False

    @property
    def has_sbom(self) -> bool:
        """Whether it wrote a usable SBOM."""
        return self.sbom == "yes"

    @property
    def as_expected(self) -> bool:
        """Whether it ended as expected: that exit status in time, and a
        usable SBOM exactly when the status is 0."""
        return (
            not self.timed_out
            and self.exit_code == self.expected
            and self.has_sbom == (self.expected == 0)
        )

    @property
    def clean(self) -> bool:
        """Whether it exited 0 in time and wrote a usable SBOM."""
        return self.exit_code == 0 and self.has_sbom and not self.timed_out


def run_statuses(
    sides: Mapping[str, Mapping[str, RunFiles]], expected: Mapping[str, int]
) -> list[RunStatus]:
    """The status of every run that is not clean (a non-zero exit, no
    usable SBOM, a timeout) or not as expected, on any side, sorted by run
    then side. A run not in *expected* is expected to exit 0."""
    found = []
    for side, runs in sorted(sides.items()):
        for run, files in sorted(runs.items()):
            sbom = "no" if files.sbom is None else "unusable"
            if usable_sbom(files.sbom) is not None:
                sbom = "yes"
            status = RunStatus(
                run, side, files.exit_code, sbom, expected.get(run, 0), files.timed_out
            )
            if not (status.clean and status.as_expected):
                found.append(status)
    return sorted(found, key=lambda s: (s.run, s.side))


def byte_diffs(
    base: Mapping[str, RunFiles], head: Mapping[str, RunFiles]
) -> list[tuple[str, str]]:
    """``(run, file)`` for every file that is not byte-identical, or that
    is on one side only (a run of one side only differs in every file);
    sorted."""
    out: list[tuple[str, str]] = []
    for run in sorted(set(base) | set(head)):
        left, right = base.get(run), head.get(run)
        for name in FILES:
            if left is None or right is None or left.file(name) != right.file(name):
                out.append((run, name))
    return out


def classify(base: Fact | None, head: Fact | None) -> str | None:
    """The class of the move from *base* to *head* (one may be ``None``),
    or ``None`` when the fact did not move."""
    if base is None and head is None:
        raise ValueError("a fact is on at least one side")
    if base is None:
        return k.RECORD_ADDED
    if head is None:
        return k.RECORD_LOST
    if base.value != head.value:
        return k.VALUE_CHANGED
    if (base.annotation, base.comment) != (head.annotation, head.comment):
        return k.PROVENANCE_CHANGED
    return None


def compare(base: Iterable[Fact], head: Iterable[Fact]) -> list[Change]:
    """Every change between the facts of the base and of the head, the
    worst class first (:data:`~_cs_constants.CLASSES`), then by key."""
    left = {fact.key: fact for fact in base}
    right = {fact.key: fact for fact in head}
    changes = []
    for key in sorted(set(left) | set(right)):
        kind = classify(left.get(key), right.get(key))
        if kind is not None:
            changes.append(Change(kind, left.get(key), right.get(key)))
    return sorted(changes, key=lambda c: (k.CLASSES.index(c.kind), c.fact.key))


def lost_inputs(base: Iterable[Fact], head: Iterable[Fact]) -> list[str]:
    """The runs that have facts in *base* and none in *head*, sorted."""
    before = Counter(fact.run for fact in base)
    after = Counter(fact.run for fact in head)
    return sorted(run for run in before if after[run] == 0)
