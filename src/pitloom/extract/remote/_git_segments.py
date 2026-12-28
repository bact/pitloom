# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The path parts of a Git page URL that are refused: one that would leave
the checkout or reach its ``.git`` directory.

See also: :mod:`pitloom.extract.remote.git_url` (what the URL names).
"""

from __future__ import annotations

import re

from pitloom.extract.remote._http_errors import remote_error, shown_url
from pitloom.messages.git import GIT_URL_INVALID, GIT_URL_PATH_LINE

__all__ = ["check_segments"]

#: The names of the checkout's ``.git`` directory, as each file system reads
#: one (case-folded, Windows' trailing dots and spaces dropped; its 8.3 short
#: name): the clone's own, which can hold the URL's user information.
#: A name Windows reads as the ``.git`` directory once its stream
#: (``:``...) and its trailing dots and spaces are cut: ``.git`` itself, or
#: an 8.3 short name ``GIT~<n>`` (in any letter case).
_GIT_DIR_NAME = re.compile(r"\.git|git~[0-9]+")


def _names_git_dir(part: str) -> bool:
    """Whether the path part *part* names the ``.git`` directory on some
    file system (:data:`_GIT_DIR_NAME`): ``.git``, ``.GIT``, ``.git.``,
    ``.git ``, ``.git::$DATA``, ``.git:x``, ``GIT~1``; never
    ``.github`` or ``foo.git``."""
    name = part.partition(":")[0].casefold().rstrip(". ")
    return _GIT_DIR_NAME.fullmatch(name) is not None


def check_segments(rest: tuple[str, ...], url: str) -> None:
    """Refuse a segment, percent-decoded, that would walk out of the
    checkout, start outside it or into its ``.git`` directory: one holding
    a ``\\`` or a NUL, or whose parts between the ``/`` it may hold (an
    encoded ``%2F``, as in a branch ``feature%2Fx``) include ``.``, ``..``,
    an empty one (``%2Fetc``) or ``.git`` (:func:`_names_git_dir`)."""
    for segment in rest:
        parts = segment.split("/")
        if (
            "\0" in segment
            or "\\" in segment
            or any(part in {"", ".", ".."} for part in parts)
            or any(_names_git_dir(part) for part in parts)
        ):
            raise remote_error(
                "git.url-invalid",
                GIT_URL_INVALID,
                GIT_URL_PATH_LINE,
                url=shown_url(url),
            )
