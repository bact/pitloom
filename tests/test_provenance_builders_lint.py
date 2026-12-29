# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: a provenance string is written by the printers of the claim
model only (:func:`pitloom.core.claim.claim_string`,
:func:`pitloom.core.claim.outcome_string`), which escape what they are given,
so a ``|`` in a file, label or archive name cannot add a segment.

It reads the source of ``src/pitloom`` (not the printers' own modules) for
f-strings and ``+`` concatenations:

- R1: a string whose literal text holds a segment key (``Source:`` and every
  other key of :data:`pitloom.core.claim.KEY_ORDER`, a numbered key) or
  ``Fetched from`` interpolates only a literal, an ``UPPER_CASE`` constant or
  a call of an approved writer.
- R2: a ``" | ".join(...)`` (a separator holding `` | ``, not a regex
  alternation's ``"|"``) joins only what a comprehension passes through
  the sanitiser.

See also: tests/test_messages_quote_paths.py (the same kind of scan for
paths in messages), tests/test_provenance_key_sets.py (the runtime net).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from pitloom.core.claim import KEY_ORDER

_SRC = Path(__file__).parent.parent / "src" / "pitloom"
_PRINTERS = {"core/claim/_string.py", "core/claim/_outcome.py"}

#: Literal text that makes a string a provenance source or a segment whose
#: value names one (R1).
_SOURCE_MARKERS = (
    "Resolution-",
    "Expansion-",
    "Fetched from",
    *(f"{key}:" for key in KEY_ORDER),
)
_CONSTANT = re.compile(r"^_*[A-Z][A-Z0-9_]*$")

#: Calls whose result is safe in a provenance string: the printers, and the
#: sanitiser of one value.
_APPROVED = frozenset({"claim_string", "outcome_string", "sanitize_provenance_text"})

#: (file relative to src/pitloom, interpolated expression) -> why it is safe.
_ALLOWED: dict[tuple[str, str], str] = {
    (
        "assemble/spdx3/_fragments_classless.py",
        "cm.reason_class(reason)",
    ): "a class of the closed vocabulary, compared and not written",
    ("export/_spdx3_credentials/_earlier.py", "notes"): "read, not written",
}


def _called_name(node: ast.AST) -> str:
    if not isinstance(node, ast.Call):
        return ""
    func = node.func
    return func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")


def _is_safe(node: ast.expr) -> bool:
    """R1: a literal, an ``UPPER_CASE`` constant or an approved call."""
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.Name):
        return _CONSTANT.match(node.id) is not None
    if isinstance(node, ast.Attribute):
        return _CONSTANT.match(node.attr) is not None
    return _called_name(node) in _APPROVED


def _operands(node: ast.expr) -> list[ast.expr]:
    """The operands of a ``+`` chain, left to right."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _operands(node.left) + _operands(node.right)
    return [node]


def _fstring_parts(node: ast.JoinedStr) -> tuple[str, list[ast.expr]]:
    """The literal text and the interpolated expressions of an f-string."""
    text, values = "", []
    for value in node.values:
        if isinstance(value, ast.FormattedValue):
            values.append(value.value)
        elif isinstance(value, ast.Constant):
            text += str(value.value)
    return text, values


def _parts(node: ast.expr) -> tuple[str, list[ast.expr]] | None:
    """The literal text and the interpolated expressions of a string
    expression (an f-string or a ``+`` chain with a string in it), else
    ``None``."""
    if isinstance(node, ast.BinOp):
        pieces = _operands(node)
    elif isinstance(node, ast.JoinedStr):
        pieces = [node]
    else:
        return None
    text, values, stringy = "", [], False
    for piece in pieces:
        if isinstance(piece, ast.Constant) and isinstance(piece.value, str):
            text, stringy = text + piece.value, True
        elif isinstance(piece, ast.JoinedStr):
            stringy = True
            literal, interpolated = _fstring_parts(piece)
            text += literal
            values += interpolated
        else:
            values.append(piece)
    return (text, values) if stringy else None


def _unsanitised_join(node: ast.AST) -> str | None:
    """R2: the joined argument of a ``"<...|...>".join(...)`` that does not
    pass each item through :data:`_APPROVED`, else ``None``."""
    if not (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "join"
        and isinstance(node.func.value, ast.Constant)
        and " | " in str(node.func.value.value)
        and node.args
    ):
        return None
    joined = node.args[0]
    comprehension = (ast.GeneratorExp, ast.ListComp, ast.SetComp)
    if isinstance(joined, comprehension) and _called_name(joined.elt) in _APPROVED:
        return None
    return ast.unparse(joined)


def _flagged(node: ast.AST) -> list[str]:
    """What *node* interpolates or joins against R1 or R2."""
    joined = _unsanitised_join(node)
    if joined is not None:
        return [joined]
    parts = _parts(node) if isinstance(node, ast.expr) else None
    if parts is None:
        return []
    text, values = parts
    flagged: list[str] = []
    if any(marker in text for marker in _SOURCE_MARKERS):
        flagged += [ast.unparse(v) for v in values if not _is_safe(v)]
    return flagged


def _all_flagged(tree: ast.AST) -> set[tuple[int, str]]:
    """``(line, expression)`` of every flagged part of *tree*, allowed or not."""
    return {
        (getattr(node, "lineno", 0), shown)
        for node in ast.walk(tree)
        for shown in _flagged(node)
    }


def _offenders(relative: str, tree: ast.AST) -> list[str]:
    return [
        f"{relative}:{line}: {shown}"
        for line, shown in sorted(_all_flagged(tree))
        if (relative, shown) not in _ALLOWED
    ]


def _trees() -> list[tuple[str, ast.AST]]:
    """``(path relative to src/pitloom, tree)`` of every module but the
    printers'."""
    found: list[tuple[str, ast.AST]] = []
    for path in sorted(_SRC.rglob("*.py")):
        relative = path.relative_to(_SRC).as_posix()
        if relative not in _PRINTERS:
            found.append((relative, ast.parse(path.read_text(encoding="utf-8"))))
    return found


def test_provenance_strings_go_through_the_builders() -> None:
    offenders = [
        line for relative, tree in _trees() for line in _offenders(relative, tree)
    ]
    assert not offenders, "write a claim with claim_string():\n" + "\n".join(offenders)


def test_every_allowed_entry_is_still_flagged() -> None:
    """An entry whose code is gone or fixed is removed, so it cannot hide a
    new one."""
    flagged = {
        (relative, shown)
        for relative, tree in _trees()
        for _, shown in _all_flagged(tree)
    }
    assert set(_ALLOWED) <= flagged, set(_ALLOWED) - flagged


def test_the_guard_sees_a_raw_name() -> None:
    """The scan is not vacuous: it flags each raw interpolation and passes
    the printers, literals and constants."""
    source = (
        "a = f'Source: {label}'\n"
        "a = f'Source: {sanitize_provenance_text(label)}'\n"
        "a = claim_string(claim)\n"
        "a = 'Source: ' + label\n"
        "a = f'Source: {POETRY_LOCK} | Method: x'\n"
        "a = f'{source} | Container: {archive}'\n"
        "a = f'{source} | Location: graph.name'\n"
        "a = f'{base} | Resolution-1: {value}'\n"
        "a = f'Fetched from AUTHORS at {mod.REPO_URL}'\n"
        "a = 'Source: x | Location: ' + f'{entry}'\n"
        "a = f'path {label}'\n"
        "a = 1 + label\n"
        "a = ' | '.join(sorted(constraints))\n"
        "a = ' | '.join(sanitize_provenance_text(c) for c in constraints)\n"
        "a = ', '.join(names)\n"
    )
    found = {line.split(":")[1] for line in _offenders("x.py", ast.parse(source))}
    assert found == {"1", "4", "6", "7", "8", "10", "13"}
