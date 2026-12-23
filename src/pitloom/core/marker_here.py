# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether an environment marker is true or false here, when that is
certain: in the Python interpreter Pitloom runs in.

Certain only: a clause that names an extra or a dependency group, orders
a text (``platform_release >= "5"``), or compares a version with what is
no version, or a system's release with a version, is unknown, and an
unknown clause alone decides nothing.
The answer depends on the interpreter and the platform, so two machines
can differ.

See also: :mod:`pitloom.core.marker_tree` (the logic),
:mod:`pitloom.assemble.spdx3.deps_installed` (the pin that gives way).
"""

from __future__ import annotations

from typing import Any, Final

from packaging.markers import Marker, default_environment
from packaging.specifiers import InvalidSpecifier

from pitloom.core.marker_tree import evaluate_marker_tree
from pitloom.core.pep440 import (
    parse_specifier_set,
    parse_version,
    specifier_contains,
)

__all__ = ["is_false_here", "is_true_here"]

#: The marker variables compared as PEP 440 versions.
_VERSION_VARIABLES: Final = frozenset(
    {"python_version", "python_full_version", "implementation_version"}
)


def _operands(
    lhs: Any, rhs: Any, environment: dict[str, str]
) -> tuple[str, str, str] | None:
    """The variable a clause tests, and its left and right values;
    ``None`` when neither side is a variable of *environment* (``extra``,
    ``extras``, ``dependency_groups``) or both are."""
    names = [
        str(side)
        for side in (lhs, rhs)
        # A quoted literal serialises with its quotes, a variable bare.
        if side.serialize() == str(side) and str(side) in environment
    ]
    if len(names) != 1:
        return None
    (name,) = names
    if lhs.serialize() == name:
        return name, environment[name], str(rhs)
    return name, str(lhs), environment[name]


def _compared_as_versions(left: str, op: str, right: str) -> bool | None:
    """``left op right`` as PEP 440 compares them, else ``None``: a comma
    would make *right* several clauses, which a marker cannot hold."""
    if parse_version(left) is None or "," in right:
        return None
    try:
        return specifier_contains(parse_specifier_set(f"{op}{right}"), left)
    except InvalidSpecifier:
        return None


def _may_be_version(text: str) -> bool:
    """Whether *text* is a PEP 440 version, or a prefix match of one
    (``23.*``)."""
    return parse_version(text.removesuffix(".*")) is not None


def _judge(clause: tuple[Any, Any, Any], environment: dict[str, str]) -> bool | None:
    """One clause against *environment*, ``None`` when unknown."""
    lhs, raw_op, rhs = clause
    op = str(raw_op)
    found = _operands(lhs, rhs, environment)
    if found is None:
        return None
    name, left, right = found
    if op in ("in", "not in"):
        return (left in right) is (op == "in")
    if name in _VERSION_VARIABLES:
        return _compared_as_versions(left, op, right)
    if _may_be_version(left) and _may_be_version(right):
        # packaging compares some other variables as versions, or not, by its
        # release (platform_release "11" with "11.0"): not certain.
        return None
    if op in ("==", "!="):
        return (left == right) is (op == "==")
    return None


def _environment() -> dict[str, str]:
    """The running interpreter's marker variables."""
    environment = {key: str(value) for key, value in default_environment().items()}
    full = environment["python_full_version"]
    if full.endswith("+"):
        # A development build ("3.15.0a1+"): not a PEP 440 version as it is.
        environment["python_full_version"] = f"{full}local"
    return environment


def _answer(marker: Marker | None) -> bool | None:
    """*marker* in the interpreter Pitloom runs in, ``None`` when unknown;
    no marker is true."""
    if marker is None:
        return True
    environment = _environment()
    return evaluate_marker_tree(marker, lambda leaf: _judge(leaf, environment))


def is_true_here(marker: Marker | None) -> bool:
    """Whether *marker* is certainly true in the interpreter Pitloom runs
    in; ``True`` for no marker, ``False`` for one that cannot be decided."""
    return _answer(marker) is True


def is_false_here(marker: Marker | None) -> bool:
    """Whether *marker* is certainly false in the interpreter Pitloom runs
    in; ``False`` for no marker and for one that cannot be decided."""
    return _answer(marker) is False
