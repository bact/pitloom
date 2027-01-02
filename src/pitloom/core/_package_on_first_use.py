# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Packages of Pitloom in a process that needs only some modules of them: in
place, so that those can be imported, but their ``__init__`` not run. Each one
of :data:`PACKAGES` imports far more than it is asked for (``pitloom`` the whole
public API), which takes longer than most of what such a process does.

See also: :mod:`pitloom.core.own_process` (``_BOOT``, which puts ``pitloom`` in
place), :mod:`pitloom.core._own_process_child` (who calls).
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
import threading
from types import ModuleType
from typing import Any, Final

__all__ = ["PACKAGES", "run_on_first_use", "run_packages_on_first_use"]

#: The packages, each after the one that holds it. None binds a name to
#: another thing than the module of that name.
PACKAGES: Final = ("pitloom", "pitloom.extract", "pitloom.extract.project")


def run_packages_on_first_use() -> None:
    """Have each of :data:`PACKAGES` run its ``__init__`` when it is first
    needed (:func:`run_on_first_use`): ``pitloom``, which is in place, and
    those not imported yet.

    Two threads that then import modules of Pitloom that need each other can end
    with the import system's ``_DeadlockError`` in one, which the
    ``__init__`` would have kept apart. It is not tried again: the ``import`` is
    a statement of theirs. Only an installed plugin of a build backend that
    imports Pitloom in threads of its own can do it."""
    run_on_first_use(sys.modules[PACKAGES[0]])
    for name in PACKAGES[1:]:
        if name in sys.modules:
            continue
        spec = importlib.util.find_spec(name)
        if spec is None:
            return
        package = importlib.util.module_from_spec(spec)
        parent, _, child = name.rpartition(".")
        sys.modules[name] = package
        setattr(sys.modules[parent], child, package)
        run_on_first_use(package)


def run_on_first_use(package: ModuleType) -> None:
    """Let *package*, in place without its ``__init__`` run, run it when a name
    it does not have is first asked of it, unless a module of its has that
    name: ``from pitloom import generate``, or ``pitloom.__version__``, in a
    plugin of a build backend, finds what it finds in any process, a little
    later. A thread that asks meanwhile waits; a name that the package does not
    have is an ``AttributeError`` as usual."""
    lock = threading.RLock()
    running = False

    def __getattr__(name: str) -> Any:
        nonlocal running
        module = f"{package.__name__}.{name}"
        if not name.startswith("__") and importlib.util.find_spec(module) is not None:
            return importlib.import_module(module)
        with lock:
            if not running:  # else the ``__init__`` itself asks
                running = True
                try:
                    _run_init(package)
                finally:
                    running = False
        try:
            return vars(package)[name]
        except KeyError:
            raise AttributeError(
                f"module {package.__name__!r} has no attribute {name!r}"
            ) from None

    vars(package)["__getattr__"] = __getattr__


def _run_init(package: ModuleType) -> None:
    """Run the ``__init__`` of *package*, unless another thread just did."""
    spec = package.__spec__
    if "__getattr__" not in vars(package) or spec is None or spec.loader is None:
        return
    spec.loader.exec_module(package)
    vars(package).pop("__getattr__", None)
