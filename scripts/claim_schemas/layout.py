# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The text of a generated JSON file: keys sorted, ASCII, LF, two spaces
a level, and a value on one line where it fits, so a closed list of words
is one line and a file stays under the size limits.

See also: ``scripts/generate_claim_schemas.py`` (which writes the files).
"""

from __future__ import annotations

import json
from typing import Final

__all__ = ["WIDTH", "json_text"]

#: The longest line a value is put on whole; a list of plain values is
#: one line whatever its length. 150, not 140: at 140 ``conflict-2``, whose
#: candidate has every key and rule of a claim and of an ``agrees`` entry,
#: is longer than the 500 lines a schema may have.
WIDTH: Final = 150


def _one_line(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True)


def _lines(value: object, indent: int, lead: str) -> list[str]:
    """The lines of *value* at *indent*, the first after *lead* (a key,
    or nothing)."""
    pad = "  " * indent
    whole = _one_line(value)
    plain = isinstance(value, list) and not any(
        isinstance(item, (dict, list)) for item in value
    )
    if not isinstance(value, (dict, list)) or not value or plain:
        return [f"{pad}{lead}{whole}"]
    if len(pad) + len(lead) + len(whole) <= WIDTH:
        return [f"{pad}{lead}{whole}"]
    if isinstance(value, dict):
        parts = [
            _lines(item, indent + 1, f"{_one_line(key)}: ")
            for key, item in sorted(value.items())
        ]
        opened, shut = "{", "}"
    else:
        parts = [_lines(item, indent + 1, "") for item in value]
        opened, shut = "[", "]"
    lines = [f"{pad}{lead}{opened}"]
    for index, part in enumerate(parts):
        if index < len(parts) - 1:
            part[-1] += ","
        lines += part
    return [*lines, f"{pad}{shut}"]


def json_text(value: object) -> str:
    """*value* as the text of a JSON file, ending in one newline."""
    return "\n".join(_lines(value, 0, "")) + "\n"
