# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An sdist archive's metadata from its root ``pyproject.toml``, when it
has no usable ``PKG-INFO``: the static ``[project]`` fields only, since
a field ``dynamic`` lists is the build's to compute.

See also: :mod:`pitloom.extract.project.sdist` (the caller).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Any

from pitloom.core.core_metadata_text import IDENTITY, REPLACEMENT
from pitloom.core.document import UNKNOWN_NAME, stated_name
from pitloom.core.placeholder_words import noted_version
from pitloom.core.project import ProjectMetadata
from pitloom.core.requirements import normalize_dependency_specifier
from pitloom.extract._extract_utils import field_declared
from pitloom.extract.project._optional_dependencies import (
    add_optional_dependencies,
    extras_table,
    static_extras,
)
from pitloom.extract.project._pyproject_fields import (
    PROJECT_DEPENDENCIES_ORIGIN,
    PROJECT_LICENSE_KEY,
    pyproject_entry,
    pyproject_licence_entry,
)
from pitloom.extract.project._pyproject_license import (
    licences_from_project_table,
    license_from_project_table,
)
from pitloom.extract.project._sdist_scan import PYPROJECT
from pitloom.messages import emit
from pitloom.messages.dynamic_fields import (
    DYNAMIC_FIELD_NEEDS_BUILD,
    SDIST_DYNAMIC_LINE,
)
from pitloom.messages.metadata import (
    METADATA_INVALID,
    TYPE_LINE,
)
from pitloom.messages.text import warn_identity_replaced

log = logging.getLogger(__name__)


def pyproject_name_entry(container: str) -> str:
    """The entry of the name ``[project].name`` of the archive
    *container*'s ``pyproject.toml`` states."""
    return pyproject_entry("name", "project.name", container)


def without_replaced(
    project: dict[str, Any], fields: Iterable[str], where: str
) -> dict[str, Any]:
    """The ``[project]`` table *project* of the archive's ``pyproject.toml``
    (*where*) without those of *fields* (``name``, ``version``) that hold
    U+FFFD, as of an archive's Core Metadata: an earlier tool put it for a
    byte it could not read. One ``WARNING:`` names them."""
    held = [field for field in fields if REPLACEMENT in str(project.get(field))]
    if not held:
        return project
    warn_identity_replaced(log, held, file=where)
    return {key: value for key, value in project.items() if key not in held}


def _warn_ignored(where: str, key: str, value: object, expected: str) -> None:
    """One ``WARNING:``: *key* of the archive's ``pyproject.toml`` (*where*,
    ``<archive>:pyproject.toml``) holds *value*, not what *expected* (an id
    of :data:`~pitloom.messages.config.EXPECTED`) names, and is ignored. The
    key may hold an untrusted extra name: the field escapes it."""
    emit(
        log,
        METADATA_INVALID,
        logging.WARNING,
        line=TYPE_LINE,
        file=where,
        field=key,
        got=value,
        expected=expected,
    )


def _base_dependencies(proj: dict[str, Any], where: str) -> list[str] | None:
    """``[project].dependencies`` as normalised requirement strings.

    A value that is not a list of strings is ignored with one ``WARNING:``.
    ``None`` when not declared or ignored."""
    deps = proj.get("dependencies")
    if deps is None:
        return None
    if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
        _warn_ignored(where, "project.dependencies", deps, "array-of-strings")
        return None
    return [normalize_dependency_specifier(d) for d in deps]


def _optional_dependencies_table(
    proj: dict[str, Any], where: str
) -> tuple[dict[str, list[str]] | None, bool]:
    """``[project.optional-dependencies]`` as extra -> requirement strings,
    and whether they are all the extras: none ignored, none ``dynamic``.

    A table that is not a table, an extra that is not a list, or an item
    that is not a string is ignored with one ``WARNING:``; the other
    entries stay. ``None`` when not declared or not a table."""
    table = proj.get("optional-dependencies")
    if table is None:
        return None, static_extras(proj.get("dynamic"))
    if not isinstance(table, dict):
        _warn_ignored(where, "project.optional-dependencies", table, "table")
        return None, False
    usable: dict[str, list[str]] = {}
    for extra, items in table.items():
        if isinstance(items, list) and all(isinstance(i, str) for i in items):
            usable[extra] = items
            continue
        key = f"project.optional-dependencies.{extra}"
        _warn_ignored(where, key, items, "array-of-strings")
    return usable, len(usable) == len(table) and static_extras(proj.get("dynamic"))


def metadata_from_pyproject(
    data: Any, licence: dict[str, bytes], sdist_name: str, container: str
) -> ProjectMetadata:
    """Fallback ProjectMetadata from a parsed ``pyproject.toml``; its
    licence as a directory reads it, a ``license.file`` from *licence*.
    A warning names the member as *sdist_name*:``pyproject.toml``; a claim
    names the archive *container* (its name in the SBOM)."""
    where = f"{sdist_name}:{PYPROJECT}"
    proj = data.get("project", {}) if isinstance(data, dict) else {}
    if not isinstance(proj, dict):
        proj = {}
    proj = without_replaced(proj, IDENTITY, where)
    license_name, license_prov = license_from_project_table(
        proj, licence.get, container
    )
    dependencies = _base_dependencies(proj, where)
    name = stated_name(proj.get("name"))
    metadata = ProjectMetadata(
        name=name or UNKNOWN_NAME,
        description=proj.get("description"),
        license_name=license_name,
        stated_licences=licences_from_project_table(proj, licence.get, container),
        dependencies=dependencies or [],
    )
    metadata.version = noted_version(metadata, proj.get("version"), PYPROJECT)
    if name:
        metadata.provenance["name"] = pyproject_name_entry(container)
    if dependencies is not None:
        metadata.record_dependencies_origin(PROJECT_DEPENDENCIES_ORIGIN)
    optional, complete = _optional_dependencies_table(proj, where)
    add_optional_dependencies(
        metadata,
        optional,
        declared=optional is not None,  # a non-table is ignored: not credited
        own=extras_table("pyproject.toml"),
        complete=complete,
    )
    if license_prov:
        metadata.provenance["license"] = license_prov
    elif field_declared(proj, "license"):
        metadata.provenance["license"] = pyproject_licence_entry(
            PROJECT_LICENSE_KEY, container
        )
    _warn_dynamic_unresolved(proj, where)
    return metadata


#: The ``[project]`` fields :func:`metadata_from_pyproject` reads.
_FALLBACK_FIELDS = (
    "version",
    "description",
    "dependencies",
    "optional-dependencies",
    "license",
    "authors",
)


def _warn_dynamic_unresolved(proj: dict[str, Any], where: str) -> None:
    """One ``WARNING:`` naming each field :func:`metadata_from_pyproject`
    reads that ``dynamic`` lists: the build computes it, and without
    ``PKG-INFO`` (which a real sdist carries, built) the archive holds
    no value for it."""
    dynamic = proj.get("dynamic")
    if not isinstance(dynamic, list):
        return
    unresolved = [field for field in _FALLBACK_FIELDS if field in dynamic]
    if unresolved:
        emit(
            log,
            DYNAMIC_FIELD_NEEDS_BUILD,
            logging.WARNING,
            line=SDIST_DYNAMIC_LINE,
            file=where,
            metadata_fields=unresolved,
        )
