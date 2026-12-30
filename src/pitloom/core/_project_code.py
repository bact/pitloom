# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a file discovery may run the scanned project's own code (a
metadata hook, a ``cmdclass``, an ``attr`` version, a build hook): decided
once, by :func:`project_code`, and handed to each discoverer.

See also: :mod:`pitloom.core._models_wheel_dispatch` (who asks),
:mod:`pitloom.core._models_wheel_clone` (what is said of the settings left
out).
"""

from __future__ import annotations

from enum import Enum

from pitloom.core.clone_mark import in_remote_clone


class ProjectCode(Enum):
    """What a discovery does with the settings that name the project's own
    code."""

    #: Its backend runs what they name.
    RUN = "run"
    #: The same, in a build the user started: a failure of theirs is the build's,
    #: with no second try without them.
    RUN_IN_BUILD = "run-in-build"
    #: They are left out, as nobody allowed a build, and named in a line.
    LEFT_OUT = "left-out"
    #: The same, for a caller that has no option to allow one.
    NOT_OFFERED = "not-offered"
    #: They are left out, as the discovery that ran them failed, and named.
    FAILED = "failed"
    #: They are left out, and matter not to what is read: no line.
    UNUSED = "unused"

    @property
    def runs(self) -> bool:
        """Whether the project's code may run."""
        return self in (ProjectCode.RUN, ProjectCode.RUN_IN_BUILD)


def project_code(*, allowed: bool | None, inside_build: bool = False) -> ProjectCode:
    """What a discovery does with the project's own code: runs it if the user
    *allowed* it (``None``: the caller has no option for it) or it is
    part of their build (*inside_build*), and never that of a Git URL's clone."""
    if in_remote_clone():
        return ProjectCode.LEFT_OUT
    if inside_build:
        return ProjectCode.RUN_IN_BUILD
    if allowed is None:
        return ProjectCode.NOT_OFFERED
    return ProjectCode.RUN if allowed else ProjectCode.LEFT_OUT
