# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A base model a GGUF entry states by its display name, and the one rule
every route compares a stated base model by, display name or not.

A GGUF ``general.base_model.<id>.name`` is a display name (the format calls
it a human-readable name), never a Hugging Face id: it gets no Hub
locator; a ``url`` the entry states is its locator, as stated. It names the
same model as a card's base model only when llama.cpp's ``gguf-py`` writes
it from that card's id: the forward transform of
``gguf.metadata.Metadata.apply_metadata_heuristic`` (gguf 0.19.0), an id's
name part through ``Metadata.id_to_title`` and its owner, as the
organisation, through the same, from any spelling of the id the Hub takes
as that id (ASCII letter case aside, :func:`_written_key`). A display name
is never read back into an id.

A stated base model is compared by one identity
(:class:`BaseIdentity`): the keys of its text, the ``version`` and
``organization`` its source states and the page it states. Two
statements name one model when they share a key, the pages they state
can be one and no version or organisation both state differs
(:func:`same_base`; a version or an organisation in any ASCII letter
case): a value one leaves out is unknown, and agrees with any. Every route
folds a model's statements into its base models by it
(:func:`~pitloom.core.base_model_fold.fold_bases`).

See also: :mod:`pitloom.core.base_model_fold` (the fold),
:mod:`pitloom.core.base_model_key` (a stated text's name, locator and
identity) and :mod:`pitloom.core.base_models` (what a source states).
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core.base_model_key import (
    base_model_identity,
    base_model_key,
    hub_model_of,
    is_hub_url,
    is_own_base,
    names_hub_model,
    package_key,
)
from pitloom.core.unkept_params import mask_unkept, mask_value

__all__ = [
    "BaseDetail",
    "BaseIdentity",
    "ReadBases",
    "base_identity",
    "entry_key",
    "id_to_title",
    "joined_identity",
    "one_page",
    "same_base",
    "stated_detail",
    "statement_hub_id",
    "statement_identity",
    "statement_is_own",
    "statement_key",
    "without_written",
]

#: A word ``id_to_title`` keeps as written: a version (``v1.2``) or one that
#: starts with a digit (``7b``).
_KEPT_WORD_RE: Final = re.compile(r"(?:v\d+(?:\.\d+)*|\d.*)")
#: What starts a written key: no name key of a stated text starts with it.
_WRITTEN_MARK: Final = "\n"
#: What ends the written key of a name ``gguf-py`` cannot write
#: (:func:`_written_key`): no key of a name it writes holds it.
_AS_WRITTEN: Final = "as written"
#: ASCII upper-case letters to lower case (:func:`_ascii_lower`).
_ASCII_LOWER: Final = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"
)


class BaseDetail(NamedTuple):
    """What a GGUF entry states of a base model beside its text: whether
    the text is a *display* name (``name``, never a Hub id), the
    *version* and *organization* it states, the *url* it states (the
    locator of a display name; ``None``: none), and whether the text is a
    ``repo_url`` (*repo*: a Hub model page, as ``gguf-py`` writes one; of a
    display name, whether its entry states a ``repo_url`` that cannot be a
    locator, and that ``repo_url``, *repo_url*: a card's local path is
    matched by it, :mod:`pitloom.core.base_model_path`)."""

    display: bool
    version: str | None = None
    organization: str | None = None
    url: str | None = None
    repo: bool = False
    repo_url: str | None = None


class ReadBases(NamedTuple):
    """A model's base models as Pitloom left them when it read a source of
    them: the *texts*, the *details* and the *relations* of each by its
    index (``base_models``, ``base_model_details`` and
    ``base_model_relations_at`` of
    :class:`~pitloom.core.ai_metadata.AiModelMetadata`), and their
    provenance *entry* (``""``: none), with the *relation_entry* beside it
    (``base_model_relation``'s). A library caller
    that states other base models differs from it
    (:mod:`pitloom.core.base_model_caller`)."""

    texts: tuple[str, ...]
    details: dict[int, BaseDetail]
    relations: dict[int, tuple[str, ...]]
    entry: str = ""
    relation_entry: str = ""

    def related(self) -> list[tuple[int, tuple[str, ...]]]:
        """The index of each base model read that has a relation, and its
        relations: not one a library caller states at an index that has no
        base model yet."""
        places = range(len(self.texts))
        return [(at, words) for at, words in self.relations.items() if at in places]


if TYPE_CHECKING:
    from typing import TypeAlias

    #: A base model as stated: its text and the detail its source states.
    Statement: TypeAlias = tuple[str, BaseDetail | None]


class BaseIdentity(NamedTuple):
    """What a stated base model is compared by: the *keys* of its text
    (:func:`statement_identity`), the *version* and *organization* its
    source states (``None``: unknown), and the keys of the page it states
    (*locus*: :func:`~pitloom.core.base_model_key.base_model_identity` of
    its locator; ``None``: none stated)."""

    keys: frozenset[str]
    version: str | None = None
    organization: str | None = None
    locus: frozenset[str] | None = None


def id_to_title(text: str) -> str:
    """*text* as ``gguf.metadata.Metadata.id_to_title`` (gguf 0.19.0)
    writes it: each ``-`` a space, runs of white space one, each word in
    lower case title-cased unless it is a version or starts with a digit
    (``bert-base-uncased`` is ``Bert Base Uncased``, ``gpt2`` ``Gpt2``)."""
    return " ".join(
        word.title() if word.islower() and not _KEPT_WORD_RE.fullmatch(word) else word
        for word in text.strip().replace("-", " ").split()
    )


def _ascii_lower(text: str) -> str:
    """*text* with only its ASCII letters in lower case: a Hub id is ASCII,
    so no other letter (the Kelvin sign) folds into one of its letters."""
    return text.translate(_ASCII_LOWER)


def _writable(text: str) -> bool:
    """Whether :func:`id_to_title` can write *text* from some spelling of
    an id: it is ASCII, as a Hub id is (``Straße`` keeps its case), and
    :func:`id_to_title` writes it so itself (``Gpt2``, ``GPT2``, not
    ``gpt2``)."""
    return text.isascii() and id_to_title(text) == text


def _written_key(name: str, organization: str | None) -> str:
    """The key a display *name* of *organization* meets a card's id by: the
    two as ``gguf-py`` writes them (no name key of a text is one), in any
    ASCII letter case, as the Hub compares ids (``GPT2`` is ``gpt2``, so
    ``gguf-py``'s ``GPT2`` and ``Gpt2`` name one model). A name or an
    organisation ``gguf-py`` cannot write (``gpt2``) keeps its case, and
    meets only the same text."""
    if _writable(name) and (organization is None or _writable(organization)):
        org = None if organization is None else _ascii_lower(organization)
        return _WRITTEN_MARK + json.dumps([_ascii_lower(name), org])
    return _WRITTEN_MARK + json.dumps([name, organization, _AS_WRITTEN])


def _exact_key(text: str) -> str:
    """The key a text meets the same text by, stripped (a JSON string: no
    :func:`_written_key`, a JSON list, is one)."""
    return _WRITTEN_MARK + json.dumps(text.strip())


def entry_key(name: str | None, organization: str | None, repo_url: str | None) -> str:
    """The key a card's local path and the GGUF display name ``gguf-py``
    writes from it meet by (:func:`~pitloom.core.base_model_path.fold_paths`):
    the entry's *name*, *organization* and *repo_url*, exactly (no name key
    of a text, no :func:`_written_key` and no :func:`_exact_key` is one)."""
    return _WRITTEN_MARK + json.dumps(["gguf-py", name, organization, repo_url])


def without_written(keys: frozenset[str]) -> frozenset[str]:
    """*keys* with no :func:`_written_key` and no :func:`_exact_key`: the
    keys a package's name or locator meets them by."""
    return frozenset(key for key in keys if not key.startswith(_WRITTEN_MARK))


def _written_of_id(text: str) -> frozenset[str]:
    """The written key of the Hub id *text* names
    (:func:`~pitloom.core.base_model_key.hub_model_of`): its name part and
    owner through :func:`id_to_title`, as ``gguf-py`` writes an id; none for
    a text that names no Hub model."""
    hub_id = hub_model_of(text)
    if hub_id is None:
        return frozenset()
    owner, _, name = hub_id.rpartition("/")
    return frozenset({_written_key(id_to_title(name), id_to_title(owner) or None)})


def statement_key(text: str, detail: BaseDetail | None) -> tuple[str, str | None]:
    """The package name and locator of the base model stated as *text*
    with *detail*: a display name as written, its stated ``url`` the
    locator (both by
    :func:`~pitloom.core.unkept_params.mask_value`); any
    other text by
    :func:`~pitloom.core.base_model_key.base_model_key`, but a ``repo_url``
    on a Hub host that names no Hub model (``gguf-py`` writes
    ``https://huggingface.co//data/m`` for a card's local path) has no
    locator: it is no page of the model."""
    if detail is not None and detail.display:
        url = detail.url
        return mask_value(text), None if url is None else mask_value(url)
    name, locator = base_model_key(text)
    if detail is not None and detail.repo and not names_hub_model(text):
        return name, None if is_hub_url(text) else locator
    return name, locator


def statement_identity(text: str, detail: BaseDetail | None) -> frozenset[str]:
    """The keys the base model stated as *text* with *detail* is compared
    by: a display name's :func:`_written_key` (with the
    :func:`~pitloom.core.base_model_key.base_model_identity` of its stated
    ``url``); any other text's identity and the written key of the Hub id
    it names. Two Hub ids that differ by more than letter case never share a
    written key (the Hub allows no ``--`` and no edge ``-``). A display name
    of no organisation also meets a text that names no Hub model spelt
    exactly as it is (:func:`_exact_key`); a Hub id only by its written
    key. The value of a ``code`` or ``model_key`` parameter is part of
    none."""
    text = mask_unkept(text)
    if detail is not None and detail.display:
        keys = frozenset({_written_key(text, detail.organization)})
        if detail.organization is None:
            keys |= {_exact_key(text)}
        if detail.url is not None:
            keys |= base_model_identity(detail.url)
        return keys
    written = _written_of_id(text)
    return base_model_identity(text) | (written or {_exact_key(text)})


def statement_hub_id(text: str, detail: BaseDetail | None) -> str | None:
    """The Hub id the base model stated as *text* names: none for a
    display name, else :func:`~pitloom.core.base_model_key.hub_model_of`."""
    if detail is not None and detail.display:
        return None
    return hub_model_of(text)


def statement_is_own(own_key: str, text: str, detail: BaseDetail | None) -> bool:
    """Whether the base model stated as *text* with *detail* names the
    model whose name compares as *own_key*: a display name whose ``url``
    names it, spelt as that name
    (:func:`~pitloom.core.base_model_key.package_key`), or that ``gguf-py``
    writes from that Hub id, by the rule of the fold
    (:func:`_written_key`: any ASCII letter case of the id, never a name
    ``gguf-py`` cannot write; a name that is no Hub id, as another display
    name of no organisation is met); any other text by
    :func:`~pitloom.core.base_model_key.is_own_base`."""
    if detail is None or not detail.display:
        return is_own_base(own_key, text)
    if detail.url is not None and is_own_base(own_key, detail.url):
        return True
    if package_key(text) == own_key:
        return True
    written = _written_key(text, detail.organization)
    if hub_model_of(own_key) is None:  # a name of no Hub id, as a display name
        return written == _written_key(own_key, None)
    return written in _written_of_id(own_key)


def base_identity(text: str, detail: BaseDetail | None) -> BaseIdentity:
    """The identity of the base model stated as *text* with *detail*: its
    keys, the version and the organisation its source states, and the
    keys of the page it states (its *locus*: a display name's ``url``; any
    other text's own, when it has a locator,
    :func:`statement_key`)."""
    keys = statement_identity(text, detail)
    if detail is not None and detail.display:
        locus = base_model_identity(detail.url) if detail.url else None
    elif statement_key(text, detail)[1] is not None:
        locus = base_model_identity(text)
    else:
        locus = None
    if detail is None:
        return BaseIdentity(keys, locus=locus)
    return BaseIdentity(keys, detail.version, detail.organization, locus)


def _agree(first: str | None, second: str | None) -> bool:
    """Whether two stated values can be one: equal, or one unknown."""
    return first is None or second is None or first == second


def _value_key(value: str | None) -> str | None:
    """What a stated version or organisation is compared by: in any ASCII
    letter case (``gguf-py`` writes either from the spelling of a Hub id,
    which the Hub compares so: ``Microsoft`` and ``MICROSOFT``, ``v0.2``
    and ``V0.2`` are one)."""
    return None if value is None else _ascii_lower(value)


def one_page(first: frozenset[str] | None, second: frozenset[str] | None) -> bool:
    """Whether two loci can be one page: one unknown, or they share a key
    (two Hub ids that differ by more than letter case never do)."""
    return first is None or second is None or bool(first & second)


def same_base(first: BaseIdentity, second: BaseIdentity) -> bool:
    """Whether two identities can name one model: they share a key, the
    pages they state can be one (a display name whose ``url`` names
    another model is not that model, whatever its text), and neither the
    version nor the organisation differs where both state one (a source
    that states none, such as a card, names any release; so does a GGUF
    entry that leaves it out)."""
    return (
        bool(first.keys & second.keys)
        and one_page(first.locus, second.locus)
        and _agree(_value_key(first.version), _value_key(second.version))
        and _agree(_value_key(first.organization), _value_key(second.organization))
    )


def joined_identity(first: BaseIdentity, second: BaseIdentity) -> BaseIdentity:
    """The identity of one model *first* and *second* both name
    (:func:`same_base`): every key and page key of either, and the version
    and the organisation either states (an unknown one never stays
    unknown, nor becomes a value of its own)."""
    loci = [locus for locus in (first.locus, second.locus) if locus is not None]
    return BaseIdentity(
        first.keys | second.keys,
        first.version if first.version is not None else second.version,
        first.organization if first.organization is not None else second.organization,
        frozenset().union(*loci) if loci else None,
    )


def stated_detail(identity: BaseIdentity) -> tuple[str | None, str | None]:
    """The version and the organisation *identity* states, as they are
    compared (:func:`_value_key`)."""
    return _value_key(identity.version), _value_key(identity.organization)
