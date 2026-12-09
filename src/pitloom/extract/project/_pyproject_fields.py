# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``[project]`` fields of a ``pyproject.toml`` as
:class:`pyproject_metadata.StandardMetadata` reads them: readme, authors,
the provenance of each declared field, and the confinement of a file it
would read to the project directory.

See also: :mod:`pitloom.extract.project.pyproject` (the caller).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from pyproject_metadata import StandardMetadata

from pitloom.core import claim as cm
from pitloom.core.field_origin import (
    FieldOrigin,
    dotted_key,
    field_provenance,
    stated_claim,
    stated_claim_entry,
    table_entry,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import NoField
from pitloom.core.path_confine import OutsideRootError, open_inside
from pitloom.extract._extract_utils import field_declared
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract.authors import collapse_whitespace
from pitloom.messages.files import warn_file_unreadable

log = logging.getLogger(__name__)

#: The suffixes from which ``pyproject-metadata`` infers a readme's type.
_README_SUFFIXES = (".md", ".rst")

#: The manifest the ``[project]`` and ``[tool.poetry]`` readers read.
PYPROJECT = "pyproject.toml"

#: Where ``[project]`` states its dependencies.
PROJECT_DEPENDENCIES_ORIGIN = FieldOrigin(PYPROJECT, "project.dependencies")

#: The ``[project]`` key that states a licence.
PROJECT_LICENSE_KEY = "project.license"

#: The fields :func:`build_provenance` gives an entry when their key is
#: declared, in entry order; each is its ``[project]`` key.
_PROJECT_FIELDS = (
    "description",
    "urls",
    "dependencies",
    "authors",
    "license",
    "keywords",
    "readme",
)


def pyproject_source(key: str, container: str | None = None) -> cm.SourceRef:
    """``pyproject.toml``, a manifest, at the key *key* (``project.name``,
    ``tool.poetry.authors``), inside *container* (an sdist) when given."""
    return cm.SourceRef(
        label=PYPROJECT, kind=cm.KIND_MANIFEST, location=key, container=container
    )


def pyproject_entry(field: str, key: str, container: str | None = None) -> str:
    """The entry of *field* as the key *key* of ``pyproject.toml`` states
    it, in the claim form (:func:`pyproject_source`)."""
    return stated_claim_entry(field, pyproject_source(key, container))


def pyproject_licence_origin(
    key: str,
    container: str | None = None,
    *,
    label: str | None = None,
    field: str | NoField | None = None,
) -> LicenceOrigin:
    """The origin of a licence ``pyproject.toml`` states at *key*
    (:func:`pyproject_source`), inside *container* (an sdist) when given.
    *label* and *field* are today's ``Source`` and ``Field`` where they
    differ (:class:`~pitloom.extract._license_entries.LicenceOrigin`);
    today's entry of a manifest in an archive names the manifest alone,
    so *label* is then the manifest unless given."""
    if label is None and container is not None:
        label = PYPROJECT
    return LicenceOrigin(pyproject_source(key, container), label=label, field=field)


def pyproject_licence_entry(key: str, container: str | None = None) -> str:
    """Today's entry of a licence the key *key* of ``pyproject.toml``
    states (``project.license``, ``tool.poetry.license``), the claim of
    :func:`pyproject_licence_origin` read as stated."""
    return stated_licence_entry(pyproject_licence_origin(key, container))


def pyproject_urls_entry(
    table: str, keys: dict[str, str], container: str | None = None
) -> str:
    """The entry of the URL table *table* (``project.urls``) of
    ``pyproject.toml``: a claim per label of *keys*, each at its key
    (``project.urls.Homepage``, or Poetry's ``tool.poetry.homepage``),
    the table itself when it has none."""
    whole = stated_claim("urls", pyproject_source(table, container))
    return table_entry(
        whole,
        (
            (label, stated_claim("urls", pyproject_source(key, container)))
            for label, key in keys.items()
        ),
    )


def project_urls_keys(urls: dict[str, Any]) -> dict[str, str]:
    """Each label of ``[project.urls]`` as read (*urls*, a table) with its
    key, ``project.urls.<label>`` quoted as TOML quotes it."""
    return {label: dotted_key("project", "urls", label) for label in urls}


def build_provenance(
    project_data: dict[str, Any],
    version_source: str | None,
    license_prov_override: str | None = None,
    description_source: str | None = None,
) -> dict[str, str]:
    """Build the provenance dict from the raw project section data."""
    prov: dict[str, str] = {"name": pyproject_entry("name", "project.name")}
    if version_source:
        prov["version"] = version_source
    elif field_declared(project_data, "version"):
        prov["version"] = pyproject_entry("version", "project.version")

    for field_key in _PROJECT_FIELDS:
        if field_key == "description" and description_source:
            prov["description"] = description_source
        elif field_key == "urls":
            if field_declared(project_data, field_key):
                keys = project_urls_keys(project_data["urls"])
                prov["urls"] = pyproject_urls_entry("project.urls", keys)
        elif field_key == "dependencies":
            # The dependencies step converts this entry; the reader then
            # records its origin over it (`record_dependencies_origin`).
            if field_declared(project_data, field_key):
                prov[field_key] = field_provenance(
                    PROJECT_DEPENDENCIES_ORIGIN, field_key
                )
        elif field_key == "license":
            # license_prov_override, when truthy, always sets prov["license"]
            # here -- nothing downstream can unset it, so no post-loop
            # fallback is needed for that case.
            if license_prov_override:
                prov["license"] = license_prov_override
            elif field_declared(project_data, field_key):
                prov["license"] = pyproject_licence_entry(PROJECT_LICENSE_KEY)
        elif field_declared(project_data, field_key):
            prov[field_key] = pyproject_entry(field_key, f"project.{field_key}")

    return prov


def strip_missing_readme(
    project_data: dict[str, Any],
    pyproject_path: Path,
    data: dict[str, Any],
) -> tuple[dict[str, Any], str | None]:
    """Remove a readme entry whose file does not exist to avoid parse errors.

    Returns the (possibly modified) data dict and an optional readme override
    value that the caller can use to preserve the declared filename.
    """
    readme_field = project_data.get("readme")
    if not (readme_field and isinstance(readme_field, str)):
        return data, None
    if (pyproject_path.parent / readme_field).exists():
        return data, None
    stripped = {
        **data,
        "project": {k: v for k, v in data["project"].items() if k != "readme"},
    }
    return stripped, readme_field


def drop_outside_file(
    data: dict[str, Any],
    project_dir: Path,
    key: str,
    file: tuple[str, str],
    *,
    quiet: bool = False,
) -> dict[str, Any]:
    """*data* (a parsed ``pyproject.toml`` in *project_dir*) without
    ``project.<key>`` when the file *file* names, ``(name, field)``, is
    outside *project_dir* (``..``, absolute or a symlink out;
    :func:`~pitloom.core.path_confine.open_inside`), which
    ``pyproject-metadata`` would read, with one
    ``file-unreadable/outside-project`` ``WARNING:`` per file, field and
    process unless *quiet*. Any other failure to open it is left for
    ``pyproject-metadata`` to report."""
    name, field = file
    try:
        with open_inside(project_dir / name, project_dir):
            return data
    except OutsideRootError as exc:
        if not quiet:
            warn_file_unreadable(
                log,
                exc,
                file=name,
                field=field,
                once=f"outside:{field}:{project_dir / name}",
            )
    except (OSError, ValueError) as error:
        reraise_internal(error)
        return data
    kept = {k: v for k, v in data["project"].items() if k != key}
    return {**data, "project": kept}


def _readme_file(readme: object) -> tuple[str, str] | None:
    """``(name, field)`` of the file ``pyproject-metadata`` reads for
    ``project.readme``: a name with a suffix it infers a type from, or a
    table of exactly a ``file`` and a ``content-type``. ``None`` for text,
    or a shape it rejects (or ignores) without reading a file."""
    if isinstance(readme, str):
        return (readme, "project.readme") if readme.endswith(_README_SUFFIXES) else None
    if (
        isinstance(readme, dict)
        and set(readme) == {"file", "content-type"}
        and all(isinstance(v, str) and v for v in readme.values())
    ):
        return readme["file"], "project.readme.file"
    return None


def confine_readme_file(
    data: dict[str, Any], project_dir: Path, *, quiet: bool = False
) -> dict[str, Any]:
    """*data* (with a ``[project]`` table) without ``project.readme`` when
    the file it names is outside *project_dir* (:func:`drop_outside_file`)."""
    file = _readme_file(data["project"].get("readme"))
    if file is None:
        return data
    return drop_outside_file(data, project_dir, "readme", file, quiet=quiet)


def extract_readme(std: StandardMetadata, override: str | None) -> str | None:
    """Return the readme text or filename from StandardMetadata."""
    if override is not None:
        return override
    readme = std.readme
    if readme:
        if hasattr(readme, "file") and readme.file:
            return str(readme.file)
        if hasattr(readme, "text") and readme.text:
            return readme.text
    return None


def extract_authors(
    std: StandardMetadata, project_data: dict[str, Any]
) -> list[dict[str, str]]:
    """Return authors as a list of ``{name, email?}`` dicts.

    ``pyproject_metadata`` fills ``"Unknown"`` for an entry declaring only an
    ``email``; the raw ``[project].authors`` entry (same order) says whether a
    name was declared, and an undeclared one stays absent. A name has its
    white space collapsed, as every surface reads it
    (:func:`~pitloom.extract.authors.collapse_whitespace`).
    """
    result = []
    # std.authors is validated one-to-one with the raw entries.
    raws = project_data.get("authors", [])
    for (name, email), raw in zip(std.authors, raws, strict=True):
        name = collapse_whitespace(name or "") if raw.get("name") else ""
        entry: dict[str, str] = {"name": name} if name else {}
        if email:
            entry["email"] = email
        if entry:
            result.append(entry)
    return result
