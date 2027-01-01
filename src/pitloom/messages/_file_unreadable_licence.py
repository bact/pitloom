# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line of a licence file of the main package that could not be read: it
leaves no licence concluded.

See also: :mod:`pitloom.messages._file_unreadable` (the entry it is of) and
:mod:`pitloom.messages._file_unreadable_warning` (what says it).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._field_tables import NO_LICENCE
from pitloom.messages._types import Line

#: One the system refused, or a link to nothing.
LICENSE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: could not read the licence file; "
    f"%(failure)s; {NO_LICENCE}",
    since="0.26.1",
)
