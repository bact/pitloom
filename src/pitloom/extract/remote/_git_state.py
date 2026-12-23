# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Git fetch resolved, as the SBOM states it: the
:class:`~pitloom.core.git_state.GitState` of one checkout, every text of it
without a credential.

The URL cloned may hold user information (typed, or set by the server's
redirect) and a path the server chose; a branch, tag or folder name is the
repository's own text.

See also: :mod:`pitloom.extract.remote.git` (the fetch) and
:mod:`pitloom.assemble.spdx3.provenance_git` (the values written).
"""

from __future__ import annotations

import re
from urllib.parse import SplitResult, unquote, unquote_plus, urlsplit

from pitloom.core.asked_address import (
    asked_target,
    asked_text,
    masked_folder,
    without_credentials,
)
from pitloom.core.git_state import GitState
from pitloom.core.internal_error import InternalError
from pitloom.extract.remote.git_url import GitPage, GitTarget

__all__ = ["git_state_of", "ignored_version", "same_repository"]

#: A commit id as ``git rev-parse`` prints it: SHA-1 or SHA-256.
_COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_DEFAULT_PORTS = {"http": 80, "https": 443}


def _place(url: str) -> tuple[str, int | None, list[str]]:
    """The host, port (a default one as ``None``) and decoded path parts
    (without a trailing ``/`` or ``.git``) of *url*, whose port is a
    number."""
    parts: SplitResult = urlsplit(url)
    port = parts.port
    if port == _DEFAULT_PORTS.get(parts.scheme):
        port = None
    path = parts.path.rstrip("/").removesuffix(".git").rstrip("/")
    return parts.hostname or "", port, [unquote(part) for part in path.split("/")]


def same_repository(asked: str, read: str) -> bool:
    """Whether two URLs name one repository: the same host, port and path,
    whatever the scheme (``http`` to ``https``), the user information, the
    percent-encoding, a trailing ``/`` or the ``.git`` a server adds
    (GitLab's ``project`` to ``project.git``)."""
    return _place(asked) == _place(read)


def ignored_version(url: str, page: GitPage) -> str | None:
    """The ``version`` of an Azure DevOps address when it names no branch,
    tag or commit and the default branch is read, as written but for what
    the run record may not hold
    (:func:`~pitloom.core.asked_address.asked_text`); else ``None``. The
    first one with a value, as the page is read
    (:func:`urllib.parse.parse_qs`)."""
    if not page.version_ignored:
        return None
    pairs = (part.partition("=") for part in urlsplit(url.strip()).query.split("&"))
    versions = (v for key, _, v in pairs if v and unquote_plus(key) == "version")
    return asked_text(next(versions))


def git_state_of(
    url: str,
    resolved: tuple[str, GitPage, GitTarget],
    commit: str,
    subdir: str,
) -> GitState:
    """The state of the checkout of *url*: *resolved* is the URL cloned, the
    page read and what it named; *commit* what was checked out, *subdir* the
    folder read.

    The address is kept as asked for when the server moved the repository
    (:func:`same_repository`) or a revision it names is not the commit read:
    a version that names none (:func:`ignored_version`), or the id of an
    annotated tag, which git reads as the commit it marks.

    Raises:
        pitloom.core.internal_error.InternalError: *commit* is no full
            commit id.
    """
    clone_url, page, target = resolved
    if _COMMIT_ID.fullmatch(commit) is None:
        raise InternalError("git named no full commit id")
    asked_ref = None
    if target.ref:
        kind = "tags" if target.tag else "heads"
        asked_ref = without_credentials(f"refs/{kind}/{target.ref}")
    version = ignored_version(url, page)
    if target.commit is not None and target.commit.lower() != commit:
        version = target.commit
    moved = not same_repository(page.repo_url, clone_url)
    return GitState(
        repository=asked_target(clone_url),
        commit=commit,
        asked_ref=asked_ref,
        commit_asked=target.commit is not None,
        subdir=masked_folder(subdir),
        asked_target=asked_target(url) if moved or version is not None else None,
        asked_revision=version,
    )
