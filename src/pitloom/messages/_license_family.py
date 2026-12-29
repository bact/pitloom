# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line for two sources of which one names only a family of licences
(``BSD License``) and the other a licence of it (``license-ambiguous/family``).

See also: :mod:`pitloom.messages.licences` (the public names),
:mod:`pitloom.messages._license_family_say` (the helpers that say it) and
:mod:`pitloom.extract._license_family` (the rule).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import Line, Message

_FAMILY: Final = (
    "%(license)s names only a family of licences; used %(expression)s, a "
    "licence of it, from another source"
)
#: Two sources of a project's metadata.
PROJECT_FAMILY_LINE: Final = Line(
    level="INFO", template=f"DIR=%(dir)s: %(field)s: {_FAMILY}"
)
#: The same for an sdist: its ``PKG-INFO`` and its ``pyproject.toml``.
SDIST_FAMILY_LINE: Final = Line(
    level="INFO", template=f"ARCHIVE=%(archive)s: %(field)s: {_FAMILY}"
)
#: Two references of a model to one dataset.
_DATASET: Final = f"DATASET=%(dataset)s FIELD=%(dataset_field)s: {_FAMILY}"
DATASET_FAMILY_LINE: Final = Line(level="INFO", template=f"FILE=%(file)s {_DATASET}")
#: The same, for a model with no file, named by its name.
MODEL_DATASET_FAMILY_LINE: Final = Line(
    level="INFO", template=f"MODEL=%(model)s {_DATASET}"
)

LICENSE_FAMILY: Final = Message(
    code="license-ambiguous/family",
    condition="ambiguous",
    lines=(
        PROJECT_FAMILY_LINE,
        SDIST_FAMILY_LINE,
        DATASET_FAMILY_LINE,
        MODEL_DATASET_FAMILY_LINE,
    ),
    summary="One source of a project's or a dataset's licence names only a "
    "family of licences (BSD License, the trove classifier's name) and "
    "another names a licence of it (BSD-3-Clause), by LicenseID's families: "
    "setup.py and setup.cfg, the declared metadata and an installed "
    ".dist-info or .egg-info, an sdist's PKG-INFO and its pyproject.toml, or "
    "two references of a model to one dataset.",
    did="Recorded the licence of the family, whichever source is read "
    "first. The provenance has the family's name too, as a claim of its "
    "own. No conflict is recorded. A licence outside the family is a conflict.",
    effect="none",
    actor="none",
    advice="Nothing to do: the two sources agree, and the SBOM states the "
    "one that says which licence it is.",
    subject_key="DIR",
    since="0.26.0",
)

ENTRIES: Final = (LICENSE_FAMILY,)
