# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line that counts the dependencies whose licence is left open, and with ``-v``
those that name each.

See also: :mod:`pitloom.messages._dependency` (the other lines of a dependency) and
:mod:`pitloom.messages.licences` (those that say why, most with ``-v`` only).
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
    "that it concludes, whatever the reason, and for how many of them that is because "
    "two of their sources differ (in conflict). Said once a run, after the "
    "dependencies; not of a dependency for which no licence is stated, "
    "or only Proprietary with no licence file.",
    topic=_TOPIC,
)
OPEN_LICENCES_HINTED: Final = Summary(
    template=f"{_TEXT}; -v names each",
    meaning="The same on the command line: with -v a line names each of them.",
    topic=_TOPIC,
)
#: With ``-v``, one line for each dependency counted, before the count.
OPEN_LICENCE_OF: Final = Summary(
    template="PACKAGE=%(package)s: licence left open",
    meaning="With -v: a dependency that the count after these lines counts. Where a "
    "line says why, it stands before these; a value that names no SPDX licence (BSD), "
    "with no licence file, has none.",
    topic=_TOPIC,
)
OPEN_LICENCES: Final = Twins(
    cli=OPEN_LICENCES_HINTED, library=OPEN_LICENCES_COUNTED, hook=OPEN_LICENCES_COUNTED
)

SUMMARIES: Final = (OPEN_LICENCES_COUNTED, OPEN_LICENCES_HINTED, OPEN_LICENCE_OF)
