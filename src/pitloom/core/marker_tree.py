# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A PEP 508 marker's tree walked with three-valued logic: a clause is
true, false or unknown (``None``), and so is the whole.

The caller judges each clause; what it cannot judge is ``None`` and never
decides the whole on its own.

See also: :mod:`pitloom.core.marker_here` (judged against the running
interpreter), :mod:`pitloom.extract.lock.pylock` (judged against the
active extras and dependency groups).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from packaging.markers import Marker

__all__ = ["evaluate_marker_tree"]


def _all3(values: list[bool | None]) -> bool | None:
    """3-valued ``all()``: ``False`` if any value is ``False``, else
    ``None`` if any value is ``None``, else ``True``."""
    if any(v is False for v in values):
        return False
    return None if any(v is None for v in values) else True


def _any3(values: list[bool | None]) -> bool | None:
    """3-valued ``any()``: ``True`` if any value is ``True``, else
    ``None`` if any value is ``None``, else ``False``."""
    if any(v is True for v in values):
        return True
    return None if any(v is None for v in values) else False


def _evaluate_node(
    node: Any, judge: Callable[[tuple[Any, Any, Any]], bool | None]
) -> bool | None:
    """One node of the tree: a leaf tuple, or a list of nodes interleaved
    with ``"and"``/``"or"`` operator strings.

    PEP 508 gives ``and`` higher precedence than ``or``, but
    ``Marker()._markers`` does not nest terms to reflect that: an
    unparenthesised ``A or B and C`` is one flat list
    ``[A, "or", B, "and", C]``. A left-to-right fold would compute
    ``(A or B) and C``. Each ``"or"`` therefore starts a new group, as in
    ``packaging.markers._evaluate_markers()``.
    """
    if isinstance(node, tuple):
        return judge(node)
    groups: list[list[bool | None]] = [[]]
    for item in node:
        if item == "or":
            groups.append([])
        elif item != "and":
            groups[-1].append(_evaluate_node(item, judge))
    return _any3([_all3(group) for group in groups])


def evaluate_marker_tree(
    marker: Marker, judge: Callable[[tuple[Any, Any, Any]], bool | None]
) -> bool | None:
    """*marker*, each of its clauses ``(lhs, op, rhs)`` judged by *judge*:
    ``True`` or ``False`` only when the clauses judged decide it whatever
    the unknown ones are, else ``None``."""
    # pylint: disable-next=protected-access
    return _evaluate_node(marker._markers, judge)  # noqa: SLF001
