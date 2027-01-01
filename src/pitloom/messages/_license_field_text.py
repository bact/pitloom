# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The lines of a licence text that the metadata holds (``license.text``, a
``License`` header) and that names no one licence: a notice, a tie, several
texts. It is declared as it is written.

See also: :mod:`pitloom.messages._license_expression` and
:mod:`pitloom.messages._license_file_read` (their messages, and a near miss) and
:func:`pitloom.extract._license_root_metadata_text.say_metadata_text` (what says them).
"""

from __future__ import annotations

from typing import Final, NamedTuple

from pitloom.messages._types import Line

_SINCE: Final = "0.26.1"


class FieldLines(NamedTuple):
    """The lines of one outcome: of a project with no concluded licence, of one
    with a licence that a library caller concludes, and of a dependency."""

    is_open: Line
    concluded: Line
    package: Line


def _field_lines(found: str, level: str) -> FieldLines:
    """The lines that a text of the metadata *found* to be so has, at *level* when
    it leaves the project with no concluded licence."""
    text = f"%(field)s: {found}; declared as %(expression)s"
    return FieldLines(
        *(
            Line(level=one, template=f"{subject}: {text}{end}", since=_SINCE)
            for one, subject, end in (
                (level, "FILE=%(file)s", ", none concluded"),
                ("INFO", "FILE=%(file)s", ""),
                ("INFO", "PACKAGE=%(package)s", ", none concluded"),
            )
        )
    )


NOTICE_FIELD_LINES: Final = _field_lines(
    "only a notice or fragment of %(nearest)s", "INFO"
)
TIE_FIELD_LINES: Final = _field_lines(
    "matches several licences alike (%(licences)s)", "INFO"
)
SEVERAL_TEXTS_FIELD_LINES: Final = _field_lines(
    "holds several licences (%(licences)s)", "WARNING"
)
