# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the sweep says: ``KEY=VALUE`` lines for stdout, the counts, and
the Markdown summary, the same bytes for the same inputs (no clock, no
machine path).

See also: ``_cs_diff.py`` (what is counted), ``__main__.py``.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import NamedTuple

import _cs_constants as k
from _cs_diff import FILES, Change, RunFiles, RunStatus
from _cs_facts import Fact
from _cs_network import NETWORK_WRITERS
from _cs_network import REACHED_BY as NETWORK_REACHED_BY
from _cs_writers import (
    NO_ENTRY,
    REACHED_BY,
    UNATTRIBUTED,
    UNREACHABLE,
    writer_counts,
    writer_of,
)

_PLAIN = re.compile(r'^[^\s"\\]+$')


def quote(value: str | None) -> str:
    """*value* as one ``KEY=VALUE`` value: as it is when it holds no space
    or quote, else JSON-quoted; ``-`` for none."""
    if value is None:
        return "-"
    return value if _PLAIN.match(value) else json.dumps(value)


def provenance_json(fact: Fact | None) -> str:
    """The provenance of *fact* as JSON: ``[annotation, comment]``."""
    pair = [None, None] if fact is None else [fact.annotation, fact.comment]
    return json.dumps(pair, separators=(",", ":"))


def change_line(change: Change) -> str:
    """The stdout line of *change*: its class, where it is, the writer and
    both values; a provenance change also carries both provenance entries
    last."""
    fact = change.fact
    run, element, field = fact.key
    parts = [
        f"CHANGE={change.kind}",
        f"RUN={run}",
        f"ELEMENT={quote(element)}",
        f"FIELD={quote(field)}",
        f"KIND={fact.kind}",
        f"WRITER={writer_of(fact)}",
        f"BASE={quote(change.base.value if change.base else None)}",
        f"HEAD={quote(change.head.value if change.head else None)}",
    ]
    if change.kind == k.PROVENANCE_CHANGED:
        parts.append(f"PROVENANCE_BASE={provenance_json(change.base)}")
        parts.append(f"PROVENANCE_HEAD={provenance_json(change.head)}")
    return " ".join(parts)


def stdout_lines(
    lost: Iterable[str],
    changes: Iterable[Change],
    byte_diffs: Iterable[tuple[str, str]],
) -> list[str]:
    """The data lines, the worst first: inputs that lost every record,
    then each change, then each file that is not byte-identical."""
    lines = [f"LOST_INPUT={run}" for run in lost]
    lines.extend(change_line(change) for change in changes)
    lines.extend(f"BYTES=differs RUN={run} FILE={name}" for run, name in byte_diffs)
    return lines


class KindCount(NamedTuple):
    """How many facts of a kind a side has, and how many of them have an
    entry in the fields Annotation and in the comment line."""

    records: int
    annotation: int
    comment: int


def kind_counts(facts: Iterable[Fact]) -> dict[str, KindCount]:
    """:class:`KindCount` for each field kind (all of :data:`~_cs_constants.KINDS`,
    zero when the side has none)."""
    seen = list(facts)
    return {
        kind: KindCount(
            sum(1 for f in seen if f.kind == kind),
            sum(1 for f in seen if f.kind == kind and f.annotation is not None),
            sum(1 for f in seen if f.kind == kind and f.comment is not None),
        )
        for kind in k.KINDS
    }


def missing_kinds(
    counts: Mapping[str, KindCount], expected: Iterable[str]
) -> list[str]:
    """The kinds of *expected* with no record on the side of *counts*."""
    return [
        kind for kind in expected if counts.get(kind, KindCount(0, 0, 0)).records == 0
    ]


def sizes_tsv(base: Mapping[str, RunFiles], head: Mapping[str, RunFiles]) -> str:
    """The SBOM size in bytes of each run on both sides (``-``: no SBOM),
    tab separated, with a header."""

    def size(files: RunFiles | None) -> str:
        return "-" if files is None or files.sbom is None else str(len(files.sbom))

    rows = ["run\tbase\thead"]
    rows.extend(
        f"{run}\t{size(base.get(run))}\t{size(head.get(run))}"
        for run in sorted(set(base) | set(head))
    )
    return "\n".join(rows) + "\n"


def total_size(runs: Mapping[str, RunFiles]) -> int:
    """The bytes of every SBOM of *runs*."""
    return sum(len(files.sbom) for files in runs.values() if files.sbom is not None)


def markdown_table(header: list[str], rows: list[list[str]]) -> list[str]:
    """The lines of a Markdown table of *header* and *rows*."""
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return lines


class Summary(NamedTuple):
    """Everything the Markdown summary shows."""

    base: Mapping[str, RunFiles]
    head: Mapping[str, RunFiles]
    base_facts: list[Fact]
    head_facts: list[Fact]
    changes: list[Change]
    lost: list[str]
    byte_diffs: list[tuple[str, str]]
    statuses: list[RunStatus]
    skipped: Mapping[str, str]
    uncovered: list[str]
    shapes_lost: tuple[list[str], list[str]]
    #: What a run with ``--network`` fetched, one line each (none: no network).
    network: tuple[str, ...] = ()
    #: The network runs that failed, by :func:`_cs_network.failed_runs`.
    failed: tuple[list[str], list[str]] = ([], [])


def _bytes_section(data: Summary) -> list[str]:
    runs = sorted(set(data.base) | set(data.head))
    differing = Counter(name for _, name in data.byte_diffs)
    rows = [
        [name, str(len(runs) - differing[name]), str(differing[name])] for name in FILES
    ]
    return [
        "## Bytes",
        "",
        *markdown_table(["file", "identical", "different"], rows),
        "",
    ]


def status_line(status: RunStatus) -> str:
    """The ``INFO:`` text of a run that did not end clean or as expected."""
    return (
        f"run={status.run} side={status.side} exit={status.exit_code} "
        f"sbom={status.sbom} expected_exit={status.expected}"
        f"{' TIMED_OUT' if status.timed_out else ''}"
        f"{'' if status.as_expected else ' UNEXPECTED'}"
    )


def _status_section(data: Summary) -> list[str]:
    rows = [
        [
            f"`{s.run}`",
            s.side,
            "timeout" if s.timed_out else str(s.exit_code),
            s.sbom,
            str(s.expected),
            "yes" if s.as_expected else "NO",
        ]
        for s in data.statuses
    ]
    header = ["run", "side", "exit", "SBOM", "expected exit", "as expected"]
    body = markdown_table(header, rows) if rows else ["None."]
    return ["## Runs that did not end clean", "", *body, ""]


def _skipped_section(data: Summary) -> list[str]:
    lines = ["## Cases skipped on this platform", ""]
    if not data.skipped:
        return [*lines, "None.", ""]
    lines += [f"- `{case}`: {why}" for case, why in data.skipped.items()]
    lines += ["", "Shapes of records this platform does not cover:", ""]
    lines += [f"- `{shape}`" for shape in data.uncovered] or ["- none"]
    return [*lines, ""]


def _shapes_lost_section(data: Summary) -> list[str]:
    shapes, writers = data.shapes_lost
    lines = ["## Shapes lost on head", ""]
    if not shapes:
        return [*lines, "None.", ""]
    lines += [f"- shape `{shape}`" for shape in shapes]
    lines += [f"- writer {writer}: no shape left" for writer in writers]
    return [*lines, ""]


def _kinds_section(data: Summary) -> list[str]:
    left, right = kind_counts(data.base_facts), kind_counts(data.head_facts)
    rows = []
    for kind in k.KINDS:
        a, b = left[kind], right[kind]
        rows.append(
            [
                kind,
                str(a.records),
                str(a.annotation),
                str(a.comment),
                str(b.records),
                str(b.annotation),
                str(b.comment),
            ]
        )
    header = [
        "kind",
        "base records",
        "base annotation",
        "base comment",
        "head records",
        "head annotation",
        "head comment",
    ]
    return ["## Records per field kind", "", *markdown_table(header, rows), ""]


def _classes_section(data: Summary) -> list[str]:
    by_class = Counter(change.kind for change in data.changes)
    by_writer = Counter((writer_of(c.fact), c.kind) for c in data.changes)
    lines: list[str] = [
        "## Changes",
        "",
        *markdown_table(
            ["class", "records"], [[c, str(by_class[c])] for c in k.CLASSES]
        ),
        "",
    ]
    lines += _writers_section(data, by_writer)
    return lines


def reachable(writer: str, records: int, network: bool) -> bool:
    """Whether a run, with ``--network`` or not, that has *records* of
    *writer* on its two sides can say something of it."""
    return (
        writer not in UNREACHABLE
        or records > 0
        or (network and writer in NETWORK_WRITERS)
    )


def _reached_text(name: str, cannot: Mapping[str, str]) -> str:
    """What reaches the writer *name*, which no case is there for."""
    if name in cannot:
        return "not reached"
    return "an older tree" if name in UNREACHABLE else ""


def _writers_section(data: Summary, by_writer: Counter[tuple[str, str]]) -> list[str]:
    left, right = writer_counts(data.base_facts), writer_counts(data.head_facts)
    net = bool(data.network)
    reached_by = {**REACHED_BY, **(NETWORK_REACHED_BY if net else {})}
    cannot = {
        w: why
        for w, why in UNREACHABLE.items()
        if not reachable(w, left[w].records + right[w].records, net)
    }
    rows = []
    for name in left:
        reached = reached_by.get(name) or _reached_text(name, cannot)
        rows.append(
            [
                name,
                reached,
                f"{left[name].records}",
                f"{left[name].with_entry}",
                f"{right[name].records}",
                f"{right[name].with_entry}",
                *[str(by_writer[(name, c)]) for c in k.CLASSES],
            ]
        )
    header = [
        "writer",
        "reached by",
        "base records",
        "base with entry",
        "head records",
        "head with entry",
        *k.CLASSES,
    ]
    lines = ["### By writer", "", *markdown_table(header, rows), ""]
    lines += [
        "A writer is told from the field, the words of the entry and the route",
        f"of the run; a record no rule matches is `{UNATTRIBUTED}` "
        f"({left[UNATTRIBUTED].records} on the base side), one with no entry "
        f"`{NO_ENTRY}`.",
        "",
        "Writers the corpus cannot reach:",
        "",
    ]
    lines += [f"- {w}: {why}" for w, why in cannot.items()] or ["None."]
    return lines + [""]


def _network_section(data: Summary) -> list[str]:
    """What a run with ``--network`` fetched (nothing for an offline one,
    so its summary is the bytes it was)."""
    if not data.network:
        return []
    return [
        "## Network",
        "",
        "This run used the network, for the cases `network-*` only (every "
        "other run had it blocked). Fetched:",
        "",
        *[f"- {line}" for line in data.network],
        *(["", "Failed:", ""] if any(data.failed) else []),
        *[f"- {entry}" for entries in data.failed for entry in entries],
        "",
        "The result holds only while those objects exist and are unchanged.",
        "",
    ]


def _lost_section(data: Summary) -> list[str]:
    lost = [c for c in data.changes if c.kind == k.RECORD_LOST]
    lines = ["## Lost", "", f"Inputs that lost every record: {len(data.lost)}", ""]
    lines += [f"- `{run}`" for run in data.lost] + [""]
    lines += [f"Lost records: {len(lost)}", ""]
    lines += [f"- `{c.fact.run}` `{c.fact.element}` `{c.fact.field}`" for c in lost]
    return lines + [""]


def summary_markdown(data: Summary, pitloom: Mapping[str, str]) -> str:
    """The Markdown summary of a sweep. *pitloom*: the label of each tree
    to the (masked) ``pitloom`` file it ran."""
    same = not data.changes and not data.byte_diffs
    failed = any(not s.as_expected for s in data.statuses) or any(data.failed)
    lines = [
        "# Content-facts sweep",
        "",
        f"Result: {'run failed' if failed else 'identical' if same else 'differs'}",
        "",
    ]
    lines += [f"- {label}: `{path}`" for label, path in sorted(pitloom.items())]
    lines += ["", f"Runs: base {len(data.base)}, head {len(data.head)}", ""]
    lines += _bytes_section(data) + _status_section(data)
    lines += _skipped_section(data) + _shapes_lost_section(data)
    lines += [
        "## Document size",
        "",
        *markdown_table(
            ["tree", "SBOM bytes"],
            [
                ["base", str(total_size(data.base))],
                ["head", str(total_size(data.head))],
            ],
        ),
        "",
    ]
    lines += _kinds_section(data) + _classes_section(data) + _lost_section(data)
    lines += _network_section(data)
    return "\n".join(lines).rstrip("\n") + "\n"


def records_jsonl(facts: Iterable[Fact]) -> str:
    """The facts as JSON lines (keys sorted, ASCII)."""
    return "".join(json.dumps(f._asdict(), sort_keys=True) + "\n" for f in facts)


def changes_jsonl(changes: Iterable[Change]) -> str:
    """The changes as JSON lines."""
    return "".join(
        json.dumps(
            {
                "class": c.kind,
                "base": None if c.base is None else c.base._asdict(),
                "head": None if c.head is None else c.head._asdict(),
            },
            sort_keys=True,
        )
        + "\n"
        for c in changes
    )
