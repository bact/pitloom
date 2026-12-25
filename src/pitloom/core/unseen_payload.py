# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a file scan did not see of a package's files: with any, the package
has no hash, since one over the rest would not be the package's.

See also: :func:`pitloom.core._models_wheel.get_wheel_files` (fills one),
:mod:`pitloom.core._models_wheel_clone` (what a Git URL's clone leaves out)
and :attr:`pitloom.core.project.ProjectMetadata.unseen_payload`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Final

from pitloom.core.claim import (
    KIND_ARTIFACT_CONTENT,
    OUTCOME_FAILED,
    OUTCOME_REFUSED,
    REASON_DIR_UNLISTABLE,
    REASON_FILE_UNREADABLE,
    Outcome,
    SourceOutcome,
    SourceRef,
)
from pitloom.core.claim.outcome_names import REASON_OUTSIDE_PROJECT

__all__ = ["OUTSIDE_LABEL", "UnseenPayload", "collected_payload", "collecting"]

#: The source of the outcome of the files outside a repository. It names no
#: path: such a path is the host's.
OUTSIDE_LABEL: Final = "files outside the project"


@dataclass
class UnseenPayload:
    """The *files* that could not be read and the *directories* that could
    not be listed, relative to the project, and whether files *outside* the
    repository of a Git URL were left out. True when there is any."""

    files: set[str] = field(default_factory=set)
    directories: set[str] = field(default_factory=set)
    outside: bool = False
    #: Whether the build backend is known to leave out every file under a
    #: directory, which then costs no hash; ``None`` when it cannot tell.
    excludes: Callable[[str], bool] | None = field(
        default=None, compare=False, repr=False
    )

    def __bool__(self) -> bool:
        return bool(self.files or self.directories or self.outside)

    def outcomes(self) -> tuple[SourceOutcome, ...]:
        """One ``failed`` outcome per file and directory, and one ``refused``
        for the files outside the project, however many."""
        found: list[tuple[str, Outcome, str]] = [
            (path, OUTCOME_FAILED, REASON_FILE_UNREADABLE)
            for path in sorted(self.files)
        ]
        found += [
            (path, OUTCOME_FAILED, REASON_DIR_UNLISTABLE)
            for path in sorted(self.directories)
        ]
        if self.outside:
            found.append((OUTSIDE_LABEL, OUTCOME_REFUSED, REASON_OUTSIDE_PROJECT))
        return tuple(
            SourceOutcome(
                source=SourceRef(label=label, kind=KIND_ARTIFACT_CONTENT),
                outcome=outcome,
                reason=reason,
            )
            for label, outcome, reason in found
        )

    def seed(self) -> str | None:
        """What it adds to the seed of the document id
        (:func:`~pitloom.core.models.compute_doc_uuid`): a project with an
        unseen part is not the one without that part. ``None`` for none."""
        if not self:
            return None
        parts = ["unread-files", *sorted(self.files)]
        parts += ["", "unlisted-directories", *sorted(self.directories)]
        parts += ["", "outside"] if self.outside else []
        return "\x00".join(parts)


_COLLECTED: ContextVar[UnseenPayload | None] = ContextVar(
    "pitloom_unseen_payload", default=None
)


@contextmanager
def collecting(unseen: UnseenPayload | None) -> Iterator[None]:
    """Within the block, :func:`collected_payload` is *unseen*: what a build
    backend's discovery, which returns files only, tells what it left out."""
    token = _COLLECTED.set(unseen)
    try:
        yield
    finally:
        _COLLECTED.reset(token)


def collected_payload() -> UnseenPayload | None:
    """The record of the scan that runs in this context, ``None`` when its
    caller writes no hash of the package."""
    return _COLLECTED.get()
