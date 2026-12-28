# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``[tool.setuptools.dynamic]`` ``dependencies`` and ``optional-dependencies``.

setuptools fills a ``[project]`` field listed in ``dynamic`` from this
table: ``dependencies = {file = [...]}`` and, per extra,
``optional-dependencies.<extra> = {file = [...]}``. ``file`` is one path
or a list, relative to the project directory, read as
:mod:`pitloom.extract.project._requirements_files` reads it (its
deliberate differences from setuptools apply). A key the ``dynamic`` list
does not name is ignored, as setuptools ignores it, and so is the table
under a build backend other than setuptools. ``attr`` is not supported;
setuptools rejects it for these fields.

A field listed in ``dynamic`` that the table has no key for keeps what
``setup.cfg`` and ``setup.py`` state (``install_requires``,
``extras_require``), as setuptools keeps it; the table's key wins over
them.

See also: :mod:`pitloom.extract.project.pyproject` (the caller) and
:mod:`pitloom.extract.project._optional_dependencies`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pitloom.core import claim as cm
from pitloom.core.field_origin import FieldOrigin
from pitloom.core.internal_error import reraise_internal
from pitloom.core.project import ProjectMetadata
from pitloom.core.requirements import normalize_dependency_specifier
from pitloom.extract.project._optional_dependencies import (
    OPTIONAL_DEPENDENCIES_FIELD,
    ExtrasClaim,
    add_optional_dependencies,
    extras_table,
)
from pitloom.extract.project._requirements_files import (
    RequirementsFiles,
    pep508_only,
    requirement_lines,
)
from pitloom.extract.project._setuptools_options import (
    SetupOptions,
    extras_complete,
    merge_setup_options,
    option_located,
    option_origin,
    read_listed_requirements,
    split_extras,
    unread_extras,
)
from pitloom.extract.project.setuptools import detect_build_backend
from pitloom.extract.project.setuptools_cfg import read_setup_cfg_options
from pitloom.extract.project.setuptools_py import read_setup_py_options
from pitloom.messages import Line, emit
from pitloom.messages.metadata import (
    DIRECTIVE_ATTR_LINE,
    DIRECTIVE_NOT_FILE_LINE,
    METADATA_INVALID,
    TYPE_LINE,
    relay_coded_warning,
)

log = logging.getLogger(__name__)

#: The table, as warnings and provenance name it.
DYNAMIC_TABLE = "tool.setuptools.dynamic"
_PYPROJECT_NAME = "pyproject.toml"

_FIELDS = ("dependencies", "optional-dependencies")
#: The provenance field an option's claim is of.
_FIELD = "dependencies"
#: The setuptools option a dynamic field keeps when the table has no key.
_SETUP_OPTION = {
    "dependencies": "install_requires",
    "optional-dependencies": "extras_require",
}


@dataclass(frozen=True)
class SetuptoolsDynamic:
    """What setuptools gives the dynamic dependency fields.

    ``None``: the field is not read (not listed in ``dynamic``, no usable
    key). A list or mapping, even empty: it is declared, so provenance
    names it: *dependencies_source* and *optional_source* (the file and
    field), and, when ``setup.py`` or ``setup.cfg`` gave the field, its
    option's claim (*dependencies_claim*, *optional_claim*: a ``setup.py``
    keyword is ``parsed``). *moved*: how many of the last *dependencies*
    are ``extras_require``'s, stated with no extra. *complete*: *optional*
    holds every extra, none left out as not readable. *files*: the
    requirements files read, as listed.
    """

    dependencies: list[str] | None = None
    optional: dict[str, list[str]] | None = None
    files: tuple[str, ...] = ()
    dependencies_source: FieldOrigin = FieldOrigin(
        _PYPROJECT_NAME, f"{DYNAMIC_TABLE}.dependencies"
    )
    optional_source: FieldOrigin = FieldOrigin(
        _PYPROJECT_NAME, f"{DYNAMIC_TABLE}.optional-dependencies"
    )
    dependencies_claim: cm.Claim | None = None
    optional_claim: cm.Claim | None = None
    moved: int = 0
    complete: bool = True

    def add_dependencies(self, metadata: ProjectMetadata) -> None:
        """Append the base requirements to *metadata*, crediting their
        source (not over that of a list ``[project]`` states), and record
        the files read as its ``dependency_files``."""
        metadata.dependency_files = list(self.files)
        if self.dependencies is None:
            return
        metadata.dependencies += [
            normalize_dependency_specifier(d) for d in self.dependencies
        ]
        static = metadata.dependencies_claims
        if static and self.moved == len(self.dependencies) > 0:
            return  # a static list, that `add_extras` credits beside the extras
        claims: tuple[cm.Claim, ...] = ()
        if self.dependencies_claim is not None:
            claims = (self.dependencies_claim,)
        metadata.record_dependencies_origin(self.dependencies_source, claims=claims)

    # pylint: disable-next=too-many-arguments
    def add_extras(
        self,
        metadata: ProjectMetadata,
        static: dict[str, list[str]],
        *,
        declared: bool,
        complete: bool,
        base_source: str | None = None,
        checked: bool = False,
        quiet: bool = False,
    ) -> None:
        """:func:`add_optional_dependencies` with the extras read here, else
        with *static* (``[project.optional-dependencies]``, *declared*, and
        *complete*: no other source adds an extra). *base_source* is the
        table the base list came from when neither this nor ``[project]``;
        *checked*: its self-references were checked there."""
        dynamic = self.optional is not None
        read = None
        if dynamic and self.optional_claim is not None:
            read = ExtrasClaim(self.optional_claim, self.moved)
        own, field = (
            self.optional_source
            if dynamic
            else (_PYPROJECT_NAME, OPTIONAL_DEPENDENCIES_FIELD)
        )
        add_optional_dependencies(
            metadata,
            self.optional if dynamic else static,
            declared=dynamic or declared,
            own=extras_table(own, field),
            read=read,
            base_source=None if checked else base_source or self._base_field(),
            complete=self.complete if dynamic else complete,
            quiet=quiet,
        )

    def _base_field(self) -> str:
        """The table stating the base requirements that are not
        ``extras_require``'s: the one read here, else ``[project]``'s."""
        if len(self.dependencies or []) > self.moved:
            return self.dependencies_source.field
        return "dependencies"


def read_setuptools_dynamic(
    data: dict[str, Any], project_dir: Path, *, quiet: bool = False
) -> SetuptoolsDynamic:
    """The dependency fields *data* (a parsed ``pyproject.toml`` in
    *project_dir*) lists in ``dynamic``, as setuptools fills them: from
    ``[tool.setuptools.dynamic]``, else from ``setup.cfg``/``setup.py``.
    *quiet* silences the ``WARNING:`` lines."""
    project = data.get("project")
    dynamic = project.get("dynamic") if isinstance(project, dict) else None
    if not isinstance(dynamic, list):
        return SetuptoolsDynamic()
    table = _subtable(data, "tool", "setuptools", "dynamic") or {}
    listed = [f for f in _FIELDS if f in dynamic]
    if not listed or detect_build_backend(project_dir, pyproject_data=data) not in (
        None,
        "setuptools",
    ):
        return SetuptoolsDynamic()
    files = RequirementsFiles(project_dir, "pyproject.toml", DYNAMIC_TABLE, quiet)
    deps = None
    if "dependencies" in table and "dependencies" in listed:
        deps = _directive(files, table["dependencies"], "dependencies")
        field = files.field("dependencies")
        deps = None if deps is None else pep508_only(deps, field, quiet)
    optional, complete = None, True
    if "optional-dependencies" in table and "optional-dependencies" in listed:
        stated = table["optional-dependencies"]
        optional = _read_extras(files, stated)
        complete = optional is not None and len(optional) == len(stated)
    files.warn_skipped()
    found = SetuptoolsDynamic(deps, optional, tuple(files.used), complete=complete)
    rest = [f for f in listed if f not in table]
    return _from_setup_files(found, rest, project_dir, quiet) if rest else found


def _subtable(data: dict[str, Any], *keys: str) -> dict[str, Any] | None:
    """The table at *keys* under *data*, ``None`` when any level is absent
    or not a table."""
    node: Any = data
    for key in keys:
        node = node.get(key) if isinstance(node, dict) else None
    return node if isinstance(node, dict) else None


def _warn_ignored(key: str, line: Line, quiet: bool, **values: object) -> None:
    """The ``WARNING:`` *line* (of ``metadata-invalid``), naming the key
    *key* of the dynamic table, with *values*; silent when *quiet*."""
    if not quiet:
        emit(
            log,
            METADATA_INVALID,
            logging.WARNING,
            line=line,
            once=None,
            extra=None,
            frame=None,
            frame_values=None,
            file="pyproject.toml",
            field=f"{DYNAMIC_TABLE}.{key}",
            **values,
        )


def _directive(
    files: RequirementsFiles, directive: object, key: str
) -> list[str] | None:
    """The requirements *directive* (the value of *key*) reads, ``None``
    when it is not a ``{file = ...}`` table."""
    names = _directive_files(directive, key, files.quiet)
    if names is None:
        return None
    return files.requirements(names, key, requirement_lines)


def _read_extras(
    files: RequirementsFiles, value: object
) -> dict[str, list[str]] | None:
    """Each extra's requirements; an extra whose directive is not usable
    is left out (warned). ``None`` when *value* is not a table."""
    if not isinstance(value, dict):
        _warn_ignored(
            "optional-dependencies",
            TYPE_LINE,
            files.quiet,
            got=value,
            expected="table",
        )
        return None
    extras: dict[str, list[str]] = {}
    for extra, directive in value.items():
        requirements = _directive(files, directive, f"optional-dependencies.{extra}")
        if requirements is not None:
            extras[extra] = requirements
    return extras


def _directive_files(directive: object, key: str, quiet: bool) -> list[str] | None:
    """The paths a ``{file = ...}`` *directive* lists, ``None`` (warned)
    when it is not one."""
    if isinstance(directive, dict) and "file" in directive:
        files = directive["file"]
        if isinstance(files, str):
            return [files]
        if isinstance(files, list) and all(isinstance(f, str) for f in files):
            return files
        _warn_ignored(
            f"{key}.file", TYPE_LINE, quiet, got=files, expected="string-or-array"
        )
    elif isinstance(directive, dict) and "attr" in directive:
        _warn_ignored(key, DIRECTIVE_ATTR_LINE, quiet)
    else:
        _warn_ignored(key, DIRECTIVE_NOT_FILE_LINE, quiet)
    return None


def read_setup_options(project_dir: Path, quiet: bool) -> SetupOptions:
    """``setup.cfg``'s and ``setup.py``'s options merged as setuptools
    merges them; one that cannot be read is left out with one ``WARNING:``
    relaying why (:func:`~pitloom.messages.metadata.relay_coded_warning`)."""

    def read(reader: Callable[[], SetupOptions]) -> SetupOptions:
        try:
            return reader()
        except FileNotFoundError:
            return {}
        except ValueError as exc:
            reraise_internal(exc)
            # The fields left unfilled are the entry's `did`.
            relay_coded_warning(log, exc, quiet=quiet)
            return unread_extras()

    cfg = read(lambda: read_setup_cfg_options(project_dir, read_config=False)[0])
    py = read(lambda: read_setup_py_options(project_dir, quiet=quiet))
    return merge_setup_options(cfg, py)


def _from_setup_files(
    found: SetuptoolsDynamic, rest: list[str], project_dir: Path, quiet: bool
) -> SetuptoolsDynamic:
    """*found* with the dynamic fields *rest*, which the table has no key
    for, filled from ``setup.cfg``/``setup.py`` as setuptools fills them:
    ``install_requires`` and ``extras_require`` (an ``extra:marker`` key
    with no extra unconditional), each crediting its own source. An
    option no field in *rest* takes is not read."""
    options = read_setup_options(project_dir, quiet)
    taken = {_SETUP_OPTION[field] for field in rest}
    merged, files = read_listed_requirements(
        {key: option for key, option in options.items() if key in taken},
        quiet=quiet,
    )
    deps, deps_source = found.dependencies, found.dependencies_source
    optional, optional_source = found.optional, found.optional_source
    deps_claim, optional_claim = found.dependencies_claim, found.optional_claim
    complete = found.complete
    unconditional: list[str] = []
    if "extras_require" in merged:
        unconditional, optional = split_extras(merged, quiet)
        complete = extras_complete(options)
        optional_source = option_origin(merged["extras_require"])
        optional_claim = option_located(merged["extras_require"]).claim_of(_FIELD)
        if unconditional and deps is None:
            deps_source, deps_claim = optional_source, optional_claim
        if unconditional:
            deps = (deps or []) + unconditional
    if "install_requires" in merged:
        deps = list(merged["install_requires"].value) + (deps or [])
        deps_source = option_origin(merged["install_requires"])
        deps_claim = option_located(merged["install_requires"]).claim_of(_FIELD)
    return SetuptoolsDynamic(
        deps,
        optional,
        tuple(dict.fromkeys(found.files + tuple(files))),
        deps_source,
        optional_source,
        deps_claim,
        optional_claim,
        len(unconditional),
        complete,
    )
