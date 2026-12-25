# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What is known of each name beside the code: the hand-kept rows of
``rulings.tsv``, and what is wrong with them.

A row holds, between tabs, a kind and a name; its standing
(:data:`STANDINGS`); the page that says so, as a path from the taxonomy's
folder; the date of the ruling; words quoted from the page; how a name
that breaks the ruled spelling is held (:data:`BREAKS`); and a note.

A name is ``ruled`` only where the page says that the owner ruled the name
itself, or accepted a list the name is on. So a ruled row needs a page, a
date and a quote, and each must be on the page: a row cannot cite what is
not there. Where the quote does not hold the name, the note says how the
quote is of it, in words with :data:`REASON`.

See also: :mod:`scripts.name_ledger.spelling` and
:mod:`scripts.name_ledger.pages`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from scripts.name_ledger.names import Name
from scripts.name_ledger.spelling import keys_named, spelling_problem

__all__ = [
    "BREAKS",
    "COLUMNS",
    "REASON",
    "STANDINGS",
    "Row",
    "parse",
    "problems",
    "standing_of",
]

COLUMNS: Final = (
    *("kind", "name", "standing", "page"),
    *("date", "quote", "breaks", "note"),
)
TAKEN: Final = "taken"
RULED: Final = "ruled"
TO_CHANGE: Final = "to-change"
PROPOSED: Final = "proposed"
#: Each standing, with how a page shows it.
STANDINGS: Final = {
    RULED: "ruled",
    TO_CHANGE: "ruled, to change",
    PROPOSED: "proposed",
    TAKEN: "taken, not ruled",
}
#: How a name that breaks the ruled spelling is held: ``kept`` (a ruling,
#: or a file's own name) or ``open`` (the owner has yet to say).
KEPT: Final = "kept"
OPEN: Final = "open"
BREAKS: Final = ("", KEPT, OPEN)
#: What the note says when the quote does not hold the name.
REASON: Final = "the quote"
_DATE: Final = re.compile(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]")


@dataclass(frozen=True)
class Row:
    """One row, at *line* of the file."""

    line: int
    kind: str
    name: str
    standing: str
    page: str
    date: str
    quote: str
    breaks: str
    note: str

    @property
    def key(self) -> tuple[str, str]:
        """The name it is of."""
        return self.kind, self.name


def parse(text: str) -> list[Row]:
    """The rows of the file *text*.

    Raises:
        ValueError: The first line does not name the columns, or a line
            has another number of cells.
    """
    first, *lines = text.splitlines()
    if tuple(first.split("\t")) != COLUMNS:
        raise ValueError(f"rulings.tsv: the first line is not {', '.join(COLUMNS)}")
    rows = []
    for number, line in enumerate(lines, start=2):
        cells = line.split("\t")
        if len(cells) != len(COLUMNS):
            raise ValueError(f"rulings.tsv:{number}: {len(cells)} cells")
        rows.append(Row(number, *cells))
    return rows


def _plain(text: str) -> str:
    return " ".join(text.split())


def _holds(quote: str, name: str) -> bool:
    """Whether *quote* has *name* as a word of its own."""
    return re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", quote) is not None


def _said(page: str, taxonomy: Path, written: Mapping[str, str]) -> str | None:
    """The text of *page*: as *written* now, else as it is on disk; or
    ``None`` for no such page."""
    if page in written:
        return written[page]
    path = taxonomy / page
    return path.read_text(encoding="utf-8") if path.is_file() else None


def _citation_problems(
    row: Row, taxonomy: Path, written: Mapping[str, str]
) -> Iterator[str]:
    """What is wrong with the page, the date and the quote of *row*."""
    if row.standing in (RULED, TO_CHANGE) and not (row.page and row.date and row.quote):
        yield "a ruling needs a page, a date and a quote"
    if row.quote and not _holds(row.quote, row.name) and REASON not in row.note:
        yield f"the quote does not hold the name; say why in the note ('{REASON} ...')"
    if row.standing == PROPOSED and not row.page:
        yield "a proposal needs a page"
    if row.date and _DATE.fullmatch(row.date) is None:
        yield f"{row.date} is no date"
    if not row.page:
        return
    found = _said(row.page, taxonomy, written)
    if found is None:
        yield f"no page {row.page}"
        return
    text = _plain(found)
    for said in (row.date, _plain(row.quote)):
        if said not in text:
            yield f"{row.page} does not say '{said}'"


def _row_problems(row: Row, names: Mapping[tuple[str, str], Name]) -> Iterator[str]:
    """What is wrong with *row* itself."""
    if row.key not in names:
        yield "the code has no such name; remove the row"
    if row.standing not in STANDINGS:
        yield f"no standing '{row.standing}'"
    if row.breaks not in BREAKS:
        yield f"no word '{row.breaks}' for a broken rule"


def _spelling(
    names: Mapping[tuple[str, str], Name], rows: Mapping[tuple[str, str], Row]
) -> Iterator[str]:
    """The names that break the ruled spelling with no row that says so,
    and the rows that say so of a name that does not. A name to change is
    let be."""
    keys = keys_named(names.values())
    for key, name in names.items():
        row = rows.get(key)
        if row is not None and row.standing == TO_CHANGE:
            continue
        problem = spelling_problem(name, keys)
        held = row is not None and row.breaks != ""
        if problem and not held:
            yield f"{name.kind} {name.name}: {problem}"
        elif held and not problem:
            yield f"{name.kind} {name.name}: it breaks no rule; empty 'breaks'"


def problems(
    names: Iterable[Name],
    rows: Iterable[Row],
    taxonomy: Path,
    written: Mapping[str, str],
) -> Iterator[str]:
    """What is wrong with the *rows*, the pages they cite being under
    *taxonomy* or about to be *written* there (path -> text), and with the
    spelling of the *names*."""
    held = {(name.kind, name.name): name for name in names}
    seen: dict[tuple[str, str], Row] = {}
    for row in rows:
        where = f"rulings.tsv:{row.line}: {row.kind} {row.name}: "
        if row.key in seen:
            yield f"{where}also at line {seen[row.key].line}"
        seen[row.key] = row
        yield from (where + problem for problem in _row_problems(row, held))
        for problem in _citation_problems(row, taxonomy, written):
            yield where + problem
    yield from _spelling(held, seen)


def standing_of(row: Row | None) -> str:
    """The standing of a name with the row *row*: with none, a name the
    code took and nobody ruled."""
    return TAKEN if row is None else row.standing
