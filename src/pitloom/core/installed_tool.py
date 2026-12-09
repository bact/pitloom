# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``Tool`` of a claim: a library by the name and version installed."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

__all__ = ["installed_tool"]


def installed_tool(distribution: str) -> str:
    """The ``Tool`` text for the library *distribution*, which did the work
    of a claim: ``<name> <version>`` as installed (``fickling 0.1.3``), or
    the name alone when it is importable with no distribution metadata."""
    try:
        return f"{distribution} {version(distribution)}"
    except PackageNotFoundError:
        return distribution
