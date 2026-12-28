# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for Python project metadata from ``[tool.poetry]`` in pyproject.toml.

Supports Poetry-based projects that declare metadata under ``[tool.poetry]``
(and optionally ``[tool.poetry.dependencies]``).

.. rubric:: Field mapping

+----------------------------------+----------------------------------+
| ``[tool.poetry]`` key            | :class:`~pitloom.core.project`   |
|                                  | ``.ProjectMetadata`` field       |
+==================================+==================================+
| ``name``                         | ``name``                         |
+----------------------------------+----------------------------------+
| ``version``                      | ``version``                      |
+----------------------------------+----------------------------------+
| ``description``                  | ``description``                  |
+----------------------------------+----------------------------------+
| ``readme``                       | ``readme``                       |
+----------------------------------+----------------------------------+
| ``authors``                      | ``authors``                      |
+----------------------------------+----------------------------------+
| ``license``                      | ``license_name``                 |
+----------------------------------+----------------------------------+
| ``keywords``                     | ``keywords``                     |
+----------------------------------+----------------------------------+
| ``homepage``                     | ``urls["Homepage"]``             |
+----------------------------------+----------------------------------+
| ``repository``                   | ``urls["Repository"]``           |
+----------------------------------+----------------------------------+
| ``documentation``                | ``urls["Documentation"]``        |
+----------------------------------+----------------------------------+
| ``dependencies.python``          | ``requires_python``              |
+----------------------------------+----------------------------------+
| ``dependencies`` (non-python)    | ``dependencies``                 |
+----------------------------------+----------------------------------+
| ``extras``                       | ``dependencies`` (tagged         |
|                                  | ``extra == "x"``)                |
+----------------------------------+----------------------------------+

.. rubric:: Dependency conversion

Each dependency becomes the requirement poetry-core writes for it
(:mod:`pitloom.extract.project._poetry_requirements`): its version
constraint, ``extras``, ``git``/``url`` source and ``markers``/``python``/
``platform`` keys; a ``path`` source is skipped with a ``WARNING:``. The
``python`` key's own constraint (``requires_python``) is converted on a
best-effort basis:

* ``^X.Y.Z`` (X > 0) -> ``>=X.Y.Z,<X+1.0.0``
* ``^0.Y.Z``          -> ``>=0.Y.Z,<0.Y+1.0``
* ``~X.Y.Z``          -> ``>=X.Y.Z,<X.Y+1.0``
* ``*``               -> no constraint
* Anything else       -> passed through unchanged.

With a non-empty ``[project] optional-dependencies``, no ``[project]
dependencies`` and neither in ``[project] dynamic``, poetry-core ignores
the table's dependencies, and so does this module, with a ``WARNING:``.

.. rubric:: Extras

A dependency with ``optional = true`` belongs to no base requirement; it is
listed once per extra that names it in ``[tool.poetry.extras]``, tagged
``extra == "x"`` as a built wheel's ``Requires-Dist`` has it. An optional
dependency named by no extra is dropped with a ``WARNING:`` (Poetry never
installs it). ``group.*`` tables are not listed (no wheel equivalent).

Wrong-typed keys are dropped first by
:mod:`pitloom.extract.project._poetry_fields`; ``[tool.poetry.extras]`` is
read by :mod:`pitloom.extract.project._poetry_extras`.

See Also:
    https://python-poetry.org/docs/pyproject/
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from pitloom.core.field_origin import (
    FieldOrigin,
    origin_source,
    stated_claim_entry,
)
from pitloom.core.internal_error import InternalError
from pitloom.core.placeholder_words import stated_version
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import stated_licences
from pitloom.extract._core_metadata import (
    license_or_classifier,
    stated_licence_classifiers,
)
from pitloom.extract._extract_utils import field_declared
from pitloom.extract.authors import author_entry, states_authors
from pitloom.extract.project._poetry_deps import parse_poetry_deps
from pitloom.extract.project._poetry_extras import (
    drop_ignored_dependencies,
    drop_ignored_extras,
    project_lists_used,
)
from pitloom.extract.project._poetry_fields import (
    drop_wrong_typed_fields,
    is_table,
    read_poetry_section,
    warn_wrong_type,
)
from pitloom.extract.project._pyproject_fields import (
    PYPROJECT,
    pyproject_entry,
    pyproject_licence_entry,
    pyproject_source,
    pyproject_urls_entry,
)
from pitloom.extract.project._pyproject_license import project_classifiers
from pitloom.extract.project._unresolved_version import (
    poetry_plugin_enabled,
    poetry_version_is_stand_in,
    pyproject_version_setting,
)
from pitloom.extract.project._version_beside import pkg_info_version
from pitloom.messages import CodedValueError
from pitloom.messages.metadata import (
    METADATA_INVALID,
    POETRY_NAME_LINE,
    PROJECT_NAME_MISSING,
    TYPE_ERROR_LINE,
)

log = logging.getLogger(__name__)

#: Each ``[tool.poetry]`` URL key, and the label Pitloom gives its URL.
_POETRY_URL_KEYS = (
    ("homepage", "Homepage"),
    ("repository", "Repository"),
    ("documentation", "Documentation"),
)


def poetry_authors_entry(container: str | None = None) -> str:
    """The entry of authors read from ``[tool.poetry].authors`` (of the
    ``pyproject.toml`` in the archive *container*, when given)."""
    return pyproject_entry("authors", "tool.poetry.authors", container)


# Matches "Name <email>", "Name", or "<email>"
_AUTHOR_RE = re.compile(r"^(?P<name>[^<]*?)\s*(?:<(?P<email>[^>]+)>)?$")


# pylint: disable-next=too-many-locals
def extract_poetry_metadata(
    data: dict[str, Any],
    project_dir: Path,
    *,
    quiet: bool = False,
    lists_read: bool = True,
) -> ProjectMetadata:
    """Extract :class:`~pitloom.core.project.ProjectMetadata` from pre-loaded data.

    Reads ``[tool.poetry]`` and ``[tool.poetry.dependencies]`` from a
    previously parsed ``pyproject.toml`` dict.  This is the internal entry
    point used by :func:`~pitloom.extract.project.pyproject.read_pyproject` so the
    file is not read twice. A key of the wrong type (``version = 3``) is
    treated as absent with one ``WARNING:``; so is a ``[tool]`` or
    ``[tool.poetry]`` that is not a table.

    Args:
        data: Full parsed ``pyproject.toml`` dict.
        project_dir: Project root directory, whose ``pyproject.toml``
            a line names.
        quiet: Suppress this extraction's own ``WARNING:`` lines (default
            ``False``) -- for a caller re-reading the same, already-read
            *data* a second time; see
            :func:`pitloom.extract.project.read_project`'s own ``quiet``.
        lists_read: Whether the caller takes the dependency list
            (:func:`~pitloom.extract.project._poetry_extras.poetry_lists_read`);
            if not, nothing is said of its entries.

    Returns:
        A populated :class:`~pitloom.core.project.ProjectMetadata`.

    Raises:
        pitloom.messages.CodedValueError: ``[tool.poetry]`` is not a table
            (``metadata-invalid``), or neither it nor ``[project]`` has a
            string ``name`` (``project-name-missing``).
        pitloom.core.internal_error.InternalError: ``[tool.poetry]`` is
            absent or empty (the one caller returns before that).
    """
    pyproject_path = project_dir / "pyproject.toml"
    poetry = read_poetry_section(data, pyproject_path, quiet=quiet)
    if poetry is not None and not is_table(poetry):
        # The one say of a non-table: the caller does not relay this error.
        warn_wrong_type(pyproject_path, "[tool.poetry]", poetry, "table", quiet=quiet)
        raise CodedValueError(
            METADATA_INVALID,
            line=TYPE_ERROR_LINE,
            file=pyproject_path,
            field="[tool.poetry]",
            got=poetry,
            expected="table",
        )
    if not poetry:
        # _try_read_poetry, the one caller, returns before it for an absent
        # or empty table.
        raise InternalError("extract_poetry_metadata: [tool.poetry] is absent")
    stated_extras = "extras" in poetry
    poetry = drop_wrong_typed_fields(poetry, pyproject_path, quiet=quiet)
    had_extras = "extras" in poetry
    extras_read = had_extras or not stated_extras
    poetry = drop_ignored_extras(poetry, data, pyproject_path, quiet=quiet)
    extras_ignored = had_extras and "extras" not in poetry
    poetry, deps_ignored = drop_ignored_dependencies(
        poetry, data, pyproject_path, quiet=quiet
    )

    name, name_field = _poetry_name(poetry, data, pyproject_path)

    version, sdist_entry = _poetry_version(poetry, data, pyproject_path.parent, name)
    description = (poetry.get("description") or "").strip() or None

    readme = _parse_poetry_readme(poetry.get("readme"))

    licence_files = _resolve_poetry_license(poetry)

    keywords: list[str] = poetry.get("keywords", [])

    authors = parse_poetry_authors(poetry.get("authors", []))
    urls = _parse_poetry_urls(poetry)

    dependencies, requires_python, python_declared = parse_poetry_deps(
        poetry.get("dependencies", {}),
        extras=poetry.get("extras"),
        project_name=name,
        quiet=quiet or not lists_read,
        warn_unlisted=not extras_ignored,
        check_base=extras_read and not project_lists_used(data),
    )
    if is_table(poetry.get("group")):
        log.debug("[tool.poetry.group.*] dependencies are not listed")
    prov = _build_poetry_provenance(
        poetry,
        version=version,
        description=description,
        readme=readme,
        license_prov=licence_files.provenance,
        python_declared=python_declared,
    )
    if sdist_entry:
        prov["version"] = sdist_entry
    if deps_ignored:
        prov.pop("dependencies", None)
    prov = {"name": pyproject_entry("name", name_field), **prov}
    if not states_authors(poetry.get("authors") or [], authors):
        prov.pop("authors", None)

    metadata = ProjectMetadata(
        name=name,
        version=version,
        description=description,
        readme=readme,
        requires_python=requires_python,
        license_name=licence_files.license_name,
        stated_licences=licence_files.stated_licences,
        keywords=keywords,
        authors=authors,
        urls=urls,
        dependencies=dependencies,
        provenance=prov,
    )
    if version is None:
        _record_no_version(metadata, poetry, data, str(pyproject_path))
    origin = None if deps_ignored else _dependencies_origin(poetry)
    if origin is not None:
        metadata.record_dependencies_origin(origin)
    return metadata


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _poetry_name(
    poetry: dict[str, Any], data: dict[str, Any], pyproject_path: Path
) -> tuple[str, str]:
    """The project's name, stripped, and the field stating it.

    Raises:
        pitloom.messages.CodedValueError: Neither table has one
            (``project-name-missing``).
    """
    name = (poetry.get("name") or "").strip()
    if name:
        return name, "tool.poetry.name"
    # Poetry 2: [project] names it, [tool.poetry] adds the rest
    if name := _project_table_name(data):
        return name, "project.name"
    raise CodedValueError(
        PROJECT_NAME_MISSING, line=POETRY_NAME_LINE, file=pyproject_path
    )


def _poetry_version(
    poetry: dict[str, Any], data: dict[str, Any], project_dir: Path, name: str
) -> tuple[str | None, str | None]:
    """The version *poetry*, ``[tool.poetry]`` of *data*, states, none for a
    placeholder. For a stand-in that a plugin replaces, the one an unpacked
    sdist's ``PKG-INFO`` states for the project *name*, with its entry."""
    version = stated_version((poetry.get("version") or "").strip() or None)
    if version and poetry_version_is_stand_in(data, version):
        return pkg_info_version(project_dir, name)
    return version, None


def _record_no_version(
    metadata: ProjectMetadata, poetry: dict[str, Any], data: dict[str, Any], file: str
) -> None:
    """Record in *metadata* why *file* states no version, for its one line."""
    if poetry_plugin_enabled(data):
        setting = pyproject_version_setting(data, None)
        metadata.unresolved_version = (file, setting)
    elif (poetry.get("version") or "").strip():
        metadata.version_placeholder_files = (file,)


def _project_table_name(data: dict[str, Any]) -> str:
    """``[project].name``, stripped; ``""`` when not a string."""
    project = data.get("project")
    name = project.get("name") if isinstance(project, dict) else None
    return name.strip() if isinstance(name, str) else ""


def _dependencies_origin(poetry: dict[str, Any]) -> FieldOrigin | None:
    """Where ``[tool.poetry]`` states its dependencies (its ``extras``
    named too when declared), ``None`` when it does not."""
    if not field_declared(poetry, "dependencies"):
        return None
    fields = "tool.poetry.dependencies"
    if field_declared(poetry, "extras"):
        fields += ", tool.poetry.extras"
    return FieldOrigin(PYPROJECT, fields)


def _build_poetry_provenance(
    poetry: dict[str, Any],
    *,
    version: str | None,
    description: str | None,
    readme: str | None,
    license_prov: dict[str, str],
    python_declared: bool,
) -> dict[str, str]:
    """Build :func:`extract_poetry_metadata`'s provenance dict."""
    prov: dict[str, str] = {}
    if version:
        prov["version"] = pyproject_entry("version", "tool.poetry.version")
    if description:
        prov["description"] = pyproject_entry("description", "tool.poetry.description")
    if readme:
        prov["readme"] = pyproject_entry("readme", "tool.poetry.readme")
    prov.update(license_prov)
    # A container field's provenance is gated on the raw key's *presence*
    # in [tool.poetry], not on whether parsing it produced a non-empty
    # result -- an explicitly declared but empty `keywords = []` is a
    # genuine, authoritative "zero" that merge_project_metadata() must not
    # silently fill in from a lower-priority source, the same None-vs-[]
    # distinction pyproject.py's [project]-table path already applies.
    if field_declared(poetry, "authors"):
        prov["authors"] = poetry_authors_entry()
    declared = [key for key, _ in _POETRY_URL_KEYS if field_declared(poetry, key)]
    if declared:
        urls = _parse_poetry_urls(poetry)
        keys = {
            label: f"tool.poetry.{key}"
            for key, label in _POETRY_URL_KEYS
            if label in urls
        }
        prov["urls"] = pyproject_urls_entry(f"tool.poetry.{declared[0]}", keys)
    origin = _dependencies_origin(poetry)
    if origin is not None:
        # In place, so the provenance keeps its order; the origin is
        # recorded with it by `record_dependencies_origin` in the caller.
        prov["dependencies"] = stated_claim_entry("dependencies", origin_source(origin))
    # Presence-gated like the container fields above, not truthy-gated --
    # see AGENTS.md's "``None``/absent vs ``[]``/``{}``" rule.
    if python_declared:
        prov["requires_python"] = pyproject_entry(
            "requires_python", "tool.poetry.dependencies.python"
        )
    if field_declared(poetry, "keywords"):
        prov["keywords"] = pyproject_entry("keywords", "tool.poetry.keywords")
    return prov


def _parse_poetry_readme(readme_raw: str | list[str] | None) -> str | None:
    """Normalise ``[tool.poetry].readme``, which may be a bare string or a
    list of strings (multiple readme files -- only the first is used)."""
    if isinstance(readme_raw, list):
        return readme_raw[0].strip() if readme_raw else None
    return (readme_raw or "").strip() or None


def _parse_poetry_urls(poetry: dict[str, Any]) -> dict[str, str]:
    """Collect ``homepage``/``repository``/``documentation`` into a URL dict."""
    urls: dict[str, str] = {}
    for toml_key, label in _POETRY_URL_KEYS:
        val = poetry.get(toml_key)
        if isinstance(val, str) and val.strip():
            urls[label] = val.strip()
    return urls


def _resolve_poetry_license(poetry: dict[str, Any]) -> ProjectMetadata:
    """Resolve ``[tool.poetry]``'s declared licence, its ``license`` or, with
    none, its ``License ::`` classifiers; the project's own
    licence files are read once every metadata source is settled
    (:func:`pitloom.extract.project.read_project`).

    Returns a nameless :class:`ProjectMetadata` holding ``license_name``
    and its provenance, ready to merge into the caller's provenance dict
    directly.
    """
    stated = (poetry.get("license") or "").strip() or None
    listed = project_classifiers(poetry)
    license_name, from_classifier = license_or_classifier(stated, listed)
    resolved = ProjectMetadata(name="", license_name=license_name)
    if license_name:
        key = "classifiers" if from_classifier else "license"
        resolved.provenance["license"] = pyproject_licence_entry(f"tool.poetry.{key}")
    resolved.stated_licences = stated_licences(
        (stated, pyproject_source("tool.poetry.license")),
        (
            stated_licence_classifiers(listed),
            pyproject_source("tool.poetry.classifiers"),
        ),
    )
    return resolved


def parse_poetry_authors(authors: list[Any]) -> list[dict[str, str]]:
    """Parse Poetry ``"Name <email>"`` author strings into dicts, one per
    string, never split, each read as every surface reads one
    (:func:`~pitloom.extract.authors.author_entry`; the directory and
    sdist routes' one reading)."""
    result: list[dict[str, str]] = []
    for author in authors:
        if not isinstance(author, str):
            continue
        m = _AUTHOR_RE.match(author.strip())
        if not m:
            continue
        entry = author_entry(m.group("name"), (m.group("email") or "").strip())
        if entry:
            result.append(entry)
    return result
