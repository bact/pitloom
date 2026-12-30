# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Setuptools' static configuration applied to a ``Distribution``.

Unless the project's *code* runs, the settings that would run
it are left out: ``cmdclass`` and an ``attr`` version (setuptools imports the
module when it cannot read the value). A local project that names neither is
applied by setuptools alone.

A Git URL's clone, whose code never runs, is also left without what would set
the ``Distribution`` itself (all of ``setup.cfg``'s ``[global]``:
``src_root``, ``command_packages``) or walk or read the host's directories or
the clone's ``.git`` (a package directory, a package or module path, a
``packages.find`` folder, a file pattern or a ``file:`` directive out of the
clone or in its ``.git``).

An ``attr`` version is always left out, as the wheel's file list
does not depend on it. The ``WARNING:`` names it only when a listing failed that
imported a module of the project for it (:func:`_would_import`); else the
metadata reader's line of a version it cannot read is enough. Of a clone's
``setup.cfg`` only the ``[metadata]``, ``[options]`` and ``[options.*]``
sections are applied; a command's section
(``[egg_info]``, ``[build_py]``) configures a command the discovery runs
with Pitloom's own settings.

The clone's path reads setuptools' private pieces (``pyprojecttoml._apply``,
``Distribution._finalize_license_files``, ``_finalize_requires``): a later
setuptools without one fails the discovery with a
:class:`~pitloom.core._models_wheel_types.BackendPieceMissingError` that the
``WARNING:`` names, and the file list falls back.

See also: :mod:`pitloom.core._models_wheel_setuptools` (the caller),
:mod:`pitloom.core._models_wheel_clone` (the warnings).
"""

from __future__ import annotations

import itertools
import os
from collections.abc import Mapping
from importlib.machinery import ModuleSpec, all_suffixes
from importlib.util import spec_from_file_location
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from pitloom.core._models_wheel_clone import LeftOut
from pitloom.core._models_wheel_types import BackendPieceMissingError
from pitloom.core._project_code import ProjectCode
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.internal_error import reraise_internal

if TYPE_CHECKING:
    from setuptools.dist import Distribution

#: What Pitloom's own version reader reads an ``attr`` directive for, as
#: the metadata reader names it (its warnings are said once per name).
_PYPROJECT_VERSION = "pyproject.toml tool.setuptools.dynamic.version"
_SETUP_CFG_VERSION = "setup.cfg metadata.version"
#: The setting a ``setup.cfg`` ``[global]`` section is named as: the whole
#: section, as a dotted setting names its table.
_GLOBAL = "global"
_COMMAND_PACKAGES = "command_packages"
#: What ``setup.cfg`` writes before the files a value is read from.
_FILE_DIRECTIVE = "file:"
#: ``Distribution`` methods ``setupcfg.apply_configuration()`` ends with
#: (setuptools 84).
_FINISHES = ("_finalize_license_files", "_finalize_requires")


class _Ignored(LeftOut):
    """What a configuration leaves out
    (:class:`~pitloom.core._models_wheel_clone.LeftOut`), and an ``attr``
    version."""

    def __init__(self, project_dir: Path, code: ProjectCode) -> None:
        super().__init__(project_dir, code)
        #: An ``attr`` version left out: its attribute, what it is read for
        #: and its setting.
        self.attr: tuple[str, str, str] | None = None

    def attr_version(self, attr: str, what: str, setting: str) -> None:
        """Note the ``attr`` version *attr* left out."""
        self.attr = (attr, what, setting)

    def warn_applied(self, file: str, package_dir: Mapping[str, str] | None) -> None:
        """Say what *file* had left out, its packages being in
        *package_dir*; an ``attr`` version only when Pitloom cannot read it
        statically there."""
        if self.attr is not None:
            # Imported here: pitloom.extract imports this package's modules.
            # pylint: disable-next=import-outside-toplevel
            from pitloom.extract.project.setuptools import resolve_attr_directive

            attr, what, setting = self.attr
            folders = package_dir or {}
            read, _ = resolve_attr_directive(attr, self.project_dir, what, folders)
            # Else the metadata reader's line of the version says it.
            failed = read is None and self.project_code is ProjectCode.FAILED
            if failed and _would_import(attr, package_dir, self.project_dir):
                self.code.append(setting)
        self.warn(file)


def _would_import(
    attr: str, package_dir: Mapping[str, str] | None, project_dir: Path
) -> bool:
    """Whether setuptools imports a module of the project to read the version
    *attr* (``package.module.name``): it holds the module, whose name is not
    assigned a literal."""
    # pylint: disable-next=import-outside-toplevel
    from setuptools.config import expand

    # pylint: disable-next=import-outside-toplevel
    from setuptools.discovery import find_package_path

    module, _dot, name = attr.strip().rpartition(".")
    module = module or "__init__"
    # No package_dir yet: setuptools finds a "src" layout by itself, later.
    folders = [package_dir] if package_dir else [{}, {"": "src"}]
    for folder, suffix in itertools.product(folders, all_suffixes()):
        start = find_package_path(module, folder, str(project_dir))
        for path in (f"{start}{suffix}", os.path.join(start, f"__init__{suffix}")):
            if os.path.isfile(path):
                spec = cast(ModuleSpec, spec_from_file_location(module, path))
                try:
                    getattr(expand.StaticModule(module, spec), name)
                # What setuptools does: any failure to read it, then the import.
                # pylint: disable-next=broad-exception-caught
                except Exception as exc:
                    reraise_internal(exc)
                    return True
                return False
    return False


def _pyproject_names_code(path: Path) -> bool:
    """Whether ``pyproject.toml`` at *path* holds a ``cmdclass`` or an
    ``attr`` version."""
    # pylint: disable-next=import-outside-toplevel
    from setuptools.config import pyprojecttoml

    table: object = pyprojecttoml.load_file(str(path))
    for key in ("tool", "setuptools"):
        table = table.get(key) if isinstance(table, dict) else None
    if not isinstance(table, dict):
        return False
    dynamic = table.get("dynamic")
    version = dynamic.get("version") if isinstance(dynamic, dict) else None
    return bool(table.get("cmdclass")) or (
        isinstance(version, dict) and "attr" in version
    )


def apply_pyproject(
    dist: Distribution, path: Path, project_dir: Path, *, code: ProjectCode
) -> None:
    """Apply ``pyproject.toml`` at *path* to *dist*, as setuptools does; in a
    clone, or when it names code that does not run, read, left without
    what this module leaves out, then expanded and applied."""
    # pylint: disable-next=import-outside-toplevel
    from setuptools.config import pyprojecttoml

    if code.runs or not (in_remote_clone() or _pyproject_names_code(path)):
        pyprojecttoml.apply_configuration(dist, str(path))
        return
    apply = _private(pyprojecttoml, "_apply", "pyprojecttoml")
    config = pyprojecttoml.read_configuration(str(path), expand=False, dist=dist)
    ignored = _Ignored(project_dir, code)
    _confine_pyproject(config, ignored)
    try:
        root = str(project_dir)
        expanded = pyprojecttoml.expand_configuration(config, root, dist=dist)
        apply(dist, expanded, str(path))
    finally:
        ignored.warn_applied("pyproject.toml", dist.package_dir)


def _private(owner: object, name: str, shown: str) -> Any:
    """The private setuptools function *name* of *owner* (named *shown*)
    the clone's path calls.

    Raises:
        pitloom.core._models_wheel_types.BackendPieceMissingError: This
            setuptools has no such function (the discovery fails, and says
            so).
    """
    found = getattr(owner, name, None)
    if not callable(found):
        raise BackendPieceMissingError(f"setuptools has no {shown}.{name}()")
    return found


def _confine_pyproject(config: dict[str, Any], ignored: _Ignored) -> None:
    """Leave out of the validated, unexpanded *config* what *ignored*
    notes."""
    tool = config.get("tool", {}).get("setuptools", {})
    if tool.pop("cmdclass", None):
        ignored.code.append("tool.setuptools.cmdclass")
    _confine_dynamic(tool.get("dynamic", {}), ignored)
    package_dir = tool.get("package-dir")
    if isinstance(package_dir, dict):
        tool["package-dir"] = {
            name: where
            for name, where in package_dir.items()
            if not ignored.outside(where)
        }
    find = tool.get("packages")
    # Validated: a find table's ``where`` is a list; absent, it is ".".
    if isinstance(find, dict) and "where" in find.get("find", {}):
        find["find"]["where"] = ignored.kept(find["find"]["where"], ignored.outside)
    for table, key in (
        (tool, "packages"),
        (tool, "py-modules"),
        (tool, "license-files"),
        (config.get("project", {}), "license-files"),
    ):
        if isinstance(table.get(key), list):
            table[key] = ignored.kept(
                table[key], ignored.pattern_outside, payload=key != "license-files"
            )
    for key in ("package-data", "exclude-package-data", "data-files"):
        patterns = tool.get(key)
        if isinstance(patterns, dict):
            tool[key] = {
                name: ignored.kept(
                    listed,
                    ignored.pattern_outside,
                    payload=key != "exclude-package-data",
                )
                for name, listed in patterns.items()
            }


def _confine_dynamic(dynamic: dict[str, Any], ignored: _Ignored) -> None:
    """Leave out of ``[tool.setuptools.dynamic]`` an ``attr`` version and
    each file out of the clone or in its ``.git`` (an empty list reads
    nothing)."""
    version = dynamic.get("version")
    if isinstance(version, dict) and "attr" in version:
        # Left dynamic and unset: setuptools resolves a dynamic version only
        # from this table, and the wheel's file list does not need it.
        del dynamic["version"]
        ignored.attr_version(
            version["attr"], _PYPROJECT_VERSION, "tool.setuptools.dynamic.version"
        )
    extras = dynamic.get("optional-dependencies")
    directives = [*dynamic.values(), *(extras.values() if extras else ())]
    for directive in directives:
        if isinstance(directive, dict) and "file" in directive:
            files = directive["file"]
            listed = [files] if isinstance(files, str) else list(files)
            directive["file"] = ignored.kept(listed, ignored.outside, payload=False)


def _setup_cfg_names_code(path: Path) -> bool:
    """Whether ``setup.cfg`` at *path*, read as setuptools reads it, holds a
    ``cmdclass``, a ``command_packages`` or an ``attr`` version."""
    # pylint: disable-next=import-outside-toplevel
    from setuptools.dist import Distribution as SetuptoolsDistribution

    probe = SetuptoolsDistribution()
    super(SetuptoolsDistribution, probe).parse_config_files(filenames=[str(path)])
    options = probe.command_options
    _spell_sections(options)
    _source, version = options.get("metadata", {}).get("version", ("", ""))
    return (
        _names_cmdclass(options)
        or bool(_command_packages(options))
        or version.startswith("attr:")
    )


def apply_setup_cfg(
    dist: Distribution, path: Path, project_dir: Path, *, code: ProjectCode
) -> None:
    """Apply ``setup.cfg`` at *path* to *dist*, as setuptools does; in a
    clone, or when it names code that does not run, its options read,
    left without what this module leaves out, then parsed and applied."""
    # pylint: disable-next=import-outside-toplevel
    from setuptools.config import setupcfg

    if code.runs or not (in_remote_clone() or _setup_cfg_names_code(path)):
        setupcfg.apply_configuration(dist, str(path))
        return
    # pylint: disable-next=import-outside-toplevel
    from setuptools.dist import Distribution as SetuptoolsDistribution

    finishes = [_private(dist, name, "Distribution") for name in _FINISHES]
    before = dict(vars(dist))
    # The base class's reading alone: setuptools' own applies them too.
    super(SetuptoolsDistribution, dist).parse_config_files(filenames=[str(path)])
    ignored = _Ignored(project_dir, code)
    if ignored.clone:
        if _GLOBAL in dist.command_options:
            ignored.code.append(_GLOBAL)
        _restore(dist, before)
    _spell_sections(dist.command_options)
    _confine_setup_cfg(dist.command_options, ignored)
    try:
        setupcfg.parse_configuration(dist, dist.command_options)
    finally:
        ignored.warn_applied("setup.cfg", dist.package_dir)
    for finish in finishes:
        finish()


def _restore(dist: Distribution, before: dict[str, Any]) -> None:
    """*dist*'s attributes as *before* holds them: what a ``[global]``
    section set on it (``src_root``, ``command_packages``) is undone."""
    for name in set(vars(dist)) - set(before):
        delattr(dist, name)
    for name, value in before.items():
        if getattr(dist, name) is not value:
            setattr(dist, name, value)


def _names_cmdclass(options: dict[str, dict[str, tuple[str, str]]]) -> bool:
    """Whether ``[options]`` holds a ``cmdclass`` that is not empty."""
    return bool(options.get("options", {}).get("cmdclass", ("", ""))[1].strip())


def _command_packages(options: dict[str, dict[str, tuple[str, str]]]) -> list[str]:
    """The sections of *options* that name packages to import commands from:
    setuptools sets any attribute of the distribution from either."""
    return [
        section
        for section in (_GLOBAL, "options")
        if options.get(section, {}).get(_COMMAND_PACKAGES, ("", ""))[1].strip()
    ]


def _spell_sections(options: dict[str, dict[str, tuple[str, str]]]) -> None:
    """Name each section of *options* as setuptools takes it: it reads
    ``[options.]`` or ``[metadata.]`` as ``[options]`` or ``[metadata]``,
    the last of two alike."""
    spelled: dict[str, dict[str, tuple[str, str]]] = {}
    for name, section in options.items():
        for prefix in ("metadata", "options"):
            if name.startswith(prefix):
                rest = name.removeprefix(prefix).lstrip(".")
                name = f"{prefix}.{rest}" if rest else prefix
                break
        spelled[name] = section
    options.clear()
    options.update(spelled)


def _keep_own_sections(options: dict[str, dict[str, tuple[str, str]]]) -> None:
    """Drop every section of *options* but ``[metadata]``, ``[options]`` and
    ``[options.*]``."""
    for name in list(options):
        if name not in ("metadata", "options") and not name.startswith("options."):
            del options[name]


def _confine_setup_cfg(
    options: dict[str, dict[str, tuple[str, str]]], ignored: _Ignored
) -> None:
    """Leave out of the read ``setup.cfg`` *options* what *ignored*
    notes and, in a clone, every section but ``[metadata]``, ``[options]``
    and ``[options.*]``."""
    if ignored.clone:
        _keep_own_sections(options)
    if _names_cmdclass(options):
        del options["options"]["cmdclass"]
        ignored.code.append("options.cmdclass")
    for where in _command_packages(options):
        del options[where][_COMMAND_PACKAGES]
        ignored.code.append(f"{where}.{_COMMAND_PACKAGES}")
    metadata = options.get("metadata", {})
    _source, version = metadata.get("version", ("", ""))
    if version.startswith("attr:"):
        del metadata["version"]
        ignored.attr_version(
            version[len("attr:") :].strip(), _SETUP_CFG_VERSION, "metadata.version"
        )
    if not ignored.clone:
        return
    _confine_cfg_paths(options, ignored)
    for section in options.values():
        for key, (source, value) in list(section.items()):
            if value.strip().startswith(_FILE_DIRECTIVE):
                spec = value.strip()[len(_FILE_DIRECTIVE) :]
                files = [part.strip() for part in spec.split(",") if part.strip()]
                kept = ignored.kept(files, ignored.outside, payload=False)
                # A value of no file left is unset: setuptools would warn of
                # the folder itself as a file it cannot find.
                if kept:
                    section[key] = (source, f"{_FILE_DIRECTIVE} {', '.join(kept)}")
                else:
                    del section[key]


def _confine_cfg_paths(
    options: dict[str, dict[str, tuple[str, str]]], ignored: _Ignored
) -> None:
    """Leave out of the read ``setup.cfg`` *options* the folders, package
    and module paths and file patterns out of the clone."""
    section = options.get("options", {})
    if "package_dir" in section:
        source, value = section["package_dir"]
        kept = [
            line
            for line in _items(value)
            if not ignored.outside(line.partition("=")[2].strip())
        ]
        section["package_dir"] = (source, "\n".join(kept))
    find = options.get("options.packages.find", {})
    if "where" in find:
        source, value = find["where"]
        find["where"] = (
            source,
            "\n".join(ignored.kept(_items(value), ignored.outside)),
        )
    patterns = [
        (options.get(name, {}), key, name != "options.exclude_package_data")
        for name in (
            "options.package_data",
            "options.exclude_package_data",
            "options.data_files",
        )
        for key in options.get(name, {})
    ]
    patterns += [(section, "packages", True), (section, "py_modules", True)]
    metadata = options.get("metadata", {})
    patterns += [(metadata, "license_files", False), (metadata, "license_file", False)]
    for table, key, payload in patterns:
        # ``find:`` reads as a name, never as a path out of the clone.
        if key in table:
            source, value = table[key]
            kept = ignored.kept(_items(value), ignored.pattern_outside, payload=payload)
            table[key] = (source, "\n".join(kept))


def _items(value: str) -> list[str]:
    """The entries of a ``setup.cfg`` list value, as setuptools splits one:
    by line when it spans several, else by comma; blank ones left out."""
    parts = value.splitlines() if "\n" in value else value.split(",")
    return [part.strip() for part in parts if part.strip()]
