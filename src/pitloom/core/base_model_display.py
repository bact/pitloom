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
organization, through the same (:func:`written_key`). A display name is
never read back into an id.

A stated base model is compared by one identity
(:func:`base_identity`): the keys of its text and the ``version`` and
``organization`` its source states. Two statements name one model when
they share a key and no version or organization both state differs
(:func:`same_base`): a value one leaves out is unknown, and agrees with
any. Every route folds a model's statements into its base models by one
rule (:func:`fold_bases`): the assembler's packages, an enrichment run's
additions and an enrichment fragment's, and the Model Provenance Kit's
count.

See also: :mod:`pitloom.core.base_model_key` (a stated text's name,
locator and identity) and :mod:`pitloom.core.base_models` (what a source
states).
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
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

__all__ = [
    "BaseDetail",
    "BaseFold",
    "BaseGroup",
    "BaseIdentity",
    "base_identity",
    "fold_bases",
    "id_to_title",
    "joined_identity",
    "lead_index",
    "same_base",
    "statement_hub_id",
    "statement_identity",
    "statement_is_own",
    "statement_key",
    "without_written",
    "written_key",
]

#: A word ``id_to_title`` keeps as written: a version (``v1.2``) or one that
#: starts with a digit (``7b``).
_KEPT_WORD_RE: Final = re.compile(r"(?:v\d+(?:\.\d+)*|\d.*)")
#: What starts a written key: no name key of a stated text starts with it.
_WRITTEN_MARK: Final = "\n"


class BaseDetail(NamedTuple):
    """What a GGUF entry states of a base model beside its text: whether
    the text is a *display* name (``name``, never a Hub id), the
    *version* and *organization* it states, the *url* it states (the
    locator of a display name; ``None``: none), and whether the text is a
    ``repo_url`` (*repo*: a Hub model page, as ``gguf-py`` writes one)."""

    display: bool
    version: str | None = None
    organization: str | None = None
    url: str | None = None
    repo: bool = False


if TYPE_CHECKING:
    from typing import TypeAlias

    #: A base model as stated: its text and the detail its source states.
    Statement: TypeAlias = tuple[str, BaseDetail | None]


class BaseIdentity(NamedTuple):
    """What a stated base model is compared by (:func:`base_identity`):
    the *keys* of its text (:func:`statement_identity`), and the
    *version* and *organization* its source states (``None``: unknown)."""

    keys: frozenset[str]
    version: str | None = None
    organization: str | None = None


class BaseGroup(NamedTuple):
    """One base model of a model's statements (:func:`fold_bases`): the
    index of each statement that names it (*members*, in order), the one
    its package is named by (*lead*, :func:`lead_index`) and the identity
    of them all (*identity*, :func:`joined_identity`)."""

    members: tuple[int, ...]
    lead: int
    identity: BaseIdentity


class BaseFold(NamedTuple):
    """A model's statements folded into its base models (:func:`fold_bases`):
    the *groups*, in the order of their first statement, and each
    statement that names several of them (*shared*: its index, and the
    position of each group it names), which is a base model of none."""

    groups: tuple[BaseGroup, ...]
    shared: tuple[tuple[int, tuple[int, ...]], ...]


def id_to_title(text: str) -> str:
    """*text* as ``gguf.metadata.Metadata.id_to_title`` (gguf 0.19.0)
    writes it: each ``-`` a space, runs of white space one, each word in
    lower case title-cased unless it is a version or starts with a digit
    (``bert-base-uncased`` is ``Bert Base Uncased``, ``gpt2`` ``Gpt2``)."""
    return " ".join(
        word.title() if word.islower() and not _KEPT_WORD_RE.fullmatch(word) else word
        for word in text.strip().replace("-", " ").split()
    )


def written_key(name: str, organization: str | None) -> str:
    """The key a display *name* of *organization* meets a card's id by: the
    two as ``gguf-py`` writes them (no name key of a text is one)."""
    return _WRITTEN_MARK + json.dumps([name, organization])


def _exact_key(text: str) -> str:
    """The key a text meets the same text by, stripped (a JSON string: no
    :func:`written_key`, a JSON list, is one)."""
    return _WRITTEN_MARK + json.dumps(text.strip())


def without_written(keys: frozenset[str]) -> frozenset[str]:
    """*keys* with no :func:`written_key` and no :func:`_exact_key`: the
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
    return frozenset({written_key(id_to_title(name), id_to_title(owner) or None)})


def statement_key(text: str, detail: BaseDetail | None) -> tuple[str, str | None]:
    """The package name and locator of the base model stated as *text*
    with *detail*: a display name as written, its stated ``url`` the
    locator; any other text by
    :func:`~pitloom.core.base_model_key.base_model_key`, but a ``repo_url``
    on a Hub host that names no Hub model (``gguf-py`` writes
    ``https://huggingface.co//data/m`` for a card's local path) has no
    locator: it is no page of the model."""
    if detail is not None and detail.display:
        return text, detail.url
    name, locator = base_model_key(text)
    if detail is not None and detail.repo and not names_hub_model(text):
        return name, None if is_hub_url(text) else locator
    return name, locator


def statement_identity(text: str, detail: BaseDetail | None) -> frozenset[str]:
    """The keys the base model stated as *text* with *detail* is compared
    by: a display name's :func:`written_key` (with the
    :func:`~pitloom.core.base_model_key.base_model_identity` of its stated
    ``url``); any other text's identity and the written key of the Hub id
    it names. Two Hub ids that differ by more than letter case never share a
    written key (the Hub allows no ``--`` and no edge ``-``). A display name
    of no organization also meets a text spelt exactly as it is
    (:func:`_exact_key`)."""
    if detail is not None and detail.display:
        keys = frozenset({written_key(text, detail.organization)})
        if detail.organization is None:
            keys |= {_exact_key(text)}
        if detail.url is not None:
            keys |= base_model_identity(detail.url)
        return keys
    return base_model_identity(text) | _written_of_id(text) | {_exact_key(text)}


def statement_hub_id(text: str, detail: BaseDetail | None) -> str | None:
    """The Hub id the base model stated as *text* names: none for a
    display name, else :func:`~pitloom.core.base_model_key.hub_model_of`."""
    if detail is not None and detail.display:
        return None
    return hub_model_of(text)


def statement_is_own(own_key: str, text: str, detail: BaseDetail | None) -> bool:
    """Whether the base model stated as *text* with *detail* names the
    model whose name compares as *own_key*: a display name spelt as that
    name (in any letter case) or whose ``url`` names it; any other text by
    :func:`~pitloom.core.base_model_key.is_own_base`."""
    if detail is not None and detail.display:
        return package_key(text).lower() == own_key.lower() or (
            detail.url is not None and is_own_base(own_key, detail.url)
        )
    return is_own_base(own_key, text)


def base_identity(text: str, detail: BaseDetail | None) -> BaseIdentity:
    """The identity of the base model stated as *text* with *detail*: the
    one every route compares a stated base model by."""
    if detail is None:
        return BaseIdentity(statement_identity(text, None))
    return BaseIdentity(
        statement_identity(text, detail), detail.version, detail.organization
    )


def _agree(first: str | None, second: str | None) -> bool:
    """Whether two stated values can be one: equal, or one unknown."""
    return first is None or second is None or first == second


def same_base(first: BaseIdentity, second: BaseIdentity) -> bool:
    """Whether two identities can name one model: they share a key, and
    neither the version nor the organization differs where both state one
    (a source that states none, such as a card, names any release; so does
    a GGUF entry that leaves it out)."""
    return (
        bool(first.keys & second.keys)
        and _agree(first.version, second.version)
        and _agree(first.organization, second.organization)
    )


def joined_identity(first: BaseIdentity, second: BaseIdentity) -> BaseIdentity:
    """The identity of one model *first* and *second* both name
    (:func:`same_base`): every key of either, and the version and the
    organization either states (an unknown one never stays unknown, nor
    becomes a value of its own)."""
    return BaseIdentity(
        first.keys | second.keys,
        first.version if first.version is not None else second.version,
        first.organization if first.organization is not None else second.organization,
    )


def lead_index(statements: Sequence[Statement]) -> int:
    """The index of the statement of *statements* (one model's) that names
    its package: the first that names a Hub model id
    (:func:`statement_hub_id`: a card's ``gpt2`` over the GGUF display
    name ``Gpt2`` written from it), else the first."""
    return next(
        (i for i, stated in enumerate(statements) if statement_hub_id(*stated)), 0
    )


def fold_bases(statements: Sequence[Statement]) -> BaseFold:
    """*statements* (one model's, in order) folded into its base models:
    each joins the one earlier base model it names (:func:`same_base`),
    else is a base model of its own; one that names several (a card's
    ``Llama`` beside two releases a GGUF file states) is a base model of
    none, so it neither merges them nor adds one. The lead of each
    (:func:`lead_index`) does not depend on the order of its statements."""
    groups: list[tuple[list[int], BaseIdentity]] = []
    shared: list[tuple[int, tuple[int, ...]]] = []
    for index, (text, detail) in enumerate(statements):
        identity = base_identity(text, detail)
        meets = [i for i, (_, g) in enumerate(groups) if same_base(g, identity)]
        if not meets:
            groups.append(([index], identity))
        elif len(meets) > 1:
            shared.append((index, tuple(meets)))
        else:
            members, held = groups[meets[0]]
            members.append(index)
            groups[meets[0]] = (members, joined_identity(held, identity))
    return BaseFold(
        tuple(
            BaseGroup(
                tuple(members),
                members[lead_index([statements[i] for i in members])],
                identity,
            )
            for members, identity in groups
        ),
        tuple(shared),
    )
