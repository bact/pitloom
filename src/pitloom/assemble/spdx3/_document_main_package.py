# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SPDX 3 creation objects and the main package of a project SBOM.

Shared by :func:`pitloom.assemble.spdx3.document.build` and
:func:`pitloom.assemble.spdx3._document_deployed.build_deployed`, so both
describe the main package by one rule.
"""

from __future__ import annotations

import logging
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.creation_info import (
    build_creation_info,
    parse_iso_datetime,
    to_spdx3_datetime,
)
from pitloom.assemble.spdx3.provenance_acquisition import yanked_text
from pitloom.assemble.spdx3.provenance_git import add_git_state
from pitloom.core.document import DocumentModel
from pitloom.core.field_origin import DOWNLOAD_URL_LABELS, HOME_PAGE_LABEL
from pitloom.core.hash_comments import PAYLOAD_ROOT_COMMENT
from pitloom.core.models import build_pypi_purl, generate_spdx_id
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.core.value_strength import is_real
from pitloom.export.spdx3_json import Spdx3JsonExporter, agent_key, sha256_hash
from pitloom.extract.copyright_notices import COPYRIGHT_NOASSERTION
from pitloom.logging_config import once_path
from pitloom.messages import Line, Twins, emit
from pitloom.messages.config import Parameter
from pitloom.messages.dynamic_fields import DYNAMIC_FIELD_NEEDS_BUILD, VERSION_LINE
from pitloom.messages.metadata import PROJECT_VERSION_MISSING

log = logging.getLogger(__name__)

#: Creator Agent types a dependency originator or an author can be.
_KEYED_CREATORS = (spdx3.Person, spdx3.Organization)


def _stated_url(urls: dict[str, str], label: str) -> str | None:
    """The URL *urls* states under *label*: ``None`` when absent, blank or
    the placeholder ``UNKNOWN`` (the ``url`` row of
    :mod:`pitloom.core.value_strength`), which states no URL."""
    url = urls.get(label)
    return url if is_real("url", url) else None


def _download_label(urls: dict[str, str]) -> str | None:
    """The label of *urls* whose URL is the download location, if any: the
    first that states one (:func:`_stated_url`)."""
    return next(
        (label for label in DOWNLOAD_URL_LABELS if _stated_url(urls, label)),
        None,
    )


def used_url_labels(urls: dict[str, str], download_url: str | None) -> frozenset[str]:
    """The labels of *urls* the main package writes: its download location
    (only when the package's, *download_url*, is that label's URL: a
    downloaded archive's is the file fetched) and its home page; a label
    stating no URL (:func:`_stated_url`) is none of them."""
    labels = set()
    download = _download_label(urls)
    if download is not None and urls[download] == download_url:
        labels.add(download)
    if _stated_url(urls, HOME_PAGE_LABEL):
        labels.add(HOME_PAGE_LABEL)
    return frozenset(labels)


def add_creation_bundle(
    exporter: Spdx3JsonExporter, doc: DocumentModel, doc_uuid: str
) -> tuple[spdx3.CreationInfo, list[spdx3.Agent]]:
    """Build the creation info, its creator Agents and its tools, add them
    to *exporter*, and return the creation info and the Agents.

    A named Person or Organization creator (one Agent per creator, in order)
    is registered under its :func:`~pitloom.export.spdx3_json.agent_key`
    before any other Agent is minted, so a dependency originator or a
    main-package author of the same type, name and address is that Agent, not
    a second one. (Every Organization an originator route mints today is a
    contributor group, keyed with its package as scope, so only a Person
    merges until another route mints an unscoped Organization.) A generic
    Agent or SoftwareAgent creator is registered under no key: an AI-model
    originator is keyed on its name alone and stays apart. With no named
    creator the one Agent is the SoftwareAgent "Pitloom".
    """
    creators = doc.creation_metadata.creators
    spdx_ci, agents, tools = build_creation_info(
        doc.creation_metadata, doc.project.name, doc_uuid
    )
    exporter.add_creation_info(spdx_ci)
    if not creators:
        for agent in agents:
            exporter.add_agent(agent)
    for creator, agent in zip(creators, agents, strict=bool(creators)):
        key = agent_key(type(agent), creator.name, creator.email)
        # Two creators of one identity: the first keeps the key.
        keyed = isinstance(agent, _KEYED_CREATORS) and not exporter.find_agent(key)
        exporter.add_agent(agent, key=key if keyed else None)
    for tool in tools:
        exporter.object_set.add(tool)
    return spdx_ci, agents


def _say_version_placeholder(file: str) -> None:
    """The one ``INFO:`` that *file*, the first that stated the version,
    gave only the placeholder ``UNKNOWN`` and no source a version: said
    once per file in a process (``log_once``: a second build in the same
    process prints nothing)."""
    emit(
        log,
        PROJECT_VERSION_MISSING,
        logging.INFO,
        once=f"version-placeholder:{once_path(file)}",
        file=file,
    )


def _say_unresolved_version(
    file: str, setting: str, line: Line | Twins[Line] | None
) -> None:
    """The one ``WARNING:`` that only a build computes the version *setting*
    of *file* gives, and no source stated one: said once per file in a
    process, as :func:`_say_version_placeholder`. *line*: the backend's own
    (:attr:`~pitloom.core.project.ProjectMetadata.unresolved_version_line`)."""
    named: dict[str, Any] = {"value" if line else "field": setting}
    emit(
        log,
        DYNAMIC_FIELD_NEEDS_BUILD,
        logging.WARNING,
        line=line or VERSION_LINE,
        once=f"unresolved-version:{once_path(file)}",
        file=file,
        **named,
    )


def _write_purl(package: spdx3.software_Package, doc: DocumentModel) -> None:
    """The PyPI PURL (``pkg:pypi/<name>@<version>``) of *doc*'s own
    *package*, only when the name was read and a real version is known: a
    placeholder name is no PyPI project
    (:func:`~pitloom.core.document.placeholder_identity` reads its absence)."""
    metadata = doc.project
    if not doc.identity_known or metadata.version in (None, "", UNKNOWN_VERSION):
        return
    purl = build_pypi_purl(metadata.name, metadata.version)
    if purl is not None:
        package.software_packageUrl = purl


def build_main_package(
    doc: DocumentModel,
    spdx_ci: spdx3.CreationInfo,
    agents: list[spdx3.Agent],
    doc_uuid: str,
    merkle_root: str | None = None,
    resolved_id: str | None = None,
) -> spdx3.software_Package:
    """Create the SPDX package representing the Python project.

    *resolved_id* is the pre-resolved registry id (see
    :func:`~pitloom.assemble.spdx3._package_ids.resolve_project_package_ids`);
    ``None`` mints one.
    """
    metadata = doc.project
    creation_metadata = doc.creation_metadata
    download_label = _download_label(metadata.urls)
    main_package = spdx3.software_Package(
        spdxId=resolved_id
        or generate_spdx_id("Package", doc_name=metadata.name, doc_uuid=doc_uuid),
        name=metadata.name,
        creationInfo=spdx_ci,
    )
    # A version no source gives is left absent (ruled 2026-12-08, Q4); one a
    # source states is written, the word "unknown" too (no reader makes it
    # up). The document id's own input "unknown" is apart (core.document).
    if metadata.version:
        main_package.software_packageVersion = metadata.version
    elif metadata.unresolved_version is not None:
        _say_unresolved_version(
            *metadata.unresolved_version, metadata.unresolved_version_line
        )
    elif metadata.version_placeholder_files:
        _say_version_placeholder(metadata.version_placeholder_files[0])
    # suppliedBy names who supplied the package, so only assert it for a named
    # person, organisation or generic agent -- not for a software agent (the
    # default "Pitloom", or a service that ran Pitloom), which made the SBOM and
    # did not supply the package.  suppliedBy is single-valued in SPDX 3, so
    # when several are named, the *first* of those is used.  With no creator
    # named, *agents* holds only the default "Pitloom" and the zip is empty.
    supplier = next(
        (
            agent
            for creator, agent in zip(creation_metadata.creators, agents, strict=False)
            if creator.type != "software-agent"
        ),
        None,
    )
    if supplier is not None:
        main_package.suppliedBy = supplier.spdxId
    if metadata.description:
        main_package.description = metadata.description
    if doc.acquisition is not None:
        # A downloaded archive: the exact file fetched is what the package
        # describes, not the project's own statement of where its source is.
        main_package.software_downloadLocation = doc.acquisition.file_url
        yanked = yanked_text(doc.acquisition)
        if yanked is not None:
            main_package.software_sourceInfo = yanked
    elif doc.git_state is not None:
        add_git_state(main_package, doc.git_state)
    elif download_label is not None:
        main_package.software_downloadLocation = metadata.urls[download_label]
    home_page = _stated_url(metadata.urls, HOME_PAGE_LABEL)
    if home_page is not None:
        main_package.software_homePage = home_page
    # The notices found in its licence files; none found is no assertion.
    main_package.software_copyrightText = (
        metadata.copyright_text or COPYRIGHT_NOASSERTION
    )
    main_package.software_primaryPurpose = spdx3.software_SoftwarePurpose.library
    if creation_metadata.build_datetime:
        # The same parse as CreationInfo.created: "Z" on every Python,
        # offsets converted to UTC, whole seconds.
        main_package.builtTime = to_spdx3_datetime(
            parse_iso_datetime(
                creation_metadata.build_datetime, Parameter("build_datetime")
            )
        )

    _write_purl(main_package, doc)

    # verifiedUsing -- the same Merkle root already folded into doc_uuid
    # (see compute_doc_uuid), asserted here as the package's own integrity
    # hash so NTIA/CISA "integrity hash" coverage extends to the main
    # package itself, not just its individual files. Not written when a leaf
    # is the oid a Git LFS pointer states: Pitloom did not measure it (ruled
    # 2026-12-09); each file keeps its own hash. Nor when a part of the
    # package was not seen: a root over the rest is not the package's.
    if (
        merkle_root is not None
        and not metadata.unseen_payload
        and not any(file.stand_in_pointer for file in metadata.files)
    ):
        main_package.verifiedUsing = [
            sha256_hash(merkle_root, comment=PAYLOAD_ROOT_COMMENT)
        ]

    return main_package
