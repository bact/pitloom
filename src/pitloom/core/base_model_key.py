# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What names a base model a source states, the one rule every route
shares: the name of its package (a Hub URL is that model's id, a credential
never part of it), its locator, and the keys two spellings of one model
meet by. The assembler names packages by it, and an enrichment run decides
by it which base models are new.

See also: :mod:`pitloom.assemble.spdx3._ai_base_model` (the packages and
the relationships) and :mod:`pitloom.core.base_models` (each base model a
source states once, by its text).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final, NamedTuple, TypeGuard
from urllib.parse import unquote

from pitloom.core.hub_areas import (
    HUB_BASE_URL,
    HUB_ONE_PART_URL_RE,
    is_hub_host,
    is_hub_model_id,
)
from pitloom.core.hub_model_url import (
    DEFAULT_BRANCH_NAMES,
    hub_url_model_id,
    url_revision,
)
from pitloom.core.hub_repo_id import hub_repo_key, is_hub_repo_id
from pitloom.core.model_name_cap import cap_model_name
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.core.url_masking import (
    holds_url_credentials,
    mask_named_params,
    sanitize_url,
    split_userinfo,
    strip_named_params,
    strip_secret_params,
)

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = [
    "base_model_identity",
    "base_model_key",
    "dot_segment_part",
    "hub_model_of",
    "is_hub_url",
    "is_own_base",
    "name_keys",
    "names_hub_model",
    "names_hub_revision",
    "own_name_key",
    "package_key",
    "spellings",
    "written_locator",
]

_URL_RE: Final = re.compile(r"https?://", re.IGNORECASE)
_URL_TAIL_RE: Final = re.compile(r"[?#]")
#: A Hub model id at a revision, as a text states it: ``owner/name@<rev>``;
#: the revision holds no ``?`` or ``#``.
_AT_REVISION_RE: Final = re.compile(r"([^@\s/]+/[^@\s/]+)@([^@\s?#]+)")
#: A one-part text with ``@``: a Hub id only at the default branch
#: (``gpt2@main``), else a plain name (``user@example.com``, ``pkg@1.0``).
_ONE_PART_AT_RE: Final = re.compile(r"([^@\s/]+)@([^@\s?#]+)")
#: What parts a path or a revision is split into: ``/`` and ``\`` (a
#: client reads a backslash of an ``https`` URL as ``/``, WHATWG).
_PART_SPLIT_RE: Final = re.compile(r"[/\\]")
#: The scheme and authority of a URL with no user information, and the rest.
_AUTHORITY_RE: Final = re.compile(
    r"(https?)://([^/?#]+)(.*)", re.IGNORECASE | re.DOTALL
)
#: The port each scheme connects to when a URL names none.
_DEFAULT_PORTS: Final = {"http": "80", "https": "443"}
#: Where a dotted text holds its ``.`` or ``..`` part (:func:`dot_segment_part`).
_PATH: Final = "path"
_REVISION: Final = "revision"
#: The path parts a client collapses (RFC 3986, section 5.2.4).
_DOT_SEGMENTS: Final = frozenset({".", ".."})
#: The parameters only possibly a credential whose value is no part of a
#: base model's identity (:func:`base_model_identity`): a name leaves the
#: value out, so two values would be two packages of one name.
_NO_IDENTITY_PARAMS: Final = frozenset({"code", "model_key"})


class _Read(NamedTuple):
    """What a base model text names: the *name* of its package, its
    *locator* (``None``: none), where it would be a Hub model but for a
    ``.`` or ``..`` part (*dotted*: ``"path"`` or ``"revision"``; ``None``:
    none), and whether it names a Hub model at a revision other than its
    default branch (*revision*)."""

    name: str
    locator: str | None
    dotted: str | None = None
    revision: bool = False


def _is_model_id(hub_id: str | None) -> TypeGuard[str]:
    """Whether *hub_id* is a Hub model's repository id: an id whose first
    part is no other repository area and no site page
    (:func:`~pitloom.core.hub_areas.is_hub_model_id`)."""
    return hub_id is not None and is_hub_model_id(hub_id)


def _dot_part(part: str) -> bool:
    """Whether the path part *part* is ``.`` or ``..``, a path parameter
    after a ``;`` aside (``..;``: a server may read it as ``..``)."""
    return part.partition(";")[0] in _DOT_SEGMENTS


def _dotted(revision: str) -> bool:
    """Whether a part of *revision*, percent-decoded once and split at
    ``/`` and ``\\``, is ``.`` or ``..`` (:func:`_dot_part`;
    ``refs%2F..%2Fx``, ``x\\..\\y``, ``..;`` too): a locator holding it
    reaches another page than the one it names."""
    return any(map(_dot_part, _PART_SPLIT_RE.split(unquote(revision))))


def _dotted_url(bare: str) -> bool:
    """Whether the URL *bare* (no user information) is a Hub URL a part of
    whose path, percent-decoded once, is ``.`` or ``..``
    (:func:`~pitloom.core.hub_areas.hub_url_dot_segment`'s rule), after a
    ``\\`` too, a ``;`` path parameter aside (:func:`_dot_part`:
    ``/org\\..\\evil``, ``/org/..;/evil``). Read from the text alone: a
    URL no parser takes (``https://[x/m``) is no Hub URL."""
    rest = _hub_url_rest(bare)
    if rest is None:
        return False
    path = _URL_TAIL_RE.split(rest, maxsplit=1)[0]
    return any(
        _dot_part(piece)
        for part in path.split("/")
        for piece in unquote(part).split("\\")
    )


def _hub_url_rest(bare: str) -> str | None:
    """What follows the authority of the URL *bare* (no user information)
    when its host is a Hub host (a port aside); ``None`` for any other text."""
    url = _AUTHORITY_RE.fullmatch(bare)
    if url is None or not is_hub_host(url.group(2).rpartition(":")[0] or url.group(2)):
        return None
    return url.group(3)


def is_hub_url(base_model_str: str) -> bool:
    """Whether the base model *base_model_str* (surrounding white space
    apart) is a URL on a Hub host, whatever page it names (a model, a
    dataset, a path no model has)."""
    return _hub_url_rest(_without_userinfo(base_model_str.strip())) is not None


def names_hub_model(base_model_str: str) -> bool:
    """Whether the base model *base_model_str* names a Hub model, at its
    default branch or at a revision (:func:`hub_model_of`,
    :func:`names_hub_revision`)."""
    return hub_model_of(base_model_str) is not None or names_hub_revision(
        base_model_str
    )


def _hub_at(text: str) -> tuple[str, str] | None:
    """The Hub model id and the revision the text *text*
    (``owner/name@<rev>``) names; ``None`` for any other text, or a
    revision with a ``.`` or ``..`` part."""
    at = _AT_REVISION_RE.fullmatch(text)
    if at is None or not _is_model_id(at.group(1)) or _dotted(at.group(2)):
        return None
    return at.group(1), at.group(2)


def _at_revision(hub_id: str, revision: str | None) -> _Read:
    """The name and locator of the model *hub_id* at *revision* (``None``,
    or the Hub's default branch: the model itself)."""
    if revision is None or unquote(revision) in DEFAULT_BRANCH_NAMES:
        return _Read(hub_id, f"{HUB_BASE_URL}/{hub_id}")
    name = f"{hub_id}@{revision}"
    return _Read(name, f"{HUB_BASE_URL}/{hub_id}/tree/{revision}", revision=True)


def _read(base_model_str: str, *, weak: bool = True) -> _Read:
    """:func:`base_model_key` of *base_model_str*, and whether it is
    dotted; with *weak* false, the name keeps the value of each parameter
    that is only possibly a credential, ``code`` and ``model_key`` aside
    (:func:`_url_name`)."""
    text = base_model_str.strip()
    if _URL_RE.match(text):
        return _read_url(text, weak=weak)
    at = _AT_REVISION_RE.fullmatch(text)
    if at is not None and _is_model_id(at.group(1)):
        if _dotted(at.group(2)):
            return _Read(text, None, dotted=_REVISION)
        return _at_revision(at.group(1), at.group(2))
    one = _ONE_PART_AT_RE.fullmatch(text)
    if one is not None and _is_model_id(one.group(1)):
        if unquote(one.group(2)) in DEFAULT_BRANCH_NAMES:
            return _at_revision(one.group(1), None)
    return _Read(text, f"{HUB_BASE_URL}/{text}" if _is_model_id(text) else None)


def _read_url(text: str, *, weak: bool) -> _Read:
    """:func:`_read` of the URL *text* (stripped)."""
    bare = _normal_authority(_without_userinfo(text))
    # Refused before its parts are read.
    dotted = _PATH if _dotted_url(bare) else None
    hub_id = None if dotted else hub_url_model_id(bare)
    one_part = HUB_ONE_PART_URL_RE.fullmatch(bare)  # a link to ``gpt2``
    if not dotted and one_part is not None and is_hub_repo_id(one_part.group(1)):
        hub_id = one_part.group(1)
    if _is_model_id(hub_id):
        revision = url_revision(bare)
        if revision is None or not _dotted(revision):
            return _at_revision(hub_id, revision)
        dotted = _REVISION
    name, hosted = _url_name(bare, weak=weak)
    if dotted or not hosted:
        return _Read(name, None, dotted=dotted)
    located = written_locator(text)
    return _Read(name, located if _URL_TAIL_RE.search(located) else located.rstrip("/"))


def written_locator(url: str) -> str:
    """The URL *url* as a base model's locator is written: the value of a
    ``code`` or ``model_key`` parameter masked (``***``), being no part of
    the model (owner ruling R-05) and possibly a secret; the rest as
    written. A URL that holds a credential besides
    (:func:`~pitloom.core.url_masking.holds_url_credentials`, as an SBOM's
    URL field is read: ``?token=``, ``user:pass@``) is written as it is:
    the SBOM states it as the source does all the same, so it is the one
    value, of one fingerprint, the credential check warns of, refuses or
    finds accepted."""
    if holds_url_credentials(url, account=True):
        return url
    return mask_named_params(url, _NO_IDENTITY_PARAMS)


def base_model_key(base_model_str: str) -> tuple[str, str | None]:
    """What names the base model *base_model_str* (surrounding white space
    apart), and its locator: a repository id is its own key, a Hub URL that
    model's id (so the URL and the id of one model meet), both at the Hub's
    canonical URL, read without the URL's user information; a revision
    other than the default branch is part of the name, in either spelling
    (``owner/name@<rev>`` and a page URL ``.../tree/<rev>``, a one-part
    id's too, are ``<id>@<rev>``, at the revision's page). A one-part text
    with ``@`` is a Hub id only at the default branch (``gpt2@main`` is
    ``gpt2``); any other (``user@example.com``, ``pkg@1.0``) is a plain
    name. A Hub URL or id
    with a ``.`` or ``..`` part of its path or revision
    (:func:`dot_segment_part`) names no Hub model: it names itself as
    stated (a URL as :func:`_url_name` names it), with no locator. Any
    other URL (a Hub site page too) is its locator as written, less the
    trailing slashes of one with no query and no fragment and with the
    value of a ``code`` or ``model_key`` parameter masked (``***``, owner
    ruling R-05; :func:`written_locator`), and is named by
    :func:`_url_name`, with no locator when it states no host; any other
    text (``hf.co/o/m``, a plain name) names itself and states no
    locator."""
    read = _read(base_model_str)
    return read.name, read.locator


def dot_segment_part(base_model_str: str) -> str | None:
    """Where the base model *base_model_str* holds a ``.`` or ``..`` part,
    raw or percent-encoded, that keeps it from naming a Hub model
    (:func:`base_model_key`): ``"path"`` (a Hub URL's path,
    :func:`~pitloom.core.hub_areas.hub_url_dot_segment`'s rule:
    ``https://huggingface.co/org/m/../../evil/x``), ``"revision"`` (the
    revision it would name: ``org/m@../../evil/x``,
    ``.../tree/refs%2F..%2Fx``), else ``None``."""
    return _read(base_model_str).dotted


def hub_model_of(base_model_str: str) -> str | None:
    """The Hub model id the base model *base_model_str* names (a Hub URL's
    id), at the default branch; ``None`` for any other text (a plain name,
    another site's URL, a model at a revision)."""
    key = base_model_key(base_model_str)[0]
    return key if _is_model_id(key) else None


def names_hub_revision(base_model_str: str) -> bool:
    """Whether the base model *base_model_str* names a Hub model at a
    revision other than its default branch (``org/m@v1``, a page URL
    ``.../tree/v1``)."""
    return _read(base_model_str).revision


def _without_userinfo(url: str) -> str:
    """*url* without its user information."""
    # The split follows git's rule (split_userinfo), a backslash included:
    # the host is what git would connect to.
    return (split_userinfo(url) or (url,))[0]


def _normal_authority(url: str) -> str:
    """*url* (no user information) with its scheme and host in lower case
    and without the port its scheme connects to by default, or an empty
    one (RFC 3986: two URLs that differ only so name one resource); one
    with no host as written."""
    parts = _AUTHORITY_RE.fullmatch(url)
    if parts is None:
        return url
    scheme, authority, rest = parts.group(1).lower(), parts.group(2), parts.group(3)
    host, colon, port = authority.lower().rpartition(":")
    authority = authority.lower()
    default = port in ("", _DEFAULT_PORTS[scheme])
    if colon and default and host and not host.endswith(":"):
        authority = host
    return f"{scheme}://{authority}{rest}"


def _url_name(bare: str, *, weak: bool = True) -> tuple[str, bool]:
    """What names the model at *bare* (``http(s)://...``, no user
    information: :func:`_without_userinfo`; scheme and host as
    :func:`_normal_authority` writes them), and whether it states a host:
    *bare* with each credential parameter of its query and fragment
    written as its name alone
    (:func:`~pitloom.core.url_masking.strip_secret_params`: a name and the
    spdxId made of it are never masked, so they hold no such value) and
    any other credential in them masked
    (:func:`~pitloom.core.url_masking.sanitize_url`: a URL with user
    information as a value), and without the trailing slashes of its path
    when it states a host, nor an empty query (a bare trailing ``?``). Any
    other parameter is kept: two URLs that differ by ``?id=`` are two
    models; two that differ only by a credential's value are one. With
    *weak* false (an identity, compared in memory and never written), a
    parameter whose name is only possibly a credential (``sort_key``,
    ``session``) keeps its value, so two that differ by it are two models,
    but for ``code`` and ``model_key`` (:data:`_NO_IDENTITY_PARAMS`): two
    that differ only by their values are one.
    With no host (``https://``, ``https:///m``) it is a plain text, no
    locator."""
    stripped = strip_secret_params(bare, weak=weak)
    if not weak:
        stripped = strip_named_params(stripped, _NO_IDENTITY_PARAMS)
    masked = sanitize_url(stripped, weak=weak)
    tail = _URL_TAIL_RE.search(masked)
    cut = len(masked) if tail is None else tail.start()
    head = masked[:cut]
    scheme = _URL_RE.match(head)
    if scheme is None or head.startswith("/", scheme.end()):
        return masked, False
    path = head.rstrip("/")
    if len(path) <= scheme.end():
        return masked, False
    rest = masked[cut:]
    return path + ("" if rest == "?" else rest), True


def package_key(name: str) -> str:
    """What a base model package's *name* is compared by: a Hub id in any
    letter case is one model
    (:func:`~pitloom.core.hub_repo_id.hub_repo_key`: ``Org-A/Llama`` is
    ``org-a/llama``), and so is the id of ``owner/name@<rev>``, its
    revision percent-decoded once (``refs%2Fpr%2F1``
    is ``refs/pr/1``, ``v%31`` is ``v1``) and otherwise as written
    (``refs/heads/v1`` is not ``v1``: a tag and a branch may differ); any
    other name is itself."""
    at = _hub_at(name)
    if at is not None:
        return f"{hub_repo_key(at[0])}@{unquote(at[1])}"
    return hub_repo_key(name)


def spellings(key: str) -> frozenset[str]:
    """The names a package of the model *key* (:func:`base_model_key`) can
    have: cut to the name cap or not, escaped (as a package already
    finished is) or not."""
    names = {key, cap_model_name(key)}
    return frozenset(names | {escape_display_controls(name) for name in names})


def name_keys(key: str) -> frozenset[str]:
    """:func:`spellings` of *key*, each as a package's name is compared
    (:func:`package_key`)."""
    return frozenset(package_key(name) for name in spellings(key))


def base_model_identity(text: str) -> frozenset[str]:
    """The keys the base model *text* states is compared by
    (:func:`name_keys` of its name as :func:`base_model_key` reads it, but
    with the value of each URL parameter that is only possibly a
    credential kept: ``?sort_key=a`` and ``?sort_key=b`` are two models):
    two texts name one model when they share one. A definite credential
    (user information, a ``token`` or ``password`` parameter) is left out,
    and so is the value of ``code`` and ``model_key``: two values of one
    of these on one address are one model (owner ruling R-05), as the
    name, which leaves them out, shows them. Compared in memory only: a
    key may hold such a value, so it is never written out (a package is
    named by :func:`base_model_key`). *text* is not blank (a blank one names
    none)."""
    return name_keys(_read(text, weak=False).name)


def own_name_key(model: AiModelMetadata) -> str:
    """What the name of *model* itself is compared by
    (:func:`package_key`): a base model it names is no base model of it
    (:func:`is_own_base`)."""
    return package_key(model.resolve_name()[0])


def is_own_base(own_key: str, text: str) -> bool:
    """Whether the base model *text* names the model whose name compares
    as *own_key* (:func:`own_name_key`, or a package's name by
    :func:`package_key`): the one rule the assembler, an enrichment run
    and the Model Provenance Kit's runner leave a model's own name out
    by."""
    return own_key in base_model_identity(text)
