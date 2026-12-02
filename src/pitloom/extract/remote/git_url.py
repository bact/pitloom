# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Git URL names: a repository, and maybe a branch and a folder.

People paste the address of the page they were looking at, not a clone URL:
``.../-/tree/main/services/x`` (GitLab, including the instances run by public
bodies), ``.../tree/main/src`` (GitHub), ``.../src/branch/main/cmd`` (Gitea,
Forgejo, Codeberg), ``.../src/main/dir`` (Bitbucket Cloud) and
``.../tree/main/item/dir`` (SourceHut), ``.../+/refs/heads/main/dir``
(Gitiles, Gerrit's code browser). Azure DevOps
(``.../_git/repo?path=/dir&version=GBmain``) and cgit (``.../tree/dir?h=main``;
Launchpad, kernel.org) put the branch in the query. The page syntax is the same
on every host that runs the same software, so no host list is kept: a URL is
read by its path, and the repository is the part before the page marker.

A branch name may hold ``/``, so the split between branch and folder cannot be
read from the URL; :func:`split_ref` takes it from the server's own refs.
Messages quote a URL without its credentials.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import SplitResult, parse_qs, unquote, urlsplit, urlunsplit

from pitloom.core.internal_error import reraise_internal
from pitloom.extract.remote._http_errors import remote_error, shown_url
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.messages.git import (
    GIT_REF_NOT_FOUND,
    GIT_REF_NOT_FOUND_LINE,
    GIT_URL_INVALID,
    GIT_URL_PATH_LINE,
)

__all__ = [
    "ALLOWED_SCHEMES",
    "GitPage",
    "GitTarget",
    "HUB_GIT_AREAS",
    "HUB_HOST_PATTERN",
    "is_git_url",
    "is_hub_model_url",
    "is_unsupported_remote_url",
    "parse_git_page",
    "repository_name",
    "scheme_allowed",
    "split_ref",
]

#: The URL schemes a repository is fetched over, and a redirect may lead to:
#: a server that redirects to ``file:`` or ``ssh:`` is not followed.
ALLOWED_SCHEMES = frozenset({"http", "https"})

#: Page markers, as path-segment sequences, with the kind of ref the page
#: names (``None``: the page does not say) and whether it is a file page.
_MARKERS: tuple[tuple[tuple[str, ...], str | None, bool], ...] = (
    (("-", "tree"), None, False),  # GitLab
    (("-", "blob"), None, True),
    (("-", "raw"), None, True),
    (("-", "commits"), None, False),
    (("src", "branch"), "branch", False),  # Gitea, Forgejo, Codeberg
    (("src", "tag"), "tag", False),
    (("src", "commit"), "commit", False),
    (("raw", "branch"), "branch", True),  # Gitea raw file
    (("raw", "tag"), "tag", True),
    (("raw", "commit"), "commit", True),
    (("tree",), None, False),  # GitHub, SourceHut
    (("blob",), None, True),
    (("raw",), None, True),  # GitHub, Bitbucket Cloud raw file
    (("src",), None, False),  # Bitbucket Cloud
    (("commits", "branch"), "branch", False),
    (("commits", "tag"), "tag", False),
    (("commits",), None, False),
    (("branch",), "branch", False),
    (("log",), None, False),  # SourceHut
)

#: A commit id given as a ref: the full 40 (SHA-1) or 64 (SHA-256) hex digits,
#: which is what a server's page URL holds and what a server can be asked for.
_COMMIT = re.compile(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}")

#: SourceHut (owners are ``~name``) puts ``item`` between the ref and the path.
_SOURCEHUT_ITEM = "item"

#: Hosts whose URLs are models, not Git repositories (``huggingface.co``, its
#: ``www.`` form and the ``hf.co`` short name), any case.
HUB_HOST_PATTERN = r"(?:www\.)?(?:huggingface|hf)\.co"
_HF_HOST = re.compile(HUB_HOST_PATTERN, re.IGNORECASE)

#: The first path segment of a Hugging Face URL that is a Git repository, not a
#: model: a Space, or a dataset.
HUB_GIT_AREAS = frozenset({"spaces", "datasets"})


def is_git_url(source: str) -> bool:
    """Whether *source* is an ``http`` or ``https`` URL of a Git repository or
    of one of its web pages: any such URL that is not a Hugging Face model
    one. A Hugging Face Space or dataset (``/spaces/...``, ``/datasets/...``)
    is a Git repository, a model is read by :func:`read_huggingface`.

    Only the scheme, host and, for Hugging Face, the first path segment are
    read; the server decides whether it is a repository. A local path is
    never one, nor is a bare ``owner/name``.
    """
    text = source.strip()
    if not text.lower().startswith(("http://", "https://")):
        return False
    try:
        parts = urlsplit(text)
        host = parts.hostname or ""
    except ValueError as exc:
        reraise_internal(exc)
        return False
    if not host:
        return False
    if _HF_HOST.fullmatch(host) is None:
        return True
    area = parts.path.lstrip("/").split("/", 1)[0].lower()
    return area in HUB_GIT_AREAS


def is_hub_model_url(source: str) -> bool:
    """Whether *source* is an ``http`` or ``https`` URL on a Hugging Face host
    that is no Git repository (:func:`is_git_url`): a model's, whether its
    path names one (``owner/name``) or not, so that a malformed one is
    refused as a Hugging Face URL, not taken for a local path."""
    text = source.strip()
    if not text.lower().startswith(("http://", "https://")):
        return False
    try:
        host = urlsplit(text).hostname or ""
    except ValueError as exc:
        reraise_internal(exc)
        return False
    return _HF_HOST.fullmatch(host) is not None and not is_git_url(text)


def scheme_allowed(url: str) -> bool:
    """Whether *url* is of a scheme a repository is fetched over
    (:data:`ALLOWED_SCHEMES`)."""
    try:
        return urlsplit(url).scheme.lower() in ALLOWED_SCHEMES
    except ValueError as exc:
        reraise_internal(exc)
        return False


#: A URL of any scheme (two or more characters, so a Windows drive is none).
_ANY_URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]+://")

#: An scp-style Git address, ``user@host:path``.
_SCP_ADDRESS = re.compile(r"[\w.-]+@[\w.-]+:(?![/\\])\S+")


def is_unsupported_remote_url(source: str) -> bool:
    """Whether *source* is a remote address Pitloom does not fetch: a URL of a
    scheme other than http(s) (``ssh://``, ``git://``, ``file://``), or an
    scp-style ``user@host:path``. Told apart so the user is told, not given
    a "directory not found". A Hugging Face URL is neither.
    """
    text = source.strip()
    if is_git_url(text) or _HF_HOST.search(text):
        return False
    return bool(_ANY_URL.match(text) or _SCP_ADDRESS.fullmatch(text))


def is_unfetchable_remote(source: str) -> bool:
    """Whether *source* is a remote address Pitloom cannot fetch
    (:func:`is_unsupported_remote_url`) and no local path of that name exists.

    The one rule ``loom model``, ``loom project`` and ``loom generate`` share,
    so all three refuse such an address alike; a file or folder literally
    named like one is still read.
    """
    return is_unsupported_remote_url(source) and not os.path.exists(source)


@dataclass(frozen=True)
class GitPage:
    """A pasted URL, read by its path.

    ``rest`` holds the segments after the page marker (the branch or tag,
    then the folder or file), already percent-decoded; it is empty for a
    plain repository URL. ``plain_url`` is the whole URL as a repository, for
    when the marker proves to be part of the repository's own path.
    ``sourcehut`` marks a SourceHut ``tree`` or ``log`` page, whose ``rest`` puts an
    ``item`` segment between the ref and the path; a ``~owner`` ``tree`` page
    with no such segment is read like any other host's.
    """

    repo_url: str
    rest: tuple[str, ...] = ()
    is_file: bool = False
    #: Whether a query or fragment was cut from the URL.
    cut: bool = False
    #: ``"branch"``, ``"tag"`` or ``"commit"`` when the page says which.
    kind: str | None = None
    plain_url: str = ""
    sourcehut: bool = False
    #: Whether the ref is in the query (Azure DevOps, cgit): then ``rest`` is
    #: the folder alone, and ``ref`` is the branch, tag or commit, empty for
    #: the default branch.
    query_style: bool = False
    ref: str = ""
    #: Whether an Azure DevOps ``version`` named no branch, tag or commit
    #: (``GB``, ``GT`` or ``GC`` prefix) and the default branch is read.
    version_ignored: bool = False

    @property
    def repo_name(self) -> str:
        """The repository's last path segment, without ``.git``."""
        return repository_name(self.repo_url)


def repository_name(url: str) -> str:
    """The name of the repository at the clone URL *url*: its last path
    segment, without ``.git``; ``""`` for a URL with no path."""
    parts = [p for p in urlsplit(url).path.split("/") if p]
    return parts[-1].removesuffix(".git") if parts else ""


@dataclass(frozen=True)
class GitTarget:
    """What to check out: a branch, tag or commit, and a folder below it.

    ``file`` is the file a file page named, so a page that names a folder
    under a file marker is still read as that folder.
    """

    ref: str | None = None
    commit: str | None = None
    subdir: str = ""
    tag: bool = False
    file: str = ""


def parse_git_page(url: str) -> GitPage:
    """The repository *url* names, and the branch and folder of a page URL.

    A URL whose last path segment ends in ``.git`` is a repository whatever
    its path holds.

    Raises:
        RemoteSourceError: ``git.url-invalid``, a ``..`` or ``.`` segment
            after the marker.
    """
    parts = urlsplit(url.strip())
    cut = bool(parts.query or parts.fragment)
    raw = [s for s in parts.path.split("/") if s]
    plain = urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), "", ""))
    if raw and raw[-1].endswith(".git"):
        return GitPage(plain, cut=cut, plain_url=plain)
    queried = _query_page(parts, raw, plain, url) or _gitiles_page(
        parts, raw, plain, url
    )
    if queried is not None:
        return queried
    # GitLab's ``-`` is unambiguous (a group may be called ``src`` or
    # ``tree``): its markers are looked for first, the others by position.
    gitlab = tuple(m for m in _MARKERS if m[0][0] == "-")
    for markers in (gitlab, _MARKERS):
        found = _find_marker(raw, markers)
        if found is None:
            continue
        index, (marker, kind, is_file) = found
        rest = tuple(unquote(s) for s in raw[index + len(marker) :])
        _check_segments(rest, url)
        sourcehut = (
            raw[0].startswith("~")
            and marker in {("tree",), ("log",)}
            and _SOURCEHUT_ITEM in rest[1:]
        )
        repo = _with_path(parts, raw[:index])
        return GitPage(repo, rest, is_file, cut, kind, plain, sourcehut)
    return GitPage(plain, cut=cut, plain_url=plain)


#: cgit's page names, which put the ref in the query (``h`` or ``id``).
_CGIT_PAGES = frozenset({"tree", "plain", "log", "commit", "diff", "about"})

#: Azure DevOps' ``version`` prefixes: branch, tag, commit.
_AZURE_VERSIONS = {"GB": "branch", "GT": "tag", "GC": "commit"}


def _query_page(
    parts: SplitResult, raw: list[str], plain: str, url: str
) -> GitPage | None:
    """The page of a host that puts the ref in the query string, or ``None``
    for any other URL: Azure DevOps (``_git/<repo>?path=...&version=GB<ref>``)
    and cgit (``<repo>/tree/<folder>?h=<ref>``, ``?id=<ref>``). The query
    wins: a cgit folder may be called ``src`` or ``tree``. A GitLab or Gitea
    marker in the path means the query is stray."""
    query = parse_qs(parts.query)
    if "_git" in raw[1:-1]:
        index = raw.index("_git", 1)
        version = (query.get("version") or [""])[0]
        kind = _AZURE_VERSIONS.get(version[:2])
        path = (query.get("path") or [""])[0]
        if not (path or kind):
            return None
        return GitPage(
            _with_path(parts, raw[: index + 2]),
            _segments(path.split("/"), url, decoded=True),  # parse_qs decoded it
            kind=kind,
            plain_url=plain,
            query_style=True,
            ref=version[2:] if kind else "",
            version_ignored=bool(version) and kind is None,
        )
    ref = (query.get("h") or query.get("id") or [""])[0]
    if not ref or _is_forge_path(raw):
        return None
    for index in range(1, len(raw)):
        if raw[index] in _CGIT_PAGES:
            return GitPage(
                _with_path(parts, raw[:index]),
                _segments(raw[index + 1 :], url),
                plain_url=plain,
                query_style=True,
                ref=ref,
            )
    return None


def _is_forge_path(raw: list[str]) -> bool:
    """Whether the path carries a forge's own unambiguous page marker (GitLab's
    ``-``, Gitea's ``src|raw/branch|tag|commit``), so a ``?h=`` or ``?id=`` after it
    is a stray query, not cgit's."""
    return any(
        entry[0][0] in {"-", "src", "raw"}
        and len(entry[0]) == 2
        and _find_marker(raw, (entry,)) is not None
        for entry in _MARKERS
    )


def _gitiles_page(
    parts: SplitResult, raw: list[str], plain: str, url: str
) -> GitPage | None:
    """The page of a Gitiles server (``<repo>/+/<ref>/<path>``, the ref in full
    as ``refs/heads/<branch>`` or ``refs/tags/<tag>``, or short), or ``None``."""
    if "+" not in raw[1:-1]:
        return None
    index = raw.index("+", 1)
    rest = _segments(raw[index + 1 :], url)
    kind = None
    if rest[:2] in {("refs", "heads"), ("refs", "tags")}:
        kind = "branch" if rest[1] == "heads" else "tag"
        rest = rest[2:]
    if not rest:
        return None
    return GitPage(_with_path(parts, raw[:index]), rest, kind=kind, plain_url=plain)


def _with_path(parts: SplitResult, segments: list[str]) -> str:
    """The URL of *parts* with the path *segments* and no query."""
    return urlunsplit((parts.scheme, parts.netloc, "/" + "/".join(segments), "", ""))


def _segments(raw: list[str], url: str, *, decoded: bool = False) -> tuple[str, ...]:
    """The non-empty segments of *raw*, percent-decoded unless *decoded*."""
    rest = tuple(s if decoded else unquote(s) for s in raw if s)
    _check_segments(rest, url)
    return rest


def _find_marker(
    raw: list[str], markers: tuple[tuple[tuple[str, ...], str | None, bool], ...]
) -> tuple[int, tuple[tuple[str, ...], str | None, bool]] | None:
    """The first page marker of *markers* in the path segments *raw*, from
    index 2 (an owner and a repository come first), with its index."""
    for index in range(2, len(raw)):
        for entry in markers:
            size = len(entry[0])
            if tuple(raw[index : index + size]) == entry[0] and index + size < len(raw):
                return index, entry
    return None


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


def _check_segments(rest: tuple[str, ...], url: str) -> None:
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


def split_ref(page: GitPage, refs: Mapping[str, frozenset[str]]) -> GitTarget:
    """The branch or tag (or commit) and the folder a page URL names, from
    *refs*, the repository's branch and tag names, each with its kinds
    (``"branch"``, ``"tag"``): the longest leading run of segments that is a
    ref wins. A name that is both a branch and a tag is the kind the page
    names (a ``src/tag`` page: the tag), else the branch. A file page names
    the folder holding the file, and that file as ``file``. On a SourceHut
    page a ref is followed by ``item`` or by nothing, and that ``item`` is
    not part of the folder.

    Raises:
        RemoteSourceError: ``git.ref-not-found``, the leading segments are no
            ref and not a full commit id.
    """
    if page.query_style:
        return _queried_target(page, refs)
    rest = list(page.rest)
    if not rest:
        return GitTarget()
    for size in range(len(rest), 0, -1):
        name = "/".join(rest[:size])
        kinds = refs.get(name)
        path = _after_ref(page, rest, size)
        if kinds and path is not None:
            folder, file = _folder(path, page.is_file)
            return GitTarget(
                ref=name,
                subdir=folder,
                tag="tag" in kinds and (page.kind == "tag" or "branch" not in kinds),
                file=file,
            )
    first = rest[0]
    path = _after_ref(page, rest, 1)
    if _COMMIT.fullmatch(first) and path is not None:
        folder, file = _folder(path, page.is_file)
        return GitTarget(commit=first, subdir=folder, file=file)
    if page.sourcehut:
        end = rest.index(_SOURCEHUT_ITEM) if _SOURCEHUT_ITEM in rest else len(rest)
        first = "/".join(rest[: max(end, 1)])
    raise _ref_not_found(page, first)


def _ref_not_found(page: GitPage, ref: str) -> RemoteSourceError:
    """``git.ref-not-found``: *page*'s repository has no branch or tag *ref*."""
    return remote_error(
        "git.ref-not-found",
        GIT_REF_NOT_FOUND,
        GIT_REF_NOT_FOUND_LINE,
        url=shown_url(page.repo_url),
        ref=ref,
    )


def _queried_target(page: GitPage, refs: Mapping[str, frozenset[str]]) -> GitTarget:
    """The target of a page whose ref is in the query: the folder is all of
    ``rest``; no ref is the default branch."""
    folder, file = _folder(list(page.rest), page.is_file)
    if not page.ref:
        return GitTarget(subdir=folder, file=file)
    kinds = refs.get(page.ref)
    if kinds:
        tag = "tag" in kinds and (page.kind == "tag" or "branch" not in kinds)
        return GitTarget(ref=page.ref, subdir=folder, tag=tag, file=file)
    if _COMMIT.fullmatch(page.ref):
        return GitTarget(commit=page.ref, subdir=folder, file=file)
    raise _ref_not_found(page, page.ref)


def _after_ref(page: GitPage, rest: list[str], size: int) -> list[str] | None:
    """The path segments after a ref of *size* segments of *rest*; on a
    SourceHut page without the ``item`` that follows the ref, and ``None``
    when another segment follows it instead."""
    path = rest[size:]
    if not page.sourcehut or not path:
        return path
    return path[1:] if path[0] == _SOURCEHUT_ITEM else None


def _folder(path: list[str], is_file: bool) -> tuple[str, str]:
    """The folder of *path* and the file it ends in: for a file page the
    folder holding it and its name, else the whole path and no file."""
    if is_file and path:
        return "/".join(path[:-1]), path[-1]
    return "/".join(path), ""
