# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The extra gate of a requirement: the extras its marker requires, read
from the marker's text, never by evaluating it, so the result does not
depend on the machine that builds the SBOM.

The one rule deciding whether a declared dependency belongs to an extra:
the edge kind (:mod:`pitloom.assemble.spdx3._dep_scope`) and the lock
pins asked for the project's extras
(:mod:`pitloom.extract.lock._extra_pins`) both read it here.
"""

from __future__ import annotations

import re
from typing import Final, NamedTuple, TypeAlias

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from pitloom.core.pep508 import MAX_MARKER_NESTING, marker_nesting

__all__ = [
    "Gate",
    "GateReading",
    "MarkerShapeError",
    "is_extra_gated",
    "parse_gate",
    "read_gate",
]

#: The extras a requirement is gated by, or ``None`` when it is required
#: (no extra gate). Never empty.
Gate: TypeAlias = "frozenset[str] | None"

_TOKEN = re.compile(
    r"""\s*(?:"[^"]*"|'[^']*'|===|==|!=|~=|<=|>=|<|>|\(|\)|[A-Za-z_][\w.]*)"""
)


class MarkerShapeError(ValueError):
    """The marker's extra gate cannot be isolated from its other terms."""


# pylint: disable-next=too-few-public-methods
class _Unisolated:
    """A term that tests an extra in a way no gate can be read from
    (``extra != "x"``, ``extra == "a" or python_version < "3.9"``)."""


_UNISOLATED: Final = _Unisolated()
#: What the parser reads a term as.
_Term: TypeAlias = "frozenset[str] | _Unisolated | None"


class GateReading(NamedTuple):
    """A marker's extra gate, and the extras an ``and`` requires together."""

    gate: Gate
    #: The extras of every ``and`` requiring two or more different extras
    #: at once (``extra == "x" and extra == "dev"``: a requirement with an
    #: extra marker of its own, declared in another extra); empty if none.
    #: Each such ``and`` gates by any of its extras, the condition that
    #: they hold together ignored.
    joined: frozenset[str]
    #: Whether an ``and`` joins a term no gate can be read from to the
    #: *gate* (``extra != "x" and extra == "dev"``): its condition is
    #: ignored, as the requirement still needs the extras of *gate*.
    partial: bool = False


# pylint: disable-next=too-few-public-methods
class _GateParser:
    """Recursive-descent reader of a marker's text: ``or`` of ``and`` of
    comparisons or parenthesised sub-markers."""

    def __init__(self, marker: str) -> None:
        text = marker.strip()
        self._tokens: list[str] = []
        pos = 0
        while pos < len(text):
            match = _TOKEN.match(text, pos)
            if match is None:
                raise MarkerShapeError(text)
            self._tokens.append(match.group().strip())
            pos = match.end()
        self._pos = 0
        #: The extras of each ``and`` of several.
        self.joined: list[frozenset[str]] = []
        self.partial = False

    def parse(self) -> Gate:
        """The whole marker's gate."""
        gate = self._or()
        if self._pos != len(self._tokens):
            raise MarkerShapeError(self._tokens[self._pos])
        if isinstance(gate, _Unisolated):
            raise MarkerShapeError("no extra gate can be isolated")
        return gate

    def _peek(self) -> str | None:
        return self._tokens[self._pos] if self._pos < len(self._tokens) else None

    def _next(self) -> str:
        token = self._peek()
        if token is None:
            raise MarkerShapeError("unexpected end")
        self._pos += 1
        return token

    def _or(self) -> _Term:
        joined, partial = len(self.joined), self.partial
        terms = [self._and()]
        while self._peek() == "or":
            self._pos += 1
            terms.append(self._and())
        if all(term is None for term in terms):
            return None
        gates = [term for term in terms if isinstance(term, frozenset)]
        if len(gates) != len(terms):
            # e.g. `extra == "a" or python_version < "3.9"`
            del self.joined[joined:]  # of a term that gates nothing
            self.partial = partial
            return _UNISOLATED
        return frozenset().union(*gates)

    def _and(self) -> _Term:
        terms = [self._atom()]
        while self._peek() == "and":
            self._pos += 1
            terms.append(self._atom())
        extra_gates = {term for term in terms if isinstance(term, frozenset)}
        is_unisolated = _UNISOLATED in terms
        if not extra_gates:
            return _UNISOLATED if is_unisolated else None
        self.partial = self.partial or is_unisolated
        union: frozenset[str] = frozenset().union(*extra_gates)
        if len(extra_gates) > 1:
            self.joined.append(union)
        return union

    def _atom(self) -> _Term:
        if self._peek() == "(":
            self._pos += 1
            gate = self._or()
            if self._next() != ")":
                raise MarkerShapeError("unbalanced parenthesis")
            return gate
        lhs, op = self._next(), self._next()
        if op == "not":
            op = f"not {self._next()}"
        rhs = self._next()
        if "extra" not in (lhs, rhs):
            return None
        value = rhs if lhs == "extra" else lhs
        if op != "==" or value[:1] not in ('"', "'") or not value[1:-1].strip():
            return _UNISOLATED
        return frozenset({canonicalize_name(value[1:-1])})


def read_gate(marker: str) -> GateReading:
    """The extra gate of a requirement whose marker reads *marker*
    (``None`` when it names no extra), and the extras an ``and`` requires
    together (:attr:`GateReading.joined`): ``extra == "x" and extra ==
    "dev"`` is gated by ``dev`` and ``x``, as an ``or`` of them. A term no
    gate can be read from, joined by ``and``, leaves the gate of the rest
    (:attr:`GateReading.partial`): an entry of an extra ``dev`` keeps
    ``dev``, whatever its own marker.

    Raises:
        MarkerShapeError: the gate cannot be isolated (``extra == "a" or
            python_version < "3.9"``, ``extra != "x"``, with no isolated
            extra beside it), or *marker* nests
            over :data:`~pitloom.core.pep508.MAX_MARKER_NESTING`; the
            caller records the requirement as required.
    """
    if marker_nesting(marker, marker=True) > MAX_MARKER_NESTING:
        raise MarkerShapeError("nested too deep")
    parser = _GateParser(marker)
    try:
        gate = parser.parse()
    except RecursionError as exc:
        raise MarkerShapeError("nested too deep") from exc
    return GateReading(gate, frozenset().union(*parser.joined), parser.partial)


def parse_gate(marker: str) -> Gate:
    """The extra gate of :func:`read_gate`.

    Raises:
        MarkerShapeError: as :func:`read_gate`.
    """
    return read_gate(marker).gate


def is_extra_gated(req: Requirement) -> bool:
    """Whether *req* belongs to an extra only: its marker's gate isolates
    (:func:`parse_gate`); one that cannot is required."""
    try:
        return req.marker is not None and parse_gate(str(req.marker)) is not None
    except MarkerShapeError:
        return False
