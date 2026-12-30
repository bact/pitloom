# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for Python wheels (Analyzed SBOM)."""

from __future__ import annotations

import email.message
import logging
import zipfile
from pathlib import Path

from pitloom._wheel_sbom_location import name_version_from_email_message
from pitloom.core.document import (
    UNKNOWN_NAME,
    ArchiveIdentity,
    archive_identity,
    name_known,
    stated_name,
)
from pitloom.core.file_hash import DigestHasher, digest_fields
from pitloom.core.given_file import require_readable
from pitloom.core.placeholder_words import noted_version
from pitloom.core.project import FilesOrigin, ProjectFile, ProjectMetadata
from pitloom.core.stated_licence import LicenceFilesTried
from pitloom.core.wheel_dist_info import (
    open_wheel_zip,
    refuse_unreadable,
    resolve_own_dist_info,
    wheel_members,
)
from pitloom.core.wheel_metadata import read_metadata_headers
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
    core_metadata_licences,
    core_metadata_license_with_source,
)
from pitloom.extract._license_detect import (
    LICENSE_FILE_CAP,
    LICENSE_FILE_MAX_BYTES,
    files_past_cap,
    within_files_cap,
)
from pitloom.extract._license_file_name import pick_license_names
from pitloom.extract._license_link import (
    is_zip_link,
    say_unread,
    zip_links,
)
from pitloom.extract._license_outcomes import Unread, over_cap, tried_files
from pitloom.extract._wheel_container import say_name, wheel_container
from pitloom.extract.authors import AuthorSplit
from pitloom.extract.copyright_notices import apply_in_package_copyright
from pitloom.messages import emit
from pitloom.messages.files import SBOM_USE, warn_archive_member_over_cap
from pitloom.messages.metadata import PROJECT_NAME_MISSING, WHEEL_NAME_LINE
from pitloom.messages.wheels import warn_dist_info

log = logging.getLogger(__name__)


def _hash_wheel_entry(
    zf: zipfile.ZipFile, info: zipfile.ZipInfo, name: str, archive: str
) -> ProjectFile:
    """Compute the SHA-256 and SHA-512 of a wheel entry in streaming chunks.

    *name* is the entry's install-location name (see
    :func:`pitloom.core.archive_member_names.zip_file_members`), the
    ``distribution_path``. ``physical_path`` is the raw archive name, so a
    registry keyed by it before names were normalised still hits. A Git LFS
    pointer keeps the digests of its own text, as ``RECORD`` has them, and
    is flagged (``lfs_pointer``).

    Raises:
        ValueError: The member cannot be read (damaged, encrypted,
            unsupported, badly named): the wheel is refused as a whole.
    """
    hasher = DigestHasher()
    with refuse_unreadable(archive, info.orig_filename), zf.open(info) as f:
        while chunk := f.read(8192):
            hasher.update(chunk)
    return ProjectFile(
        physical_path=info.orig_filename,
        distribution_path=name,
        **digest_fields(hasher.digests(), bytes_as_is=True),
    )


def _license_members(
    zf: zipfile.ZipFile,
    members: list[tuple[str, zipfile.ZipInfo]],
    prefix: str,
    wheel: Path,
    container: str,
) -> tuple[dict[str, bytes], LicenceFilesTried]:
    """The licence files of the own ``.dist-info`` *prefix*, basename to
    bytes: the names
    :func:`~pitloom.extract._license_file_name.pick_license_names` picks among the
    files right in its ``licenses/`` (PEP 639), then right in it (an older
    wheel), a name in ``licenses/`` winning, up to the cap
    (:func:`~pitloom.extract._license_detect.within_files_cap`). One over the
    size cap is warned about, as *wheel*'s file name:name, and left out. Also
    the files tried, by their names in the wheel, *container* in a claim."""
    picked: dict[str, list[tuple[str, zipfile.ZipInfo]]] = {}
    for folder in (f"{prefix}licenses/", prefix):
        # A nested name ("vendor/LICENSE") is no licence-file name.
        here = {
            name[len(folder) :]: info
            for name, info in members
            if name.startswith(folder)
        }
        for base in pick_license_names(here):
            picked.setdefault(base, []).append((folder, here[base]))
    found: dict[str, bytes] = {}
    kept = within_files_cap(list(picked), wheel.name, key=str(wheel))
    unread: dict[str, Unread] = {}
    for base in kept:
        for folder, info in picked[base]:
            # Read whole above (hashed): a damaged member refused the wheel.
            with zf.open(info) as fh:
                raw = fh.read(LICENSE_FILE_MAX_BYTES + 1)
            if len(raw) <= LICENSE_FILE_MAX_BYTES:
                found[base] = raw
                break
            warn_archive_member_over_cap(
                log, LICENSE_FILE_CAP, wheel, f"{folder}{base}"
            )
            unread[f"{folder}{base}"] = over_cap(LICENSE_FILE_CAP)
    named = [f"{picked[base][0][0]}{base}" for base in kept]
    named = [name for name in named if name not in unread]
    unread.update(_unread_links(zf, members, named, wheel))
    past = files_past_cap(list(picked), kept)
    if past is not None:
        past = past.renamed(lambda base: f"{picked[base][0][0]}{base}")
    return found, tried_files((), unread, container, past=past)


def _unread_links(
    zf: zipfile.ZipFile,
    members: list[tuple[str, zipfile.ZipInfo]],
    names: list[str],
    wheel: Path,
) -> dict[str, Unread]:
    """Those of *names*, licence files of *wheel*, that are a link to none of
    its *members*, each said
    (:func:`~pitloom.extract._license_link.say_unread`), with why."""
    archive = zip_links(zf)
    files = {name for name, info in members if not is_zip_link(info)}
    found: dict[str, Unread] = {}
    for name in names:
        try:
            archive.follow(name, files)
        except OSError as failure:
            shown = f"{wheel.name}:{name}"
            found[name] = say_unread(failure, shown, f"{wheel}:{name}")
    return found


def _parse_metadata_urls(msg: email.message.Message) -> dict[str, str]:
    """Extract URLs from email METADATA message."""
    return parse_project_urls(msg, include_download=True)


def _populate_identity(
    metadata: ProjectMetadata,
    provenance: dict[str, str],
    msg: email.message.Message,
    source: CoreMetadataSource,
) -> None:
    """The name and version of the parsed ``METADATA`` *msg*, into *metadata*
    and *provenance*, each entry a claim of *source*."""
    raw_name, raw_version = name_version_from_email_message(msg)
    version = noted_version(metadata, raw_version, source.file)
    name = stated_name(raw_name)
    if name:
        metadata.name = name
        provenance["name"] = core_metadata_entry("name", source)
    if version:
        metadata.version = version
        provenance["version"] = core_metadata_entry("version", source)


def _populate_metadata_from_email(
    metadata: ProjectMetadata,
    provenance: dict[str, str],
    msg: email.message.Message,
    source: CoreMetadataSource,
    author_splits: list[AuthorSplit] | None = None,
) -> None:
    """Populate ProjectMetadata and provenance from parsed METADATA msg,
    each field's entry a claim of *source* but the name and version
    (:func:`_populate_identity`); *author_splits* as for
    :func:`read_wheel`."""
    if msg.get("Summary"):
        metadata.description = msg["Summary"]
        provenance["description"] = core_metadata_entry("description", source)
    if msg.get("Requires-Python"):
        metadata.requires_python = msg["Requires-Python"]

    origin = core_metadata_licence_origin(source)
    metadata.stated_licences = core_metadata_licences(msg, origin)
    license_name, license_source = core_metadata_license_with_source(msg, origin)
    if license_name:
        metadata.license_name = license_name
        provenance["license"] = license_source

    reqs = msg.get_all("Requires-Dist")
    if reqs:
        metadata.dependencies = reqs
        provenance["dependencies"] = core_metadata_entry("dependencies", source)

    metadata.authors, split = read_core_metadata_authors(msg, splits=author_splits)
    if metadata.authors:
        provenance["authors"] = core_metadata_authors_entry(msg, source, split=split)
    metadata.urls = _parse_metadata_urls(msg)
    if metadata.urls:
        provenance["urls"] = core_metadata_urls_entry(
            msg, source, include_download=True
        )


def wheel_identity(metadata: ProjectMetadata) -> tuple[str | None, str | None]:
    """The (name, version) the wheel's ``METADATA`` declared, from what
    :func:`read_wheel` returned: ``None`` for each it did not.

    ``metadata.name`` is the sentinel ``"unknown"`` where the header is
    absent or the legacy ``UNKNOWN``
    (:func:`~pitloom.core.document.name_known`); only ``provenance`` says
    whether the version was read.
    """
    return (
        metadata.name if name_known(metadata) else None,
        metadata.version if "version" in metadata.provenance else None,
    )


class WheelDocumentIdentity(ArchiveIdentity):
    """The :class:`~pitloom.core.document.DocumentModel` fields that say
    whether a wheel's name was read, and that its files are the wheel's
    members (:func:`wheel_document_identity`)."""

    files_origin: FilesOrigin


def wheel_document_identity(
    metadata: ProjectMetadata,
    wheel_path: Path | str,
    project_dir: Path | str | None = None,
) -> WheelDocumentIdentity:
    """``identity_known``, ``identity_seed`` and ``files_origin`` for a
    document of the wheel at *wheel_path*, read as *metadata*: every route
    that builds one passes them on
    (``DocumentModel(..., **wheel_document_identity(...))``), so each keys
    the wheel's members alike. An embed's *project_dir* (its files only add
    header extras) is the origin's, so a member is keyed below the
    project's prefix in the registry, as a built file is.

    A wheel whose name was not read is not looked up in an ID registry, and
    its base file name seeds the document UUID (see
    :func:`~pitloom.core.document.archive_identity`).
    """
    return {
        **archive_identity(wheel_identity(metadata)[0] is not None, wheel_path),
        "files_origin": FilesOrigin(
            project_dir=None if project_dir is None else Path(project_dir),
            archive=True,
        ),
    }


def payload_files(files: list[ProjectFile], wheel_name: str) -> list[ProjectFile]:
    """*files* minus the wheel's own ``.dist-info``.

    An SBOM describes the project that is packaged, not its package: nothing
    under the own ``.dist-info`` (``RECORD``, ``METADATA``, ``licenses/``,
    ``sboms/``, signatures, ...) is listed, linked or hashed into the package
    Merkle root, as with the Hatchling build hook's SBOM. *wheel_name* is the
    wheel file name; with no single own ``.dist-info``, *files* is returned
    as is. Another ``*.dist-info`` (vendored under a package) is payload.
    """
    prefix = resolve_own_dist_info(
        wheel_name, [f.distribution_path for f in files]
    ).prefix
    if prefix is None:
        return files
    return [f for f in files if not f.distribution_path.startswith(prefix)]


def read_wheel(
    wheel_path: Path | str,
    *,
    author_splits: list[AuthorSplit] | None = None,
    describe: bool = True,
) -> tuple[ProjectMetadata, list[ProjectFile]]:
    """Extract project metadata and file records from a built wheel.

    Args:
        wheel_path: Path to the .whl file.
        author_splits: When given, an ``Author``/``Author-email`` string
            split into several entries is appended to it instead of warned
            about, for a caller that may replace the wheel's authors
            (:func:`~pitloom.extract.authors.warn_author_splits`).
        describe: ``False`` for a caller that makes no SBOM of the wheel (it
            embeds a given one): of the metadata, the name and version alone
            are read, no licence file is, and nothing is said of what an
            SBOM would list or how it would name the wheel. Every refusal,
            and what is said of the wheel's own ``.dist-info`` and its
            ``METADATA``, stays.

    Returns:
        A tuple of (ProjectMetadata, list of ProjectFile): the wheel's
        payload, see :func:`payload_files`.
        The ProjectMetadata contains core fields extracted from the
        ``METADATA`` of the wheel's own top-level ``.dist-info`` (see
        :func:`pitloom.core.wheel_dist_info.resolve_own_dist_info`); any
        other ``*.dist-info`` directory is an ordinary file.

    Raises:
        ValueError: The wheel is refused as a whole
            (:class:`~pitloom.core.wheel_dist_info.WheelRefused`): not a ZIP
            archive, a member cannot be read (damaged, encrypted,
            unsupported, badly named), two members have one name or one
            holds a NUL.
        FileNotFoundError: Nothing is at *wheel_path*, or a directory
            (``input-not-found``, carrying the code).
        pitloom.messages.CodedOSError: *wheel_path* cannot be opened
            (permission denied: ``file-unreadable``).
    """
    wheel_path_obj = Path(wheel_path)
    metadata = ProjectMetadata(name=UNKNOWN_NAME)
    project_files: list[ProjectFile] = []
    provenance: dict[str, str] = {}
    archive = wheel_path_obj.name

    require_readable(wheel_path_obj, use=SBOM_USE, shown=wheel_path)
    with open_wheel_zip(wheel_path_obj) as zf:
        members = wheel_members(zf, archive, log if describe else None)
        named = wheel_container(zf, members, archive)
        if describe:
            say_name(archive, named, "the SBOM names it")
        container = named.name
        choice = resolve_own_dist_info(archive, [name for name, _ in members])
        if choice.problem:
            warn_dist_info(log, archive, choice.problem, chosen=choice.prefix)
        # Every member is read, the own .dist-info's too, so a damaged one
        # still refuses the wheel; it is not listed afterwards.
        project_files = payload_files(
            [_hash_wheel_entry(zf, info, name, archive) for name, info in members],
            archive,
        )
        msg = (
            read_metadata_headers(
                zf, members, choice.prefix, archive, say_malformed=True
            )
            if choice.prefix
            else None
        )
        licences, tried = (
            _license_members(zf, members, choice.prefix, wheel_path_obj, container)
            if choice.prefix and describe
            else ({}, None)
        )

    if msg is not None:
        source = archive_metadata_source("METADATA", container)
        _populate_identity(metadata, provenance, msg, source)
        if describe:
            if "name" not in provenance:
                emit(
                    log,
                    PROJECT_NAME_MISSING,
                    logging.WARNING,
                    line=WHEEL_NAME_LINE,
                    archive=archive,
                )
            _populate_metadata_from_email(
                metadata, provenance, msg, source, author_splits
            )
        metadata.version_placeholder_files = tuple(
            f"{archive}:{choice.prefix}{file}"
            for file in metadata.version_placeholder_files
        )
    metadata.provenance = provenance
    metadata.licence_files_tried = tried
    apply_in_package_copyright(metadata, licences, container)
    # Archive order is the writer's; SPDX ids are minted in file order.
    project_files.sort(key=lambda f: f.distribution_path)
    metadata.files = project_files
    return metadata, project_files
