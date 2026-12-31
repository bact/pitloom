# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which statements stand for the licence of a package: the one of the source
is chosen for it, with what that source and the others state beside it.

See also: :mod:`pitloom.extract._license_root` (what is declared and concluded
from them) and :mod:`pitloom.extract._license_root_list` (the classifiers).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from pitloom.core.field_conflict import FieldConflict
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_relation import (
    names_no_licence,
    statement_family,
    states_proprietary,
)
from pitloom.extract._license_root_conflict import metadata_conflict
from pitloom.extract._license_root_list import (
    Standing,
    other_list,
    own_standing,
    say_passed_lists,
    without_replaced,
)
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootRead,
    other_metadata,
    read_beside,
)
from pitloom.extract._license_root_values import licences_recorded
from pitloom.extract._license_words import tells_a_licence

__all__ = ["Heard", "heard_of", "passed_lists"]


class Heard(NamedTuple):
    """The statements that stand for a package's licence."""

    #: The metadata's statement; ``None`` when it is silent, or several.
    main: RootRead | None
    #: The licences of several classifiers, each on its own.
    listed: tuple[RootRead, ...]
    #: What else the metadata states.
    others: tuple[RootRead, ...]
    #: Those that stand and the files', each read beside the others.
    stated: list[RootRead]
    #: The names of the classifiers that an expression replaces.
    left_out: tuple[str, ...] = ()
    #: The one the licence concluded is of: :attr:`main`, or the licence
    #: beside it when it names none.
    settled: RootRead | None = None
    #: Whether a licence file that was not read leaves the licence open.
    is_open: bool = False

    def reads_after(self, main: RootRead | None) -> list[RootRead]:
        """Each statement heard, after *main*, the settled one if any."""
        return [r for r in (main, *self.stated, *self.others) if r is not None]


def _declaring_beside(
    main: RootRead | None, metadata: ProjectMetadata
) -> RootRead | None:
    """The first other statement of the project's metadata that declares a
    licence, when *main*, its settled one, names none (``see LICENSE``
    beside the ``MIT License`` classifier), is too long to be matched or names a
    family; a licence before a family, which says less."""
    if main is None or main.source is None:
        return None
    is_family = statement_family(main.statement) is not None
    is_silent = names_no_licence(main.statement) or main.over_cap is not None
    if not is_family and not is_silent:
        return None
    found = [r for r in other_metadata(main, metadata) if r.declares]
    named = (
        r
        for r in found
        if r.statement.expression is not None or states_proprietary(r.statement)
    )
    return next(named, found[0] if found and not is_family else None)


def _list_beside(
    main: RootRead, metadata: ProjectMetadata, recorded: set[str]
) -> Standing:
    """The list of another source when *main* names no licence, nor tells of
    one (``GPL``), and is in no conflict (*recorded*)."""
    read = main.statement
    if recorded or not names_no_licence(read) or tells_a_licence(read):
        return Standing()
    return other_list(main, metadata) or Standing()


def heard_of(
    settled: RootRead | None,
    apart: Sequence[RootRead],
    metadata: ProjectMetadata,
    conflicts: Sequence[FieldConflict],
) -> tuple[Heard, FieldConflict | None]:
    """The statements that stand for the licence of the project's *metadata*,
    *settled* or what its source says with its list of classifiers, with the
    files *apart* from it; and the conflict of two statements of the
    metadata, when no reader found one (*conflicts*)."""
    if (main := settled) is None:
        return Heard(None, (), (), list(apart), ()), None
    said, metadata = metadata, without_replaced(main, metadata)
    beside, found = _declaring_beside(main, metadata), None
    if not conflicts:
        found = metadata_conflict(main, beside, metadata)
    recorded = licences_recorded(conflicts if found is None else (found,))
    own = Standing()
    # another source that names a licence goes before the list
    if beside is None or main.classified:
        own = own_standing(main, said) or own
    if main.names in recorded:
        beside = None
    if beside is None and own == Standing():
        own = _list_beside(main, metadata, recorded)
    others = tuple(other_metadata(main, metadata))
    held = {(r.source, r.text) for r in others}
    others += tuple(r for r in own.vague if (r.source, r.text) not in held)
    if own.one not in (None, main) and beside is None:
        main, others = own.one or main, (main, *others)
    if own.listed:
        stated = read_beside([*own.listed, *apart], others)
        others = others if main.classified else (main, *others)
        listed = tuple(stated[: len(own.listed)])
        return Heard(None, listed, others, stated), found
    if beside is not None and main.declares:
        # a family beside one of its licences, or one it is not told of
        main, beside = beside, None
    stated = [main, *apart] if beside is None else [main, beside, *apart]
    stated = read_beside(stated, others)
    heard = Heard(stated[0], (), others, stated, own.left_out)
    return heard._replace(settled=beside or stated[0]), found


def passed_lists(
    main: RootRead | None,
    heard: Heard,
    metadata: ProjectMetadata,
    declared: Sequence[RootRead],
    recorded: set[str],
) -> list[StatedLicence]:
    """The lists of *metadata* passed over, said
    (:func:`~pitloom.extract._license_root_list.say_passed_lists`)."""
    # beside a conflict that a reader found, a source's own list is not compared
    if metadata.field_conflicts.get(DECLARED_KEY) and not heard.left_out:
        main = None
    return say_passed_lists(main, metadata, declared, recorded)
