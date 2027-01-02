# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Generic project metadata representation with provenance tracking."""

from __future__ import annotations

import dataclasses
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, NamedTuple

from pitloom.core import field_conflict
from pitloom.core.claim import (
    KIND_MANIFEST,
    Claim,
    SourceKind,
    SourceOutcome,
    SourceRef,
)
from pitloom.core.claim_entry import claims_entry
from pitloom.core.field_origin import FieldOrigin, origin_source, stated_claim
from pitloom.core.file_hash import HexDigests
from pitloom.core.internal_error import InternalError
from pitloom.core.lfs_pointer import LfsPointer
from pitloom.core.lock_origin import (
    LockOrigin,
    PriorLockRead,
    lock_outcomes,
    lock_provenance,
    lock_seed_facts,
)
from pitloom.core.locked_hash import LockedHash
from pitloom.core.path_below import nfc
from pitloom.core.placeholder_merge import prefer_claims
from pitloom.core.provenance_keys import provenance_key_for
from pitloom.core.stated_licence import (
    LicenceFilesTried,
    StatedLicence,
    joined_licences,
)
from pitloom.core.unseen_payload import UnseenPayload

if TYPE_CHECKING:
    from pitloom.messages import Line, Twins

# The archive extensions an sdist is distributed as.
SDIST_EXTENSIONS = (".tar.gz", ".tgz", ".tar.bz2", ".tar.xz", ".zip")


def sdist_extension(file_name: str) -> str | None:
    """The one of :data:`SDIST_EXTENSIONS` that *file_name* ends in, in any
    letter case, or ``None``."""
    lowered = file_name.lower()
    return next((one for one in SDIST_EXTENSIONS if lowered.endswith(one)), None)


def is_sdist_archive(path: Path) -> bool:
    """Whether *path* is an existing sdist archive file.

    One authority for every caller that branches on "sdist archive vs
    project directory" (the project reader, the build-flag settle). A
    directory named like an archive is not one, hence the file check
    before the extension match. ``os.path.isfile``, not
    ``Path.is_file()``: never raises (e.g. EACCES).
    """
    if not os.path.isfile(path):
        return False
    return sdist_extension(os.path.basename(os.fspath(path))) is not None


@dataclass
# pylint: disable-next=too-many-instance-attributes
class ProjectFile:
    """A file included in the project distribution.

    Attributes:
        physical_path: Project-root-relative path to the physical file on
            disk (see AGENTS.md's ``physical_path``/``distribution_path``
            contract). A file sourced by the ``--allow-build`` build-and-read
            mechanism (``pitloom.core._models_wheel_build_and_read``) has an
            absolute path into a temporary extraction directory instead
            (``built`` is then true). A consumer that joins it onto
            ``project_dir`` or bakes it into a determinism-sensitive string
            goes through :func:`project_relative_or_fallback`, since
            ``pathlib`` discards the left operand of a join with an absolute
            right operand. For a wheel member it is the raw archive name
            (never a filesystem path); for an sdist member, its name without
            the sdist's top directory (a member outside it: the raw name).
            ``distribution_path`` is the normalised member name. The registry
            key comes from one or the other per
            :func:`~pitloom.id_registry.keys.file_lookup_key`.
        distribution_path: Canonical path of the file inside the wheel/package.
        digest_sha256: Hex-encoded SHA-256 digest of the file contents.
            ``None`` when discovered via
            ``pitloom.core._models_wheel.get_wheel_files(skip_merkle_root=True)``,
            which skips per-file hashing entirely. For a Git LFS pointer
            in a checkout, the pointer's ``oid``: the content's SHA-256
            as the pointer states it (see
            :func:`~pitloom.core.file_hash.digest_fields`).
        digest_sha512: Hex-encoded SHA-512 digest of the same read;
            ``None`` when ``digest_sha256`` is, and for a pointer whose
            ``oid`` stands in (no SHA-512 of the content was read).
        copyright_text: The file's own declared copyright text, from an
            ``SPDX-FileCopyrightText:`` tag or a bare ``Copyright (c) ...``
            fallback line in its header. ``None`` when neither is present
            or file-header scanning is off (see
            ``pitloom.extract._file_headers.parse_file_header``).
        copyright_source: ``"spdx_tag"`` or ``"bare_copyright_line"`` --
            which form produced ``copyright_text``.
        file_contributors: Every ``SPDX-FileContributor:`` value from the
            file's header, in order. Empty when none are present.
        file_type: The raw ``SPDX-FileType:`` tag value, untranslated.
        spdx_license_identifier: The file's own ``SPDX-License-Identifier:``
            expression, independent of the project's overall licence.
        content_type: A real IANA media type detected from the file's
            content/filename (``magika`` or a filename-extension
            fallback), or asserted directly by a
            ``[[tool.pitloom.content-type.override]]`` config match,
            independent of ``file_type`` -- see
            ``pitloom.extract._file_headers.guess_content_type``/
            ``resolve_content_type_override``. ``None`` when
            content-type detection is off or inconclusive.
        content_type_method: ``"magika"``, ``"extension_guess"``,
            ``"format_signature"`` or ``"config_override"`` -- which
            tool (or config match) resolved ``content_type``.
        content_type_source: The configuration file, and the table in it,
            that a ``"config_override"`` was read from; ``None`` for any
            other method, or an override a library caller built.
        built: Extracted from a just-built wheel (``--allow-build``), so
            ``physical_path`` is an absolute temp path and there is no
            project path.
        on_disk: Found by the project scan in the user's own tree (not
            an archive member, not a built copy): see :attr:`element_name`.
        lfs_pointer: What the file states when its bytes are a Git LFS
            pointer (an LFS-tracked file in a checkout made with LFS off),
            on every route, whichever digests were recorded; ``None`` for
            any other file or one not hashed. Its header and content are
            not read: the header and content-type fields stay empty, but
            for a ``config_override`` content type.
    """

    physical_path: str
    distribution_path: str
    digest_sha256: str | None = None
    digest_sha512: str | None = None
    copyright_text: str | None = None
    copyright_source: str | None = None
    file_contributors: list[str] = field(default_factory=list)
    file_type: str | None = None
    spdx_license_identifier: str | None = None
    content_type: str | None = None
    content_type_method: str | None = None
    content_type_source: SourceRef | None = None
    built: bool = False
    lfs_pointer: LfsPointer | None = None
    on_disk: bool = False

    @property
    def element_name(self) -> str:
        """The name of the file's element: ``distribution_path``, in NFC
        for a file on disk, as an ID registry key and a ``Source`` are; an
        archive member's name is as the archive states it."""
        return nfc(self.distribution_path) if self.on_disk else self.distribution_path

    def hex_digests(self) -> HexDigests | None:
        """This file's digests as its ``verifiedUsing`` states them;
        ``None`` when it was not hashed."""
        if self.digest_sha256 is None:
            return None
        return HexDigests(self.digest_sha256, self.digest_sha512)

    @property
    def stand_in_pointer(self) -> LfsPointer | None:
        """The Git LFS pointer whose ``oid`` is recorded as this file's
        SHA-256 (no SHA-512 read), else ``None``: an archive's pointer keeps
        its own digests (:func:`~pitloom.core.file_hash.digest_fields`)."""
        if self.digest_sha512 is not None:
            return None
        return self.lfs_pointer

    def registry_sha256(self) -> str | None:
        """The SHA-256 an ID registry entry for this file records, and every
        lookup of it gates on: for a Git LFS pointer its ``oid`` on every
        route, whatever ``digest_sha256`` the SBOM states (an archive or the
        hook states the pointer text's), so the routes share one entry;
        else ``digest_sha256`` (``None``: not hashed)."""
        if self.lfs_pointer is not None:
            return self.lfs_pointer.oid
        return self.digest_sha256


class FilesOrigin(NamedTuple):
    """How a document's file list was produced: scanned under
    *project_dir*, or read from an *archive* (a wheel; with *sdist*, an
    sdist); the defaults name neither (see
    :func:`~pitloom.id_registry.keys.file_lookup_key`)."""

    project_dir: Path | None = None
    archive: bool = False
    sdist: bool = False


def project_relative_or_fallback(physical_path: str, fallback: str) -> str:
    """*physical_path* if it's project-relative, else *fallback*.

    Every consumer that needs a stable, project-relative stand-in for
    ``ProjectFile.physical_path`` (a registry-lookup key, a
    determinism-sensitive provenance string, a directory to join onto
    ``project_dir``) hits the same hazard documented on
    :attr:`ProjectFile.physical_path`: for a build-and-read
    (``--allow-build``) discovered file, ``physical_path`` is an
    absolute path into a fresh ``tempfile.mkdtemp()`` directory that
    differs every run and never matches a project-relative value.
    *fallback* is normally ``distribution_path``/``file_path_relative``.
    """
    if Path(physical_path).is_absolute():
        return fallback
    return physical_path


@dataclass
# pylint: disable-next=too-many-instance-attributes
class ProjectMetadata:
    """Format-neutral representation of project metadata with provenance tracking.

    This dataclass is the common currency between the extract and assemble
    layers.  It carries no knowledge of how the data was obtained; any
    extractor (``pyproject.toml``, ``setup.cfg``, build logs, ...) can
    populate it.

    Provenance is recorded per field in :attr:`provenance`: each entry is a
    claim (:func:`~pitloom.core.claim.claim_text`); free text is refused.

    :attr:`field_conflicts` records, per provenance key, each genuine
    disagreement between two sources of this metadata (``setup.py`` and
    ``setup.cfg``; this metadata and an in-tree ``.egg-info``/``.dist-info``,
    see :mod:`pitloom.extract.project.installed`): a typed conflict record
    with the candidate that stands and the rule, or the candidates alone
    (:mod:`pitloom.core.field_conflict`). Empty when no two sources
    disagreed.

    Pitloom tool settings such as ``fragments`` and ``pretty`` are **not** stored
    here; they live in :class:`~pitloom.core.config.PitloomConfig` which is returned
    alongside this object by
    :func:`~pitloom.extract.project.pyproject.read_pyproject`.
    """

    name: str
    version: str | None = None
    description: str | None = None
    readme: str | None = None
    requires_python: str | None = None
    license_name: str | None = None
    license_concluded: str | None = None
    #: Whether the project states a licence that could not be read (computed by
    #: ``setup.py``): a licence file alone then concludes nothing.
    licence_unread: bool = False
    #: What each source read says of the licence, as written, those that
    #: ``license_name`` was not taken from included, in the order read:
    #: the metadata, then the project's own files.
    stated_licences: tuple[StatedLicence, ...] = ()
    #: The file ``project.license.file`` names, as it was read, a pointer or
    #: no text included, for its line; ``None`` with no such table.
    license_table_file: StatedLicence | None = None
    #: The licence files the reader went to, with why each one not read was
    #: not; ``None`` when no reader looked for any.
    licence_files_tried: LicenceFilesTried | None = None
    #: The copyright notices found in the project's own licence files
    #: (:mod:`pitloom.extract.copyright_notices`), ``None`` when none was.
    copyright_text: str | None = None
    keywords: list[str] = field(default_factory=list)
    authors: list[dict[str, str]] = field(default_factory=list)
    urls: dict[str, str] = field(default_factory=dict)
    dependencies: list[str] = field(default_factory=list)
    #: Where ``dependencies`` is stated (several files or fields joined by
    #: ``", "``, as provenance shows them), the same statement as
    #: ``provenance["dependencies"]`` (:meth:`record_dependencies_origin`
    #: writes both); ``None`` when no reader set it.
    dependencies_origin: FieldOrigin | None = None
    #: The source kind of :attr:`dependencies_origin`'s file, recorded with
    #: it (``None`` with it; read as ``manifest`` when not recorded).
    dependencies_kind: SourceKind | None = None
    #: The claims of ``provenance["dependencies"]``, recorded with
    #: :attr:`dependencies_origin` (one per file, its keys a location);
    #: empty when none was recorded.
    dependencies_claims: tuple[Claim, ...] = ()
    #: The claims of each requirement of ``dependencies``, by its canonical
    #: spelling, when the list is read from two files
    #: (:mod:`pitloom.core.dependency_statements`); empty when one claim
    #: is every requirement's, or no reader set it.
    dependency_claims: dict[str, tuple[Claim, ...]] = field(default_factory=dict)
    #: The files, relative to the project directory as the project lists
    #: them, the dependencies were read from (a requirements file
    #: ``[tool.setuptools.dynamic]`` or ``setup.cfg``'s ``file:`` names):
    #: declared dependencies, never a lock
    #: (:func:`~pitloom.extract.lock.cascade.apply_locked_dependencies`).
    dependency_files: list[str] = field(default_factory=list)
    locked_dependencies: list[str] = field(default_factory=list)
    locked_dependency_hashes: dict[str, LockedHash] = field(default_factory=dict)
    #: Which lock gave ``locked_dependencies``; :meth:`record_lock_origin` sets it.
    locked_dependencies_origin: LockOrigin | None = None
    #: The lock read, usable or not, before the cascade, which skips it.
    prior_lock_read: PriorLockRead | None = None
    provenance: dict[str, str] = field(default_factory=dict)
    files: list[ProjectFile] = field(default_factory=list)
    #: What the file scan did not see of the package, set with ``files``:
    #: with any, the package has no hash (it would be over the rest).
    unseen_payload: UnseenPayload = field(default_factory=UnseenPayload)
    field_conflicts: dict[str, tuple[field_conflict.FieldConflict, ...]] = field(
        default_factory=dict
    )
    #: The files, in the order read, that stated the version as ``UNKNOWN``:
    #: no version (:func:`~pitloom.core.placeholder_words.stated_version`).
    version_placeholder_files: tuple[str, ...] = ()
    #: The file and the setting of a version only a build computes, that no
    #: line has told of yet; a source read later may still give the version.
    unresolved_version: tuple[str, str] | None = None
    #: The backend's own line for it, whose ``value`` is the setting;
    #: ``None``: the general one.
    unresolved_version_line: Line | Twins[Line] | None = None

    #: Every dict/list-valued field name on this dataclass: the fields
    #: :meth:`replace_with_fresh_containers` copies. Listed by hand; a new
    #: dict/list field must be added here.
    _CONTAINER_FIELD_NAMES: ClassVar[tuple[str, ...]] = (
        "keywords",
        "authors",
        "urls",
        "dependencies",
        "dependency_claims",
        "dependency_files",
        "locked_dependencies",
        "locked_dependency_hashes",
        "provenance",
        "files",
        "field_conflicts",
    )

    def replace_with_fresh_containers(self, **changes: Any) -> ProjectMetadata:
        """``dataclasses.replace(self, **changes)``, but every dict/list-
        valued field not explicitly given in *changes* gets a fresh
        shallow copy first.

        :func:`dataclasses.replace` shares every field not in *changes* with
        *self* by reference, so a caller that then mutates a container of the
        result in place (a key of ``.provenance``, an item of
        ``.field_conflicts``) would change *self* too. Use this method rather
        than a bare ``dataclasses.replace()`` whenever the result is mutated
        in place.
        """
        fresh_containers = {
            name: getattr(self, name).copy()
            for name in self._CONTAINER_FIELD_NAMES
            if name not in changes
        }
        return dataclasses.replace(self, **fresh_containers, **changes)

    def record_dependencies_origin(
        self,
        origin: FieldOrigin,
        kind: SourceKind = KIND_MANIFEST,
        *,
        claims: tuple[Claim, ...] = (),
    ) -> None:
        """Record *origin*, a file of the kind *kind*, as where
        ``dependencies`` is stated: the typed fact and its provenance
        entry in the claim form, together. *claims*: the entry's claims
        when they are not *origin*'s one (several files; keys of one file
        as a location); *origin* then holds their labels and keys joined.

        Raises:
            pitloom.core.internal_error.InternalError: A claim breaks a
                rule of the claim model (a writer's constant).
        """
        self.dependencies_origin = origin
        self.dependencies_kind = kind
        self.dependencies_claims = claims or (
            stated_claim("dependencies", origin_source(origin, kind)),
        )
        self.provenance["dependencies"] = claims_entry(*self.dependencies_claims)

    def stated_dependencies_claims(self) -> tuple[Claim, ...] | None:
        """The claims behind ``provenance["dependencies"]`` while that
        entry is still the one recorded (:meth:`stated_dependencies_origin`)."""
        if self.stated_dependencies_origin() is None:
            return None
        return self.dependencies_claims

    def stated_dependencies_origin(self) -> FieldOrigin | None:
        """:attr:`dependencies_origin` when the provenance entry is still
        the one recorded with it, else ``None`` (the entry was set or
        removed since)."""
        origin = self.dependencies_origin
        if origin is None or not self.dependencies_claims:
            return None
        entry = claims_entry(*self.dependencies_claims)
        same = self.provenance.get("dependencies") == entry
        return origin if same else None

    def record_lock_origin(self, origin: LockOrigin) -> None:
        """Record *origin* as the source of ``locked_dependencies``: the
        typed fact and its provenance string, together."""
        self.locked_dependencies_origin = origin
        self.provenance["locked_dependencies"] = lock_provenance(origin)

    def stated_lock_origin(self) -> LockOrigin | None:
        """:attr:`locked_dependencies_origin` when the provenance string is
        still the one recorded with it, else ``None`` (the string was set
        or removed since)."""
        origin = self.locked_dependencies_origin
        if origin is None:
            return None
        same = self.provenance.get("locked_dependencies") == lock_provenance(origin)
        return origin if same else None

    def lock_source_outcomes(self) -> tuple[SourceOutcome, ...]:
        """The outcomes of the lock source of ``locked_dependencies`` for
        its entries it could not use
        (:func:`~pitloom.core.lock_origin.lock_outcomes`), while its entry
        is the one recorded (:meth:`stated_lock_origin`); else none."""
        origin = self.stated_lock_origin()
        return () if origin is None else lock_outcomes(origin)

    def locked_dependencies_seed(self) -> str | None:
        """What the lock source adds to the seed of the document id
        (:func:`~pitloom.core.models.compute_doc_uuid`): the facts of
        ``locked_dependencies_origin``
        (:func:`~pitloom.core.lock_origin.lock_seed_facts`), ``None`` with no
        origin. No provenance string is an id input, whoever wrote it: a
        caller who drops the lock sets the origin to ``None`` too."""
        origin = self.locked_dependencies_origin
        return None if origin is None else lock_seed_facts(origin)


def merge_project_metadata(
    primary: ProjectMetadata, secondary: ProjectMetadata
) -> ProjectMetadata:
    """Merge two :class:`ProjectMetadata` instances, *primary* winning
    field-by-field; *secondary* fills gaps where *primary*'s value is absent.

    Iterates :func:`dataclasses.fields`, so a new :class:`ProjectMetadata`
    field is merged with the same rule without a change here.

    Two fields are special-cased:

    - ``name`` -- always *primary*'s, even if empty.
    - ``provenance`` -- dict-merged, *primary*'s entries winning on key
      conflict, rather than replaced wholesale.

    Every other field takes *primary*'s value when present, else
    *secondary*'s, for scalar and container fields alike. A falsy *primary*
    value (an empty container, or a scalar ``None`` such as
    ``requires_python`` left unset by an explicit ``python = "*"``) whose
    provenance confirms it was declared is authoritative and kept. A falsy
    value absent from *primary*'s provenance is unresolved and filled from
    *secondary*. A non-empty *primary* list replaces *secondary*'s, never
    unions with it.

    The "explicitly declared" check looks up *provenance* by the field's own
    name (e.g. ``provenance["keywords"]``) -- except ``license_name``, whose
    extractors record its provenance under the literal key ``"license"``
    (see ``project.pyproject``/``project._setuptools_options``), not
    ``"license_name"``; :func:`provenance_key_for`
    maps that known mismatch so the same presence check finds it.

    ``stated_licences`` holds both sides', *primary*'s first, whichever
    licence is kept. ``field_conflicts`` is dict-merged like ``provenance``;
    the merged result holds fresh containers, so neither input is modified.

    Raises:
        pitloom.core.internal_error.InternalError: both sides hold a
            ``field_conflicts`` entry for one field (only *primary* may
            carry conflicts: the readers record them before the merge).
    """
    merged = primary.replace_with_fresh_containers()
    merged.provenance = {**secondary.provenance, **primary.provenance}
    colliding_fields = set(secondary.field_conflicts) & set(primary.field_conflicts)
    if colliding_fields:
        raise InternalError(
            "merge_project_metadata: both sides have a field_conflicts entry "
            f"for {sorted(colliding_fields)}; only primary may carry one"
        )
    merged.field_conflicts = {**secondary.field_conflicts, **primary.field_conflicts}
    for f in dataclasses.fields(ProjectMetadata):
        if f.name in ("name", "provenance", "field_conflicts", "stated_licences"):
            continue
        primary_value = getattr(primary, f.name)
        provenance_key = provenance_key_for(f.name)
        if not primary_value and provenance_key not in primary.provenance:
            setattr(merged, f.name, getattr(secondary, f.name))
    merged.stated_licences = joined_licences(
        primary.stated_licences, secondary.stated_licences
    )
    prefer_claims(merged, primary, secondary)
    return merged
