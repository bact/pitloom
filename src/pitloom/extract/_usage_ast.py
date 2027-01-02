# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read what Python code does with a model file, from its syntax tree.

This reads the syntax tree, not the text: a string that is path-shaped and
names a model is followed to where it is used, and that use says the access:
a call that opens or loads it reads, one that saves or dumps it writes, one
that only prints it (or logs it, or puts it in an exception message) is no
use at all. Comments
and docstrings are not in the tree. Nothing is run or imported.

Paths are followed within one file: a name assigned once, ``Path(...) / "x"``,
``os.path.join``, f-strings, ``str.format`` and ``%``. A path that comes from
another module, a call's result or a configuration file is not seen.

See also: :mod:`pitloom.extract._usage_paths` (the paths expressions spell),
:mod:`pitloom.extract._usage_table` (the calls),
:mod:`pitloom.extract._usage_match` (what names a model),
:mod:`pitloom.extract._usage_parse` (the parse) and
:mod:`pitloom.extract.scanner` (``attach_usage_references``: the file
reading, the pre-filter and the messages).
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Sequence

from pitloom.core.model_usage import UsageAccess
from pitloom.extract._usage_match import (
    UsageModel,
    matches,
)
from pitloom.extract._usage_paths import PATH_NODES, PathReader
from pitloom.extract._usage_table import (
    MODE_CALLS,
    RECEIVER_MODE_POSITION,
    access_of_argument,
    access_of_mode,
    access_of_name,
    is_mention_call,
)

__all__ = ["find_usages"]


class _Scan(PathReader):
    """One file's walk: the facts about its names, then the hits."""

    def __init__(self, tree: ast.Module, models: Sequence[UsageModel]) -> None:
        super().__init__(tree)
        self._models = models
        # Per node, so a call with many arguments or nested conditionals
        # costs time in its size, not in its size squared.
        self._arg_indices: dict[ast.Call, dict[ast.AST, int]] = {}
        self._modes: dict[tuple[ast.Call, int], UsageAccess] = {}
        self._climbs: dict[ast.AST, tuple[ast.AST, ast.AST | None, bool]] = {}
        self._reached: list[set[str]] = [set() for _ in models]
        self.found: list[set[UsageAccess]] = [set() for _ in models]

    def run(self, tree: ast.Module) -> None:
        """Walk *tree* and record every top-level path expression that names a
        model. Non-binding expressions run first so a constant bound to a model
        path only falls back to ``unknown access`` when no read of that constant
        in the file reaches the model."""
        bindings: list[tuple[ast.AST, str]] = []
        for node in ast.walk(tree):
            bound = self._bound_name(node)
            if bound is not None:
                bindings.append((node, bound))
            else:
                self._take(node)
        hit = [(node, name, self._hits(node)) for node, name in bindings]
        self._propagate_reach(hit)
        for _, name, indices in hit:
            for index in indices:
                if name not in self._reached[index]:
                    self.found[index].add(UsageAccess.UNKNOWN)

    def _propagate_reach(self, hit: list[tuple[ast.AST, str, list[int]]]) -> None:
        """A constant built from others is a read of them when it is read."""
        built: dict[str, list[tuple[set[str], list[int]]]] = {}
        for node, name, indices in hit:
            built.setdefault(name, []).append((self._loaded_names(node), indices))
        for index, reached in enumerate(self._reached):
            pending = list(reached)
            while pending:
                for loaded, indices in built.get(pending.pop(), ()):
                    if index in indices:
                        new = loaded - reached
                        reached |= new
                        pending.extend(new)

    def results(self) -> list[frozenset[UsageAccess]]:
        """The accesses recorded for each model in the order given."""
        return [frozenset(found) for found in self.found]

    # -- uses ----------------------------------------------------------

    def _bound_name(self, node: ast.AST) -> str | None:
        """If *node* is the value of a single-bound constant or parameter
        default, that name; else ``None``."""
        if node in self._defaults:
            return self._defaults[node]
        parent = self._parents.get(node)
        if isinstance(parent, (ast.Assign, ast.AnnAssign)) and parent.value is node:
            targets = (
                parent.targets if isinstance(parent, ast.Assign) else [parent.target]
            )
            if len(targets) == 1 and isinstance(targets[0], ast.Name):
                name = targets[0].id
                if name in self._consts:
                    return name
        return None

    def _hits(self, node: ast.AST) -> list[int]:
        """Indices of *self._models* that top-level path *node* matches."""
        if not isinstance(node, PATH_NODES) or self._in_parent_path(node):
            return []
        text = self._static(node)
        if text is None:
            return []
        return [i for i, model in enumerate(self._models) if matches(text, model)]

    @staticmethod
    def _loaded_names(node: ast.AST) -> set[str]:
        """The names *node* reads."""
        return {
            sub.id
            for sub in ast.walk(node)
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load)
        }

    def _take(self, node: ast.AST) -> None:
        """Record *node* if it is a top-level path expression naming a model."""
        hits = self._hits(node)
        if not hits:
            self._take_mention(node)
            return
        names = self._loaded_names(node)
        access = self._access(node)
        for index in hits:
            self._reached[index].update(names)
            if access is not None:
                self.found[index].add(access)

    def _take_mention(self, node: ast.AST) -> None:
        """A top-level expression that names no model but is only mentioned
        (``print(f"loading {P}")``) reads the constants it is built from for
        no use: they count as reached, as ``print(P)`` does."""
        if not isinstance(node, PATH_NODES) or self._in_parent_path(node):
            return
        names = self._path_names(node)
        if not names or self._access(node) is not None:
            return
        for reached in self._reached:
            reached.update(names)

    def _path_names(self, node: ast.AST) -> set[str]:
        """The constants read by the parts of the path expression *node*:
        its operands, theirs, and so on (not the arguments of a call in it
        that is no path call)."""
        names: set[str] = set()
        pending = [node]
        while pending:
            part = pending.pop()
            if isinstance(part, ast.Name) and part.id in self._consts:
                names.add(part.id)
            pending.extend(
                child
                for child in ast.iter_child_nodes(part)
                if self._in_parent_path(child)
                # The callee of a path method: its receiver is an operand.
                or (
                    isinstance(child, ast.Attribute)
                    and self._in_parent_path(child.value)
                )
            )
        return names

    def _access(self, node: ast.AST) -> UsageAccess | None:
        """What the code does with the path *node*; ``None`` when it only
        mentions it. A path rendered into a string (``f"{path!r}"``) is not the
        path any more: whatever consumes it, other than a mention, is unknown."""
        argument, parent, rendered = self._climb(node)
        access = self._consumer_access(argument, parent)
        return UsageAccess.UNKNOWN if rendered and access is not None else access

    @staticmethod
    def _passes_on(argument: ast.AST, parent: ast.AST) -> bool:
        """Whether *parent* hands the value *argument* on to its own parent."""
        if isinstance(parent, ast.IfExp):
            return argument is not parent.test
        return isinstance(
            parent,
            (ast.keyword, ast.Starred, ast.BoolOp, ast.JoinedStr, ast.FormattedValue),
        )

    def _climb(self, node: ast.AST) -> tuple[ast.AST, ast.AST | None, bool]:
        """The outermost node that hands *node*'s value on unchanged or
        rendered, its parent, and whether an f-string rendered it on the way.
        Each node climbed through remembers its own answer."""
        trail: list[tuple[ast.AST, bool]] = []
        argument, parent = node, self._parents.get(node)
        while (
            argument not in self._climbs
            and parent is not None
            and self._passes_on(argument, parent)
        ):
            trail.append((argument, isinstance(parent, ast.FormattedValue)))
            argument, parent = parent, self._parents.get(parent)
        top, consumer, rendered = self._climbs.setdefault(
            argument, (argument, parent, False)
        )
        for passed, into_fstring in reversed(trail):
            rendered = rendered or into_fstring
            self._climbs[passed] = (top, consumer, rendered)
        return self._climbs[node]

    def _consumer_access(
        self, argument: ast.AST, parent: ast.AST | None
    ) -> UsageAccess | None:
        """What *parent* does with *argument*, the path it was given."""
        if isinstance(parent, ast.Call) and argument is not parent.func:
            return self._call_access(parent, argument)
        if isinstance(parent, ast.Attribute) and argument is parent.value:
            return self._attribute_access(parent)
        if isinstance(parent, (ast.Expr, ast.Raise, ast.Assert)):
            return None
        return UsageAccess.UNKNOWN

    def _attribute_access(self, attr: ast.Attribute) -> UsageAccess:
        """What ``path.method(...)`` or ``path.attr`` does with ``path``."""
        call = self._parents.get(attr)
        if isinstance(call, ast.Call) and call.func is attr:
            if attr.attr == "open":
                return self._mode_access(call, RECEIVER_MODE_POSITION, "r")
            return access_of_name(attr.attr)
        return UsageAccess.UNKNOWN

    def _call_access(self, call: ast.Call, argument: ast.AST) -> UsageAccess | None:
        """What a call does with the path it is given as *argument*."""
        if getattr(self._parents.get(call), "exc", None) is call:  # not a cause
            return None
        _, last = self._callee(call.func)
        if last is None:
            return UsageAccess.UNKNOWN
        if is_mention_call(last):
            return None
        if last in MODE_CALLS:
            position, default = MODE_CALLS[last]
            return self._mode_access(call, position, default)
        if call not in self._arg_indices:
            self._arg_indices[call] = {arg: i for i, arg in enumerate(call.args)}
        return access_of_argument(last, self._arg_indices[call].get(argument))

    def _mode_access(self, call: ast.Call, position: int, default: str) -> UsageAccess:
        """The access of an ``open``-like call from its mode argument; its
        default mode when left out, unknown when not a string."""
        key = (call, position)
        if key not in self._modes:
            self._modes[key] = self._read_mode(call, position, default)
        return self._modes[key]

    def _read_mode(self, call: ast.Call, position: int, default: str) -> UsageAccess:
        """:meth:`_mode_access`, not remembered."""
        mode: ast.AST | None = None
        if len(call.args) > position:
            mode = call.args[position]
        else:
            mode = next((kw.value for kw in call.keywords if kw.arg == "mode"), None)
        if mode is None:
            return access_of_mode(default)
        text = self._static_text(mode)
        return UsageAccess.UNKNOWN if text is None else access_of_mode(text)


def find_usages(
    tree: ast.Module,
    models: Sequence[UsageModel],
    over_cap: Callable[[], None] = lambda: None,
) -> list[frozenset[UsageAccess]]:
    """For each of *models*, the accesses *tree* makes to it, in the order of
    *models*; an empty set for a model it does not use. A path expression
    over the depth or length caps is not followed. *over_cap* is called when a
    template was not read (:data:`~pitloom.extract._usage_match.MAX_TEMPLATE_CHARS`).
    """
    scan = _Scan(tree, models)
    scan.run(tree)
    if scan.templates.over_cap:
        over_cap()
    return scan.results()
