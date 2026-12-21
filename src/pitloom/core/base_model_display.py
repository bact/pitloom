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
(:func:`same_base`; an organisation in any ASCII letter case): a value one
leaves out is unknown, and agrees with any. Every route folds a model's
statements into its base models by one rule, whatever their order
(:func:`fold_bases`): the assembler's packages, an enrichment run's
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
    locator)."""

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
    """What a stated base model is compared by: the *keys* of its text
    (:func:`statement_identity`), the *version* and *organization* its
    source states (``None``: unknown), and the keys of the page it states
    (*locus*: :func:`~pitloom.core.base_model_key.base_model_identity` of
    its locator; ``None``: none stated)."""

    keys: frozenset[str]
    version: str | None = None
    organization: str | None = None
    locus: frozenset[str] | None = None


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


def _ascii_lower(text: str) -> str:
    """*text* with only its ASCII letters in lower case: a Hub id is ASCII,
    so no other letter (the Kelvin sign) folds into one of its letters."""
    return text.translate(_ASCII_LOWER)


def _writable(text: str) -> bool:
    """Whether :func:`id_to_title` can write *text* from some spelling of
    an id: it writes it so itself (``Gpt2``, ``GPT2``, not ``gpt2``)."""
    return id_to_title(text) == text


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
    by: a display name's :func:`_written_key` (with the
    :func:`~pitloom.core.base_model_key.base_model_identity` of its stated
    ``url``); any other text's identity and the written key of the Hub id
    it names. Two Hub ids that differ by more than letter case never share a
    written key (the Hub allows no ``--`` and no edge ``-``). A display name
    of no organisation also meets a text that names no Hub model spelt
    exactly as it is (:func:`_exact_key`); a Hub id only by its written
    key."""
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
    model whose name compares as *own_key*: a display name spelt as that
    name, or as ``gguf-py`` writes it from that Hub id (its name part and
    owner, the organisation, through :func:`id_to_title`), in any letter
    case, or whose ``url`` names it; any other text by
    :func:`~pitloom.core.base_model_key.is_own_base`."""
    if detail is None or not detail.display:
        return is_own_base(own_key, text)
    if detail.url is not None and is_own_base(own_key, detail.url):
        return True
    if package_key(text).lower() == own_key.lower():
        return True
    owner, _, name = own_key.rpartition("/")
    said = (text.lower(), (detail.organization or "").lower())
    return said == (id_to_title(name).lower(), id_to_title(owner).lower())


def _identity(text: str, detail: BaseDetail | None) -> BaseIdentity:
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


def _org_key(organization: str | None) -> str | None:
    """What a stated *organization* is compared by: in any ASCII letter
    case (``gguf-py`` writes it from a Hub owner, which the Hub compares
    so: ``Microsoft`` and ``MICROSOFT`` are one)."""
    return None if organization is None else _ascii_lower(organization)


def _one_page(first: frozenset[str] | None, second: frozenset[str] | None) -> bool:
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
        and _one_page(first.locus, second.locus)
        and _agree(first.version, second.version)
        and _agree(_org_key(first.organization), _org_key(second.organization))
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


def _sort_key(text: str, detail: BaseDetail | None) -> tuple[str, str]:
    """A total order of statements that does not depend on where they
    stand: the text, then the detail."""
    return text, json.dumps(detail)


def _lead_rank(
    text: str, detail: BaseDetail | None
) -> tuple[bool, bool, bool, str, str, str]:
    """How well the statement *text* with *detail* names its package (the
    least is best): one naming a Hub model id, then one with a locator,
    then one stating it (a URL over the id it names: a stated locator is
    never dropped), then by its package's name and :func:`_sort_key`."""
    key, locator = statement_key(text, detail)
    return (
        statement_hub_id(text, detail) is None,
        locator is None,
        text.strip() == key,
        key,
        *_sort_key(text, detail),
    )


def lead_index(statements: Sequence[Statement]) -> int:
    """The index of the statement of *statements* (one model's) that names
    its package, whatever their order (:func:`_lead_rank`): one that names
    a Hub model id (a card's ``gpt2`` over the GGUF display name ``Gpt2``
    written from it), a URL over the id it names, the same of either order
    of ``[Org/A, org/a]``."""
    return min(
        range(len(statements)), key=lambda i: _lead_rank(*statements[i]), default=0
    )


class _Parts:
    """Statements joined into parts (a union-find), each part's identity
    kept: a join that would put two pages in one part is refused."""

    def __init__(self, identities: list[BaseIdentity]) -> None:
        self.root = list(range(len(identities)))
        self.identity = dict(enumerate(identities))

    def find(self, index: int) -> int:
        """The part *index* is in."""
        while self.root[index] != index:
            self.root[index] = self.root[self.root[index]]
            index = self.root[index]
        return index

    def join(self, first: int, second: int) -> None:
        """Join the parts of *first* and *second*, unless their pages
        differ."""
        one, other = self.find(first), self.find(second)
        if one == other or not _one_page(
            self.identity[one].locus, self.identity[other].locus
        ):
            return
        self.root[other] = one
        self.identity[one] = joined_identity(
            self.identity[one], self.identity.pop(other)
        )

    def parts(self) -> dict[int, list[int]]:
        """Each part, by its root, its indices in order."""
        found: dict[int, list[int]] = {}
        for index in range(len(self.root)):
            found.setdefault(self.find(index), []).append(index)
        return found


def _detail_of(identity: BaseIdentity) -> tuple[str | None, str | None]:
    """The version and the organisation *identity* states, the
    organisation as it is compared (:func:`_org_key`)."""
    return identity.version, _org_key(identity.organization)


def _first_pass(
    statements: Sequence[Statement], identities: list[BaseIdentity]
) -> _Parts:
    """Join each two statements that name one model and state the same
    version and organisation (both none counts as the same), in an order
    of their own (:func:`_sort_key`), so a refused join does not depend on
    where they stand."""
    parts = _Parts(identities)
    order = sorted(range(len(statements)), key=lambda i: _sort_key(*statements[i]))
    for at, first in enumerate(order):
        for second in order[at + 1 :]:
            one, other = identities[first], identities[second]
            if _detail_of(one) == _detail_of(other) and same_base(one, other):
                parts.join(first, second)
    return parts


def _stated(identity: BaseIdentity) -> int:
    """How many of the version and the organisation *identity* states."""
    return sum(value is not None for value in _detail_of(identity))


def _broader(narrow: BaseIdentity, wide: BaseIdentity) -> bool:
    """Whether *wide* states every value *narrow* states, and more, and
    names the same model (:func:`same_base`)."""
    return _stated(wide) > _stated(narrow) and same_base(narrow, wide)


def _joining(
    parts: _Parts, level: int, shared: dict[int, tuple[int, ...]]
) -> dict[int, list[int]]:
    """The parts stating *level* values that each join the one part they
    name that states more (by its root: the roots joining it); each that
    names several goes in *shared* instead."""
    roots = [r for r in parts.parts() if r not in shared]
    joining: dict[int, list[int]] = {}
    for root in roots:
        if _stated(parts.identity[root]) != level:
            continue
        named = tuple(
            r for r in roots if _broader(parts.identity[root], parts.identity[r])
        )
        if len(named) > 1:
            shared[root] = named
        elif named:
            joining.setdefault(named[0], []).append(root)
    return joining


def _second_pass(parts: _Parts) -> dict[int, tuple[int, ...]]:
    """Join each part that leaves out a version or an organisation to the
    one part it names that states more, those stating one value before
    those stating none, each against the parts as the step before left
    them; return each that names several (by its root: the roots it
    names), which joins none. Parts that would put two pages in one part
    stay apart."""
    shared: dict[int, tuple[int, ...]] = {}
    for level in (1, 0):
        for target, joiners in _joining(parts, level, shared).items():
            loci = [
                parts.identity[r].locus
                for r in (target, *joiners)
                if parts.identity[r].locus is not None
            ]
            if all(
                _one_page(a, b) for at, a in enumerate(loci) for b in loci[at + 1 :]
            ):
                for root in joiners:
                    parts.join(target, root)
    return shared


def fold_bases(statements: Sequence[Statement]) -> BaseFold:
    """*statements* (one model's) folded into its base models, whatever
    their order. First, each two that name one model (:func:`same_base`)
    and state the same version and organisation are one. Then each that
    leaves either out joins the one base model it names that states more
    (one stating a value before one stating none); one naming several
    (a card's ``Llama`` beside two releases a GGUF file states) is a base
    model of none, so it neither merges them nor adds one, and one naming
    none is a base model of its own. No base model holds two pages (two
    Hub ids that differ by more than letter case). Each is led by
    :func:`lead_index`."""
    identities = [_identity(*statement) for statement in statements]
    parts = _first_pass(statements, identities)
    shared = _second_pass(parts)
    found = parts.parts()
    groups = sorted((m, r) for r, m in found.items() if r not in shared)
    position = {root: at for at, (_, root) in enumerate(groups)}
    return BaseFold(
        tuple(
            BaseGroup(
                tuple(members),
                members[lead_index([statements[i] for i in members])],
                parts.identity[root],
            )
            for members, root in groups
        ),
        tuple(
            sorted(
                (index, tuple(sorted(position[parts.find(r)] for r in named)))
                for root, named in shared.items()
                for index in found[root]
            )
        ),
    )
