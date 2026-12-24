# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Wheel file discovery facade and per-file metadata extraction.

Runs one shared per-file processing loop (hashing, header/content-type
extraction, Merkle root) over whatever file list
:mod:`pitloom.core._models_wheel_dispatch` resolves, regardless of
which backend or mechanism produced it.

See also: :mod:`pitloom.core._models_wheel_dispatch` for backend
dispatch (a registered backend's static module, the generic
``--allow-build`` mechanism, or the Hatchling-based heuristic
fallback) and :data:`~pitloom.core._models_wheel_lock._DISCOVERY_LOCK`;
:mod:`pitloom.core.models` for SPDX model identifiers and Merkle
calculation; :mod:`pitloom.core._models_wheel_types` for the shared
``IncludedFile``/``FileHeaderExtras``/``FileScanConfig`` types;
:mod:`pitloom.core.build_signals` for the termination guard that keeps a
build-and-read result from leaking.
"""

from __future__ import annotations

import dataclasses
import logging
import operator
import os
import posixpath
import stat
from collections.abc import Callable
from pathlib import Path

from pitloom.core._models_wheel_clone import drop_outside_clone
from pitloom.core._models_wheel_dispatch import (
    _discover_included_files,
    _noop_cleanup,
)
from pitloom.core._models_wheel_types import (
    FileHeaderExtras,
    FileScanConfig,
    IncludedFile,
    override_sources,
)
from pitloom.core._models_wheel_unlistable import warn_unlistable_dirs
from pitloom.core.build_options import BuildOptions
from pitloom.core.build_signals import TerminationGuard
from pitloom.core.claim import SourceRef
from pitloom.core.content_type_config import ContentTypeOverride
from pitloom.core.file_hash import DigestHasher, digest_fields, sha256_digest
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.lfs_pointer import parse_lfs_pointer
from pitloom.core.path_probe import is_missing_errno, stat_if_present
from pitloom.core.project import ProjectFile, project_relative_or_fallback
from pitloom.core.walk_rules import RegistryCopy, SameFile, warn_registry_left_out
from pitloom.messages.files import warn_file_unreadable

log = logging.getLogger(__name__)


def _resolve_file_header_extras(
    raw_bytes: bytes,
    file: str,
    distribution_path: str,
    scan_config: FileScanConfig,
    *,
    lfs_pointer: bool = False,
) -> FileHeaderExtras:
    """The header/content-type fields of *raw_bytes*, read from *file* (its
    ``physical_path``; a warning names it project-relative). An
    *lfs_pointer*'s text is not the content: no header is parsed and no
    content type detected, though a config override still applies."""
    named = project_relative_or_fallback(file, distribution_path)
    header = (
        scan_config.parse_header(raw_bytes, distribution_path, named)
        if scan_config.parse_header and not lfs_pointer
        else None
    )
    content_type: str | None = None
    resolved_method: str | None = None
    override_source: SourceRef | None = None
    if scan_config.detect_content:
        override = None
        if scan_config.content_type_overrides:
            # pylint: disable-next=import-outside-toplevel
            from pitloom.extract._file_headers import resolve_content_type_override

            override = resolve_content_type_override(
                distribution_path, scan_config.content_type_overrides
            )
        if override is not None:
            content_type = override.content_type
            resolved_method = "config_override"
            if override.origin is not None:
                override_source = scan_config.override_sources[override.origin]
        elif not lfs_pointer:
            content_type, resolved_method = scan_config.detect_content(
                raw_bytes, posixpath.basename(file), scan_config.content_type_detector
            )
    return FileHeaderExtras(
        copyright_text=header.copyright_text if header else None,
        copyright_source=header.copyright_source if header else None,
        file_contributors=header.file_contributors if header else [],
        file_type=header.file_type if header else None,
        spdx_license_identifier=(header.spdx_license_identifier if header else None),
        content_type=content_type,
        content_type_method=resolved_method,
        content_type_source=override_source,
    )


def _discovery_failure_result() -> tuple[
    str | None, list[ProjectFile], Callable[[], None]
]:
    """The shared ``(None, [], _noop_cleanup)`` :func:`get_wheel_files`
    return value for both failure paths (discovery raised, or no readable
    file): one spelling, so both stay in sync."""
    return None, [], _noop_cleanup


def _physical_path(source: Path, project_dir: Path, *, built: bool) -> str:
    """*source*'s ``ProjectFile.physical_path``: project-relative, or
    absolute when *source* lies outside *project_dir* or a build extracted
    it (``IncludedFile.built``: a ``TMPDIR`` inside the project would
    otherwise name the run's random extraction directory)."""
    if built:
        return source.as_posix()
    try:
        return source.relative_to(project_dir).as_posix()
    except ValueError as exc:
        reraise_internal(exc)
        return source.as_posix()


def _build_project_file_entry(
    source: Path,
    included_file: IncludedFile,
    project_dir: Path,
    *,
    need_bytes: bool,
    skip_merkle_root: bool,
    scan_config: FileScanConfig,
) -> tuple[ProjectFile, bytes | None]:
    """Build one *source*'s :class:`ProjectFile` entry (and its digest, if hashed).

    *source* must already be known to exist as a regular file (the
    caller's ``stat()`` check).
    When *need_bytes* is ``False``, *source* is still opened and
    immediately closed (no read) -- a genuine access failure
    (permissions, a TOCTOU race) still raises here, same as a full read
    would, instead of silently producing an entry for an unreadable file.

    Returns the built :class:`ProjectFile` (its digests set from one pass
    over the bytes, through
    :func:`~pitloom.core.file_hash.digest_fields`) and the raw SHA-256 it
    records, the Merkle leaf (or ``None``, both digests unset, when
    *skip_merkle_root* left them uncomputed). A Git LFS pointer's leaf is
    its ``oid`` unless a build extracted it or *scan_config* keeps bytes
    as they are.
    """
    distribution_path = included_file.distribution_path
    if need_bytes:
        raw_bytes = source.read_bytes()
    else:
        with source.open("rb"):
            pass
        raw_bytes = b""

    digests = None
    if not skip_merkle_root:
        hasher = DigestHasher()
        hasher.update(raw_bytes)
        digests = hasher.digests()
    # Unhashed, the header and content-type scans still read the bytes.
    pointer = parse_lfs_pointer(raw_bytes) if digests is None else digests.lfs_pointer
    rel_path = _physical_path(source, project_dir, built=included_file.built)
    extras = _resolve_file_header_extras(
        raw_bytes,
        rel_path,
        distribution_path,
        scan_config,
        lfs_pointer=pointer is not None,
    )
    project_file = ProjectFile(
        physical_path=rel_path,
        distribution_path=distribution_path,
        built=included_file.built,
        on_disk=not included_file.built,
        **extras,
    )
    if digests is None:
        return project_file, None
    fields = digest_fields(
        digests, bytes_as_is=included_file.built or scan_config.bytes_as_is
    )
    project_file = dataclasses.replace(project_file, **fields)
    return project_file, bytes.fromhex(fields["digest_sha256"])


class _DeclaredRegistry:
    """The declared registry among discovered files: the file itself
    (:class:`~pitloom.core.walk_rules.SameFile`, given the scan's own
    ``stat()``), or one build-and-read copy of it -- a file a build
    extracted (``IncludedFile.built``, wherever ``TMPDIR`` put it) whose
    wheel path names the registry
    (:meth:`~pitloom.core.walk_rules.RegistryCopy.pick`) and whose bytes
    are the registry's (the build just read it)."""

    def __init__(self, registry: Path, project_dir: Path) -> None:
        self._same = SameFile(registry)
        self._copy = RegistryCopy(registry, project_dir)
        self.path = registry
        #: Whether the registry, or its copy, was left out.
        self.left_out = False

    def is_registry(self, path: Path, path_stat: os.stat_result) -> bool:
        """Whether the scanned *path* is the registry file itself."""
        if self._same.matches(path, path_stat):
            self.left_out = True
            return True
        return False

    def without_copy(self, included_files: list[IncludedFile]) -> list[IncludedFile]:
        """*included_files* minus the build-and-read copy of the registry."""
        candidates = {
            f.distribution_path: f
            for f in included_files
            if f.built and self._copy.matches(f.distribution_path)
        }
        if not candidates:
            return included_files
        try:
            digest = sha256_digest(self.path)
        except OSError:  # the registry was loaded; gone since: no copy
            return included_files
        same_bytes = [p for p, f in candidates.items() if _same_bytes(f, digest)]
        chosen = self._copy.pick(same_bytes)
        if chosen is None:
            return included_files
        self.left_out = True
        return [f for f in included_files if f is not candidates[chosen]]


def _same_bytes(included_file: IncludedFile, digest: bytes) -> bool:
    """Whether *included_file* holds the bytes whose SHA-256 is *digest*."""
    try:
        return sha256_digest(included_file.path) == digest
    except OSError:  # an unreadable copy is warned about by the scan
        return False


# pylint: disable-next=too-many-locals,too-many-arguments
def get_wheel_files(
    project_dir: Path,
    *,
    scan_file_headers: bool = False,
    detect_content_type: bool = False,
    content_type_detector: str = "auto",
    content_type_overrides: tuple[ContentTypeOverride, ...] = (),
    assume_backend: str | None = None,
    skip_merkle_root: bool = False,
    bytes_as_is: bool = False,
    build_options: BuildOptions = BuildOptions(),
    exclude_path: Path | None = None,
    on_left_out: Callable[[Path], None] = warn_registry_left_out,
) -> tuple[str | None, list[ProjectFile], Callable[[], None]]:
    """Get all files included in the wheel and compute their SHA-256 Merkle root.

    Returns ``(merkle_root, project_files, cleanup)``. ``cleanup`` MUST be
    called once the caller is done reading any returned
    :class:`~pitloom.core.project.ProjectFile`'s bytes from disk. It
    removes the temporary directory files may physically live in: the
    extraction directory of a build-and-read-sourced result (see
    *build_options* below), or the build directory of a PDM discovery,
    where a build hook may write files; a no-op for the other static
    backends. Call it only after every
    downstream step that re-reads a file's bytes from
    ``physical_path`` finishes (e.g. AI-model scanning/enrichment) --
    calling it too early turns those re-reads into spurious "file not
    found" failures for build-and-read-sourced files specifically
    (their ``physical_path`` doesn't resolve under *project_dir* at
    all, unlike every other backend's).

    Until this returns, the extraction directory is removed on every exit
    path: a failure (the ``(None, [], ...)`` result carries a no-op), an
    error computing the Merkle root (propagated), ``KeyboardInterrupt``,
    or SIGTERM/SIGHUP/SIGBREAK (see
    :class:`~pitloom.core.build_signals.TerminationGuard`). After that it
    is the caller's: run ``cleanup`` in a ``finally``. A signal then
    ends the process without it under ``SIG_DFL``, unless the caller
    holds a ``TerminationGuard`` around both this call and its use of
    the files, as Pitloom's own entry points do.

    Discovers the file set via the project's build backend (see
    :func:`_discover_included_files`), respecting that backend's own
    include/exclude/packages configuration, then hashes and extracts
    optional per-file metadata for each file.

    *assume_backend* (e.g. ``"hatchling"``) skips backend detection
    entirely -- pass it when the caller already knows the backend by
    construction, to avoid a redundant ``pyproject.toml`` parse.

    *project_dir* is resolved (canonicalized, symlinks followed) before
    use, so a relative or symlink-containing path can't produce a
    ``physical_path`` that diverges from *project_dir*'s own on-disk
    identity -- see :class:`~pitloom.core.project.ProjectFile`'s
    ``physical_path`` contract.

    *exclude_path*, the declared Loom ID registry file, is left out of the
    result (and so of the Merkle root) when the walk finds it, with one
    ``WARNING:``: the registry is rewritten after the SBOM is built, so
    counting it would change the root on every run. Matched by file
    identity, or, for one build-and-read copy (a file the build extracted,
    wherever it lies), by its wheel path and bytes (see
    :class:`_DeclaredRegistry`). ``None``
    excludes nothing. *on_left_out* gives that warning; a caller that warns
    once for a batch passes its own.

    *skip_merkle_root* skips per-file SHA-256 hashing and the Merkle
    root computation: the returned root is always ``None`` and every
    returned :class:`~pitloom.core.project.ProjectFile` has
    ``digest_sha256=None``. Only meaningful when *scan_file_headers*
    and *detect_content_type* are both off too -- otherwise each
    file's bytes are already read for those scanners and hashing them
    on top is nearly free. A file that fails to open is still detected
    (a cheap open/close probe replaces the full read) so a genuine
    access failure is still warned about and skipped, same as when
    hashing is on.

    A Git LFS pointer is flagged, its text never scanned, and recorded by
    its ``oid`` (the root is the one after ``git lfs pull``); with
    *bytes_as_is* (the hook: ``RECORD`` hashes the pointer text), or when
    a build extracted it, by its own digests (see
    :func:`~pitloom.core.file_hash.digest_fields`).

    In a Git URL's clone a file outside the repository is left out unread
    (:func:`~pitloom.core._models_wheel_clone.drop_outside_clone`).

    A discovered file that exists but cannot be read (permissions, a
    race) gets one ``WARNING:`` naming its project-relative path and is
    left out; the other files are still returned. A directory the
    backend's walk could not list gets one ``WARNING:`` too (see
    :mod:`pitloom.core._models_wheel_unlistable`); nothing under it can
    be in the result, though the backend may have excluded it anyway.

    *build_options* (``allow`` on) opts into the build-and-read
    mechanism as a fallback when static discovery has no module for the
    backend or that backend's own static discovery fails -- this
    executes third-party build-time code from *project_dir* (subprocess;
    may install build-requires from the network unless ``no_isolation``),
    bounded by ``timeout``. Off by default; deliberately has no
    ``[tool.pitloom]`` config-file equivalent (unlike every other keyword
    here) -- the target project's own config must never be able to
    silently opt itself into code execution for whoever scans it. A
    ``no_isolation``/``timeout`` given without ``allow`` gets one
    ``WARNING:`` per flag from :meth:`~pitloom.core.build_options.BuildOptions.settle`,
    called here -- a no-op for a caller that already settled its build
    options earlier (e.g. a CLI command handler), so this is only ever
    the first (and only) warning for a direct library caller of this
    function.
    """
    project_dir = project_dir.resolve()
    build_options = build_options.settle(project_dir)
    parse_header = None
    if scan_file_headers:
        # pylint: disable-next=import-outside-toplevel
        from pitloom.extract._file_headers import read_file_header

        parse_header = read_file_header

    detect_content = None
    if detect_content_type:
        # pylint: disable-next=import-outside-toplevel
        from pitloom.extract._file_headers import (
            guess_content_type,
            require_magika_available,
        )

        if content_type_detector == "magika":
            require_magika_available()
        detect_content = guess_content_type

    scan_config = FileScanConfig(
        parse_header=parse_header,
        detect_content=detect_content,
        content_type_overrides=content_type_overrides,
        content_type_detector=content_type_detector,
        bytes_as_is=bytes_as_is,
        override_sources=override_sources(content_type_overrides, project_dir),
    )

    # Owns signal handling until this returns, unless the caller entered
    # its own guard first (see pitloom.core.build_signals).
    with TerminationGuard():
        cleanup_discovery = _noop_cleanup
        # Every exit but the last return runs the cleanup handed over: a
        # caller's outer guard removes it only if the error reaches it.
        try:
            try:
                with warn_unlistable_dirs(project_dir):
                    included_files, cleanup_discovery = _discover_included_files(
                        project_dir,
                        assume_backend=assume_backend,
                        build=build_options.settings(),
                    )
            except InternalError:
                raise
            # pylint: disable-next=broad-exception-caught
            except Exception:
                cleanup_discovery()
                return _discovery_failure_result()
            included_files = drop_outside_clone(included_files, project_dir)
            registry = (
                None
                if exclude_path is None
                else _DeclaredRegistry(exclude_path, project_dir)
            )
            scanned = _scan_included_files(
                (
                    included_files
                    if registry is None
                    else registry.without_copy(included_files)
                ),
                project_dir,
                need_bytes=(
                    scan_file_headers or detect_content_type or not skip_merkle_root
                ),
                skip_merkle_root=skip_merkle_root,
                scan_config=scan_config,
                registry=registry,
            )
            if registry is not None and registry.left_out:
                on_left_out(registry.path)
        except BaseException:
            cleanup_discovery()
            raise
        if scanned is None:
            cleanup_discovery()
            return _discovery_failure_result()
        merkle_root, project_files = scanned
        return merkle_root, project_files, cleanup_discovery


def _scan_included_files(
    included_files: list[IncludedFile],
    project_dir: Path,
    *,
    need_bytes: bool,
    skip_merkle_root: bool,
    scan_config: FileScanConfig,
    registry: _DeclaredRegistry | None = None,
) -> tuple[str | None, list[ProjectFile]] | None:
    """Hash and scan *included_files*: ``(merkle_root, project_files)``,
    or ``None`` when none of them is a readable regular file.

    A missing or non-regular path is skipped silently (one gone between
    its ``stat()`` and its read too), and so is the *registry* file,
    matched by the same ``stat()``; a file that exists but cannot be read
    gets one ``file-unreadable`` ``WARNING:`` and is skipped alone. See
    :func:`get_wheel_files` for *need_bytes*/*skip_merkle_root*."""
    project_files: list[ProjectFile] = []
    file_entries: list[tuple[str, bytes]] = []
    for included_file in included_files:
        source = Path(included_file.path)
        try:
            source_stat = stat_if_present(source)
            if source_stat is None or not stat.S_ISREG(source_stat.st_mode):
                continue
            if registry is not None and registry.is_registry(source, source_stat):
                continue
            project_file, digest_bytes = _build_project_file_entry(
                source,
                included_file,
                project_dir,
                need_bytes=need_bytes,
                skip_merkle_root=skip_merkle_root,
                scan_config=scan_config,
            )
        except OSError as exc:
            if not is_missing_errno(exc):  # gone since the stat(): absent
                warn_file_unreadable(
                    log,
                    exc,
                    file=project_relative_or_fallback(
                        _physical_path(source, project_dir, built=included_file.built),
                        included_file.distribution_path,
                    ),
                    use="for file scanning",
                )
            continue
        project_files.append(project_file)
        if digest_bytes is not None:
            file_entries.append((project_file.distribution_path, digest_bytes))
    if not project_files:
        return None

    # Discovery order isn't guaranteed stable across runs/filesystems
    # (e.g. setuptools' find_all_modules() uses glob.glob() with no
    # sort) -- sort both the Merkle-root input and the returned file
    # list by distribution_path so the SBOM is bit-for-bit identical
    # across builds of the same, unchanged project.
    project_files.sort(key=lambda project_file: project_file.distribution_path)
    if skip_merkle_root:
        return None, project_files

    file_entries.sort(key=operator.itemgetter(0))
    # pylint: disable-next=import-outside-toplevel,cyclic-import
    from pitloom.core.models import _build_merkle_tree

    return _build_merkle_tree([digest for _, digest in file_entries]), project_files
