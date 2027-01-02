# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read the path a Python expression spells, from its syntax tree: string
constants, single-bound names and defaults, ``Path(...) / "x"``,
``os.path.join``, f-strings, ``str.format`` and ``%``, within one file. A
bytes constant is a path only where Python takes one: by itself or through a
single-bound name, added to bytes, joined with bytes by ``os.path.join`` or
passed through an ``os.path`` function.

See also: :mod:`pitloom.extract._usage_ast` (the scan that reads what each
path is used for) and :mod:`pitloom.extract._usage_match` (the joins).
"""

from __future__ import annotations

import ast
import collections
import enum
from collections.abc import Iterable, Sequence
from typing import Any, Final

from pitloom.extract._usage_match import (
    Templates,
    after_first_separator,
    join_path,
    join_paths,
    literal_text,
)

__all__ = ["PATH_NODES", "PathReader"]

#: Caps on following one path expression. An expression over either is not
#: followed at all (no edge from it), not read as its tail.
_MAX_DEPTH: Final = 64
_MAX_PATH_CHARS: Final = 4096
#: An f-string conversion that leaves a string as it is: none or ``!s``.
_PLAIN_CONVERSIONS: Final = (-1, ord("s"))
#: Calls that build a path from their arguments, by the last name of the
#: callee (the module is not told apart: ``Path`` is ``pathlib.Path``).
_PATH_TYPES: Final = frozenset({"Path", "PurePath", "PurePosixPath", "PureWindowsPath"})
#: Calls that give their one argument's path back.
_PATH_FUNCTIONS: Final = frozenset(
    {"str", "fspath", "normpath", "abspath", "realpath", "expanduser", "expandvars"}
)
#: ``os.path.join`` as the callee is spelt after its imports are resolved.
_JOINS: Final = frozenset({"os.path.join", "posixpath.join", "ntpath.join"})
#: Methods that give the receiver's path back (``Path(...).resolve()``).
_SAME_PATH_METHODS: Final = frozenset({"resolve", "expanduser", "absolute"})
#: The nodes that can be a whole path expression.
PATH_NODES: Final = (ast.Constant, ast.Name, ast.JoinedStr, ast.BinOp, ast.Call)


#: The nodes that bind a type parameter (``def f[P]``): Python 3.12 or later.
_TYPE_PARAMS: Final[tuple[type[Any], ...]] = tuple(
    getattr(ast, name)
    for name in ("TypeVar", "ParamSpec", "TypeVarTuple")
    if hasattr(ast, name)
)


class _UsageOverCap(Exception):
    """A path expression is deeper or longer than the caps allow."""


class _PathOverCap(enum.Enum):
    """What is remembered of such an expression."""

    YES = enum.auto()


def _import_aliases(tree: ast.AST) -> dict[str, str]:
    """Each name the file imports to the dotted name it stands for
    (``np`` to ``numpy``, ``load`` to ``joblib.load``)."""
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                top = item.name.split(".")[0]
                aliases[item.asname or top] = item.name if item.asname else top
        elif isinstance(node, ast.ImportFrom):
            prefix = f"{node.module}." if node.module and not node.level else ""
            for item in node.names:
                aliases[item.asname or item.name] = f"{prefix}{item.name}"
    return aliases


def _bind_counts(tree: ast.AST) -> collections.Counter[str]:
    """How many times each name is bound anywhere in the file."""
    counts: collections.Counter[str] = collections.Counter()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            counts[node.id] += 1
        elif isinstance(node, ast.arg):
            counts[node.arg] += 1
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for item in node.names:
                counts[(item.asname or item.name).split(".")[0]] += 1
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            counts[node.name] += 1
        elif isinstance(node, ast.ExceptHandler) and node.name:
            counts[node.name] += 1
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            counts[node.name] += 1
        elif isinstance(node, ast.MatchMapping) and node.rest:
            counts[node.rest] += 1
        elif isinstance(node, _TYPE_PARAMS):
            param: Any = node
            counts[param.name] += 1
    return counts


# pylint: disable-next=too-few-public-methods
class PathReader:
    """The facts about one file's names, and the paths its expressions spell."""

    def __init__(self, tree: ast.Module) -> None:
        self._parents: dict[ast.AST, ast.AST] = {
            child: parent
            for parent in ast.walk(tree)
            for child in ast.iter_child_nodes(parent)
        }
        self._aliases = _import_aliases(tree)
        self._consts: dict[str, str] = {}
        self._defaults: dict[ast.AST, str] = {}
        self._cache: dict[ast.AST, str | _PathOverCap | None] = {}
        # The levels of path expressions read below a node, and those below
        # the node being read so far.
        self._heights: dict[ast.AST, int] = {}
        self._levels = 0
        self._templates = Templates()
        # The names and expressions whose path is a bytes object: a path
        # where Python takes one, not where it would format or refuse it.
        self._bytes_consts: set[str] = set()
        self._bytes: set[ast.AST] = set()
        # Per node, so a long callee costs time in its size, not its square.
        self._callees: dict[ast.AST, tuple[str | None, str | None]] = {}
        self._track_constants(tree)
        self._cache.clear()
        self._heights.clear()
        self._bytes.clear()
        self._settle(reversed(self._parents))  # walked parents first

    def _track_constants(self, tree: ast.Module) -> None:
        """Remember each name that is bound to a path once, in source order
        (so ``B = A + "/x"`` finds ``A``), including function defaults."""
        counts = _bind_counts(tree)
        binders = sorted(
            (
                n
                for n in ast.walk(tree)
                if isinstance(
                    n,
                    (ast.Assign, ast.AnnAssign, ast.FunctionDef, ast.AsyncFunctionDef),
                )
            ),
            key=lambda n: (n.lineno, n.col_offset),
        )
        for node in binders:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._track_defaults(node.args, counts)
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if node.value is None or len(targets) != 1:
                continue
            target = targets[0]
            if isinstance(target, ast.Name) and counts[target.id] == 1:
                self._bind(target.id, node.value)

    def _track_defaults(
        self, args: ast.arguments, counts: collections.Counter[str]
    ) -> None:
        """Record single-bound parameter defaults as path constants."""
        pos = args.posonlyargs + args.args
        offset = len(pos) - len(args.defaults)
        pairs = [
            *zip(pos[offset:], args.defaults, strict=True),
            *zip(args.kwonlyargs, args.kw_defaults, strict=True),
        ]
        for arg, default in pairs:
            if default is not None and counts[arg.arg] == 1:
                if self._bind(arg.arg, default):
                    self._defaults[default] = arg.arg

    def _bind(self, name: str, value: ast.AST) -> bool:
        """Remember *name* as the path *value* spells; whether it spells one."""
        if isinstance(value, PATH_NODES):
            self._settle(reversed(list(ast.walk(value))))
        text = self._static(value)
        if text is None:
            return False
        self._consts[name] = text
        if value in self._bytes:
            self._bytes_consts.add(name)
        return True

    def _static_text(self, node: ast.AST) -> str | None:
        """:meth:`_static` for a ``str`` only: ``None`` for a bytes object
        (an ``open`` mode, which Python refuses as bytes)."""
        text = self._static(node)
        return None if node in self._bytes else text

    def _static(self, node: ast.AST) -> str | None:
        """The path *node* spells, or the end of it when its start is not
        known; ``None`` when it is no path of this file or is over the caps."""
        try:
            return self._sub(node)
        except _UsageOverCap:
            return None

    def _sub(self, node: ast.AST) -> str | None:
        """:meth:`_static` for a part of an expression, each node read once.

        Raises:
            _UsageOverCap: The expression is too deep or too long to follow.
        """
        if node not in self._cache:
            outer, self._levels = self._levels, 0
            self._cache[node] = self._settled(node)
            self._heights[node], self._levels = self._levels, outer
        value = self._cache[node]
        if isinstance(value, _PathOverCap):
            raise _UsageOverCap
        self._levels = max(self._levels, self._heights[node] + 1)
        return value

    def _settled(self, node: ast.AST) -> str | _PathOverCap | None:
        """What to remember of *node*: its path, or that it is over a cap.
        :attr:`_levels` is then the levels of expressions read below it."""
        try:
            value = self._eval_static(node)
        except _UsageOverCap:
            return _PathOverCap.YES
        too_long = value is not None and len(value) > _MAX_PATH_CHARS
        return _PathOverCap.YES if too_long or self._levels > _MAX_DEPTH else value

    def _settle(self, nodes: Iterable[ast.AST]) -> None:
        """Read each path expression of *nodes*, given parts first: a long
        chain of calls is then read a link at a time, each link once, not
        from each of its links down to the depth cap."""
        for node in nodes:
            if isinstance(node, PATH_NODES):
                self._static(node)

    def _text(self, node: ast.AST) -> str | None:
        """:meth:`_sub` where Python takes a ``str`` only (an f-string
        value, a ``%`` or ``str.format`` operand, a ``Path`` part): ``None``
        for a bytes object, which is formatted as its ``repr`` or refused."""
        text = self._sub(node)
        return None if node in self._bytes else text

    def _same_kind(self, node: ast.AST, parts: Sequence[ast.AST]) -> bool:
        """Whether the known *parts* of *node* are all ``str`` or all bytes
        (Python refuses a mix); *node* is then noted as bytes when they are."""
        known = {
            part in self._bytes for part in parts if self._cache.get(part) is not None
        }
        if len(known) > 1:
            return False
        if True in known:
            self._bytes.add(node)
        return True

    def _name(self, node: ast.Name) -> str | None:
        """The path a single-bound name that is read stands for."""
        if not isinstance(node.ctx, ast.Load):
            return None
        if node.id in self._bytes_consts:
            self._bytes.add(node)
        return self._consts.get(node.id)

    def _eval_static(self, node: ast.AST) -> str | None:
        """Compute the static path string for *node*."""
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bytes):
                self._bytes.add(node)
            return literal_text(node.value) or None
        if isinstance(node, ast.Name):
            return self._name(node)
        if isinstance(node, ast.JoinedStr):
            return self._fstring(node)
        if isinstance(node, ast.BinOp):
            return self._binop(node)
        if isinstance(node, ast.Call):
            return self._call_path(node)
        return None

    def _fstring_part(self, part: ast.expr) -> str | None:
        """The text of one part of an f-string; ``None`` when not known."""
        if isinstance(part, ast.Constant):
            return literal_text(part.value)
        if (
            isinstance(part, ast.FormattedValue)
            and part.conversion in _PLAIN_CONVERSIONS
            and part.format_spec is None
        ):
            return self._text(part.value)
        return None

    def _fstring(self, node: ast.JoinedStr) -> str | None:
        """An f-string as a path; after a part that is not known, only what
        follows its last one, from the first separator on."""
        text, restarted = "", False
        for part in node.values:
            piece = self._fstring_part(part)
            if piece is None:
                text, restarted = "", True
            else:
                text += piece
        if restarted:
            return after_first_separator(text)
        return text or None

    def _values(self, nodes: Sequence[ast.expr]) -> list[str | None]:
        """The paths of *nodes*, up to the first ``*iterable`` (what follows
        it has no known position)."""
        values: list[str | None] = []
        for node in nodes:
            if isinstance(node, ast.Starred):
                break
            values.append(self._text(node))
        return values

    def _percent(self, node: ast.BinOp) -> str | None:
        """``template % values`` as a path."""
        template = self._text(node.left)
        if template is None:
            return None
        operand = node.right
        if isinstance(operand, ast.Dict):
            named: dict[str, str | None] = {}
            told: set[str] = set()  # those named since the last ``**d``
            for key, value in zip(operand.keys, operand.values, strict=True):
                if not isinstance(key, ast.Constant):
                    # ``**d`` or a computed key may replace any earlier key.
                    named.update(dict.fromkeys(told))
                    told.clear()
                elif isinstance(key.value, str):
                    named[key.value] = self._text(value)
                    told.add(key.value)
            return self._templates.percent(template, named)
        elts = operand.elts if isinstance(operand, ast.Tuple) else [operand]
        return self._templates.percent(template, self._values(elts))

    def _binop(self, node: ast.BinOp) -> str | None:
        """``a + b``, ``a / b`` (``Path``) and ``a % b`` as a path."""
        if isinstance(node.op, ast.Mod):
            return self._percent(node)
        if isinstance(node.op, ast.Div):
            right = self._text(node.right)
            left = self._sub(node.left)
            refused = node.left in self._bytes
            return None if right is None or refused else join_path(left, right)
        right = self._sub(node.right)
        if right is None or not isinstance(node.op, ast.Add):
            return None
        left = self._sub(node.left)
        if not self._same_kind(node, (node.left, node.right)):
            return None
        if left is None:
            return after_first_separator(right)
        return left + right

    def _callee(self, func: ast.AST) -> tuple[str | None, str | None]:
        """The dotted name a call's callee stands for, with the file's
        imports resolved, and its last name; ``None`` where the callee is not
        a name (``f()()``), the last name still given for ``obj().method``."""
        if func not in self._callees:
            self._callees[func] = self._resolve_callee(func)
        return self._callees[func]

    def _resolve_callee(self, func: ast.AST) -> tuple[str | None, str | None]:
        """:meth:`_callee`, not remembered."""
        names: list[str] = []
        node = func
        while isinstance(node, ast.Attribute):
            names.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name):
            return None, func.attr if isinstance(func, ast.Attribute) else None
        names.append(node.id)
        names.reverse()
        dotted = ".".join([self._aliases.get(names[0], names[0]), *names[1:]])
        return dotted, dotted.rsplit(".", 1)[-1]

    def _call_path(self, call: ast.Call) -> str | None:
        """What a call that builds or passes on a path gives, else ``None``."""
        dotted, last = self._callee(call.func)
        if dotted in _JOINS:
            parts = [self._sub(arg) for arg in call.args]
            if not self._same_kind(call, call.args):
                return None
            return join_paths(parts) if parts else None
        if last == "str" or last not in _PATH_FUNCTIONS or len(call.args) != 1:
            return self._text_call_path(call, last)
        path = self._sub(call.args[0])
        self._same_kind(call, call.args)
        return path

    def _text_call_path(self, call: ast.Call, last: str | None) -> str | None:
        """:meth:`_call_path` for a call that takes no bytes object."""
        parts = [self._text(arg) for arg in call.args]
        if last in _PATH_TYPES:
            refused = any(arg in self._bytes for arg in call.args)
            return join_paths(parts) if parts and not refused else None
        if last == "str" and len(parts) == 1:
            return parts[0]
        if isinstance(call.func, ast.Attribute):
            return self._method_path(call, call.func)
        return None

    def _method_path(self, call: ast.Call, func: ast.Attribute) -> str | None:
        """What a method call on a path, or ``str.format``, gives."""
        receiver = self._text(func.value)
        if func.attr == "format" and receiver is not None:
            kwargs = {
                kw.arg: self._text(kw.value)
                for kw in call.keywords
                if kw.arg is not None
            }
            return self._templates.format(receiver, self._values(call.args), kwargs)
        if func.value in self._bytes or any(arg in self._bytes for arg in call.args):
            return None
        if func.attr in _SAME_PATH_METHODS:
            return receiver
        if func.attr == "joinpath":
            return join_paths([receiver, *(self._text(a) for a in call.args)])
        return None

    def _is_path_call(self, call: ast.Call) -> bool:
        """Whether *call* builds, passes through or formats a path."""
        dotted, last = self._callee(call.func)
        if dotted in _JOINS or last in _PATH_TYPES:
            return bool(call.args)
        if last in _PATH_FUNCTIONS:
            return len(call.args) == 1
        return isinstance(call.func, ast.Attribute) and call.func.attr in (
            *_SAME_PATH_METHODS,
            "joinpath",
            "format",
        )

    def _in_parent_path(self, node: ast.AST) -> bool:
        """Whether *node* is an operand of an enclosing path expression."""
        parent = self._parents.get(node)
        if isinstance(parent, ast.JoinedStr):
            return True
        if isinstance(parent, ast.FormattedValue):
            return parent.conversion in _PLAIN_CONVERSIONS and not parent.format_spec
        if isinstance(parent, ast.BinOp):
            return isinstance(parent.op, (ast.Add, ast.Div, ast.Mod))
        if isinstance(parent, (ast.Tuple, ast.Dict)):
            grand = self._parents.get(parent)
            return isinstance(grand, ast.BinOp) and isinstance(grand.op, ast.Mod)
        if isinstance(parent, ast.keyword):
            parent = self._parents.get(parent)
        if isinstance(parent, ast.Attribute) and parent.value is node:
            call = self._parents.get(parent)
            return (
                isinstance(call, ast.Call)
                and call.func is parent
                and self._is_path_call(call)
            )
        return (
            isinstance(parent, ast.Call)
            and node is not parent.func
            and self._is_path_call(parent)
        )
