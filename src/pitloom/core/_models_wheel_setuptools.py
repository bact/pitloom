# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Setuptools-backed wheel file discovery, from static config only.

Resolves ``packages``/``packages.find``/``package_dir``/``package_data``/
``include_package_data`` via setuptools' own config-resolution API
(``setuptools.config.pyprojecttoml``/``setupcfg``), applying both
``setup.cfg`` and ``pyproject.toml`` when present (not mutually
exclusive) the same way a real setuptools build would -- without
executing ``setup.py``. A project with neither file (packages only
resolvable by running an imperative ``setup.py``) is out of scope,
matching :mod:`pitloom.extract.project.setuptools`'s existing
static-analysis-only boundary; see
``working-docs/implementation/sbom-lifecycle-stages.md`` for the full
rationale.

See also: :mod:`pitloom.core._models_wheel_dispatch` (dispatch facade),
:mod:`pitloom.core._models_wheel_types`,
:mod:`pitloom.core._models_wheel_setuptools_plugins` (installed plugins),
:mod:`pitloom.core._models_wheel_setuptools_relay` (setuptools' warnings and
stderr as tagged log records).
"""

from __future__ import annotations

import configparser
import logging
import os
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from pitloom.core._models_wheel_guard import discovery_chdir, discovery_deadline
from pitloom.core._models_wheel_setuptools_clone import (
    apply_pyproject,
    apply_setup_cfg,
)
from pitloom.core._models_wheel_setuptools_plugins import (
    files_found_by_pitloom,
    without_plugins,
)
from pitloom.core._models_wheel_setuptools_relay import relay_setuptools_output
from pitloom.core._models_wheel_types import (
    IncludedFile,
    discovery_failure_text,
    failure_is_unsaid,
    has_resolvable_pyproject_config,
    mark_discovery_failed,
    to_posix_distribution_path,
    warn_discovery_failed,
)
from pitloom.core._project_code import ProjectCode
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import is_inside
from pitloom.core.project_file import read_project_file
from pitloom.logging_config import once_path
from pitloom.messages import CodedValueError
from pitloom.messages.file_discovery import (
    IMPERATIVE_LINE,
    PACKAGES_AMBIGUOUS_LINE,
    WHEEL_PATH_LINE,
    warn_discovery,
)
from pitloom.messages.files import DISCOVERY_USE
from pitloom.messages.metadata import relay_coded_warning

if TYPE_CHECKING:
    from setuptools.command.build_py import build_py as BuildPyCommand
    from setuptools.dist import Distribution

log = logging.getLogger(__name__)

# setup() keyword arguments that decide which files end up in the
# wheel. Static config (pyproject.toml/setup.cfg) can resolve a
# Distribution without ever inspecting setup.py -- but if setup.py
# *also* passes one of these imperatively (a plain literal, a
# find_packages() call, anything), it silently takes precedence in a
# real build. discover() never executes setup.py (see the module
# docstring), so it has no way to know the real value; the best it can
# do is warn that the statically-resolved file list may be incomplete
# or wrong.
_IMPERATIVE_PACKAGING_KWARGS = frozenset(
    {
        "packages",
        "py_modules",
        "package_dir",
        "package_data",
        "include_package_data",
        "exclude_package_data",
        "data_files",
    }
)

# A setup() keyword argument outside the static config that turns
# setuptools' auto-discovery off (``ext_modules``: setuptools' own
# ``ConfigDiscovery._explicitly_specified``) or changes the file list.
_AUTO_DISCOVERY_BLOCKERS = _IMPERATIVE_PACKAGING_KWARGS | {"ext_modules"}


@contextmanager
def _isolated_sys_modules(project_dir: Path) -> Iterator[None]:
    """``[tool.setuptools.dynamic]``/``attr:`` resolution can fall back to
    importing the target project's own module (when static AST-based
    reading of the value fails), caching it in the process-global
    ``sys.modules`` by module name only -- not by file path. Remove any
    module newly imported *from beneath project_dir* during the wrapped
    block once it's done, so a later ``discover()`` call for a
    *different* project with a same-named module doesn't silently reuse
    this project's cached module instead of importing its own. A module
    imported as a side effect from outside *project_dir* (a third-party
    dependency pulled in transitively) is left in place -- evicting it
    has no benefit specific to this project and risks breaking a module
    that isn't safe to import twice in one interpreter (some C
    extensions)."""
    before = set(sys.modules)
    try:
        yield
    finally:
        resolved_project_dir = project_dir.resolve()
        for name in set(sys.modules) - before:
            module = sys.modules.get(name)
            module_file = getattr(module, "__file__", None)
            if module_file is None:
                continue
            try:
                in_project = is_inside(
                    Path(module_file).resolve(), resolved_project_dir
                )
            except (OSError, RuntimeError, ValueError):
                in_project = False
            if in_project:
                del sys.modules[name]


def _load_distribution(
    project_dir: Path,
    pyproject_data: dict[str, object] | None,
    *,
    code: ProjectCode,
) -> Distribution | None:
    """Resolve a setuptools :class:`~setuptools.dist.Distribution` from
    static config only.

    Must run with the process cwd already set to *project_dir* (see the
    ``discovery_chdir`` call in :func:`discover`): ``apply_configuration()`` is
    what performs ``[tool.setuptools.dynamic]``/``attr:`` resolution,
    which can import the target project's own modules -- running it
    with the wrong cwd risks resolving that import against an unrelated
    module reachable from Pitloom's own cwd/``sys.path`` instead of the
    intended one, silently reading the wrong package's data.

    ``setup.cfg`` is applied first (legacy config as a base), then
    ``pyproject.toml`` on top -- matching how a real setuptools build
    consults both rather than treating them as mutually exclusive. Unless
    the project's *code* runs, without the settings that would import the project's code
    (:mod:`pitloom.core._models_wheel_setuptools_clone`).

    *pyproject_data*, when given, is the already-parsed
    ``pyproject.toml`` (see
    :func:`pitloom.extract.project.setuptools.read_pyproject_toml`) -- pass it
    when the caller already parsed the file, to avoid re-parsing it here.
    """
    pyproject_path = project_dir / "pyproject.toml"
    setup_cfg_path = project_dir / "setup.cfg"

    if pyproject_data is None and pyproject_path.is_file():
        # pylint: disable-next=import-outside-toplevel
        from pitloom.extract.project.setuptools import read_pyproject_toml

        pyproject_data = read_pyproject_toml(project_dir)

    has_pyproject = pyproject_data is not None and has_resolvable_pyproject_config(
        pyproject_data, "setuptools"
    )
    has_setup_cfg = setup_cfg_path.is_file()
    if not (
        has_pyproject
        or has_setup_cfg
        or _auto_discovery_only(
            project_dir, has_pyproject_file=pyproject_data is not None
        )
    ):
        return None

    # pylint: disable-next=import-outside-toplevel
    from setuptools.dist import Distribution as SetuptoolsDistribution

    dist = SetuptoolsDistribution()
    dist.script_name = "setup.py"

    if has_setup_cfg:
        apply_setup_cfg(dist, setup_cfg_path, project_dir, code=code)
    if has_pyproject:
        apply_pyproject(dist, pyproject_path, project_dir, code=code)
    if not code.runs:
        # Packages that a command is imported from. Set as setup.cfg is parsed,
        # before what it names can be left out.
        dist.command_packages = None

    # apply_configuration() only applies what's explicitly declared --
    # setuptools' zero-config auto-discovery (flat-layout/src-layout
    # package detection for a project with no `packages`/`py_modules`
    # anywhere) is a *separate* mechanism, normally triggered by
    # Distribution.run_command() before running a real command. Since
    # discover() never runs a real command, it must be triggered
    # explicitly here, or a genuine zero-config PEP 621 project (no
    # `[tool.setuptools]` at all) resolves to no packages -- an empty
    # file list, not the "fall back to Hatchling" `None` this module
    # returns for a project with no config at all, so this must run
    # before returning a Distribution as "resolvable".
    # set_defaults is a ConfigDiscovery instance assigned in
    # Distribution.__init__, not a class-level attribute -- types-setuptools
    # doesn't stub it.
    dist.set_defaults()  # type: ignore[attr-defined]
    return dist


def _distribution_path(package: str, filename: str) -> str:
    """Build a wheel-relative, forward-slash-only distribution path for
    *filename* under *package* -- without a leading slash when *package*
    is the top-level (empty) package (e.g. top-level ``py_modules``/
    ``package_data``), and with any backslash normalised regardless of
    source (a malformed ``packages``/``package_dir`` entry, or a
    Windows-style *filename* from setuptools' own file enumeration)."""
    prefix = package.replace(".", "/")
    path = f"{prefix}/{filename}" if prefix else filename
    return to_posix_distribution_path(path)


def _discover_module_files(build_py_cmd: BuildPyCommand) -> list[IncludedFile]:
    files: list[IncludedFile] = []
    # find_all_modules is inherited from distutils' build_py, which
    # types-setuptools doesn't stub.
    modules = build_py_cmd.find_all_modules()  # type: ignore[no-untyped-call]
    for package, _module, module_file in modules:
        distribution_path = _distribution_path(package, Path(module_file).name)
        files.append(
            IncludedFile(path=module_file, distribution_path=distribution_path)
        )
    return files


def _discover_data_files(build_py_cmd: BuildPyCommand) -> list[IncludedFile]:
    """Resolve ``package_data``/``include_package_data`` (MANIFEST.in-driven)
    files. ``include_package_data`` requires setuptools' own manifest
    analysis, which invokes the real ``egg_info`` command -- redirected
    to a temp directory via ``egg_base`` so the project directory is never
    mutated by this read-only discovery pass."""
    with tempfile.TemporaryDirectory() as egg_base:
        egg_info_cmd = build_py_cmd.distribution.get_command_obj("egg_info")
        egg_info_cmd.egg_base = egg_base

        files: list[IncludedFile] = []
        # pylint: disable-next=protected-access
        for package, src_dir, _build_dir, filenames in build_py_cmd._get_data_files():
            for filename in filenames:
                distribution_path = _distribution_path(package, filename)
                physical_path = str(Path(src_dir, filename))
                files.append(
                    IncludedFile(
                        path=physical_path, distribution_path=distribution_path
                    )
                )
        return files


def _own_path(path: str) -> str:
    """The absolute form of *path*, relative to the cwd, with each link kept
    as itself: a link resolved to its target would hide from the readers that
    it leads out of the project. Only what stands before a ``..`` is resolved,
    as ``link/..`` is the parent of the link's target."""
    parts = Path(path).parts
    if os.pardir not in parts:
        return os.path.abspath(path)
    after = len(parts) - parts[::-1].index(os.pardir)
    return os.path.join(os.path.realpath(os.path.join(*parts[:after])), *parts[after:])


def _dedupe_by_distribution_path(
    files: list[IncludedFile], project_dir: Path
) -> list[IncludedFile]:
    """Drop later entries that share a ``distribution_path`` with an
    earlier one -- e.g. a ``package_data`` glob that also matches a
    ``.py`` module already found by :func:`_discover_module_files`.

    Silent when the colliding entries share the same source ``path``
    too (the benign, common case above). Logs a ``WARNING:`` when they
    don't: two *different* source files resolving to the same
    ``distribution_path`` (e.g. overlapping ``package_dir`` entries) is
    a real misconfiguration silently shrinking the wheel's file set --
    only the first one found survives, with no other signal.
    """
    seen: dict[str, IncludedFile] = {}
    for included_file in files:
        existing = seen.get(included_file.distribution_path)
        if existing is None:
            seen[included_file.distribution_path] = included_file
        elif existing.path != included_file.path:
            warn_discovery(
                log,
                WHEEL_PATH_LINE,
                dir=project_dir,
                entry=included_file.distribution_path,
                kept=str(existing.path),
                dropped=str(included_file.path),
            )
    return list(seen.values())


def _setup_py_packaging_kwargs(
    setup_py_path: Path, names: frozenset[str] = _IMPERATIVE_PACKAGING_KWARGS
) -> list[str] | None:
    """Names of *names* passed to any ``setup()``/``setuptools.setup()``-
    named call found in *setup_py_path*, regardless of whether the value
    itself is a static literal -- unlike metadata extraction, this only
    needs to know a packaging-relevant argument was passed at all, not
    its value. Every matching call is inspected, not just the first, so
    an unrelated ``.setup()``-named call earlier in the file (e.g.
    ``logger.setup()``) can't hide the real one. A ``**kwargs`` unpack in
    a matching call's argument list is itself reported (as the literal
    string ``"**kwargs"``) since its contents can't be inspected
    statically and may hide a packaging-relevant argument. An empty list
    means a ``setup()``-named call passing none of them; ``None`` means
    no readable ``setup.py`` or no ``setup()``-named call in it. Never
    raises (a ``setup.py`` this module can't even parse is not this
    function's problem to report; one over its cap is said once)."""
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.project.setup_calls import iter_setup_calls

    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.python_parse import parse_source

    try:
        raw = read_project_file(setup_py_path, use=DISCOVERY_USE)
        tree = parse_source(raw.decode("utf-8"), str(setup_py_path))
    except CodedValueError as exc:  # over its cap
        once = f"discovery-setup-py:{once_path(setup_py_path)}"
        relay_coded_warning(log, exc, quiet=False, once=once)
        return None
    # ValueError: not UTF-8, or a null byte before Python 3.12;
    # RecursionError and MemoryError: a too deeply nested expression.
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        reraise_internal(exc)
        return None
    calls = list(iter_setup_calls(tree))
    if not calls:
        return None
    found: set[str] = set()
    for node in calls:
        for kw in node.keywords:
            if kw.arg is None:
                found.add("**kwargs")
            elif kw.arg in names:
                found.add(kw.arg)
    return sorted(found)


def _auto_discovery_only(project_dir: Path, *, has_pyproject_file: bool) -> bool:
    """Whether setuptools' own auto-discovery alone decides the file list
    when neither ``pyproject.toml`` nor ``setup.cfg`` configures it: a
    ``setup.py`` whose ``setup()`` call passes no file-selection argument
    (:data:`_AUTO_DISCOVERY_BLOCKERS`), or no ``setup.py`` beside a
    parsed ``pyproject.toml`` (PEP 517's ``setuptools.build_meta:__legacy__``
    default for a ``pyproject.toml`` with no ``build-backend``)."""
    setup_py_path = project_dir / "setup.py"
    if not setup_py_path.is_file():
        return has_pyproject_file
    return _setup_py_packaging_kwargs(setup_py_path, _AUTO_DISCOVERY_BLOCKERS) == []


def _warn_if_setup_py_overrides_packaging(project_dir: Path) -> None:
    """Log a warning when *project_dir*'s ``setup.py`` passes any
    file-selection argument imperatively. Static config can still
    resolve *a* file list in this case (so :func:`discover` returns it,
    not ``None``) -- but since ``setup.py`` is never executed, that list
    may be silently incomplete or wrong relative to what a real build
    would produce, and there is no way to tell without running it."""
    setup_py_path = project_dir / "setup.py"
    if not setup_py_path.is_file():
        return
    imperative_kwargs = _setup_py_packaging_kwargs(setup_py_path)
    if imperative_kwargs:
        warn_discovery(log, IMPERATIVE_LINE, dir=project_dir, kwargs=imperative_kwargs)


def discover(
    project_dir: Path,
    *,
    pyproject_data: dict[str, object] | None = None,
    # pylint: disable-next=unused-argument
    build_dir: Path | None = None,
    code: ProjectCode = ProjectCode.LEFT_OUT,
) -> list[IncludedFile] | None:
    """Discover a setuptools wheel's file set from static config only.

    Returns ``None`` when there's no static ``pyproject.toml``/
    ``setup.cfg`` config to resolve from, or on any setuptools
    introspection failure -- both signal "fall back", not "found zero
    files".

    *pyproject_data*, when given, is the already-parsed
    ``pyproject.toml`` (see
    :func:`pitloom.extract.project.setuptools.read_pyproject_toml`) -- pass it
    when the caller already parsed the file, to avoid re-parsing it here.
    """
    # pylint: disable-next=import-outside-toplevel
    from setuptools.command.build_py import build_py

    # pylint: disable-next=import-outside-toplevel
    from setuptools.errors import PackageDiscoveryError

    try:
        with (
            discovery_chdir(project_dir, code=code),
            relay_setuptools_output(project_dir),
            files_found_by_pitloom(project_dir, code),
            without_plugins(code),
            discovery_deadline(project_dir),
        ):
            with _isolated_sys_modules(project_dir):
                dist = _load_distribution(project_dir, pyproject_data, code=code)
            if dist is None:
                return None

            build_py_cmd = build_py(dist)
            build_py_cmd.finalize_options()
            files = _dedupe_by_distribution_path(
                _discover_module_files(build_py_cmd)
                + _discover_data_files(build_py_cmd),
                project_dir,
            )
            _warn_if_setup_py_overrides_packaging(project_dir)
            # Resolve to absolute paths while still inside project_dir --
            # matches Hatchling's IncludedFile.path contract ("the
            # absolute path"), since the caller reads these after this
            # context manager has already restored the original cwd.
            return [
                IncludedFile(
                    path=_own_path(f.path),
                    distribution_path=f.distribution_path,
                )
                for f in files
            ]
    except PackageDiscoveryError as exc:
        if not failure_is_unsaid():
            warn_discovery(
                log,
                PACKAGES_AMBIGUOUS_LINE,
                dir=project_dir,
                error=discovery_failure_text(exc, project_dir),
            )
        mark_discovery_failed()
        return None
    except configparser.InterpolationError as exc:
        # A bad "%" in a setup.cfg section Pitloom does not read: setuptools
        # fails on it, so discovery does, naming the section and key. Imported
        # here: pitloom.extract imports this package's modules.
        # pylint: disable-next=import-outside-toplevel
        from pitloom.extract.project.setup_cfg_interpolation import (
            interpolation_problem,
            read_uninterpolated,
        )

        warn_discovery_failed(
            log,
            "Setuptools",
            project_dir,
            ValueError(
                interpolation_problem(
                    read_uninterpolated(project_dir / "setup.cfg"), exc
                )
            ),
        )
        return None
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        warn_discovery_failed(log, "Setuptools", project_dir, exc)
        return None
