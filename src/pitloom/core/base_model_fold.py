# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's stated base models folded into its base models, by the one
identity every route compares them by
(:func:`~pitloom.core.base_model_display.same_base`), whatever their
order: the assembler's packages, an enrichment run's additions and an
enrichment fragment's, and the Model Provenance Kit's count. Only two
statements that share a key, the detail a pass compares and a page (or
of which one states none) are compared, so the fold takes time linear in
a list of distinct base models, of releases of one name or of pages of
one name; many spellings of one model that state no page are still
compared pairwise.

See also: :mod:`pitloom.core.base_model_display` (the identity of one
statement) and :mod:`pitloom.core.base_models` (what a source states).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core.base_model_display import (
    BaseDetail,
    BaseIdentity,
    base_identity,
    joined_identity,
    one_page,
    same_base,
    stated_detail,
    statement_hub_id,
    statement_key,
)
from pitloom.core.base_model_path import fold_paths, is_local_path

if TYPE_CHECKING:
    from typing import TypeAlias

    from pitloom.core.base_model_display import Statement

__all__ = ["BaseFold", "BaseGroup", "fold_bases", "lead_index"]


class BaseGroup(NamedTuple):
    """One base model of a model's statements (:func:`fold_bases`): the
    index of each statement that names it (*members*, in order), the one
    its package is named by (*lead*, :func:`lead_index`), the identity
    of them all (*identity*, :func:`joined_identity`), and, when the lead
    states no locator, the statement naming several base models whose
    locator its package takes (*located*; ``None``: none)."""

    members: tuple[int, ...]
    lead: int
    identity: BaseIdentity
    located: int | None = None


class BaseFold(NamedTuple):
    """A model's statements folded into its base models (:func:`fold_bases`):
    the *groups*, in the order of their first statement; each statement
    that names several of them (*shared*: its index, and the position of
    each group it names), which is a base model of none; and each that
    states no page and names several that state different pages (*ties*:
    its index and the position of each), joined to the one its group is
    by sort order; and each card's local path no GGUF entry joined beside
    a GGUF display name (*apart*: its index, and that of another card
    text that gives the entry ``gguf-py`` writes from it, ``None``: none,
    :func:`~pitloom.core.base_model_path.fold_paths`; *several*: each of
    those that several GGUF entries are the one ``gguf-py`` writes from,
    and their count); and each statement
    naming several whose locator none of them takes (*unkept*: its index,
    and that of the statement whose locator they take instead)."""

    groups: tuple[BaseGroup, ...]
    shared: tuple[tuple[int, tuple[int, ...]], ...]
    ties: tuple[tuple[int, tuple[int, ...]], ...] = ()
    apart: tuple[tuple[int, int | None], ...] = ()
    unkept: tuple[tuple[int, int], ...] = ()
    several: tuple[tuple[int, int], ...] = ()


def _sort_key(text: str, detail: BaseDetail | None) -> tuple[str, str]:
    """A total order of statements that does not depend on where they
    stand: the text, then the detail."""
    return text, json.dumps(detail)


def _lead_rank(
    text: str, detail: BaseDetail | None
) -> tuple[bool, bool, bool, bool, str, str, str]:
    """How well the statement *text* with *detail* names its package (the
    least is best): one naming a Hub model id, then one with a locator,
    then one that is no local path (a path names a place, not a model:
    the GGUF display name written from it names the package), then one
    stating it (a URL over the id it names: a stated locator is never
    dropped), then by its package's name and :func:`_sort_key`."""
    key, locator = statement_key(text, detail)
    return (
        statement_hub_id(text, detail) is None,
        locator is None,
        detail is None and is_local_path(text),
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
        if one == other or not one_page(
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


#: A key of a statement and a mark of what else its bucket holds in common
#: (:func:`_by_key`).
_Bucket: TypeAlias = "tuple[str, object]"


def _by_key(
    identities: dict[int, BaseIdentity],
    marks: Callable[[BaseIdentity], Iterable[object]],
) -> dict[_Bucket, list[int]]:
    """Each key of *identities* (by index, in the order given) with each of
    the *marks* of the identity holding it, and the indices whose identity
    holds both, in that order: two identities that share no key never name
    one model (:func:`same_base`), and each pass compares only identities
    of the marks it needs, so only these are compared, not every two."""
    found: dict[_Bucket, list[int]] = {}
    for index, identity in identities.items():
        for mark in marks(identity):
            for key in identity.keys:
                found.setdefault((key, mark), []).append(index)
    return found


def _pages(identity: BaseIdentity) -> tuple[str | None, ...]:
    """The keys of the page *identity* states, or ``(None,)`` for none."""
    return (None,) if identity.locus is None else tuple(identity.locus)


class _Index(NamedTuple):
    """Identities by key and a mark (*whole*), and by key, that mark and
    a key of the page each states (*paged*, :func:`_pages`)."""

    whole: dict[_Bucket, list[int]]
    paged: dict[_Bucket, list[int]]

    @classmethod
    def of(
        cls,
        identities: dict[int, BaseIdentity],
        mark: Callable[[BaseIdentity], object],
    ) -> _Index:
        """The index of *identities* by each one's *mark*."""
        return cls(
            _by_key(identities, lambda i: (mark(i),)),
            _by_key(identities, lambda i: [(mark(i), p) for p in _pages(i)]),
        )

    def buckets(
        self, identity: BaseIdentity, marks: Iterable[object]
    ) -> list[list[int]]:
        """The buckets of the identities that share a key with *identity*,
        hold one of *marks*, and whose page can be one with its own
        (:func:`~pitloom.core.base_model_display.one_page`: one states
        none, or they share a key): two that state two pages never name one
        model, so a list of pages of one name is not compared pairwise."""
        marks = tuple(marks)
        if identity.locus is None:
            return [self.whole.get((k, m), []) for k in identity.keys for m in marks]
        return [
            self.paged.get((k, (m, p)), [])
            for k in identity.keys
            for m in marks
            for p in (None, *identity.locus)
        ]


def _sharing(index: int, buckets: list[list[int]], at: dict[int, int]) -> list[int]:
    """The indices after *index* (by their place *at*) in any of *buckets*
    (:func:`_by_key`), in that order."""
    found = {other for bucket in buckets for other in bucket if at[other] > at[index]}
    return sorted(found, key=at.__getitem__)


def _first_pass(
    statements: Sequence[Statement], identities: list[BaseIdentity]
) -> tuple[_Parts, dict[int, set[int]]]:
    """Join each two statements that name one model and state the same
    version and organisation (both none counts as the same), in an order
    of their own (:func:`_sort_key`), so a refused join does not depend on
    where they stand. A statement repeated as it is (its text and its
    detail) joins the first of its run: it meets every other statement as
    that one does. Return the parts, and each statement that states no
    page and names statements of several pages (:func:`_ties`)."""
    parts = _Parts(identities)
    order = sorted(range(len(statements)), key=lambda i: _sort_key(*statements[i]))
    leads: list[int] = []
    for index in order:
        if leads and statements[leads[-1]] == statements[index]:
            parts.join(leads[-1], index)
        else:
            leads.append(index)
    at = {index: place for place, index in enumerate(leads)}
    found = _Index.of({lead: identities[lead] for lead in leads}, stated_detail)
    for first in leads:
        one = identities[first]
        buckets = found.buckets(one, (stated_detail(one),))
        # Each shares a key, the detail and a page with it (or one states
        # none): the two name one model (same_base).
        for second in _sharing(first, buckets, at):
            parts.join(first, second)
    return parts, _ties(parts, {lead: identities[lead] for lead in leads})


def _ties(parts: _Parts, identities: dict[int, BaseIdentity]) -> dict[int, set[int]]:
    """Each of *identities* (by index) that states no page and shares a
    key and the detail with those of two or more parts that state
    different pages, and those parts' roots: it joined the one its order
    reached first. Each page of a key is looked at once, so a list of
    pages of one name is not compared pairwise."""
    paged: dict[tuple[str, object], dict[frozenset[str], int]] = {}
    for index, identity in identities.items():
        if identity.locus is not None:
            mark = stated_detail(identity)
            for key in identity.keys:
                paged.setdefault((key, mark), {}).setdefault(identity.locus, index)
    ties: dict[int, set[int]] = {}
    for index, identity in identities.items():
        if identity.locus is not None:
            continue
        mark = stated_detail(identity)
        roots = {
            parts.find(held)
            for key in identity.keys
            for held in paged.get((key, mark), {}).values()
        }
        if len(roots) > 1:
            ties[index] = roots
    return ties


#: How many values a statement can state beside its text: a version and an
#: organisation (:func:`_stated`).
_DETAILS: Final = 2


def _stated(identity: BaseIdentity) -> int:
    """How many of the version and the organisation *identity* states."""
    return sum(value is not None for value in stated_detail(identity))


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
    at = {root: place for place, root in enumerate(roots)}
    index = _Index.of({root: parts.identity[root] for root in roots}, _stated)
    joining: dict[int, list[int]] = {}
    for root in roots:
        identity = parts.identity[root]
        if _stated(identity) != level:
            continue
        wider = range(level + 1, _DETAILS + 1)
        sharing = {r for bucket in index.buckets(identity, wider) for r in bucket}
        named = tuple(
            r
            for r in sorted(sharing, key=at.__getitem__)
            if _broader(identity, parts.identity[r])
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
            if all(one_page(a, b) for at, a in enumerate(loci) for b in loci[at + 1 :]):
                for root in joiners:
                    parts.join(target, root)
    return shared


def _located(
    statements: Sequence[Statement],
    identities: list[BaseIdentity],
    found: dict[int, list[int]],
    shared: dict[int, tuple[int, ...]],
) -> tuple[dict[int, int], set[tuple[int, int]]]:
    """The statement naming several base models (of *shared*, by root)
    whose locator each part it names takes (by its root): of those with a
    locator, the one :func:`lead_index` ranks first (owner ruling R-07);
    and each other one whose page is not that one's and whose locator no
    part takes, with the one taken instead (said by the caller)."""
    offered: dict[int, list[int]] = {}
    for root, named in shared.items():
        for index in found[root]:
            if statement_key(*statements[index])[1] is not None:
                for target in named:
                    offered.setdefault(target, []).append(index)
    located: dict[int, int] = {}
    unkept: set[tuple[int, int]] = set()
    for target, held in offered.items():
        kept = held[lead_index([statements[i] for i in held])]
        located[target] = kept
        page = identities[kept].locus
        unkept.update(
            (index, kept)
            for index in held
            if not one_page(identities[index].locus, page)
        )
    taken = set(located.values())
    return located, {pair for pair in unkept if pair[0] not in taken}


def fold_bases(
    statements: Sequence[Statement], raw: Sequence[str] | None = None
) -> BaseFold:
    """*statements* (one model's) folded into its base models, whatever
    their order. First, each two that name one model (:func:`same_base`)
    and state the same version and organisation are one; one stating no
    page that names several of different pages joins the one its order
    reaches first (a tie, said by the caller). Then each that
    leaves either out joins the one base model it names that states more
    (one stating a value before one stating none); one naming several
    (a card's ``Llama`` beside two releases a GGUF file states) is a base
    model of none, so it neither merges them nor adds one, and one naming
    none is a base model of its own; each it names whose lead states no
    locator takes its locator, of several such statements of different
    pages the one :func:`lead_index` ranks first (the others' are
    *unkept*). A card's local path and the GGUF
    display name ``gguf-py`` writes from it alone share a key
    (:func:`~pitloom.core.base_model_path.fold_paths`). No base model
    holds two pages (two Hub ids that differ by more than letter case).
    Each is led by :func:`lead_index`. *raw*: each statement's text as its
    source states it, before it was stripped, which ``gguf-py`` writes an
    entry from (``None``: as given)."""
    identities = [base_identity(*statement) for statement in statements]
    paths = fold_paths(statements, raw)
    for index, keys in paths.keys.items():
        identities[index] = identities[index]._replace(
            keys=identities[index].keys | keys
        )
    parts, ties = _first_pass(statements, identities)
    shared = _second_pass(parts)
    found = parts.parts()
    groups = sorted((m, r) for r, m in found.items() if r not in shared)
    position = {root: at for at, (_, root) in enumerate(groups)}
    located, unkept = _located(statements, identities, found, shared)
    return BaseFold(
        tuple(
            _group(statements, members, parts.identity[root], located.get(root))
            for members, root in groups
        ),
        tuple(
            sorted(
                (index, tuple(sorted(position[parts.find(r)] for r in named)))
                for root, named in shared.items()
                for index in found[root]
            )
        ),
        _tied(ties, parts, position),
        tuple(sorted(paths.apart.items())),
        tuple(sorted(unkept)),
        tuple(sorted(paths.several.items())),
    )


def _group(
    statements: Sequence[Statement],
    members: list[int],
    identity: BaseIdentity,
    located: int | None,
) -> BaseGroup:
    """The base model of the statements at *members*, of *identity*, led
    by :func:`lead_index`; when its lead states no locator, at the one the
    statement at *located* (naming several, :func:`_located`) states, its
    page joined to *identity*."""
    lead = members[lead_index([statements[i] for i in members])]
    if located is None or statement_key(*statements[lead])[1] is not None:
        return BaseGroup(tuple(members), lead, identity)
    page = base_identity(*statements[located]).locus
    joined = joined_identity(identity, BaseIdentity(frozenset(), locus=page))
    return BaseGroup(tuple(members), lead, joined, located)


def _tied(
    ties: dict[int, set[int]], parts: _Parts, position: dict[int, int]
) -> tuple[tuple[int, tuple[int, ...]], ...]:
    """Each tie (:func:`_ties`) whose statement still names several base
    models once the fold is done, with the position of each, in order; one
    whose own part names several (a statement naming several, by
    *position*'s absence) is left out: the shared line says it."""
    found: list[tuple[int, tuple[int, ...]]] = []
    for index, roots in sorted(ties.items()):
        if parts.find(index) not in position:
            continue
        named = {parts.find(r) for r in roots} | {parts.find(index)}
        at = sorted(position[r] for r in named if r in position)
        if len(at) > 1:
            found.append((index, tuple(at)))
    return tuple(found)
