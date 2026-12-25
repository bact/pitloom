# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed package whose own metadata file cannot be used:
``installed-metadata-unusable/package``, its line and the problems it names.

See also: :mod:`pitloom.messages._installed_package_say` (the helper),
:mod:`pitloom.messages._metadata_dynamic` (the family's entry for the
``.dist-info`` in a project directory) and
:mod:`pitloom.extract.env_left_out` (``loom env``, which says it).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

#: Why an installed package is not in ``pipdeptree``'s list
#: (:data:`PACKAGE_LEFT_OUT_LINE`'s ``why``): a closed table.
METADATA_NOT_UTF8: Final = "not UTF-8"
METADATA_REFUSED: Final = "could not be opened"
METADATA_ABSENT: Final = "no such file"
METADATA_NO_NAME: Final = "names no package"
METADATA_OVER_CAP: Final = "cause not known, headers read up to the cap only"
PACKAGE_PROBLEMS: Final = (
    METADATA_NOT_UTF8,
    METADATA_REFUSED,
    METADATA_ABSENT,
    METADATA_NO_NAME,
    METADATA_OVER_CAP,
)

#: One installed package ``pipdeptree`` left out for its metadata file.
PACKAGE_LEFT_OUT_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: metadata of an installed package: %(why)s; "
    "the package is left out",
)

INSTALLED_METADATA_UNUSABLE_PACKAGE: Final = Message(
    code="installed-metadata-unusable/package",
    condition="unusable",
    lines=(PACKAGE_LEFT_OUT_LINE,),
    summary="A package installed in the environment 'loom env' describes has a "
    "metadata file (METADATA of its .dist-info, PKG-INFO of its .egg-info) "
    "whose headers are not UTF-8 or name no package, that could not be opened, "
    "or that is not there. pipdeptree, which lists the environment, passes over "
    "such a package and does not say so. A package it does not list whose headers "
    "are over the cap of Pitloom (16 MiB, 10000 headers) is named too: Pitloom "
    "reads them up to there, and when nothing is wrong in that part it does not "
    "know why the package is not listed.",
    did="Left the package and its dependency relationships out of the SBOM, and "
    "went on: a package that only it requires is listed under the root. The root "
    "package's provenance has a source outcome (failed) for each such file.",
    effect="thinner",
    actor="user",
    advice="Tell the user which installed package is not in the SBOM: the "
    "directory in the line names it. They reinstall it, or remove that one if "
    "it is left from an uninstall, and run again. Do not reinstall or delete "
    f"it for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (INSTALLED_METADATA_UNUSABLE_PACKAGE,)
