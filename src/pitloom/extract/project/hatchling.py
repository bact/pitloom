# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for project metadata resolved by the Hatchling build backend.

Unlike :func:`~pitloom.extract.project.pyproject.read_pyproject`, which re-parses
``pyproject.toml`` from scratch, this module maps the metadata that
Hatchling has *already resolved* -- including dynamic ``version``,
``dependencies``, and metadata-hook-populated fields -- into Pitloom's
format-neutral :class:`~pitloom.core.project.ProjectMetadata`.  Only the
Hatchling build hook (:mod:`pitloom.plugins.hatch`) uses it; the CLI and the
library use :func:`~pitloom.extract.project.read_project`.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeAlias

from pitloom.core import claim as cm
from pitloom.core._project_toml import load_project_toml
from pitloom.core.claim_entry import claims_entry
from pitloom.core.field_origin import (
    FieldOrigin,
    backend_tool,
    dotted_key,
    origin_source,
    stated_claim,
    table_entry,
)
from pitloom.core.lfs_pointer import is_pointer_text
from pitloom.core.project import ProjectMetadata
from pitloom.core.requirements import normalize_dependency_specifier
from pitloom.core.stated_licence import (
    LicenceFilesTried,
    StatedLicence,
    stated_licences,
)
from pitloom.extract._core_metadata import (
    license_or_classifier,
    stated_licence_classifiers,
)
from pitloom.extract._extract_utils import field_declared
from pitloom.extract._license import (
    apply_in_package_license_files,
    licence_file_text,
    stated_license_entry,
    warn_unless_expression,
)
from pitloom.extract._license_detect import read_license_sources
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract.authors import author_entry, states_authors
from pitloom.extract.project._optional_dependencies import (
    OPTIONAL_DEPENDENCIES_FIELD,
    ExtrasClaim,
    add_optional_dependencies,
    extras_table,
)
from pitloom.extract.project._pyproject_license import (
    PEP_639_LICENSE_FIELD,
    confine_license_file,
    license_table_file,
)
from pitloom.extract.project._pyproject_parse import say_same_licence
from pitloom.extract.project.pyproject import PoetryFill, fill_from_poetry
from pitloom.messages.metadata import METADATA_USE

_SOURCE_NAME = "Hatchling build backend"

if TYPE_CHECKING:
    #: A PEP 639 expression, and the licence (:func:`_stated_values`).
    _Stated: TypeAlias = tuple[str | None, str | None]


def _poetry_fallback_metadata(
    metadata: ProjectMetadata, project_dir: Path
) -> PoetryFill:
    """*metadata* with gaps filled from *project_dir*'s ``[tool.poetry]``
    as :func:`~pitloom.extract.project.pyproject.read_pyproject` fills them
    (:func:`~pitloom.extract.project.pyproject.fill_from_poetry`),
    returned as is when ``pyproject.toml`` is missing. Hatchling has read the
    file by then, so its size is not checked.

    Passes ``include_locked_dependencies=False``: this path runs from the
    Hatchling build hook (build/embed stage), where ``poetry.lock`` --
    a source-stage-only artifact never consulted by the real build -- must
    not influence the emitted SBOM. See
    :mod:`pitloom.extract.lock.poetry`'s module docstring.
    """
    pyproject_path = project_dir / "pyproject.toml"
    if not pyproject_path.exists():
        return PoetryFill(metadata)
    data: dict[str, Any] = load_project_toml(
        pyproject_path, kind="pyproject.toml", use=METADATA_USE, whole=True
    )
    return fill_from_poetry(
        metadata, data, project_dir, include_locked_dependencies=False
    )


def _declared_authors(authors: list[dict[str, str]]) -> list[dict[str, str]]:
    """Hatchling's ``authors`` as ``[{name?, email?}, ...]`` in declared
    order, each entry read as every surface reads one
    (:func:`~pitloom.extract.authors.author_entry`), entries left with
    neither dropped."""
    result = []
    for entry in authors:
        author = author_entry(entry.get("name"), entry.get("email"))
        if author:
            result.append(author)
    return result


def _hatch_authors(core: Any, provenance: dict[str, str]) -> list[dict[str, str]]:
    """*core*'s authors (:func:`_declared_authors`), their entry set in
    *provenance* when declared and stating something: ``[]`` states that
    there are none, a list of placeholders only nothing
    (:func:`~pitloom.extract.authors.states_authors`)."""
    authors = _declared_authors(core.authors or [])
    if _hatchling_field_declared(core, "authors") and states_authors(
        core.authors or [], authors
    ):
        provenance["authors"] = _hatch_entry("authors")
    return authors


def _hatch_origin(key: str) -> FieldOrigin:
    """``project.<key>`` as Hatchling resolved it, in memory (a source of
    the kind ``build-backend``)."""
    return FieldOrigin(_SOURCE_NAME, f"project.{key}")


def _hatch_claim(field: str, location: str) -> cm.Claim:
    """The claim of *field* as Hatchling resolved it at *location*
    (``project.<key>``), in memory: ``read`` from a ``build-backend``
    source, Hatchling in ``Tool``."""
    claim = stated_claim(
        field, origin_source(FieldOrigin(_SOURCE_NAME, location), cm.KIND_BUILD_BACKEND)
    )
    return dataclasses.replace(claim, tool=backend_tool("hatchling"))


def _hatch_entry(field: str, key: str | None = None) -> str:
    """The entry of *field* as Hatchling resolved ``project.<key>`` (*key*
    is *field* unless given), in the claim form."""
    return claims_entry(_hatch_claim(field, f"project.{field if key is None else key}"))


def _hatch_urls_entry(urls: dict[str, str]) -> str:
    """The entry of the URL table Hatchling resolved, a claim per label at
    ``project.urls.<label>``."""
    return table_entry(
        _hatch_claim("urls", "project.urls"),
        (
            (label, _hatch_claim("urls", dotted_key("project", "urls", label)))
            for label in urls
        ),
    )


def _licence_origin(key: str) -> LicenceOrigin:
    """The origin of a licence Hatchling resolved from ``project.<key>``,
    in memory (a source of the kind ``build-backend``, Hatchling in
    ``Tool``, as :func:`_hatch_claim`)."""
    source = origin_source(_hatch_origin(key), cm.KIND_BUILD_BACKEND)
    return LicenceOrigin(source, tool=backend_tool("hatchling"))


def _hatchling_field_declared(core: Any, project_key: str) -> bool:
    """Return whether ``[project.<project_key>]`` was actually declared,
    via ``core.config`` (the raw, unprocessed ``[project]`` table) --
    never a container field's own *parsed* truthiness, which can't
    distinguish "declared but empty" (e.g. ``dependencies = []``, a
    genuine, authoritative zero) from "not declared at all" (fall back to
    a lower-priority source in :func:`pitloom.core.project.merge_project_metadata`).
    ``core.config`` access can raise ``OSError`` the same way the
    property accessors it backs can (see :func:`_resolve_hatchling_readme`),
    so the lookup goes through :func:`field_declared` rather than a bare
    ``in`` check.
    """
    try:
        config = core.config
    except OSError:
        return False
    return field_declared(config, project_key)


def _resolve_hatchling_readme(core: Any) -> str | None:
    """Extract readme string or path safely from Hatchling core metadata."""
    try:
        return core.readme_path or core.readme or None
    except OSError:
        return None


def _unread_table_file(core: Any, project_dir: Path) -> LicenceFilesTried | None:
    """The record of the file the ``license`` table names, not to be read
    (:func:`~pitloom.extract.project._pyproject_license.confine_license_file`)."""
    data = {"project": {"license": _license_table(core)}}
    return confine_license_file(data, project_dir)[1]


def _stated_values(core: Any, *, is_unread: bool) -> _Stated:
    """The PEP 639 expression Hatchling core states, and the licence: that
    expression, else the ``license`` table's text. A file that cannot be read, is
    a Git LFS pointer or is not to be read (*is_unread*) states none."""
    if is_unread:
        return None, None
    try:
        expression = core.license_expression or None
        licence = expression or core.license or None
        if licence is not None and is_pointer_text(licence):
            licence = None
    except OSError:
        return None, None
    if expression is None and (_license_table(core) or {}).get("file"):
        licence = licence_file_text(licence)
    return expression, licence


def _resolve_hatchling_license(
    core: Any, stated: _Stated, provenance: dict[str, str]
) -> str | None:
    """The licence Hatchling core states: ``project.license``, then a
    ``License ::`` classifier (the rule every surface uses). A PEP 639
    string that is no SPDX expression Pitloom reads (an id newer than its
    bundled list; Hatchling refuses an unknown one) is text, with a
    ``WARNING:``, as from ``pyproject.toml``. The project's own licence
    files follow in :func:`metadata_from_hatchling`."""
    expression, license_hint = stated
    license_hint, from_classifier = license_or_classifier(
        license_hint, core.classifiers or []
    )
    if from_classifier:
        provenance["license"] = stated_licence_entry(_licence_origin("classifiers"))
        return license_hint
    if expression is not None:
        warn_unless_expression(expression, PEP_639_LICENSE_FIELD)
    origin = _stated_origin(core, expression)
    license_name, license_prov = stated_license_entry(license_hint, origin)
    if license_prov:
        provenance["license"] = license_prov
    elif license_name:
        provenance["license"] = stated_licence_entry(origin)
    return license_name


def _say_stated_twice(core: Any, expression: str | None, project_dir: Path) -> None:
    """The ``WARNING:`` of a licence that ``[project]`` states in a PEP 639
    string and in its classifiers, as from ``pyproject.toml``
    (:func:`~pitloom.extract.project._pyproject_parse.say_same_licence`)."""
    stated = {"license": expression, "classifiers": core.classifiers}
    say_same_licence(stated, project_dir / "pyproject.toml", once=True)


def _hatchling_licences(core: Any, stated: _Stated) -> tuple[StatedLicence, ...]:
    """What ``project.license`` and the ``License ::`` classifiers each say
    of the licence, as Hatchling core holds them: both, not only the one
    :func:`_resolve_hatchling_license` picks."""
    expression, licence = stated
    return stated_licences(
        (licence, _stated_origin(core, expression).ref),
        (
            stated_licence_classifiers(core.classifiers or []),
            _licence_origin("classifiers").ref,
        ),
    )


def _license_table(core: Any) -> dict[str, Any] | None:
    """The ``license`` table ``[project]`` states, raw; ``None`` when it
    states a string or nothing, or ``core.config`` is unreadable (as for
    :func:`_hatchling_field_declared`) or no table."""
    try:
        config = getattr(core, "config", None)
    except OSError:
        return None
    if not isinstance(config, dict):
        return None
    raw = config.get("license")
    if not isinstance(raw, dict):
        return None
    return raw


def _hatchling_table_file(
    core: Any, project_dir: Path, *, is_unread: bool
) -> StatedLicence | None:
    """The file the ``license`` table names
    (:func:`~pitloom.extract.project._pyproject_license.license_table_file`);
    ``None`` for one not to be read (*is_unread*)."""
    file = (_license_table(core) or {}).get("file")
    if not file or is_unread:
        return None
    try:
        return license_table_file(core.license, file, project_dir)
    except OSError:
        return None


def _license_field(core: Any, expression: str | None) -> str:
    """The ``[project]`` key a stated licence comes from, as the CLI names
    it: ``license.text`` for a ``{text = ...}`` table, else ``license``."""
    raw = _license_table(core)
    if expression is None and raw is not None and raw.get("text"):
        return "license.text"
    return "license"


def _stated_origin(core: Any, expression: str | None) -> LicenceOrigin:
    """Where ``[project]`` states the licence Hatchling resolved, the key
    :func:`_license_field` names; a ``{file = ...}`` table is one source,
    the manifest's claim at ``project.license.file``."""
    key = _license_field(core, expression)
    if key != "license":
        return _licence_origin(key)
    raw = _license_table(core)
    if raw is None or not raw.get("file"):
        return _licence_origin(key)
    return _licence_origin("license.file")


def _add_licence(metadata: ProjectMetadata, core: Any, project_dir: Path) -> None:
    """Set what Hatchling core states of the licence in *metadata*, with the file
    its ``license`` table names, or the record of why that is not read."""
    unread = _unread_table_file(core, project_dir)
    stated = _stated_values(core, is_unread=unread is not None)
    metadata.license_name = _resolve_hatchling_license(
        core, stated, metadata.provenance
    )
    _say_stated_twice(core, stated[0], project_dir)
    metadata.stated_licences = _hatchling_licences(core, stated)
    metadata.licence_files_tried = unread
    metadata.license_table_file = _hatchling_table_file(
        core, project_dir, is_unread=unread is not None
    )


def metadata_from_hatchling(
    hatch_metadata: Any,
    project_dir: Path,
) -> ProjectMetadata:
    """Map Hatchling's resolved project metadata into a :class:`ProjectMetadata`."""
    core = hatch_metadata.core
    version = str(hatch_metadata.version) if hatch_metadata.version else None
    provenance: dict[str, str] = {
        "name": _hatch_entry("name"),
    }
    if version:
        provenance["version"] = _hatch_entry("version")

    description = core.description or None
    if description:
        provenance["description"] = _hatch_entry("description")

    readme = _resolve_hatchling_readme(core)
    if _hatchling_field_declared(core, "readme"):
        provenance["readme"] = _hatch_entry("readme")

    requires_python = core.requires_python or None
    # Presence-gated, not truthy-gated -- see AGENTS.md's "``None``/absent
    # vs ``[]``/``{}``" rule: an explicit `requires-python = ""` is PEP 621's
    # equivalent of Poetry's `python = "*"`.
    if _hatchling_field_declared(core, "requires-python"):
        provenance["requires_python"] = _hatch_entry(
            "requires_python", "requires-python"
        )

    # Provenance for a container field is gated on presence in the raw
    # [project] table (`_hatchling_field_declared`), not on the resolved
    # value's truthiness -- an explicitly declared but empty
    # `dependencies = []` is a genuine, authoritative "zero" that
    # merge_project_metadata() must not silently fill in from a
    # lower-priority source ([tool.poetry] gap-fill below).
    authors = _hatch_authors(core, provenance)

    urls = dict(core.urls or {})
    if _hatchling_field_declared(core, "urls"):
        provenance["urls"] = _hatch_urls_entry(urls)

    dependencies = [
        normalize_dependency_specifier(dep) for dep in (core.dependencies or [])
    ]
    dependencies_origin = (
        _hatch_origin("dependencies")
        if _hatchling_field_declared(core, "dependencies")
        else None
    )
    if dependencies_origin is not None:
        # In place, so the provenance keeps its order; the origin is
        # recorded with it by `record_dependencies_origin` below.
        provenance["dependencies"] = _hatch_entry("dependencies")

    if _hatchling_field_declared(core, "keywords"):
        provenance["keywords"] = _hatch_entry("keywords")

    metadata = ProjectMetadata(
        name=core.raw_name,
        version=version,
        description=description,
        readme=readme,
        requires_python=requires_python,
        keywords=list(core.keywords or []),
        authors=authors,
        urls=urls,
        dependencies=dependencies,
        provenance=provenance,
    )
    _add_licence(metadata, core, project_dir)
    if dependencies_origin is not None:
        metadata.record_dependencies_origin(
            dependencies_origin,
            cm.KIND_BUILD_BACKEND,
            claims=(_hatch_claim("dependencies", dependencies_origin.field),),
        )

    # Fill any remaining gaps from [tool.poetry], exactly mirroring what
    # read_pyproject() does for the CLI path (project fields always win).
    metadata, from_poetry, base_source = _poetry_fallback_metadata(
        metadata, project_dir
    )
    # Once every metadata source is settled: a licence file never fills a
    # placeholder that [tool.poetry] states a licence for.
    found = read_license_sources(project_dir)
    apply_in_package_license_files(
        metadata, found.members, project=project_dir, tried=found.tried
    )
    # Hatchling has already expanded a self-reference (`demo[dev]`).
    add_optional_dependencies(
        metadata,
        core.optional_dependencies,
        declared=_hatchling_field_declared(core, "optional-dependencies")
        and not from_poetry,
        own=extras_table(
            _SOURCE_NAME, OPTIONAL_DEPENDENCIES_FIELD, cm.KIND_BUILD_BACKEND
        ),
        read=ExtrasClaim(_hatch_claim("dependencies", OPTIONAL_DEPENDENCIES_FIELD)),
        base_source=None if from_poetry else base_source or "dependencies",
    )

    return metadata


__all__ = ["metadata_from_hatchling"]
