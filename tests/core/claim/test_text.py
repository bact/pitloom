# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the in-memory marker of a claim string, and a guard that no
production code outside the claim package makes one yet: every
provenance value Pitloom writes stays in today's form, so no output can
change through it.

See also: :mod:`pitloom.core.claim._text`.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from pitloom.core.claim import (
    Claim,
    ClaimText,
    SourceRef,
    claim_string,
    claim_text,
)

pytestmark = pytest.mark.platform  # reads the source files

_SRC = Path(__file__).parents[3] / "src" / "pitloom"
_CLAIM_PACKAGE = _SRC / "core" / "claim"
_CONSTRUCTORS = frozenset({"ClaimText", "claim_text"})
_CLAIM = Claim(
    field="f",
    source=SourceRef(label="data.bin", kind="artifact-content"),
    asserter="sbom-tool",
    method="derived",
    technique="content-hash",
    basis="not-measured",
    reason="over-cap",
)


#: The module of the marker, whose import under any alias is a reference.
_TEXT_MODULE = "pitloom.core.claim._text"
#: Files exempt from the guard, by path under ``src/pitloom``: the one maker.
_EXEMPT: frozenset[str] = frozenset({"core/legacy_entry.py"})


def _is_marker(node: ast.AST) -> bool:
    return (isinstance(node, ast.Name) and node.id in _CONSTRUCTORS) or (
        isinstance(node, ast.Attribute) and node.attr in _CONSTRUCTORS
    )


def _allowed_nodes(tree: ast.AST) -> set[int]:
    """The ids of the nodes that may name the marker: the class argument of
    an ``isinstance`` (alone or in a tuple) and every annotation."""
    allowed: set[int] = set()
    for node in ast.walk(tree):
        subtrees: list[ast.AST] = []
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "isinstance"
            and len(node.args) == 2
        ):
            second = node.args[1]
            subtrees.extend(second.elts if isinstance(second, ast.Tuple) else [second])
        elif isinstance(node, (ast.arg, ast.AnnAssign)) and node.annotation:
            subtrees.append(node.annotation)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns:
            subtrees.append(node.returns)
        for subtree in subtrees:
            allowed.update(id(inner) for inner in ast.walk(subtree))
    return allowed


def _imports_marker(node: ast.AST) -> bool:
    """An import that renames the marker, or that imports its module."""
    if isinstance(node, ast.ImportFrom):
        module = node.module or ""
        return any(
            (alias.name in _CONSTRUCTORS and alias.asname is not None)
            or f"{module}.{alias.name}" == _TEXT_MODULE
            or module == _TEXT_MODULE
            for alias in node.names
        )
    return isinstance(node, ast.Import) and any(
        alias.name == _TEXT_MODULE for alias in node.names
    )


def _getattr_string(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "getattr"
        and any(
            isinstance(arg, ast.Constant) and arg.value in _CONSTRUCTORS
            for arg in node.args
        )
    )


def _constructions(source: str) -> list[int]:
    """The lines of *source* that refer to the marker other than as the
    class of an ``isinstance`` or in an annotation: a call, a rename, a
    subclass, an argument (``map``), ``__new__``, a ``getattr`` string, an
    import of its module."""
    tree = ast.parse(source)
    allowed = _allowed_nodes(tree)
    return sorted(
        {
            node.lineno
            for node in ast.walk(tree)
            if isinstance(node, (ast.stmt, ast.expr))
            and (
                _imports_marker(node)
                or _getattr_string(node)
                or (_is_marker(node) and id(node) not in allowed)
            )
        }
    )


def test_the_marker_is_the_claim_string() -> None:
    text = claim_text(_CLAIM)
    assert isinstance(text, ClaimText)
    assert text == claim_string(_CLAIM)
    assert not isinstance(claim_string(_CLAIM), ClaimText)


def test_a_str_operation_drops_the_marker() -> None:
    """The hazard the type's docstring names: each of these gives today's
    form back, so a value must be passed on as it is."""
    text = claim_text(_CLAIM)
    for changed in (f"{text}", text + "", text.strip(), text[:], str(text)):
        assert changed == text
        assert not isinstance(changed, ClaimText)


@pytest.mark.parametrize(
    ("sample", "lines"),
    [
        ("ClaimText('x')\n", [1]),
        ("claim.claim_text(c)\n", [1]),
        ("from pitloom.core.claim import ClaimText as CT\n", [1]),
        ("import pitloom.core.claim._text as t\n", [1]),
        ("from pitloom.core.claim import _text\n", [1]),
        ("class X(ClaimText):\n    pass\n", [1]),
        ("list(map(ClaimText, xs))\n", [1]),
        ("getattr(mod, 'ClaimText')\n", [1]),
        ("ClaimText.__new__(ClaimText, 'x')\n", [1]),
        ("isinstance(v, ClaimText)\n", []),
        ("isinstance(v, (str, claim.ClaimText))\n", []),
        ("def f(text: ClaimText) -> ClaimText:\n    return text\n", []),
        ("from pitloom.core.claim import ClaimText\n", []),
    ],
    ids=[
        "call",
        "attr-call",
        "alias",
        "module-alias",
        "module-import",
        "subclass",
        "map",
        "getattr",
        "new",
        "isinstance",
        "isinstance-tuple",
        "annotation",
        "plain-import",
    ],
)
def test_the_guard_finds_each_way_to_make_one(sample: str, lines: list[int]) -> None:
    assert _constructions(sample) == lines


def test_no_production_code_outside_the_claim_package_makes_one() -> None:
    """Only ``core/legacy_entry.py`` (``claim_entry``) makes one: a
    ``ClaimText`` made by another writer would change what an encoder or a
    filter does with it."""
    found = {
        str(path.relative_to(_SRC)): lines
        for path in sorted(_SRC.rglob("*.py"))
        if _CLAIM_PACKAGE not in path.parents
        and path.relative_to(_SRC).as_posix() not in _EXEMPT
        and (lines := _constructions(path.read_text(encoding="utf-8")))
    }
    assert found == {}
