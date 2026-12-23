# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Git address resolved to: the repository cloned, the commit read
and what of it was asked for.

:class:`GitState` is format-neutral: the Git fetch
(:func:`pitloom.extract.remote.git.fetch_git_project`) makes it, the
generators pass it on, and the SPDX 3 assembler writes it on the element
the SBOM describes and in the run record
(:mod:`pitloom.assemble.spdx3.provenance_git`). A local target has none.

See also: :mod:`pitloom.core.acquisition` (a file of a package index).
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["GitState"]


@dataclass(frozen=True)
class GitState:
    """A repository fetched by its address, no value holding a credential.

    Attributes:
        repository: The URL cloned, after the server's redirects.
        commit: The commit checked out, in full (lower-case hex).
        asked_ref: The branch or tag the address named, in full
            (``refs/heads/<branch>``, ``refs/tags/<tag>``); ``None`` when it
            named none.
        commit_asked: Whether the address named the commit itself.
        subdir: The folder read, relative to the repository's root; empty
            for the root.
        asked_target: The address asked for, when the SBOM differs from it;
            else ``None``.
        asked_revision: The revision the address named, when another was
            read; else ``None``.
    """

    repository: str
    commit: str
    asked_ref: str | None = None
    commit_asked: bool = False
    subdir: str = ""
    asked_target: str | None = None
    asked_revision: str | None = None

    @property
    def default_branch(self) -> bool:
        """Whether the address named no revision, so the repository's
        default branch was read."""
        return self.asked_ref is None and not self.commit_asked
