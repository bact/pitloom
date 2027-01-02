# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The shared flags that steer how licences are read.

See also: :mod:`pitloom.cli.parser` (the parent parser they join) and
:mod:`pitloom.core.licence_settings` (the settings).
"""

from __future__ import annotations

import argparse

from pitloom.core.licence_settings import LICENSE_VARIANTS

__all__ = ["add_licence_arguments"]


def add_licence_arguments(parser: argparse.ArgumentParser) -> None:
    """Add ``--license-variant`` and ``--read-dependency-license-files``."""
    parser.add_argument(
        "--license-variant",
        choices=sorted(LICENSE_VARIANTS),
        default=None,
        help=(
            "The variant to conclude for a GNU-style licence when nothing "
            "states one: for GPL-2.0, 'only' gives GPL-2.0-only, 'or-later' "
            "gives GPL-2.0-or-later and 'none' keeps GPL-2.0. A declared "
            "licence never changes, and a variant that is stated wins. Defers "
            "to [tool.pitloom] license-variant ('only' by default) when "
            "omitted."
        ),
    )
    parser.add_argument(
        "--read-dependency-license-files",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Read an installed dependency's own licence files also when its "
            "metadata states an SPDX licence, and compare them: about 0.05 s "
            "of CPU time for each. With --no-read-dependency-license-files "
            "they are read only when the metadata names no SPDX licence. "
            "Defers to [tool.pitloom] read-dependency-license-files (on by "
            "default) when omitted."
        ),
    )
