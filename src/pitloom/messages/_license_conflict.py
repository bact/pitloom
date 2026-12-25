# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The lines for an SPDX license expression beside ``License ::`` classifiers
(``license-conflict``).

See also: :mod:`pitloom.messages.licence_conflicts` (the public names),
:mod:`pitloom.messages._license_file_conflict` (a licence file that differs)
and :mod:`pitloom.extract._license_root_list` (what says it).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

_BOTH: Final = (
    "an SPDX license expression and License :: classifiers both state a licence; "
    "kept the expression, dropped the classifiers (PEP 639 transitional state)"
)
#: The pyproject.toml declaring both, of the same licence, of one with an
#: exception, or of licences that Pitloom cannot compare.
CONFLICT_LINE: Final = Line(level="WARNING", template=f"FILE=%(file)s: {_BOTH}")
#: The same for a dependency, *package*, by its metadata; never of the same
#: licence, which its maintainers alone would have to tidy.
PACKAGE_CONFLICT_LINE: Final = Line(
    level="WARNING", template=f"PACKAGE=%(package)s: {_BOTH}", since="0.26.0"
)

_DIFFERS: Final = (
    "the SPDX license expression %(expression)s does not name the licence of "
    "the classifiers %(classifiers)s; kept the expression, dropped the classifiers"
)
#: The same, where *classifiers* name licences that *expression* does not.
CONFLICT_DIFFERS_LINE: Final = Line(
    level="WARNING", template=f"FILE=%(file)s: {_DIFFERS}", since="0.26.0"
)
#: The same for a dependency, *package*, by its metadata.
PACKAGE_CONFLICT_DIFFERS_LINE: Final = Line(
    level="WARNING", template=f"PACKAGE=%(package)s: {_DIFFERS}", since="0.26.0"
)

LICENSE_CONFLICT: Final = Message(
    code="license-conflict",
    condition="conflict",
    lines=(
        CONFLICT_LINE,
        PACKAGE_CONFLICT_LINE,
        CONFLICT_DIFFERS_LINE,
        PACKAGE_CONFLICT_DIFFERS_LINE,
    ),
    summary="An SPDX license expression (PEP 639: project.license, or "
    "License-Expression in core metadata) stands beside License :: trove "
    "classifiers, which PEP 639 forbids and pyproject-metadata refuses. A "
    "project moving to PEP 639 often declares both. The line that names the "
    "classifiers: they name licences that the expression does not. The other "
    "line: they name the same licence, the same without an exception "
    "(GPL-2.0-or-later WITH Classpath-exception-2.0), or one that Pitloom "
    "cannot compare (LicenseRef-Acme beside the BSD one). PACKAGE= for a "
    "dependency, which has no line for the same licence.",
    did="Left the License :: classifiers out; the SBOM states the "
    "expression, and the provenance of the licence names the classifiers "
    "that may state another licence (Note).",
    effect="none",
    actor="user",
    advice="Tell the user that the SBOM states project.license and leaves "
    "out the License :: classifiers, as PEP 639 asks; the line goes once "
    "they remove the classifiers from pyproject.toml. Where the line names the "
    "classifiers, ask first which licence is right: one is out of date. For an "
    "expression Pitloom cannot compare, ask whether both are the same. For a "
    "dependency, its maintainers correct it. Do not edit the project for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since="0.25.0",
)

ENTRIES: Final = (LICENSE_CONFLICT,)
