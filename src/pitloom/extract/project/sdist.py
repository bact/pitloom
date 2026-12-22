# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for an sdist archive: project metadata (``PKG-INFO``, falling
back to ``pyproject.toml``), the licence its own licence files state, and
the project's own Pitloom config (the root ``pyproject.toml``'s
``[tool.pitloom]``, else ``setup.cfg``'s ``[tool:pitloom]``), read as for
the unpacked project directory.

See also: :mod:`pitloom.extract.project.reader` (the directory counterpart),
:func:`pitloom.core.config.select_project_config` (the rule both share),
:mod:`pitloom.extract.project._sdist_scan` (the archive pass) and
:mod:`pitloom.extract.project._sdist_pyproject` (the fallback).
"""

from __future__ import annotations

import dataclasses
import email
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple, TypeVar

from pitloom.core._project_toml import decode_member_text, load_project_toml_bytes
from pitloom.core.config import (
    PitloomConfig,
    parse_pitloom_config,
    pyproject_config_applies,
    select_project_config,
)
from pitloom.core.document import UNKNOWN_NAME, stated_name
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.placeholder_words import noted_version
from pitloom.core.project import ProjectFile, ProjectMetadata
from pitloom.core.quote_source import quote_source
from pitloom.core.url_table import filled_urls
from pitloom.extract._core_metadata import (
    CoreMetadataSource,
    archive_metadata_source,
    core_metadata_authors_entry,
    core_metadata_entry,
    core_metadata_urls_entry,
    parse_project_urls,
    read_core_metadata_authors,
)
from pitloom.extract._core_metadata_license import (
    core_metadata_licence_origin,
    core_metadata_license_with_source,
)
from pitloom.extract._license import apply_in_package_license_files
from pitloom.extract._sdist_container import sdist_container
from pitloom.extract.authors import author_entry, states_authors
from pitloom.extract.project._pyproject_fields import (
    project_urls_keys,
    pyproject_entry,
    pyproject_urls_entry,
)
from pitloom.extract.project._sdist_pyproject import (
    metadata_from_pyproject,
    pyproject_name_entry,
)
from pitloom.extract.project._sdist_scan import (
    PKG_INFO,
    PYPROJECT,
    SETUP_CFG,
    scan_archive,
)
from pitloom.extract.project.poetry import (
    parse_poetry_authors,
    poetry_authors_entry,
)
from pitloom.extract.project.setuptools_cfg import setup_cfg_pitloom_config
from pitloom.logging_config import field_loss_suffix
from pitloom.messages import CodedValueError, code_of
from pitloom.messages.files import (
    OVER_CAP,
    SOURCE_LINE,
    Cap,
    warn_over_cap,
)
from pitloom.messages.metadata import METADATA_USE, relay_coded_warning
from pitloom.messages.targets import input_not_found, is_input_file

log = logging.getLogger(__name__)


#: The label of an sdist's Core Metadata in the entries not converted yet
#: (a licence's, the dependencies').
_LEGACY_PKG_INFO = "sdist PKG-INFO"


def _parse_pkg_info(
    pkg_info_text: str, source: CoreMetadataSource, *, quiet_authors: bool = False
) -> ProjectMetadata:
    """Parse Metadata-Version 2.x PKG-INFO content into ProjectMetadata,
    each field's entry a claim of *source*.

    *quiet_authors* silences every author ``WARNING:`` (a split, a cap, an
    address) when the archive's ``pyproject.toml`` declares the authors,
    which then replace these: a discarded read."""
    msg = email.message_from_string(pkg_info_text)
    name = stated_name(msg.get("Name"))
    summary = msg.get("Summary")
    license_name, license_source = core_metadata_license_with_source(
        msg, core_metadata_licence_origin(source)
    )
    license_name = license_name or None
    requires_python = msg.get("Requires-Python")

    metadata = ProjectMetadata(
        name=name or UNKNOWN_NAME,
        description=summary,
        license_name=license_name,
        requires_python=requires_python,
    )
    version = noted_version(metadata, msg.get("Version"), PKG_INFO)
    metadata.version = version
    if name:
        metadata.provenance["name"] = core_metadata_entry("name", source)
    # Unlike Poetry's `python = "*"` or setup.cfg's `python_requires =`,
    # PKG-INFO has no convention where an empty header value means
    # "explicitly no constraint", so truthy-gating these is correct.
    if version:
        metadata.provenance["version"] = core_metadata_entry("version", source)
    if summary:
        metadata.provenance["description"] = core_metadata_entry("description", source)
    if license_name:
        metadata.provenance["license"] = license_source
    if requires_python:
        metadata.provenance["requires_python"] = core_metadata_entry(
            "requires_python", source
        )

    urls = parse_project_urls(msg, include_homepage=False)
    if urls:
        metadata.urls = urls
        metadata.provenance["urls"] = core_metadata_urls_entry(
            msg, source, include_homepage=False
        )

    authors, split = read_core_metadata_authors(msg, quiet=quiet_authors)
    if authors:
        metadata.authors = authors
        metadata.provenance["authors"] = core_metadata_authors_entry(
            msg, source, split=split
        )

    requires_dist = msg.get_all("Requires-Dist") or []
    if requires_dist:
        metadata.dependencies = [r.strip() for r in requires_dist]
        metadata.provenance["dependencies"] = core_metadata_entry(
            "dependencies", source
        )

    return metadata


_METADATA_FIELDS = ("name", "version", "description", "dependencies")
#: What :func:`_parse_pkg_info` reads beyond :data:`_METADATA_FIELDS`.
_PKG_INFO_ONLY_FIELDS = ("license", "requires_python", "urls", "authors")


class SdistContents(NamedTuple):
    """What :func:`read_sdist` found in an archive."""

    metadata: ProjectMetadata
    files: list[ProjectFile]
    #: The project's own config; the defaults when it has none (or when
    #: :func:`read_sdist` was told not to read it).
    config: PitloomConfig
    #: The member the config came from (``"pyproject.toml"``/
    #: ``"setup.cfg"``), or ``None``.
    config_member: str | None


def _member_bytes(root: dict[str, bytes | Cap], member: str, sdist_name: str) -> bytes:
    """A present root member's bytes; over the cap is a read failure."""
    raw = root[member]
    if isinstance(raw, Cap):
        raise CodedValueError(
            OVER_CAP,
            line=SOURCE_LINE,
            file=f"{sdist_name}:{member}",
            use=METADATA_USE,
            **raw.reason_values(),
        )
    return raw


def _load_pyproject(raw: bytes, sdist_name: str) -> Any:
    """The root ``pyproject.toml`` of the archive *sdist_name* parsed,
    ``ValueError`` (``config-malformed`` or ``file-unreadable/not-utf8``)
    naming the member when it cannot be."""
    return load_project_toml_bytes(
        raw, file=f"{sdist_name}:{PYPROJECT}", use=METADATA_USE
    )


def _metadata_pyproject(raw: bytes | Cap, sdist_name: str) -> Any:
    """The root ``pyproject.toml`` parsed for metadata only (no PKG-INFO,
    config not read), or ``None`` with one ``WARNING:`` when it cannot be."""
    skipped = field_loss_suffix("skipped", *_METADATA_FIELDS)
    if isinstance(raw, Cap):
        warn_over_cap(log, raw, f"{sdist_name}:{PYPROJECT}", f"not read{skipped}")
        return None
    try:
        return _load_pyproject(raw, sdist_name)
    except ValueError as exc:  # config-malformed or file-unreadable/not-utf8
        reraise_internal(exc)
        # The fields left unset are the entry's `did`.
        relay_coded_warning(log, exc, quiet=False)
        return None


def _warn_pkg_info_over_cap(sdist_name: str, cap: Cap, *, fallback: bool) -> None:
    """One ``WARNING:`` for a ``PKG-INFO`` header block over *cap*
    (:data:`~pitloom.core.wheel_dist_info.MAX_METADATA_BYTES` or
    :data:`~pitloom.core.wheel_dist_info.MAX_METADATA_HEADERS`): its fields
    come from the root ``pyproject.toml`` when *fallback*, else stay
    unset."""
    if fallback:
        loss = field_loss_suffix("degraded", *_METADATA_FIELDS)
        loss += field_loss_suffix("skipped", *_PKG_INFO_ONLY_FIELDS)
    else:
        loss = field_loss_suffix("skipped", *_METADATA_FIELDS, *_PKG_INFO_ONLY_FIELDS)
    warn_over_cap(log, cap, f"{sdist_name}:{PKG_INFO}", f"not read{loss}")


class _DeclaredAuthors(NamedTuple):
    """The authors a ``pyproject.toml`` declares, and their provenance."""

    authors: list[dict[str, str]]
    source: str


def _poetry_authors(pyproject: Any, container: str) -> _DeclaredAuthors | None:
    """``[tool.poetry].authors`` (``"Name <email>"`` strings, never split)
    as the directory reads them, or ``None`` when not a list of strings;
    the archive *container* holds the file."""
    tool = pyproject.get("tool") if isinstance(pyproject, dict) else None
    poetry = tool.get("poetry") if isinstance(tool, dict) else None
    declared = poetry.get("authors") if isinstance(poetry, dict) else None
    if not isinstance(declared, list) or not all(
        isinstance(entry, str) for entry in declared
    ):
        return None
    authors = parse_poetry_authors(declared)
    if not states_authors(declared, authors):
        return None
    return _DeclaredAuthors(authors, poetry_authors_entry(container))


def _declared_authors(pyproject: Any, container: str) -> _DeclaredAuthors | None:
    """``[project].authors`` of a parsed ``pyproject.toml`` as
    ``{name?, email?}`` dicts in declared order (each read as every
    surface reads one, :func:`~pitloom.extract.authors.author_entry`), else,
    as the directory fills that gap, ``[tool.poetry].authors``
    (:func:`_poetry_authors`);
    ``None`` when neither is declared as a list of tables with string
    values or of strings (``PKG-INFO`` then stays the source). The archive
    *container* holds the file."""
    proj = pyproject.get("project") if isinstance(pyproject, dict) else None
    declared = proj.get("authors") if isinstance(proj, dict) else None
    if declared is None:
        return _poetry_authors(pyproject, container)
    if not isinstance(declared, list):
        return None
    authors: list[dict[str, str]] = []
    for entry in declared:
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(key, ""), str) for key in ("name", "email")
        ):
            return None
        author = author_entry(entry.get("name"), entry.get("email"))
        if author:
            authors.append(author)
    if not states_authors(declared, authors):
        return _poetry_authors(pyproject, container)
    return _DeclaredAuthors(
        authors, pyproject_entry("authors", "project.authors", container)
    )


def _apply_declared_authors(
    metadata: ProjectMetadata, declared: _DeclaredAuthors | None
) -> None:
    """Take *metadata*'s authors from the archive's ``pyproject.toml``
    (*declared*, :func:`_declared_authors`) when it declares them:
    ``PKG-INFO`` lists authors with an address before the others, the
    declared order is only in ``pyproject.toml`` (see
    :func:`~pitloom.extract.authors.author_pairs`)."""
    if declared is None:
        return
    metadata.authors = declared.authors
    metadata.provenance["authors"] = declared.source


def _apply_manifest(metadata: ProjectMetadata, pyproject: Any, container: str) -> None:
    """Fill what *metadata*, read from ``PKG-INFO``, lacks from the
    ``[project]`` table of the archive's parsed *pyproject* (in the archive
    *container*): the name, the version, the description and the URL
    table, each when the table states it (ruled 2026-12-08, Q6:
    ``PKG-INFO`` first, the manifest filling in), and a URL label
    ``PKG-INFO`` states only as a placeholder
    (:func:`~pitloom.core.url_table.filled_urls`)."""
    project = pyproject.get("project") if isinstance(pyproject, dict) else None
    if not isinstance(project, dict):
        return
    name = stated_name(project.get("name"))
    if name and "name" not in metadata.provenance:
        metadata.name = name
        metadata.provenance["name"] = pyproject_name_entry(container)
    for field in ("version", "description"):
        value = project.get(field)
        if field == "version" and "version" not in metadata.provenance:
            value = noted_version(metadata, value, PYPROJECT)
        if isinstance(value, str) and value and field not in metadata.provenance:
            setattr(metadata, field, value)
            entry = pyproject_entry(field, f"project.{field}", container)
            metadata.provenance[field] = entry
    urls = project.get("urls")
    stated = isinstance(urls, dict) and all(
        isinstance(url, str) for url in urls.values()
    )
    if not (stated and urls):
        return
    keys = project_urls_keys(urls)
    entry = pyproject_urls_entry("project.urls", keys, container)
    if "urls" not in metadata.provenance:
        metadata.urls = dict(urls)
        metadata.provenance["urls"] = entry
        return
    # PKG-INFO's labels stated empty or as UNKNOWN take the manifest's.
    filled = filled_urls(metadata.urls, metadata.provenance["urls"], urls, entry)
    if filled is not None:
        metadata.urls, metadata.provenance["urls"] = filled


def _optional_pyproject(raw: bytes | Cap, sdist_name: str) -> Any:
    """The root ``pyproject.toml`` parsed only for the declared authors, or
    ``None`` with one ``WARNING:`` when it cannot be (``config-malformed``
    or ``file-unreadable/not-utf8``, relayed): the authors then come from
    ``PKG-INFO``, without their declared order, name-only authors joined
    into one ``Author`` field read as one."""
    where = f"{sdist_name}:{PYPROJECT}"
    if isinstance(raw, Cap):
        outcome = f"project metadata not read, authors from the {PKG_INFO}"
        warn_over_cap(log, raw, where, outcome)
        return None
    try:
        return _load_pyproject(raw, sdist_name)
    except ValueError as exc:  # config-malformed or file-unreadable/not-utf8
        reraise_internal(exc)
        relay_coded_warning(log, exc, quiet=False)
        return None


_T = TypeVar("_T")


def _member_config(sdist_name: str, member: str, parse: Callable[[], _T]) -> _T:
    """*parse*; a coded failure names the archive member already, an uncoded
    one is a programming error (:func:`pitloom.core.config_cascade
    .load_config_file` is the directory route)."""
    try:
        return parse()
    except InternalError:
        raise  # already named: not re-wrapped (an InternalError is a ValueError)
    except ValueError as exc:
        if code_of(exc) is None:
            raise InternalError(
                f"config file {quote_source(sdist_name + ':' + member)}: "
                f"the reader raised an uncoded {type(exc).__name__}"
            ) from None
        raise  # names the file already


def _config(
    root: dict[str, bytes | Cap], pyproject: Any, sdist_name: str
) -> tuple[PitloomConfig, str | None]:
    """The archive's own config and the member it came from, chosen by the
    rule a directory uses (:func:`~pitloom.core.config.select_project_config`).
    *pyproject* is the parsed root ``pyproject.toml``, ``None`` when absent."""
    pyproject_config = (
        None
        if pyproject is None
        else _member_config(
            sdist_name,
            PYPROJECT,
            lambda: parse_pitloom_config(pyproject, source=f"{sdist_name}:{PYPROJECT}"),
        )
    )

    def read_setup_cfg() -> PitloomConfig:
        raw = _member_bytes(root, SETUP_CFG, sdist_name)
        where = f"{sdist_name}:{SETUP_CFG}"
        return _member_config(
            sdist_name,
            SETUP_CFG,
            lambda: setup_cfg_pitloom_config(
                decode_member_text(raw, file=where, use=METADATA_USE), where
            ),
        )

    config, member = select_project_config(
        pyproject_config,
        pyproject_config_applies(pyproject),
        read_setup_cfg if SETUP_CFG in root else None,
    )
    # Neither can apply to an archive: an id-registry names a file inside it,
    # and fragments merge only into a directory's SBOM. Dropped here, so
    # every surface given this config ignores them (documented, not warned).
    return dataclasses.replace(config, id_registry=None, fragments=[]), member


def read_sdist(sdist_path: Path, *, read_config: bool = True) -> SdistContents:
    """Read metadata, files and the project's own config from an sdist
    archive (.tar.gz, .tgz, .zip).

    The config is read as for the unpacked directory: the root
    ``pyproject.toml``'s ``[tool.pitloom]``, else ``setup.cfg``'s
    ``[tool:pitloom]`` (:func:`~pitloom.core.config.select_project_config`),
    minus ``id-registry`` and fragments, which cannot apply to an archive.
    Without *read_config* it is not parsed and the defaults are returned --
    an explicit config replaces it, so a fault in it cannot fail the read.

    Raises:
        FileNotFoundError: Nothing is at *sdist_path*, or not a regular
            file (``input-not-found``, carrying the code).
        pitloom.messages.CodedValueError: *sdist_path* cannot be looked at
            (``file-unreadable``: a directory on its way refuses search).
        ValueError: with *read_config*, the archive's own config cannot be
            read (invalid TOML, not UTF-8, over the size cap) or is invalid,
            as for a directory; the message names the member
            (``<archive>:pyproject.toml``).
    """
    if not is_input_file(sdist_path):
        raise input_not_found("sdist archive", sdist_path)

    # The archive as given, as load_config_file() names a --config file.
    name = str(sdist_path)
    members = scan_archive(sdist_path)
    raw_pkg_info = members.root.get(PKG_INFO)
    pyproject: Any = None
    if PYPROJECT in members.root and read_config:
        raw = _member_bytes(members.root, PYPROJECT, name)
        pyproject = _member_config(name, PYPROJECT, lambda: _load_pyproject(raw, name))
    elif PYPROJECT in members.root and not isinstance(raw_pkg_info, bytes):
        pyproject = _metadata_pyproject(members.root[PYPROJECT], name)
    elif PYPROJECT in members.root:
        pyproject = _optional_pyproject(members.root[PYPROJECT], name)

    container = sdist_container(raw_pkg_info, pyproject, sdist_path.name)
    declared_authors = _declared_authors(pyproject, container)
    if isinstance(raw_pkg_info, bytes):
        metadata = _parse_pkg_info(
            raw_pkg_info.decode("utf-8", errors="replace"),
            archive_metadata_source(PKG_INFO, container, _LEGACY_PKG_INFO),
            quiet_authors=declared_authors is not None,
        )
        _apply_manifest(metadata, pyproject, container)
    elif pyproject is not None:
        metadata = metadata_from_pyproject(pyproject, members.licence, name, container)
    else:
        metadata = ProjectMetadata(name=UNKNOWN_NAME)
    _apply_declared_authors(metadata, declared_authors)
    metadata.version_placeholder_files = tuple(
        f"{name}:{member}" for member in metadata.version_placeholder_files
    )
    if isinstance(raw_pkg_info, Cap):
        _warn_pkg_info_over_cap(name, raw_pkg_info, fallback=pyproject is not None)
    apply_in_package_license_files(
        metadata, members.licence, container, project=sdist_path
    )

    config, member = (
        _config(members.root, pyproject, name)
        if read_config
        else (PitloomConfig(), None)
    )
    # Archive order is the writer's; SPDX ids are minted in file order.
    members.files.sort(key=lambda f: f.distribution_path)
    return SdistContents(metadata, members.files, config, member)


def sdist_config_source(sdist_path: Path) -> tuple[str | None, dict[str, Any]]:
    """For ``--verbose``: the member an sdist's own config comes from (see
    :attr:`SdistContents.config_member`), and its raw ``[tool.pitloom]``
    table when that member is ``pyproject.toml`` (``{}`` otherwise, as for a
    directory's ``setup.cfg``). Reads only the root members.

    Raises:
        ValueError: as :func:`read_sdist` does for an invalid config.
    """
    root = scan_archive(sdist_path, root_only=True).root
    pyproject: Any = None
    if PYPROJECT in root:
        raw = _member_bytes(root, PYPROJECT, str(sdist_path))
        pyproject = _member_config(
            str(sdist_path), PYPROJECT, lambda: _load_pyproject(raw, str(sdist_path))
        )
    _, member = _config(root, pyproject, str(sdist_path))
    tool = pyproject.get("tool") if isinstance(pyproject, dict) else None
    table = tool.get("pitloom") if isinstance(tool, dict) else None
    if member != PYPROJECT or not isinstance(table, dict):
        return member, {}
    return member, table
