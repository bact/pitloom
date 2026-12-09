# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The segments of a one-line provenance string, each value read back.

Both one-line forms (today's ``Source: x | Field: y`` and a claim string)
write a value through :func:`pitloom.core.provenance.sanitize_provenance_text`:
a ``|`` as an escape, a backslash twice. :func:`segments` splits a string
on ``" | "`` and undoes, in each value, the comment writer's escape of
a ``;`` first (:func:`pitloom.core.provenance.unescape_provenance_comment_part`)
and then those escapes
(:func:`pitloom.core.provenance.unescape_provenance_value`), so a value
read from the comment form compares equal to the same value in the JSON
form, but for a display control (escaped in both, alike).

See also: ``_cs_deps_rules.py``, ``_cs_entry_classes.py``, ``_cs_facts.py``,
``_cs_project_rules.py`` and ``_cs_writers.py`` (the readers).
"""

from __future__ import annotations

from pitloom.core.provenance import (
    unescape_provenance_comment_part,
    unescape_provenance_value,
)

SEPARATOR = " | "
KEY_SEPARATOR = ": "


def segments(text: str) -> list[tuple[str, str, str]]:
    """Each segment of *text* as ``(key, separator, value)``, as
    :meth:`str.partition` on ``": "`` gives it, the value read back; a
    segment with no ``": "`` as ``(segment, "", "")``, the segment read
    back."""
    found: list[tuple[str, str, str]] = []
    for part in unescape_provenance_comment_part(text).split(SEPARATOR):
        key, sep, value = part.partition(KEY_SEPARATOR)
        if sep:
            found.append((key, sep, unescape_provenance_value(value)))
        else:
            found.append((unescape_provenance_value(part), "", ""))
    return found


def read_back(text: str) -> str:
    """*text*, one value of a one-line provenance string from a comment,
    read back."""
    return unescape_provenance_value(unescape_provenance_comment_part(text))
