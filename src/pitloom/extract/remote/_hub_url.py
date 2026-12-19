# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Hugging Face model target names: the model id of a Hub URL or a
bare ``owner/name``, the revision a page URL names, and the refusal of one
that names no model (``hf-url-invalid``: a malformed URL, a site page such
as ``/docs/hub``, a bare id whose first part the Hub reserves), all before
any request.

See also: :mod:`pitloom.extract.remote.huggingface` (the reader, which
re-exports these), :mod:`pitloom.core.hub_areas` (the reserved names) and
:mod:`pitloom.extract.remote.git_url` (a Space, dataset or kernel URL).
"""

from __future__ import annotations

import logging
import os
import re
from typing import Final
from urllib.parse import unquote

from pitloom.core.hub_areas import (
    HUB_GIT_AREAS,
    HUB_HOST_PATTERN,
    HUB_ONE_PART_URL_RE,
    HUB_URL_FLAGS,
    first_part_reserved,
    hub_url_dot_segment,
    is_hub_git_area,
    is_hub_model_id,
)
from pitloom.core.hub_repo_id import is_hub_repo_id
from pitloom.core.quote_source import quote_source
from pitloom.core.url_masking import sanitize_url
from pitloom.extract.remote._http_errors import shown_url
from pitloom.extract.remote.git_url import is_hub_model_url
from pitloom.messages import CodedValueError, Line, Twins, emit
from pitloom.messages.network import HUB_REVISION_UNPINNED_URL
from pitloom.messages.targets import (
    HF_ID_RESERVED_LINE,
    HF_ID_SITE_PAGE_LINE,
    HF_URL_DOT_SEGMENT_LINE,
    HF_URL_INVALID,
    HF_URL_LINE,
    HF_URL_ONE_PART_LINE,
    HF_URL_SITE_PAGE_LINE,
    HUB_MODEL_NOT_LOCAL_LINES,
    HUB_MODEL_NOT_PROJECT_LINES,
    TARGET_AMBIGUOUS_HF_URL,
    TARGET_AMBIGUOUS_HF_URL_PATH,
    TARGET_WRONG_FORMAT,
)

log = logging.getLogger(__name__)

__all__ = [
    "CANONICAL_PREFIX",
    "DEFAULT_BRANCH_NAMES",
    "is_hub_model_target",
    "is_huggingface_source",
    "log_hf_url_revision",
    "log_hf_url_rewrite",
    "names_hub_model",
    "parse_hf_model_id",
    "refuse_hub_enrich_source",
    "refuse_hub_model_target",
    "require_hf_model_id",
    "url_path",
    "url_revision",
]

# Match full HF model URLs: https://huggingface.co/owner/name[/anything], also
# as http, www.huggingface.co or hf.co, in any ASCII case of the scheme and host. A
# Space, a dataset or a kernel (``HUB_GIT_AREAS``) is a Git repository, not a
# model.
_HF_URL_RE = re.compile(
    rf"https?://{HUB_HOST_PATTERN}/"
    rf"(?!(?:{'|'.join(sorted(map(re.escape, HUB_GIT_AREAS)))})/)"
    r"([^/?#]+/[^/?#]+?)(?:[/?#].*)?$",
    HUB_URL_FLAGS,
)
CANONICAL_PREFIX = "https://huggingface.co/"
#: The first path part of a Hub URL, whatever follows it.
_HUB_PATH_RE: Final = re.compile(
    rf"https?://{HUB_HOST_PATTERN}/([^/?#]*)", HUB_URL_FLAGS
)

#: The first part of a model page's path after the model id
#: (``<id>/tree/main``, ``<id>/blob/main/README.md``): the Hub's page kinds.
_PAGE_SEGMENTS: Final = frozenset(
    {
        "blame",
        "blob",
        "commit",
        "commits",
        "discussions",
        "edit",
        "raw",
        "resolve",
        "settings",
        "tree",
    }
)
#: The path segment that starts the rest of a Hub URL after ``owner/name``.
_NEXT_SEGMENT_RE: Final = re.compile(r"/([^/?#]+)")
#: The page kinds whose next segment is a revision (a branch, tag or
#: commit): ``<id>/tree/<rev>``, ``<id>/blob/<rev>/<file>``,
#: ``<id>/commit/<sha>``.
_REVISION_PAGES: Final = _PAGE_SEGMENTS - {"discussions", "settings"}
#: The spellings of the Hub's default branch (percent-decoded): a URL naming
#: one asks for what is read anyway, and a base model at it is the model.
DEFAULT_BRANCH_NAMES: Final = frozenset({"main", "refs/heads/main"})


def log_hf_url_rewrite(source: str, model_id: str) -> None:
    """One ``INFO:`` when *source* is a Hub URL spelt other than
    ``https://huggingface.co/<id>`` (``hf.co``, ``www.``, ``http://``, a
    mixed-case host), naming the URL it is read as; credentials and query
    tokens are masked. Every route says it through
    :func:`~pitloom.extract.remote.huggingface.read_huggingface`, before anything is
    fetched (offline too)."""
    source = source.strip()
    if _HF_URL_RE.match(source) and not source.startswith(CANONICAL_PREFIX):
        emit(
            log,
            TARGET_AMBIGUOUS_HF_URL,
            logging.INFO,
            url=shown_url(source),
            target=f"{CANONICAL_PREFIX}{model_id}",
        )


def parse_hf_model_id(source: str) -> str | None:
    """Return the HF model ID (``owner/name``) from a URL or direct ID.

    Returns ``None`` when *source* does not look like a Hugging Face reference.
    The check is intentionally conservative: the ``owner/name`` pattern is
    only accepted when nothing is at that path on the local file system (not
    even a dangling symbolic link), to avoid misidentifying relative project
    paths like ``models/my_model``.
    Surrounding white space is no part of it, as
    :func:`~pitloom.extract.remote.git_url.is_hub_model_url` and
    ``generate()``'s classification take it.

    A page of a model with a one-part id (one the Hub keeps for a model it
    moved: ``https://huggingface.co/gpt2/tree/main``) names that id
    (:func:`_legacy_page_id`), as a model card's ``base_model`` link is
    read; as a target it is refused (:func:`require_hf_model_id`). One with
    no part after the page kind is read
    as the two parts (``https://huggingface.co/gpt2/settings``, a page that
    needs a login; the Hub itself answers ``gpt2/tree`` with a 401).

    An id no Hub repository can have (``a/b--c``, ``a/b.git``, a name over
    96 characters: :func:`~pitloom.core.hub_repo_id.is_hub_repo_id`) is
    none: a URL holding one is refused (``hf-url-invalid``), a bare one is a
    path. So is one whose first part the Hub reserves
    (:func:`~pitloom.core.hub_areas.is_hub_model_id`: ``/docs/hub``,
    ``/learn/x``, a bare ``kernels/gemm``), refused unless a local path has
    the bare one's name (:func:`_reserved_bare_id`).
    """
    source = source.strip()
    url_match = _HF_URL_RE.match(source)
    if url_match:
        model_id = _legacy_page_id(url_match) or url_match.group(1)
        return model_id if is_hub_model_id(model_id) else None

    # Accept bare owner/name that has no local counterpart
    if (
        source.count("/") == 1
        and is_hub_model_id(source)
        and not os.path.lexists(source)
    ):
        return source

    return None


def _reserved_bare_id(source: str) -> bool:
    """Whether *source* (stripped) is spelt as a bare ``owner/name`` whose
    first part the Hub reserves (``docs/hub``, ``kernels/gemm``) and no
    local path has its name: neither a model id nor a path to read."""
    return (
        source.count("/") == 1
        and is_hub_repo_id(source)
        and first_part_reserved(source)
        and not os.path.lexists(source)
    )


def _page_parts(source: str) -> list[str] | None:
    """The path parts of the Hub model URL *source* after its model id, from
    its page kind on (``tree``, ``main``, ``sub``), a one-part id's
    (``gpt2/tree/<rev>``) too; ``None`` when it names no revision page
    (:data:`_REVISION_PAGES`) or nothing after one."""
    url_match = _HF_URL_RE.match(source.strip())
    if url_match is None:
        return None
    rest = re.split(r"[?#]", url_match.string[url_match.end(1) :], maxsplit=1)[0]
    segments = [part for part in rest.split("/") if part]
    if _legacy_page_id(url_match) is not None:
        segments = [url_match.group(1).split("/")[1], *segments]
    if len(segments) < 2 or segments[0] not in _REVISION_PAGES:
        return None
    return segments


def _revision_width(segments: list[str]) -> int:
    """How many of *segments* (from :func:`_page_parts`) after the page kind
    are the revision: a Hub ref ``refs/<kind>/<name>`` (``refs/pr/1``) is
    three, any other one."""
    return 3 if segments[1] == "refs" and len(segments) >= 4 else 1


def url_revision(source: str) -> str | None:
    """The revision a Hub model URL names after a page kind
    (``<id>/tree/<rev>``, ``<id>/blob/<rev>/<file>``, ``<id>/commit/<sha>``,
    a one-part id's ``gpt2/tree/<rev>`` too), as written; a Hub ref
    ``refs/<kind>/<name>`` (``refs/pr/1``) is three segments. ``None`` when it
    names none, or ``main`` or ``refs/heads/main`` (percent-decoded), the
    Hub's default branch."""
    segments = _page_parts(source)
    if segments is None:
        return None
    revision = "/".join(segments[1 : 1 + _revision_width(segments)])
    return None if unquote(revision) in DEFAULT_BRANCH_NAMES else revision


def url_path(source: str) -> str | None:
    """The file or directory a Hub model URL names after its page kind and
    revision (``<id>/resolve/<rev>/<file>``, ``<id>/tree/<rev>/<dir>``), as
    written; ``None`` when it names none (``<id>/tree/main``, a commit
    page)."""
    segments = _page_parts(source)
    if segments is None or segments[0] == "commit":
        return None
    return "/".join(segments[1 + _revision_width(segments) :]) or None


def log_hf_url_revision(source: str) -> None:
    """One ``WARNING:`` when the Hub model URL *source* names a revision
    (:func:`url_revision`): its files are read at the default branch, not
    at that revision; and one when it names a file or directory
    (:func:`url_path`): the repository is read, not that file or directory.
    Said by
    :func:`~pitloom.extract.remote.huggingface.read_huggingface` before
    anything is fetched (offline too)."""
    revision = url_revision(source)
    if revision is not None:
        emit(
            log,
            HUB_REVISION_UNPINNED_URL,
            logging.WARNING,
            url=shown_url(source.strip()),
            ref=revision,
        )
    path = url_path(source)
    if path is not None:
        emit(
            log,
            TARGET_AMBIGUOUS_HF_URL_PATH,
            logging.WARNING,
            url=shown_url(source.strip()),
            path=path,
        )


def _legacy_page_id(url_match: re.Match[str]) -> str | None:
    """The one-part model id a Hub URL matched by :data:`_HF_URL_RE` names,
    or ``None``: its path is ``<id>/<page>/<part>`` where ``<page>`` is
    one of :data:`_PAGE_SEGMENTS` and ``<part>`` is not (a revision, a
    commit). ``<owner>/tree/tree/main`` is a page of the model
    ``<owner>/tree``: the part after a page is never a page itself."""
    first, second = url_match.group(1).split("/")
    rest = url_match.string[url_match.end(1) :]
    part = _NEXT_SEGMENT_RE.match(rest)
    if second not in _PAGE_SEGMENTS or part is None:
        return None
    return None if part.group(1) in _PAGE_SEGMENTS else first


def is_huggingface_source(source: str) -> bool:
    """Return ``True`` when *source* is a Hugging Face model ID, or a URL on
    the Hub that is no Git repository
    (:func:`~pitloom.extract.remote.git_url.is_hub_model_url`): every route
    then refuses one :func:`parse_hf_model_id` reads no ID from
    (``hf-url-invalid``) instead of taking it for a local path. So is a bare
    id whose first part the Hub reserves (:func:`_reserved_bare_id`)."""
    return (
        parse_hf_model_id(source) is not None
        or is_hub_model_url(source)
        or _reserved_bare_id(source.strip())
    )


def names_hub_model(source: str) -> bool:
    """Whether *source* names a Hub model: a model id
    (:func:`parse_hf_model_id`) or a Hub URL that is no Git repository
    (:func:`~pitloom.extract.remote.git_url.is_hub_model_url`), well-formed
    or not. A bare id whose first part the Hub reserves (``docs/hub``) is
    not one: it is a local path that is not there."""
    return parse_hf_model_id(source) is not None or is_hub_model_url(source)


def refuse_hub_enrich_source(source: str) -> None:
    """Refuse *source*, given as the local model file to enrich, when it
    names a Hub model (:func:`names_hub_model`): the one check ``loom
    enrich`` and :func:`~pitloom.assemble.enrich_model` make. A bare id
    whose first part the Hub reserves (``docs/hub``) passes: a missing path.

    Raises:
        pitloom.messages.CodedValueError: It names no model
            (``hf-url-invalid``, :func:`require_hf_model_id`), else it is a
            model, not a local file (``target-wrong-format``, naming ``loom
            model`` on the CLI and ``generate_model_sbom()`` from the library).
    """
    if names_hub_model(source):
        require_hf_model_id(source)
        raise CodedValueError(
            TARGET_WRONG_FORMAT,
            line=HUB_MODEL_NOT_LOCAL_LINES,
            url=sanitize_url(source.strip()),
        )


def is_hub_model_target(text: str) -> bool:
    """Whether *text* is the ``http`` or ``https`` URL of a Hugging Face
    model, well-formed or not (:func:`is_huggingface_source`): a target a
    project or Git route refuses (:func:`refuse_hub_model_target`). A bare model
    id is not one: it may name a local directory."""
    stripped = text.strip()
    return stripped.lower().startswith(("http://", "https://")) and (
        is_huggingface_source(stripped)
    )


def refuse_hub_model_target(
    target: object, *, line: Line | Twins[Line] = HUB_MODEL_NOT_PROJECT_LINES
) -> None:
    """Refuse *target*, given where a project or a Git repository is read,
    when it is a Hugging Face model URL (:func:`is_hub_model_target`): the
    one classification ``loom project``, the library's project entry
    point (:func:`~pitloom.assemble.generate_project_sbom`) and every Git
    fetch (:func:`~pitloom.extract.remote.git.fetch_git_project`, with
    ``line`` :data:`~pitloom.messages.targets.HUB_MODEL_NOT_GIT_LINE`)
    make. Anything else, a path
    object included, passes. *line* says what the model is not (a
    project, by default).

    Raises:
        pitloom.messages.CodedValueError: It names no model
            (``hf-url-invalid``, :func:`require_hf_model_id`), else it is a
            model (``target-wrong-format``, *line*: naming ``loom model``
            on the CLI and ``generate_model_sbom()`` from the library); the
            URL is named with its credentials masked.
    """
    if not isinstance(target, str) or not is_hub_model_target(target):
        return
    require_hf_model_id(target)
    raise CodedValueError(
        TARGET_WRONG_FORMAT, line=line, url=sanitize_url(target.strip())
    )


def require_hf_model_id(source: str) -> str:
    """The model id of the Hugging Face target *source*
    (:func:`parse_hf_model_id`): the one check every route that takes a
    Hub URL (``loom model``, ``loom project``'s refusal of a model,
    :func:`~pitloom.extract.remote.huggingface.read_huggingface`) makes, so a
    malformed URL says so at once.

    Raises:
        pitloom.messages.CodedValueError: It names no model
            (``hf-url-invalid``), named with its credentials masked; the
            line says when it is a Hub site page or a bare id whose first
            part the Hub reserves, or a Hub URL with a ``.`` or ``..``
            path part (:func:`~pitloom.core.hub_areas.hub_url_dot_segment`),
            or a Hub URL of a one-part id, which names no owner
            (:func:`_one_part_target`), before any request; a blank one
            too. The last two are checked here, not by
            :func:`parse_hf_model_id`: a model card's ``base_model`` link of
            either shape keeps the model it names.
    """
    text = source.strip()
    dotted = _HUB_PATH_RE.match(text) is not None and hub_url_dot_segment(text)
    model_id = None if dotted else parse_hf_model_id(source)
    one_part = not dotted and _one_part_target(text, model_id)
    if model_id is None or one_part:
        line = HF_URL_LINE
        if dotted:
            line = HF_URL_DOT_SEGMENT_LINE
        elif one_part:
            line = HF_URL_ONE_PART_LINE
        elif _reserved_bare_id(text):
            area = is_hub_git_area(text.split("/", 1)[0])
            line = HF_ID_RESERVED_LINE if area else HF_ID_SITE_PAGE_LINE
        elif _site_page_url(text):
            line = HF_URL_SITE_PAGE_LINE
        # A blank source is no URL to mask (sanitize_url refuses one): it
        # is shown quoted, as given.
        shown = sanitize_url(text) if text else quote_source(source)
        raise CodedValueError(HF_URL_INVALID, line=line, url=shown)
    return model_id


def _one_part_target(text: str, model_id: str | None) -> bool:
    """Whether the Hub target *text*, read as *model_id*
    (:func:`parse_hf_model_id`), names a one-part id: the page of one
    (``/gpt2/tree/main``, read as ``gpt2``) or its URL (``/gpt2``, read as
    none), its part no reserved name. The Hub moved such models under an
    owner (``openai-community/gpt2``)."""
    if model_id is not None:
        return "/" not in model_id
    match = HUB_ONE_PART_URL_RE.fullmatch(text)
    return match is not None and is_hub_model_id(match.group(1))


def _site_page_url(text: str) -> bool:
    """Whether the Hub URL *text* names one of the site's own pages: its
    first path part, ASCII-folded, is in
    :data:`~pitloom.core.hub_areas.HUB_SITE_PAGES`."""
    path = _HUB_PATH_RE.match(text)
    first = "" if path is None else path.group(1)
    return first_part_reserved(first) and not is_hub_git_area(first)
