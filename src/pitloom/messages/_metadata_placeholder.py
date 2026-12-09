# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project whose version is stated only as the placeholder ``UNKNOWN``
(``project-version-missing``): an ``INFO`` decision, said once when no
other source gives a version.

See also: :mod:`pitloom.messages.metadata` (the public names),
:mod:`pitloom.core.placeholder_words` (the placeholder words).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import Line, Message

#: The version stated only as the placeholder, in the first file named.
VERSION_PLACEHOLDER_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: version stated as the placeholder UNKNOWN; "
    "the SBOM states no version",
)

PROJECT_VERSION_MISSING: Final = Message(
    code="project-version-missing",
    condition="missing",
    lines=(VERSION_PLACEHOLDER_LINE,),
    summary="The project states its version only as UNKNOWN, the word "
    "legacy setuptools writes for a missing one, in setup.py, setup.cfg, "
    "[tool.poetry], an sdist's PKG-INFO or pyproject.toml, a wheel's "
    "METADATA or a .dist-info or .egg-info beside the project, and no other "
    "source gives a version. The line names the first such file.",
    did="Wrote no version, and so no PURL, for the package: UNKNOWN is no "
    "version. Another source's version, when one is read, is written "
    "instead, with no line.",
    effect="none",
    actor="none",
    advice="Nothing to do: the SBOM states what the project holds, no "
    "version, and a check that needs a component version reports it "
    "missing. A real version set in the project is written in the next SBOM.",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (PROJECT_VERSION_MISSING,)
