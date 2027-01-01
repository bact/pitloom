# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one line that counts the dependencies whose licence is left open.

See also: :mod:`pitloom.messages._dependency` (the other lines of a dependency) and
:mod:`pitloom.messages.licences` (the lines that name each, most with ``-v`` only).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._summary import Summary
from pitloom.messages._surface import Twins

_TOPIC: Final = "licence-conflicts"
_TEXT: Final = "licence left open for %(dependencies_open)s"

#: What the library and the hook say, and the command line with ``-v``.
OPEN_LICENCES_COUNTED: Final = Summary(
    template=_TEXT,
    meaning="How many dependencies have a licence that the SBOM declares and none "
    "that it concludes, as two of their sources differ (in conflict), or as a licence "
    "file is in words of its own, changed, of several licences or not read. Said once "
    "a run, after the dependencies; not of a dependency that states no licence, or "
    "only one that is no SPDX licence (Proprietary).",
    topic=_TOPIC,
)
OPEN_LICENCES_HINTED: Final = Summary(
    template=f"{_TEXT}; -v names each",
    meaning="The same on the command line: with -v a line names each of them.",
    topic=_TOPIC,
)
OPEN_LICENCES: Final = Twins(
    cli=OPEN_LICENCES_HINTED, library=OPEN_LICENCES_COUNTED, hook=OPEN_LICENCES_COUNTED
)

SUMMARIES: Final = (OPEN_LICENCES_COUNTED, OPEN_LICENCES_HINTED)
