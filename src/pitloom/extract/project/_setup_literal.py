# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The literal a ``setup()`` keyword holds in a parsed ``setup.py``.

See also: :mod:`pitloom.extract.project.setuptools_py` (its caller).
"""

from __future__ import annotations

import ast
from typing import Any, Final

__all__ = ["UNRESOLVABLE", "ast_literal", "setup_literal"]

#: Sentinel for "not a resolvable literal" (a variable, function call,
#: f-string, ...), distinct from a genuine literal ``None`` constant
#: (``Constant(value=None)``) -- conflating the two would make a real
#: ``[None]`` list element indistinguishable from an unresolvable one.
UNRESOLVABLE: Final = object()


def ast_literal(node: ast.expr) -> Any:
    """Extract a Python literal value from an AST expression.

    Returns :data:`UNRESOLVABLE` for non-literal expressions (variables,
    function calls, f-strings, etc.) rather than raising -- never ``None``
    for that case, so a genuine literal ``None`` stays distinguishable.
    """
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        # All-or-nothing, as the dict branch below: silently dropping
        # just the unresolvable elements would misrepresent a list like
        # `install_requires=[SOME_CONSTANT]` as the literal empty list
        # `[]` -- a "no dependencies" claim indistinguishable from a
        # genuinely empty `install_requires=[]`, which downstream
        # presence-based provenance treats as authoritative.
        # `UNRESOLVABLE` here correctly propagates "not a resolvable
        # literal" instead, without colliding with a real `None` element.
        values = [ast_literal(elt) for elt in node.elts]
        return UNRESOLVABLE if any(v is UNRESOLVABLE for v in values) else values
    if isinstance(node, ast.Dict):
        # All-or-nothing too: a dict missing its unresolvable entries would
        # override setup.cfg's with less than setup.py states.
        result: dict[str, Any] = {}
        for key, value in zip(node.keys, node.values, strict=False):
            if key is None:  # **unpacking
                return UNRESOLVABLE
            k = ast_literal(key)
            v = ast_literal(value)
            if not isinstance(k, str) or v is UNRESOLVABLE:
                return UNRESOLVABLE
            result[k] = v
        return result
    return UNRESOLVABLE


def setup_literal(node: ast.expr, default: Any) -> Any:
    """The literal *node*, a ``setup()`` keyword's value, holds, a tuple as a
    list; *default* when it is none (:func:`ast_literal`)."""
    value = ast_literal(node)
    return default if value is UNRESOLVABLE else value
