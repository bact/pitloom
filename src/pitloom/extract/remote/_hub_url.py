# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Hugging Face model target names: the model id of a Hub URL or a
bare ``owner/name`` (a URL's parts are read by
:mod:`pitloom.core.hub_model_url`), and the refusal of one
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

from pitloom.core.hub_areas import (
    HUB_HOST_PATTERN,
    HUB_ONE_PART_URL_RE,
    HUB_URL_FLAGS,
    first_part_reserved,
    hub_url_dot_segment,
    is_hub_git_area,
    is_hub_model_id,
)
from pitloom.core.hub_model_url import (
    HUB_MODEL_URL_RE,
    asked_of_hub_url,
    hub_url_model_id,
    url_path,
    url_revision,
)
from pitloom.core.hub_repo_id import is_hub_repo_id
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.quote_source import quote_source
from pitloom.core.run_settings import RUN_RECORD_TEXT_MAX
from pitloom.core.url_masking import sanitize_url
from pitloom.extract.remote._http_errors import shown_url
from pitloom.extract.remote.git_url import is_hub_model_url
from pitloom.messages import CodedValueError, Line, Twins, emit, url_text
from pitloom.messages.network import HUB_REVISION_UNPINNED_URL
from pitloom.messages.targets import (
    HF_ID_RESERVED_LINE,
    HF_ID_SITE_PAGE_LINE,
    HF_URL_DOT_SEGMENT_LINE,
    HF_URL_INVALID,
    HF_URL_INVISIBLE_LINE,
    HF_URL_LINE,
    HF_URL_LONG_LINE,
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
    "is_hub_model_target",
    "is_huggingface_source",
    "log_hf_url_revision",
    "log_hf_url_rewrite",
    "names_hub_model",
    "parse_hf_model_id",
    "refuse_hub_enrich_source",
    "refuse_hub_model_target",
    "require_hf_model_id",
]

CANONICAL_PREFIX = "https://huggingface.co/"
#: The first path part of a Hub URL, whatever follows it.
_HUB_PATH_RE: Final = re.compile(
    rf"https?://{HUB_HOST_PATTERN}/([^/?#]*)", HUB_URL_FLAGS
)


def log_hf_url_rewrite(source: str, model_id: str) -> None:
    """One ``INFO:`` when *source* is a Hub URL spelt other than
    ``https://huggingface.co/<id>`` (``hf.co``, ``www.``, ``http://``, a
    mixed-case host), naming the URL it is read as; credentials and query
    tokens are masked. Every route says it through
    :func:`~pitloom.extract.remote.huggingface.read_huggingface`, before anything is
    fetched (offline too)."""
    source = source.strip()
    if HUB_MODEL_URL_RE.match(source) and not source.startswith(CANONICAL_PREFIX):
        emit(
            log,
            TARGET_AMBIGUOUS_HF_URL,
            logging.INFO,
            url=shown_url(source),
            target=f"{CANONICAL_PREFIX}{model_id}",
        )


def _on_disk(source: str) -> bool:
    """Whether a local path has the name *source*, a dangling link included.
    So has one the system will not look at (a directory in it cannot be
    searched): the check of the input then says why, and no name of a local
    path is sent to the Hub."""
    try:
        os.lstat(source)
    except OSError as exc:
        return not is_missing_errno(exc)
    return True


def parse_hf_model_id(source: str) -> str | None:
    """Return the HF model ID (``owner/name``) from a URL or direct ID.

    Returns ``None`` when *source* does not look like a Hugging Face reference.
    The check is intentionally conservative: the ``owner/name`` pattern is
    only accepted when nothing is at that path on the local file system (not
    even a dangling symbolic link, or one the system refuses to look at:
    :func:`_on_disk`), to avoid misidentifying relative project
    paths like ``models/my_model``.
    Surrounding white space is no part of it, as
    :func:`~pitloom.extract.remote.git_url.is_hub_model_url` and
    ``generate()``'s classification take it.

    A page of a model with a one-part id (one the Hub keeps for a model it
    moved: ``https://huggingface.co/gpt2/tree/main``) names that id
    (:func:`~pitloom.core.hub_model_url.hub_url_model_id`), as a model
    card's ``base_model`` link is read; as a target it is refused
    (:func:`require_hf_model_id`). One with no part after the page kind is
    read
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
    model_id = hub_url_model_id(source)
    if model_id is not None:
        return model_id if is_hub_model_id(model_id) else None

    # Accept bare owner/name that has no local counterpart
    if source.count("/") == 1 and is_hub_model_id(source) and not _on_disk(source):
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
        and not _on_disk(source)
    )


def log_hf_url_revision(source: str) -> None:
    """One ``WARNING:`` when the Hub model URL *source* names a revision
    (:func:`~pitloom.core.hub_model_url.url_revision`): its files are read
    at the default branch, not at that revision; and one when it names a
    file or directory (:func:`~pitloom.core.hub_model_url.url_path`): the
    repository is read, not that file or directory. Said by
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
            (:func:`_one_part_target`), or a URL that is too long or holds
            an invisible character (:func:`_refuse_untypable`), before any
            request; a blank one
            too. The last two are checked here, not by
            :func:`parse_hf_model_id`: a model card's ``base_model`` link of
            either shape keeps the model it names.
    """
    text = source.strip()
    _refuse_untypable(text)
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


def _refuse_untypable(text: str) -> None:
    """Refuse the URL *text* (stripped; a bare id passes) for what the run
    record, which keeps the address asked for, cannot hold: a character
    that is not printable, or more than
    :data:`~pitloom.core.run_settings.RUN_RECORD_TEXT_MAX` characters, its
    query and fragment aside.

    Raises:
        pitloom.messages.CodedValueError: ``hf-url-invalid``.
    """
    if not text.lower().startswith(("http://", "https://")):
        return
    if not text.isprintable():
        raise CodedValueError(
            HF_URL_INVALID, line=HF_URL_INVISIBLE_LINE, url=url_text(text)
        )
    # As typed and as kept: masking may lengthen it.
    kept = (asked_of_hub_url(text, None) or {}).values()
    typed = re.split(r"[?#]", text, maxsplit=1)[0]
    if any(len(value) > RUN_RECORD_TEXT_MAX for value in (typed, *kept)):
        raise CodedValueError(
            HF_URL_INVALID,
            line=HF_URL_LONG_LINE,
            url=url_text(text),
            limit=RUN_RECORD_TEXT_MAX,
        )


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
