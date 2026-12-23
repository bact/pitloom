# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The values pages: what each ``<name>`` a catalogued line shows stands for,
split by the first letter of the name so no page nears the size limit.

See also: ``scripts/generate_message_reference.py`` (writes the pages) and
``scripts/message_reference/sections.py`` (the other tables).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages import FIELDS, FRAMES, MESSAGES, SUMMARIES
from scripts.message_reference.sections import cell, wrap

#: The first word of a values page's slug; no topic may start with it.
VALUES_TOPIC: Final = "values"
#: Each page's first letters, as ``first-last``: together ``a`` to ``z``.
VALUE_PARTS: Final = ("a-j", "k-z")

#: What a values page says of its table.
_RULE: Final = (
    "A line shows each value as `<name>` in the catalogue; a line printed by "
    "Pitloom holds the value there. The table lists every name from {} that a "
    "line or a prefix uses."
)


def _letters(part: str) -> str:
    """*part* (``a-j``) as a page's text names it (``a to j``)."""
    return part.replace("-", " to ")


def value_names(part: str) -> list[str]:
    """Every name a line, a prefix or a summary uses that *part* holds, the
    lines' first.

    Raises:
        ValueError: A name is shown with no first letter from ``a`` to ``z``,
            so no page would list it.
    """
    first, last = part.split("-")
    used = sorted({n for m in MESSAGES.values() for ln in m.lines for n in ln.fields})
    framed = {n for f in FRAMES for n in f.fields}
    used += sorted((framed | {n for s in SUMMARIES for n in s.fields}) - set(used))
    initials = {n: FIELDS[n].shown.lstrip("'<")[0] for n in used}
    stray = [n for n, letter in initials.items() if not "a" <= letter <= "z"]
    if stray:
        raise ValueError(f"no values page takes the name of: {', '.join(stray)}")
    return [n for n, letter in initials.items() if first <= letter <= last]


def values_link(part: str, name: str) -> list[str]:
    """The index's bullet for the page *name* that holds *part*."""
    text = f"[Values, {_letters(part)}]({name}): the `<name>`s of those letters"
    return wrap(text, "- ", "  ")


def values_blocks(part: str) -> list[list[str]]:
    """The blocks of *part*'s page after its head."""
    rows = [
        f"| `{FIELDS[n].shown}` | {cell(FIELDS[n].meaning)} |"
        for n in value_names(part)
    ]
    return [
        wrap(_RULE.format(_letters(part))),
        ["## Values"],
        ["| Value | What it is |", "| --- | --- |", *rows],
    ]
